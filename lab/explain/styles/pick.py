"""lab/explain/styles/pick.py: which visual style an explain Short uses (owner decision 2026-12-11).

Target mix: 3D ~50 %, cartoon acting ~30 %, AI pictures ~20 %; "classic" (the current Explain look) is the fallback.

  python lab/explain/styles/pick.py --channel worldinnumbers [--date 2026-12-11] [--slot am] [--json]

Rules (all deterministic, no model call, no randomness):
- Weights: setting `explain_style_weights` (JSON object) or env EXPLAIN_STYLE_WEIGHTS, default DEFAULT_WEIGHTS.
- Live gate: a style is only picked once it is live: setting `explain_styles_live` (JSON list) or env
  EXPLAIN_STYLES_LIVE ("cartoon,pictures"). Default: only "classic" is live, so production is unchanged until the
  owner flips the setting. A style that is not live gives its share to "classic".
- Channel gate: channel.json `explain_styles.disabled` (list) and setting `explain_styles_disabled`
  ({"<channel>": [...]}) switch styles off per channel; a channel with `explain_styles.no_people: true` (Islam
  Heritage: never depict prophets/companions or faces of real people) can never get a style that draws people,
  whatever the settings say.
- Order: one fixed cycle per channel built so every style gets its share and no style runs twice in a row (only
  impossible when one style weighs more than half). Slot n = days since EPOCH * 3 + slot index (am/pm/eve); the
  channel's cycle is offset by a hash of its key so channels do not all show the same style at once.
- Override: env LAB_STYLE=<style> forces a style (samples, owner retries); "auto" or empty = the rules above.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPLAIN = HERE.parent

STYLES = ("classic", "3d", "cartoon", "pictures")
DEFAULT_WEIGHTS = {"3d": 0.5, "cartoon": 0.3, "pictures": 0.2}
DEFAULT_LIVE = ("classic",)
# Styles that draw people/characters. Islam Heritage (no_people) never gets these: no prophets, companions or faces.
# 3d has no human characters at all, and plan.py ONLY_TOPICS limits this channel to its own machine/building scenes.
DRAWS_PEOPLE = {"cartoon", "pictures"}
SLOTS = ("am", "pm", "eve")
EPOCH = dt.date(2026, 1, 1)
UNITS = 20   # weights are rounded to 5 % steps; the cycle is at most 20 slots long


# ------------------------------------------------------------------ settings (Supabase; quietly absent offline)
def _setting(name: str):
    url, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not (url and key):
        return None
    try:
        r = urllib.request.Request(f"{url}/rest/v1/settings?select=value&key=eq." + urllib.parse.quote(name),
                                   headers={"apikey": key, "Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(r, timeout=15) as resp:
            rows = json.loads(resp.read() or b"[]")
        v = rows[0]["value"] if rows else None
        return json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v
    except Exception as e:   # a settings hiccup never stops a Short: defaults apply
        print(f"style settings: {name} skipped ({type(e).__name__})", file=sys.stderr, flush=True)
        return None


def _env_json(name: str):
    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return [x.strip() for x in raw.split(",") if x.strip()]


def channel_rules(channel: str) -> dict:
    p = EXPLAIN / "channels" / channel / "channel.json"
    cfg = json.loads(p.read_text()) if p.exists() else {}
    return cfg.get("explain_styles") or {}


def allowed(channel: str, style: str, disabled_setting: dict | None = None) -> tuple[bool, str]:
    """(ok, reason). Classic is always allowed (it is the fallback)."""
    if style == "classic":
        return True, ""
    if style not in STYLES:
        return False, f"unknown style {style!r}"
    rules = channel_rules(channel)
    if rules.get("no_people") and style in DRAWS_PEOPLE:
        return False, "channel never depicts people (explain_styles.no_people)"
    if style in (rules.get("disabled") or []):
        return False, "disabled in channel.json"
    if style in ((disabled_setting or {}).get(channel) or []):
        return False, "disabled by setting explain_styles_disabled"
    return True, ""


def effective_weights(channel: str, weights: dict | None = None, live=None, disabled: dict | None = None) -> dict:
    """Weights after the live and channel gates; whatever is switched off goes to classic."""
    w = {k: max(0.0, float(v)) for k, v in (weights or DEFAULT_WEIGHTS).items() if k in STYLES}
    live = set(live or DEFAULT_LIVE) | {"classic"}
    out = {s: v for s, v in w.items() if s != "classic" and s in live and allowed(channel, s, disabled)[0] and v > 0}
    total = sum(w.values()) or 1.0
    out = {s: v / total for s, v in out.items()}
    out["classic"] = max(0.0, 1.0 - sum(out.values()))
    return {s: round(v, 4) for s, v in out.items() if v > 0}


def cycle(weights: dict) -> list[str]:
    """A fixed order where each style appears in proportion to its weight and never twice in a row, also across the
    wrap-around, whenever no style weighs more than half: lay the styles out by count (largest first) and fill the
    even positions first, then the odd ones. Example 3d .5 / cartoon .3 / pictures .2 ->
    3d cartoon 3d cartoon 3d cartoon 3d pictures 3d pictures (10 slots, about 3.3 days)."""
    from math import gcd
    units = {s: round(v * UNITS) for s, v in weights.items()}
    units = {s: u for s, u in units.items() if u > 0} or {"classic": 1}
    g = 0
    for u in units.values():
        g = gcd(g, u)
    units = {s: u // g for s, u in units.items()}
    n = sum(units.values())
    flat = [s for s in sorted(units, key=lambda s: (-units[s], STYLES.index(s))) for _ in range(units[s])]
    seq: list[str] = [""] * n
    for s, pos in zip(flat, list(range(0, n, 2)) + list(range(1, n, 2))):
        seq[pos] = s
    return seq


def slot_of(now: dt.datetime | None = None) -> str:
    """Production crons: 07:30 am, 15:30 pm, 21:30 eve (UTC)."""
    h = (now or dt.datetime.now(dt.timezone.utc)).hour
    return "am" if h < 12 else "pm" if h < 19 else "eve"


def pick(channel: str, date: dt.date | None = None, slot: str | None = None, *, weights=None, live=None,
         disabled=None, force: str | None = None, use_settings: bool = True) -> dict:
    """-> {"style", "why", "weights", "cycle", "index", "date", "slot"} (never raises for bad settings)."""
    date = date or dt.datetime.now(dt.timezone.utc).date()
    slot = slot if slot in SLOTS else slot_of()
    if use_settings:
        weights = weights or _env_json("EXPLAIN_STYLE_WEIGHTS") or _setting("explain_style_weights")
        live = live or _env_json("EXPLAIN_STYLES_LIVE") or _setting("explain_styles_live")
        disabled = disabled or _setting("explain_styles_disabled")
    if not isinstance(weights, dict):
        weights = None
    if not isinstance(live, list):
        live = None
    if not isinstance(disabled, dict):
        disabled = None
    eff = effective_weights(channel, weights, live, disabled)
    seq = cycle(eff)
    n = (date - EPOCH).days * len(SLOTS) + SLOTS.index(slot)
    off = int(hashlib.sha256(channel.encode()).hexdigest(), 16) % len(seq)
    idx = (n + off) % len(seq)
    res = {"style": seq[idx], "why": "cycle", "weights": eff, "cycle": seq, "index": idx, "date": date.isoformat(),
           "slot": slot, "previous": seq[idx - 1]}
    force = (force if force is not None else os.environ.get("LAB_STYLE", "")).strip().lower()
    if os.environ.get("LAB_ACTING") == "1" and not force:   # explain-acting branch switch, kept for its samples
        force = "cartoon"
    if force and force != "auto":
        ok, why = allowed(channel, force, disabled)
        res.update({"style": force if ok else "classic", "why": f"forced by LAB_STYLE={force}" + ("" if ok else f" ({why}: classic)")})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--date", default="")
    ap.add_argument("--slot", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = pick(a.channel, dt.date.fromisoformat(a.date) if a.date else None, a.slot or None)
    print(json.dumps(r) if a.json else r["style"])


if __name__ == "__main__":
    main()
