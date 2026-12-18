"""lab/kit/llm.py: step client for lab Shorts. One config maps each step to provider:model.

- Config lab/kit/llm_config.json; env LAB_STEP_<NAME>=provider:model overrides one step. A step that the env
  override routes to lunaroute runs with thinking disabled (structured output; GLM thinks itself to max_tokens).
  Env LAB_STEP_MAX_TOKENS_<NAME>=N raises that step's token ceiling to at least N (never lowers it), and
  LAB_STEP_RETRIES_<NAME>=N repeats a failed call (HTTP error, timeout, max_tokens, empty reply) up to N times.
  Used by hold mode (daily-shorts.yml, lab_hold_mode) when Claude is unavailable; verdict thresholds are unchanged.
  Env LAB_STEP_PANEL_<NAME>=provider:model,provider:model,... runs that JSON step once per listed model and merges the
  replies strictly (merge_votes: a checked item agrees only if every vote agrees; a score is the lowest vote, blocking
  items are the union). A vote that errors is skipped (logged); at least one must succeed. Hold mode uses it so free
  models, which miss errors at random (lab/gates study, 2026-12-11), must agree. LAB_BACKOFF_S="30,90,180" overrides the
  busy-gateway waits.
- Providers: anthropic (api.anthropic.com) and lunaroute (LUNAROUTE_BASE_URL). Never falls back.
- Prompted JSON, local schema validation, exactly one repair call, then raises.
- Every call (including the repair and failed HTTP attempts) is logged to <out>/costs.json with
  model, tokens, USD and seconds. A budget (max_usd) is checked before each call.
- Keys come from the environment only and are never printed.
"""
from __future__ import annotations

import base64
import http.client
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

CONFIG = Path(__file__).with_name("llm_config.json")


class BudgetExceeded(RuntimeError):
    pass


class StepFailed(RuntimeError):
    pass


class Transient(StepFailed):
    """Gateway busy or briefly down (429/5xx): worth waiting for. retry_after: the server's Retry-After seconds, if sent."""

    def __init__(self, msg: str, retry_after: float | None = None):
        super().__init__(msg)
        self.retry_after = retry_after


class TokensOut(StepFailed):
    """The reply was cut at max_tokens."""


TRANSIENT_HTTP = {408, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}
BACKOFF_S = (20, 60, 120)
MAX_WAIT_S = 180   # a Retry-After above this is capped
JITTER = 0.25      # up to +25 % per wait, so parallel matrix jobs hit by the same 429 do not retry in lockstep


def backoff_wait(base: float, retry_after: float | None = None, rnd=random.random) -> float:
    """Seconds to wait before the next try: the larger of our step and the server's Retry-After (capped), plus jitter."""
    w = min(max(float(base), float(retry_after or 0)), MAX_WAIT_S)
    return round(w * (1 + JITTER * rnd()), 1)


def _retry_after(headers) -> float | None:
    try:
        v = (headers or {}).get("Retry-After")
        return float(v) if v is not None and str(v).strip().replace(".", "", 1).isdigit() else None
    except Exception:   # noqa: BLE001 - an odd header never breaks the call
        return None


def env_backoff() -> list[float]:
    try:
        return [float(x) for x in os.environ.get("LAB_BACKOFF_S", "").split(",") if x.strip()]
    except ValueError:
        return []


ITEM_KEYS = ("n", "code", "id", "index")


