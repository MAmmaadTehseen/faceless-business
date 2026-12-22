"""Integration health: checks every account/token/service and writes the result to the
settings table as `integration_health`, which the dashboard's owner-only Accounts page reads.

Runs from .github/workflows/health.yml (every 6 h, and on demand from the dashboard) or locally:
    python -m pipeline.health            # check and write
    python -m pipeline.health --print    # check and print, write nothing

Rules: tokens never leave this process. Results carry only status, plain text and names.
Every detail string passes through `redact()`, which strips any secret value from the env.
Each check returns {"status": green|amber|red, "detail": str, "fix": str, "checked_at": iso}.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

log = logging.getLogger("health")

ROOT = Path(__file__).resolve().parent.parent
CHANNELS_DIR = ROOT / "channels"
GRAPH = "https://graph.facebook.com/v21.0"
IG = "https://graph.instagram.com/v21.0"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DEFAULT_CHANNEL = "futurework"
# Owner dropped these on 2026-12-04: not checked, not shown on the Accounts page.
RETIRED = {"futurework", "tradewinds", "filmreview"}
IG_TOKEN_DAYS = 60
FB_SCOPES = ("pages_manage_posts", "pages_read_engagement", "pages_manage_engagement", "read_insights")
WORKFLOWS = ("daily-shorts.yml", "sync.yml", "engage.yml")
GLOBAL_SECRETS = ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "ANTHROPIC_API_KEY", "LUNAROUTE_API_KEY",
                  "YT_CLIENT_ID", "YT_CLIENT_SECRET", "GDRIVE_REFRESH_TOKEN", "HOMELAB_SSH_KEY",
                  "TS_OAUTH_CLIENT_ID", "TS_OAUTH_SECRET")
CHANNEL_SECRETS = ("YT_REFRESH_TOKEN", "META_ACCESS_TOKEN", "META_PAGE_ID", "META_IG_USER_ID", "IG_ACCESS_TOKEN")
# One probe per migration: a column (table.column) or a read-only function (rpc:name).
MIGRATION_PROBES = {
    "002": "content.channel", "003": "articles.id", "004": "quota_log.day", "005": "comments.reply_text",
    "006": "articles.faqs", "007": "content.media_url", "008": "hub_events.ts", "009": "articles.updated_at",
    "010": "quota_log.uploads", "013": "articles.thumbnail_path", "014": "recap_films.content_hash",
    "015": "publications.status_changed_at", "017": "rpc:latest_metrics", "018": "rpc:banked_summary",
    "022": "views_daily.day", "023": "rpc:db_size_bytes", "024": "knowledge_chunks.kind",
}
DB_LIMIT_MB = 500  # Supabase free plan database size limit
SECRET_NAME = re.compile(r"(TOKEN|SECRET|KEY|PASSWORD)", re.I)


def now() -> datetime:
    return datetime.now(timezone.utc)


def redact(text: Any) -> str:
    """Plain one-line text with every secret-looking env value removed."""
    s = str(text)
    for name, value in os.environ.items():
        if value and len(value) >= 8 and SECRET_NAME.search(name) and value in s:
            s = s.replace(value, "[hidden]")
    s = re.sub(r"(access_token|refresh_token|key)=[^&\s]+", r"\1=[hidden]", s)
    return " ".join(s.split())[:300]


def result(status: str, detail: str, fix: str = "", **extra) -> dict:
    out = {"status": status, "detail": redact(detail), "fix": fix, "checked_at": now().isoformat(timespec="seconds")}
    out.update(extra)
    return out


def _error_text(resp) -> str:
    try:
        body = resp.json()
    except Exception:
        return f"HTTP {resp.status_code}"
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        return err.get("message") or err.get("type") or f"HTTP {resp.status_code}"
    if isinstance(err, str):
        return body.get("error_description") or err
    return f"HTTP {resp.status_code}"


# ---------------------------------------------------------------- channels

def channel_configs() -> list[dict]:
    """Every channel with a channel.json, plus channels that only have local.json (film review)."""
    out = []
    for d in sorted(p for p in CHANNELS_DIR.iterdir() if p.is_dir() and p.name not in RETIRED):
        for name in ("channel.json", "local.json"):
            f = d / name
            if f.exists():
                cfg = json.loads(f.read_text())
                out.append({"key": d.name, "name": cfg.get("name", d.name), "handle": cfg.get("handle", ""),
                            "instagram_handle": cfg.get("instagram_handle", "")})
                break
    return out


def channel_env(key: str, base: str) -> str:
    v = os.getenv(f"{base}_{key.upper()}")
    if v:
        return v
    return os.getenv(base, "") if key == DEFAULT_CHANNEL else ""


def missing_fix(names: list[str], default: str) -> str:
    """On GitHub a missing token usually means the secret was never added, not that the login broke."""
    if os.getenv("GITHUB_ACTIONS") == "true":
        return f"Add GitHub secret {' + '.join(names)} (value is in your .env): gh secret set NAME"
    return default


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def check_youtube(key: str, name: str, http=requests) -> dict:
    token = channel_env(key, "YT_REFRESH_TOKEN")
    if not token:
        return result("red", "No YouTube refresh token.", missing_fix([secret_names(key)[0]], f"Run: python scripts/youtube_auth.py steps {key}"))
    cid, secret = os.getenv("YT_CLIENT_ID"), os.getenv("YT_CLIENT_SECRET")
    if not (cid and secret):
        return result("red", "YouTube app client ID/secret missing.", "Add YT_CLIENT_ID and YT_CLIENT_SECRET secrets.")
    try:
        r = http.post(TOKEN_URL, data={"client_id": cid, "client_secret": secret, "refresh_token": token,
                                       "grant_type": "refresh_token"}, timeout=20)
        if r.status_code != 200:
            return result("red", f"Login expired: {_error_text(r)}", f"Re-authorise: python scripts/youtube_auth.py steps {key}")
        access = r.json()["access_token"]
        r = http.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": f"Bearer {access}"}, timeout=20)
        if r.status_code != 200:
            return result("red", f"Channel read failed: {_error_text(r)}", "Check the YouTube Data API in Google Cloud.")
        items = r.json().get("items") or []
        if not items:
            return result("red", "Token works but has no channel.", f"Re-authorise and pick the {name} brand account.")
        sn = items[0]["snippet"]
        title, handle = sn.get("title", ""), (sn.get("customUrl") or "").lstrip("@")
        ident = {"title": title, "id": items[0].get("id", ""), "handle": handle}
        if _norm(title) != _norm(name):
            return result("amber", f"Token is for '{title}', expected '{name}'.",
                          f"Re-authorise with the {name} brand account.", identity=ident)
        return result("green", f"Works: {title}" + (f" (@{handle})" if handle else ""), identity=ident)
    except Exception as e:
        return result("red", f"Check failed: {e}", "Try again later; if it stays red, re-authorise.")


def ig_token(db, key: str) -> tuple[str, str]:
    """(token, source). The refreshed copy in settings wins over the env seed, like pipeline/publish/meta.py."""
    tok = None
    try:
        tok = db.setting(f"ig_token_{key}") if db else None
    except Exception:
        tok = None
    if tok:
        return tok, "settings"
    return channel_env(key, "IG_ACCESS_TOKEN"), "env"


def check_instagram(db, key: str, handle: str, http=requests) -> dict:
    from .publish import meta
    if meta.ig_paused(key):  # setting instagram_paused: no Instagram request at all
        return result("amber", "Not checked: Instagram is paused.", "")
    tok, _ = ig_token(db, key)
    if not tok:
        return result("red", "No Instagram token.", missing_fix([f"IG_ACCESS_TOKEN_{key.upper()}", f"META_IG_USER_ID_{key.upper()}"],
                      "Create one in the Meta app (Instagram Login) and set IG_ACCESS_TOKEN_" + key.upper() + "."))
    try:
        r = http.get(f"{IG}/me", params={"fields": "user_id,username", "access_token": tok}, timeout=20)
        if r.status_code != 200:
            return result("red", f"Token rejected: {_error_text(r)}",
                          "Make a new Instagram token in the Meta app and update the secret.")
        me = r.json()
        ident = {"username": me.get("username", ""), "id": str(me.get("user_id") or me.get("id") or "")}
    except Exception as e:
        return result("red", f"Check failed: {e}", "Try again later.")
    refreshed = None
    try:
        refreshed = db.setting(f"ig_token_refreshed_{key}") if db else None
    except Exception:
        pass
    days_left, basis = None, "refreshed"
    start = refreshed
    if not start and db is not None:
        # No refresh recorded: count from the first time this exact token was seen (a short hash, never the token).
        fp = hashlib.sha256(tok.encode()).hexdigest()[:16]
        try:
            seen = db.setting(f"ig_token_seen_{key}") or {}
            if seen.get("fp") != fp:
                seen = {"fp": fp, "at": now().isoformat(timespec="seconds")}
                db.set_setting(f"ig_token_seen_{key}", seen)
            start, basis = seen["at"], "first seen"
        except Exception:
            start = None
    if start:
        try:
            days_left = (datetime.fromisoformat(start) + timedelta(days=IG_TOKEN_DAYS) - now()).days
        except ValueError:
            days_left = None
    if handle and ident["username"] and _norm(handle) != _norm(ident["username"]):
        return result("amber", f"Token is for @{ident['username']}, expected @{handle}.",
                      "Check the token belongs to this channel.", identity=ident, days_left=days_left)
    if days_left is None:
        return result("amber", f"Works (@{ident['username']}); expiry date unknown (no refresh recorded).",
                      "Sync's token refresh has never saved a date; check sync logs for 'instagram token refresh'.",
                      identity=ident, days_left=None)
    if days_left <= 0:
        return result("red", "Token expired.", "Make a new Instagram token in the Meta app.", identity=ident, days_left=days_left)
    if days_left < 10:
        return result("amber", f"Works, but expires in {days_left} days and refresh is not working.",
                      "Check sync logs for 'instagram token refresh failed'.", identity=ident, days_left=days_left)
    left = f"{days_left} days left" if basis == "refreshed" else f"about {days_left} days left (counted from first check)"
    return result("green", f"Works (@{ident['username']}), {left}", identity=ident, days_left=days_left)


def check_facebook(key: str, http=requests) -> dict:
    tok, page_id = channel_env(key, "META_ACCESS_TOKEN"), channel_env(key, "META_PAGE_ID")
    if not (tok and page_id):
        return result("red", "No Facebook Page token or Page ID.", missing_fix(
            [f"META_ACCESS_TOKEN_{key.upper()}", f"META_PAGE_ID_{key.upper()}"],
            f"Run scripts/meta_page_env.py and set META_ACCESS_TOKEN_{key.upper()} + META_PAGE_ID_{key.upper()}."))
    try:
        r = http.get(f"{GRAPH}/me", params={"fields": "id,name,link", "access_token": tok}, timeout=20)
        if r.status_code != 200:
            return result("red", f"Token rejected: {_error_text(r)}",
                          "Regenerate the Page token (Graph API Explorer) and run scripts/meta_page_env.py.")
        me = r.json()
        ident = {"name": me.get("name", ""), "id": me.get("id", ""),
                 "link": me.get("link") or f"https://www.facebook.com/{me.get('id', page_id)}"}
        if me.get("id") != page_id:
            return result("amber", f"Token is for '{ident['name']}', not Page {page_id}.",
                          "Set the right Page token for this channel.", identity=ident)
        app_id, app_secret = os.getenv("META_APP_ID"), os.getenv("META_APP_SECRET")
        if not (app_id and app_secret):
            return result("amber", f"Works ({ident['name']}); permissions not checked.",
                          "Add META_APP_ID and META_APP_SECRET secrets so permissions can be checked.", identity=ident)
        r = http.get(f"{GRAPH}/debug_token", params={"input_token": tok, "access_token": f"{app_id}|{app_secret}"}, timeout=20)
        data = (r.json() or {}).get("data", {}) if r.status_code == 200 else {}
        if not data:
            return result("amber", f"Works ({ident['name']}); permission check failed: {_error_text(r)}", "", identity=ident)
        if not data.get("is_valid", False):
            return result("red", "Token is no longer valid.", "Regenerate the Page token.", identity=ident)
        missing = [s for s in FB_SCOPES if s not in (data.get("scopes") or [])]
        expires = int(data.get("expires_at") or 0)
        if missing:
            return result("amber", f"Works ({ident['name']}) but lacks: {', '.join(missing)}",
                          "Regenerate the user token with these permissions, then run scripts/meta_page_env.py.",
                          identity=ident, missing=missing)
        if expires and datetime.fromtimestamp(expires, timezone.utc) - now() < timedelta(days=10):
            return result("amber", f"Works ({ident['name']}), expires soon.", "Regenerate the Page token.", identity=ident)
        return result("green", f"Works ({ident['name']}), all permissions", identity=ident)
    except Exception as e:
        return result("red", f"Check failed: {e}", "Try again later.")


def present_secrets() -> set[str] | None:
    """Names of GitHub Actions secrets. In Actions: env names the workflow mapped and that are non-empty
    (health.yml maps every expected secret). Locally: `gh secret list` (names only). None = unknown."""
    if os.getenv("GITHUB_ACTIONS") == "true":
        return {k for k, v in os.environ.items() if v}
    try:
        out = subprocess.run(["gh", "secret", "list", "--json", "name", "-q", ".[].name"],
                             capture_output=True, text=True, timeout=30, cwd=ROOT)
        if out.returncode == 0:
            return set(out.stdout.split())
    except Exception:
        pass
    return None


def secret_names(key: str) -> list[str]:
    return [b if key == DEFAULT_CHANNEL and b == "YT_REFRESH_TOKEN" else f"{b}_{key.upper()}" for b in CHANNEL_SECRETS]


def check_secrets(names: list[str], present: set[str] | None) -> dict:
    if present is None:
        return result("amber", "Could not list GitHub secrets.", "Run the health workflow on GitHub.")
    missing = [n for n in names if n not in present]
    if missing:
        return result("red", f"Missing GitHub secrets: {', '.join(missing)}",
                      "Add them: gh secret set NAME (values from .env).", missing=missing)
    return result("green", f"All {len(names)} secrets present")


# ---------------------------------------------------------------- global

def _rest(path: str, http=requests, **params):
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_KEY", "")
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    if path.startswith("rpc/"):
        return http.post(f"{url}/rest/v1/{path}", json=params.get("json", {}), headers=headers, timeout=20)
    return http.get(f"{url}/rest/v1/{path}", params=params, headers=headers, timeout=20)


def check_supabase(http=requests) -> dict:
    if not (os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY")):
        return result("red", "Supabase URL/key not set here.", "Set SUPABASE_URL and SUPABASE_SERVICE_KEY.")
    try:
        r = _rest("settings", http, select="key", limit="1")
        if r.status_code != 200:
            return result("red", f"Database unreachable: {_error_text(r)}", "Check the Supabase project is not paused or restricted.")
        missing = []
        for num, probe in MIGRATION_PROBES.items():
            if probe.startswith("rpc:"):
                body = {"p_ids": []} if probe == "rpc:latest_metrics" else {}
                rr = _rest(f"rpc/{probe[4:]}", http, json=body)
            else:
                table, col = probe.split(".")
                rr = _rest(table, http, select=col, limit="0")
            if rr.status_code >= 400:
                missing.append(num)
        if missing:
            return result("amber", f"Reachable; migrations not applied: {', '.join(missing)}",
                          "Run those files from supabase/migrations/ in the Supabase SQL editor, then scripts/check_rls.py.",
                          missing=missing)
        size_mb = None
        try:
            rs = _rest("rpc/db_size_bytes", http, json={})
            if rs.status_code == 200:
                size_mb = round(int(rs.json()) / 1048576, 1)
        except Exception:
            pass
        size = f"; database {size_mb} MB of {DB_LIMIT_MB} MB" if size_mb is not None else ""
        if size_mb is not None and size_mb >= DB_LIMIT_MB * 0.95:
            return result("red", f"Reachable{size}", "Database almost full: prune old metrics or move off the free plan.", size_mb=size_mb)
        if size_mb is not None and size_mb >= DB_LIMIT_MB * 0.8:
            return result("amber", f"Reachable{size}", "Database is filling up: plan pruning of old metrics.", size_mb=size_mb)
        return result("green", f"Reachable; all {len(MIGRATION_PROBES)} migration checks pass{size}", size_mb=size_mb)
    except Exception as e:
        return result("red", f"Check failed: {e}", "Check Supabase status.")


def check_claude(db, http=requests) -> dict:
    key = os.getenv("ANTHROPIC_API_KEY")
    spent = budget = None
    try:
        spent = float(db.month_to_date_cost()) if db else None
        budget = float(db.setting("monthly_budget_usd", 100)) if db else None
    except Exception:
        pass
    money = f"${spent:.2f} of ${budget:.0f} this month" if spent is not None and budget else "spend unknown"
    extra = {"spent_usd": spent, "budget_usd": budget}
    if not key:
        return result("red", f"No API key here; {money}.", "Set the ANTHROPIC_API_KEY secret.", **extra)
    try:
        r = http.get("https://api.anthropic.com/v1/models", params={"limit": 1},
                     headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=20)
    except Exception as e:
        return result("red", f"Unreachable: {e}; {money}.", "Try again later.", **extra)
    if r.status_code in (401, 403):
        return result("red", f"Key rejected; {money}.", "Make a new key at console.anthropic.com and update the secret.", **extra)
    if r.status_code != 200:
        return result("amber", f"API answered {r.status_code}; {money}.", "Check status.anthropic.com.", **extra)
    if spent is not None and budget:
        if spent >= budget:
            return result("red", f"Key works; budget used up: {money}.", "Raise the budget on the Automation page or wait for next month.", **extra)
        if spent >= 0.85 * budget:
            return result("amber", f"Key works; {money} (over 85%).", "Watch spend or raise the budget.", **extra)
    return result("green", f"Key works; {money}", **extra)


def check_lunaroute(http=requests) -> dict:
    key = os.getenv("LUNAROUTE_API_KEY")
    base = os.getenv("LUNAROUTE_BASE_URL", "https://gw.lunaroute.com").rstrip("/")
    base = base[:-3] if base.endswith("/v1") else base
    if not key:
        return result("red", "No LunaRoute key here.", "Set the LUNAROUTE_API_KEY secret.")
    try:
        r = http.get(f"{base}/v1/models", headers={"Authorization": f"Bearer {key}", "x-api-key": key}, timeout=20)
    except Exception as e:
        return result("red", f"Unreachable: {e}", "Check gw.lunaroute.com is up.")
    if r.status_code in (401, 403):
        return result("red", "Key rejected.", "Make a new LunaRoute key and update the secret.")
    if r.status_code >= 500:
        return result("red", f"Gateway error {r.status_code}.", "LunaRoute is down; retry later.")
    if r.status_code != 200:
        return result("amber", f"Reachable (HTTP {r.status_code}).", "")
    return result("green", "Reachable, key works")


def check_github(present: set[str] | None, http=requests) -> dict:
    repo, tok = os.getenv("GITHUB_REPOSITORY", "MAmmaadTehseen/faceless-business"), os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if not tok:
        try:
            tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=15).stdout.strip() or None
        except Exception:
            tok = None
    runs: dict[str, dict] = {}
    worst = "green"
    rank = {"green": 0, "amber": 1, "red": 2}
    for wf in WORKFLOWS:
        try:
            r = http.get(f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs",
                         params={"per_page": 5, "status": "completed"},
                         headers={"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {tok}"} if tok else {})},
                         timeout=20)
            items = r.json().get("workflow_runs", []) if r.status_code == 200 else []
        except Exception:
            items = []
        last = next((x for x in items if x.get("conclusion") not in ("skipped", "cancelled")), None)
        if not last:
            runs[wf] = {"conclusion": "unknown", "at": None, "url": None}
            worst = max(worst, "amber", key=rank.get)
            continue
        runs[wf] = {"conclusion": last.get("conclusion"), "at": last.get("updated_at"), "url": last.get("html_url")}
        if last.get("conclusion") != "success":
            worst = max(worst, "red", key=rank.get)
    secrets = check_secrets(list(GLOBAL_SECRETS), present)
    failed = [wf.replace(".yml", "") for wf, v in runs.items() if v["conclusion"] not in ("success",)]
    parts = ["last runs OK" if not failed else "last run not OK: " + ", ".join(failed)]
    if secrets["status"] != "green":
        parts.append(secrets["detail"])
        worst = max(worst, secrets["status"], key=rank.get)
    fix = "Open the failed run on GitHub Actions and read the error." if failed else ""
    if secrets.get("missing"):
        fix = (fix + " " if fix else "") + "Add the missing secrets with gh secret set."
    return result(worst, "; ".join(parts), fix, runs=runs)


def check_homelab(run=subprocess.run) -> dict:
    keyfile = os.getenv("HOMELAB_SSH_KEY_FILE")
    host = os.getenv("HOMELAB_SSH_HOST", "100.90.201.126")
    user = os.getenv("HOMELAB_SSH_USER", "ammaad")
    root = os.getenv("HOMELAB_STOCKPILE_ROOT", "/mnt/data/stockpile")
    if os.getenv("GITHUB_ACTIONS") == "true" and not keyfile:
        return result("amber", "Not checked: this run has no home-server key.", "Set Actions variable STOCKPILE_BACKEND=homelab.")
    args = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=15"]
    if keyfile:
        args += ["-o", "IdentitiesOnly=yes", "-i", keyfile]
    try:
        done = run(args + [f"{user}@{host}", f"df -B1 --output=avail {root} | tail -1"],
                   capture_output=True, text=True, timeout=45)
    except Exception as e:
        return result("red", f"Unreachable: {e}", "Check the home server is on and Tailscale is up.")
    if done.returncode != 0:
        return result("red", f"SSH failed ({done.returncode}).", "Check the home server is on, Tailscale is up and the CI key is allowed.")
    try:
        free_gb = int(done.stdout.strip()) / 2**30
    except ValueError:
        return result("amber", "Reachable; free space unknown.", "")
    if free_gb < 20:
        return result("red", f"Reachable; only {free_gb:.0f} GB free (floor 20).", "Free space on /mnt/data.", free_gb=round(free_gb, 1))
    if free_gb < 50:
        return result("amber", f"Reachable; {free_gb:.0f} GB free.", "Space is getting low.", free_gb=round(free_gb, 1))
    return result("green", f"Reachable; {free_gb:.0f} GB free", free_gb=round(free_gb, 1))


def check_drive(http=requests) -> dict:
    tok, cid, secret = os.getenv("GDRIVE_REFRESH_TOKEN"), os.getenv("YT_CLIENT_ID"), os.getenv("YT_CLIENT_SECRET")
    if not tok:
        return result("amber", "No Drive token here (only old stockpile bundles use Drive).",
                      "Run scripts/youtube_auth.py url drive if Drive is still needed.")
    if not (cid and secret):
        return result("red", "Google client ID/secret missing.", "Set YT_CLIENT_ID and YT_CLIENT_SECRET.")
    try:
        r = http.post(TOKEN_URL, data={"client_id": cid, "client_secret": secret, "refresh_token": tok,
                                       "grant_type": "refresh_token"}, timeout=20)
        if r.status_code != 200:
            return result("red", f"Drive login expired: {_error_text(r)}", "Re-authorise: python scripts/youtube_auth.py url drive")
        access = r.json()["access_token"]
        r = http.get("https://www.googleapis.com/drive/v3/about", params={"fields": "storageQuota"},
                     headers={"Authorization": f"Bearer {access}"}, timeout=20)
        if r.status_code != 200:
            return result("amber", f"Token works; quota read failed: {_error_text(r)}", "")
        q = r.json().get("storageQuota", {})
        limit, used = int(q.get("limit") or 0), int(q.get("usage") or 0)
        free = (limit - used) / 2**30 if limit else None
        if free is not None and free < 5:
            return result("amber", f"Token works; only {free:.1f} GB free.", "Free Drive space (keep 5 GB).")
        return result("green", "Token works" + (f"; {free:.0f} GB free" if free is not None else ""))
    except Exception as e:
        return result("red", f"Check failed: {e}", "Try again later.")


# ---------------------------------------------------------------- run

def run_all(db, http=requests, run=subprocess.run) -> dict:
    present = present_secrets()
    channels = {}
    for ch in channel_configs():
        key = ch["key"]
        channels[key] = {
            "name": ch["name"],
            "youtube": check_youtube(key, ch["name"], http),
            "instagram": check_instagram(db, key, ch["instagram_handle"], http),
            "facebook": check_facebook(key, http),
            "secrets": check_secrets(secret_names(key), present),
        }
    glob = {
        "supabase": check_supabase(http),
        "claude": check_claude(db, http),
        "lunaroute": check_lunaroute(http),
        "github": check_github(present, http),
        "homelab": check_homelab(run),
        "drive": check_drive(http),
    }
    return {"checked_at": now().isoformat(timespec="seconds"),
            "source": "github" if os.getenv("GITHUB_ACTIONS") == "true" else "local",
            "run_url": (f"{os.getenv('GITHUB_SERVER_URL')}/{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}"
                        if os.getenv("GITHUB_RUN_ID") else None),
            "global": glob, "channels": channels}


def summary(report: dict) -> str:
    lines = []
    for name, r in report["global"].items():
        lines.append(f"{r['status']:5} {name}: {r['detail']}")
    for key, ch in report["channels"].items():
        for part in ("youtube", "instagram", "facebook", "secrets"):
            r = ch[part]
            lines.append(f"{r['status']:5} {key}/{part}: {r['detail']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--print", action="store_true", help="print only, do not write settings")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    db = None
    try:
        from .db import DB
        db = DB()
    except Exception as e:
        log.warning("db unavailable: %s", redact(e))
    report = run_all(db)
    print(summary(report))
    if not a.print and db is not None:
        db.set_setting("integration_health", report)
        print("written to settings.integration_health")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
