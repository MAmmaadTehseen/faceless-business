"""lab/kit/llm.py: step client for lab Shorts. One config maps each step to provider:model.

- Config lab/kit/llm_config.json; env LAB_STEP_<NAME>=provider:model overrides one step.
- Providers: anthropic (api.anthropic.com) and lunaroute (LUNAROUTE_BASE_URL). Never falls back.
- Prompted JSON, local schema validation, exactly one repair call, then raises.
- Every call (including the repair and failed HTTP attempts) is logged to <out>/costs.json with
  model, tokens, USD and seconds. A budget (max_usd) is checked before each call.
- Keys come from the environment only and are never printed.
"""
from __future__ import annotations

import base64
import json
import os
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
    """Gateway busy or briefly down (429/5xx, dropped connection): worth waiting for."""


class TokensOut(StepFailed):
    """The reply was cut at max_tokens."""


TRANSIENT_HTTP = {408, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}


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
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.max_usd = max_usd
        self.timeout = timeout
        self.log_path = self.out / "costs.json"
        self.log: list[dict] = json.loads(self.log_path.read_text()) if self.log_path.exists() else []

    # ---- config ----
    def route(self, step: str) -> tuple[str, str]:
        spec = os.environ.get(f"LAB_STEP_{step.upper()}") or self.cfg["steps"].get(step)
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
        # LAB_NO_THINKING (comma list) only affects LunaRoute calls: free sample runs reroute
        # Anthropic steps to GLM, which otherwise thinks itself to max_tokens.
        extra = [s.strip() for s in os.environ.get("LAB_NO_THINKING", "").split(",") if s.strip()]
        if step in self.cfg.get("thinking_disabled", []) or (prov == "lunaroute" and step in extra):
            body["thinking"] = {"type": "disabled"}
        req = urllib.request.Request(base.rstrip("/") + "/v1/messages", json.dumps(body).encode(), {
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json",
            "user-agent": "shorts-lab"})
        # fail-rare sprint 2026-12-16: a busy or briefly broken gateway (429/5xx, reset connection) is waited out on
        # both providers instead of failing the Short; a timeout or a client error still fails the step at once
        waits = [20, 40, 80, 120, 180] if prov == "lunaroute" else [20, 60, 120]
        while True:
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                detail = e.read()[:400].decode("utf-8", "replace")
                err = f"{prov} HTTP {e.code} on step {step!r}: {detail}"
                if e.code not in TRANSIENT_HTTP:
                    raise StepFailed(err) from None
            except (ConnectionResetError, ConnectionRefusedError) as e:
                err = f"{prov} {type(e).__name__} on step {step!r}: {str(e)[:200]}"
            except urllib.error.URLError as e:
                err = f"{prov} URLError on step {step!r}: {str(e)[:200]}"
                if not isinstance(e.reason, (ConnectionResetError, ConnectionRefusedError)):
                    raise StepFailed(err) from None
            except (TimeoutError, ConnectionError, OSError) as e:
                # a slow gateway is a failed step (the caller falls back / tries the next topic), not a crash
                raise StepFailed(f"{prov} {type(e).__name__} on step {step!r}: {str(e)[:200]}") from None
            if not waits:
                raise StepFailed(err + " (after retries)")
            w = waits.pop(0)
            print(f"{step}: gateway busy ({err[:80]}), waiting {w} s", flush=True)
            time.sleep(w)

    def call(self, step: str, prompt: str, images: list[Path] | None = None, max_tokens: int = 2000,
             attempt: str = "main") -> str:
        """fail-rare sprint 2026-12-16: a reply cut at max_tokens is asked again once with twice the room (16000 at most);
        the per-run USD cap still applies to the second attempt"""
        try:
            return self._call_once(step, prompt, images, max_tokens, attempt)
        except TokensOut:
            if max_tokens >= 16000:
                raise
            big = min(max_tokens * 2, 16000)
            print(f"{step}: reply cut off, asking again with max_tokens {big}", flush=True)
            return self._call_once(step, prompt, images, big, attempt + "-long")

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
        """Prompted JSON + local validation (+ optional extra check fn returning errors) + one repair."""
        full = prompt + "\n\nReply with one JSON object only, matching this JSON Schema:\n" + json.dumps(schema)
        text = self.call(step, full, images, max_tokens)
        errs = self._errors(text, schema, check)
        if not errs:
            return extract_json(text)
        repair = (full + "\n\nYour previous reply was:\n" + text[:6000] + "\n\nIt failed validation:\n- " +
                  "\n- ".join(errs[:20]) + "\nReturn the corrected JSON object only.")
        for n in (1, 2):   # two repairs (fail-rare sprint 2026-12-16: a single bad repair killed ~7 Shorts a week)
            text = self.call(step, repair, images, max_tokens, attempt="repair" if n == 1 else f"repair{n}")
            errs = self._errors(text, schema, check)
            if not errs:
                return extract_json(text)
            repair = (full + "\n\nYour previous reply was:\n" + text[:6000] + "\n\nIt failed validation:\n- " +
                      "\n- ".join(errs[:20]) + "\nReturn the corrected JSON object only.")
        raise StepFailed(f"step {step}: invalid after two repairs: {errs[:5]}")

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