def merge_votes(votes: list[dict], models: list[str] | None = None) -> dict:
    """Strict merge of several replies to the same JSON step (hold-mode panels).
    - Checked items (an 'items' list of dicts with 'agree'): an item agrees only if every vote has it and agrees;
      the notes of the votes that disagreed (or skipped it) are kept.
    - Otherwise per top-level field: numbers -> lowest, booleans -> all true, lists of strings -> union in order,
      strings -> distinct values joined, anything else -> the first vote's. A judge thus keeps its lowest score and every
      blocking item any vote found. '_votes' records each vote's model and score / disagreements."""
    models = models or [f"vote{i + 1}" for i in range(len(votes))]
    if len(votes) == 1:
        return votes[0]
    first = votes[0]
    items = first.get("items") if isinstance(first, dict) else None
    if isinstance(items, list) and items and all(isinstance(i, dict) and "agree" in i for i in items):
        key = next((k for k in ITEM_KEYS if all(k in i for i in items)), None)
        if key is not None:
            order, by = [], {}
            for m, v in zip(models, votes):
                for it in v.get("items", []):
                    if isinstance(it, dict) and key in it:
                        if it[key] not in by:
                            order.append(it[key])
                            by[it[key]] = {}
                        by[it[key]][m] = it
            out = []
            for k in order:
                got = by[k]
                agree = len(got) == len(models) and all(it.get("agree") is True for it in got.values())
                base = dict(next(iter(got.values())))
                notes = [f"{m}: {it.get('note', '')}" for m, it in got.items() if it.get("agree") is not True]
                notes += [f"{m}: did not check it" for m in models if m not in got]
                base.update({"agree": agree, "note": " | ".join(notes)[:1200] if notes else base.get("note", "")})
                out.append(base)
            merged = dict(first)
            merged["items"] = out
            merged["_votes"] = [{"model": m, "disagree": sum(1 for it in v.get("items", []) if isinstance(it, dict)
                                                            and it.get("agree") is not True)} for m, v in zip(models, votes)]
            return merged
    merged = {}
    for k, v0 in first.items():
        vals = [v.get(k) for v in votes if k in v]
        if isinstance(v0, bool):
            merged[k] = all(x is True for x in vals)
        elif isinstance(v0, (int, float)) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals):
            merged[k] = min(vals)
        elif isinstance(v0, list) and all(isinstance(x, list) for x in vals) and all(isinstance(y, str) for x in vals for y in x):
            seen: list[str] = []
            for x in vals:
                seen += [y for y in x if y not in seen]
            merged[k] = seen
        elif isinstance(v0, str) and all(isinstance(x, str) for x in vals):
            merged[k] = " | ".join(dict.fromkeys(x for x in vals if x))[:1500]
        else:
            merged[k] = v0
    merged["_votes"] = [{"model": m, **({"score": v["score"]} if isinstance(v.get("score"), (int, float)) else {}),
                         **({"blocking": len(v["blocking"])} if isinstance(v.get("blocking"), list) else {})}
                        for m, v in zip(models, votes)]
    return merged


# ---------- minimal JSON Schema subset validator (no external deps) ----------
def validate(obj, schema: dict, path: str = "$") -> list[str]:
    errs: list[str] = []
    t = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool}
    if t == "number":
        if isinstance(obj, bool) or not isinstance(obj, (int, float)):
            return [f"{path}: expected number"]
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append(f"{path}: {obj} < {schema['minimum']}")
        if "maximum" in schema and obj > schema["maximum"]:
            errs.append(f"{path}: {obj} > {schema['maximum']}")
        return errs
    if t in types and not isinstance(obj, types[t]):
        return [f"{path}: expected {t}"]
    if "enum" in schema and obj not in schema["enum"]:
        errs.append(f"{path}: {obj!r} not in {schema['enum']}")
    if t == "string":
        if len(obj) < schema.get("minLength", 0):
            errs.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(obj) > schema["maxLength"]:
            errs.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            errs.append(f"{path}: {obj!r} does not match {schema['pattern']}")
    if t == "array":
        if len(obj) < schema.get("minItems", 0):
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(obj) > schema["maxItems"]:
            errs.append(f"{path}: more than {schema['maxItems']} items")
        for i, it in enumerate(obj):
            errs += validate(it, schema.get("items", {}), f"{path}[{i}]")
    if t == "object":
        for k in schema.get("required", []):
            if k not in obj:
                errs.append(f"{path}: missing {k}")
        props = schema.get("properties", {})
        for k, v in obj.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}")
    return errs


def extract_json(text: str):
    s = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if m:
        s = m.group(1).strip()
    i = min([p for p in (s.find("{"), s.find("[")) if p >= 0], default=-1)
    if i < 0:
        raise ValueError("no JSON in reply")
    obj, _ = json.JSONDecoder().raw_decode(s[i:])
    return obj


class Client:
    def __init__(self, out: Path, max_usd: float = 0.60, timeout: float = 300):
        self.cfg = json.loads(CONFIG.read_text())
        self.forced: dict[str, str] = {}   # step -> provider:model for the current panel vote
        self.dead: set[str] = set()         # panel models that failed once: skipped for the rest of this run
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.max_usd = max_usd
        self.timeout = timeout
        self.log_path = self.out / "costs.json"
        self.log: list[dict] = json.loads(self.log_path.read_text()) if self.log_path.exists() else []

    # ---- config ----
    def route(self, step: str) -> tuple[str, str]:
        spec = self.forced.get(step) or os.environ.get(f"LAB_STEP_{step.upper()}") or self.cfg["steps"].get(step)
        if not spec or ":" not in spec:
            raise StepFailed(f"no provider:model configured for step {step!r}")
        prov, model = spec.split(":", 1)
        if prov not in ("anthropic", "lunaroute"):
            raise StepFailed(f"unknown provider {prov!r} for step {step!r}")
        return prov, model

    def spent(self) -> float:
        return round(sum(r.get("usd", 0) for r in self.log), 6)

    def _price(self, prov: str, model: str) -> tuple[float, float]:
        if prov == "lunaroute":
            return (0.0, 0.0)
        p = self.cfg["prices"].get(model)
        if not p:
            raise StepFailed(f"no price for {model}; add it to llm_config.json")
        return float(p[0]), float(p[1])

    def _save(self) -> None:
        self.log_path.write_text(json.dumps(self.log, indent=1))

    # ---- HTTP ----
    def _post(self, prov: str, model: str, content, max_tokens: int, step: str) -> dict:
        if prov == "anthropic":
            base, key = "https://api.anthropic.com", os.environ.get("ANTHROPIC_API_KEY", "")
        else:
            base = os.environ.get("LUNAROUTE_BASE_URL") or "https://gw.lunaroute.com"
            key = os.environ.get("LUNAROUTE_API_KEY", "")
        if not key:
            raise StepFailed(f"{prov} key missing from environment for step {step!r}")
        body = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]}
        if step in self.cfg.get("thinking_disabled", []) or (
                prov == "lunaroute" and (os.environ.get(f"LAB_STEP_{step.upper()}") or step in self.forced)):
            body["thinking"] = {"type": "disabled"}
        req = urllib.request.Request(base.rstrip("/") + "/v1/messages", json.dumps(body).encode(), {
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json",
            "user-agent": "shorts-lab"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read()[:400].decode("utf-8", "replace")
            if e.code in TRANSIENT_HTTP:
                raise Transient(f"{prov} HTTP {e.code} on step {step!r}: {detail}", _retry_after(e.headers)) from None
            raise StepFailed(f"{prov} HTTP {e.code} on step {step!r}: {detail}") from None
        except (http.client.HTTPException, json.JSONDecodeError) as e:   # a reply cut off half-way killed a whole run (2026-12-18)
            raise Transient(f"{prov} {type(e).__name__} on step {step!r}: {str(e)[:200]}") from None
        except (ConnectionResetError, ConnectionRefusedError) as e:
            raise Transient(f"{prov} {type(e).__name__} on step {step!r}: {str(e)[:200]}") from None
        except urllib.error.URLError as e:
            if isinstance(e.reason, (ConnectionResetError, ConnectionRefusedError)):
                raise Transient(f"{prov} URLError on step {step!r}: {str(e)[:200]}") from None
            raise StepFailed(f"{prov} URLError on step {step!r}: {str(e)[:200]}") from None
        except (TimeoutError, ConnectionError, OSError) as e:
            # a slow or dropped gateway is a failed step (the caller falls back / tries the next topic), not a crash
            raise StepFailed(f"{prov} {type(e).__name__} on step {step!r}: {str(e)[:200]}") from None

    def call(self, step: str, prompt: str, images: list[Path] | None = None, max_tokens: int = 2000,
             attempt: str = "main") -> str:
        floor = os.environ.get(f"LAB_STEP_MAX_TOKENS_{step.upper()}", "")
        if floor.isdigit():
            max_tokens = max(max_tokens, int(floor))
        retries = os.environ.get(f"LAB_STEP_RETRIES_{step.upper()}", "")
        retries = int(retries) if retries.isdigit() else 0
        for n in range(retries + 1):
            try:
                return self._resilient(step, prompt, images, max_tokens, attempt if n == 0 else f"{attempt}-retry{n}")
            except StepFailed:
                if n >= retries:
                    raise
                print(f"{step}: call failed, retry {n + 1} of {retries}", flush=True)

    def _resilient(self, step: str, prompt: str, images, max_tokens: int, attempt: str) -> str:
        """Fail-rare sprint 2026-12-16 (7-day log: 13 max_tokens hits, 8 LunaRoute 429/503s were whole failed Shorts):
        a busy gateway (429/5xx) is waited out (BACKOFF_S), and a reply cut at max_tokens is asked again once with
        twice the room. The per-run USD cap (_call_once) still applies to every attempt."""
        waits = env_backoff() or list(BACKOFF_S)
        grown = False
        while True:
            try:
                return self._call_once(step, prompt, images, max_tokens, attempt)
            except Transient as e:
                if not waits:
                    raise StepFailed(str(e)) from None
                w = backoff_wait(waits.pop(0), getattr(e, "retry_after", None))
                print(f"{step}: gateway busy ({str(e)[:80]}), waiting {w}s", flush=True)
                time.sleep(w)
                attempt += "-wait"
            except TokensOut:
                if grown:
                    raise
                grown, max_tokens = True, min(max_tokens * 2, 16000)
                print(f"{step}: reply cut off, asking again with max_tokens {max_tokens}", flush=True)
                attempt += "-long"

    def _call_once(self, step: str, prompt: str, images: list[Path] | None, max_tokens: int, attempt: str) -> str:
        prov, model = self.route(step)
        pin, pout = self._price(prov, model)
        est_in = len(prompt) / 3.5 + 1600 * len(images or [])
        worst = (est_in * pin + max_tokens * pout) / 1e6
        if self.spent() + worst > self.max_usd:
            raise BudgetExceeded(f"step {step}: spent {self.spent():.3f} + worst case {worst:.3f} > max {self.max_usd:.2f} USD")
        content: list[dict] = []
        for img in images or []:
            mt = "image/png" if str(img).endswith(".png") else "image/jpeg"
            content.append({"type": "image", "source": {"type": "base64", "media_type": mt,
                                                        "data": base64.b64encode(Path(img).read_bytes()).decode()}})
        content.append({"type": "text", "text": prompt})
        t0 = time.time()
        row = {"step": step, "attempt": attempt, "provider": prov, "model": model}
        try:
            res = self._post(prov, model, content, max_tokens, step)
        except Exception as e:
            row.update({"seconds": round(time.time() - t0, 2), "in": 0, "out": 0, "usd": 0.0,
                        "error": str(e)[:300]})
            self.log.append(row)
            self._save()
            raise
        u = res.get("usage", {})
        tin = int(u.get("input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0) or 0) + int(u.get("cache_creation_input_tokens", 0) or 0)
        tout = int(u.get("output_tokens", 0))
        row.update({"seconds": round(time.time() - t0, 2), "in": tin, "out": tout,
                    "usd": round((tin * pin + tout * pout) / 1e6, 6), "stop": res.get("stop_reason")})
        self.log.append(row)
        self._save()
        text = "".join(b.get("text", "") for b in res.get("content", []) if b.get("type") == "text")
        if res.get("stop_reason") == "max_tokens":
            raise TokensOut(f"step {step}: hit max_tokens ({max_tokens})")
        if not text.strip():
            raise StepFailed(f"step {step}: empty reply")
        return text

    def json_step(self, step: str, prompt: str, schema: dict, images=None, max_tokens: int = 2000, check=None):
        """Prompted JSON + local validation (+ optional extra check fn returning errors) + one repair. With env
        LAB_STEP_PANEL_<STEP> set: one vote per listed model, merged strictly (merge_votes)."""
        panel = [x.strip() for x in os.environ.get(f"LAB_STEP_PANEL_{step.upper()}", "").split(",") if ":" in x]
        if not panel:
            return self._json_once(step, prompt, schema, images, max_tokens, check)
        votes, models, last = [], [], None
        live = [x for x in panel if x not in self.dead] or panel[:1]
        for i, spec in enumerate(live):
            self.forced[step] = spec
            try:
                votes.append(self._json_once(step, prompt, schema, images, max_tokens, check))
                name = spec.split(":", 1)[1]
                models.append(name if name not in models else f"{name}#{i + 1}")   # the same model may vote twice
            except BudgetExceeded:
                raise
            except StepFailed as e:   # a model that is down or keeps failing is skipped; the others still decide
                last = e
                if spec not in panel[:1]:
                    self.dead.add(spec)
                print(f"{step}: panel vote {spec} failed ({str(e)[:120]}); the other votes decide", flush=True)
            finally:
                self.forced.pop(step, None)
        if not votes:
            raise last or StepFailed(f"step {step}: no panel vote")
        merged = merge_votes(votes, models)
        errs = validate(merged, schema) + (list(check(merged)) if check else [])
        if errs:   # cannot happen for the verify/judge shapes; never hand on an invalid merge
            raise StepFailed(f"step {step}: merged panel reply invalid: {errs[:3]}")
        return merged

    def _json_once(self, step: str, prompt: str, schema: dict, images=None, max_tokens: int = 2000, check=None):
        full = prompt + "\n\nReply with one JSON object only, matching this JSON Schema:\n" + json.dumps(schema)
        text = self.call(step, full, images, max_tokens)
        errs = self._errors(text, schema, check)
        if not errs:
            return extract_json(text)
        repair = (full + "\n\nYour previous reply was:\n" + text[:6000] + "\n\nIt failed validation:\n- " +
                  "\n- ".join(errs[:20]) + "\nReturn the corrected JSON object only.")
        for n in (1, 2):   # two repairs (fail-rare sprint: ~7 Shorts a week died on a single bad repair)
            text = self.call(step, repair, images, max_tokens, attempt=f"repair{n}" if n > 1 else "repair")
            errs = self._errors(text, schema, check)
            if not errs:
                return extract_json(text)
            repair = (full + "\n\nYour previous reply was:\n" + text[:6000] + "\n\nIt failed validation:\n- " +
                      "\n- ".join(errs[:20]) + "\nReturn the corrected JSON object only.")
        rescue = getattr(check, "salvage", None)   # the caller can mend what is left in code (one bad picture, not the story)
        if rescue:
            try:
                obj = rescue(extract_json(text))
            except Exception as e:  # noqa: BLE001 - a failed rescue is the old failure
                obj = print(f"{step}: rescue failed: {str(e)[:160]}", flush=True)
            if obj is not None and not validate(obj, schema):
                print(f"{step}: rescued in code after {errs[:3]}", flush=True)
                return obj
        raise StepFailed(f"step {step}: invalid after one repair: {errs[:5]}")

    @staticmethod
    def _errors(text, schema, check) -> list[str]:
        try:
            obj = extract_json(text)
        except Exception as e:
            return [f"not JSON: {e}"]
        errs = validate(obj, schema)
        if not errs and check:
            errs = list(check(obj))
        return errs
