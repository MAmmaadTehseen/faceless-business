"""Owner-run: reconnect Facebook and every Instagram account after Meta logged them all out.

    .venv/bin/python scripts/reconnect_meta.py            # one guided run; safe to stop and start again
    .venv/bin/python scripts/reconnect_meta.py --check    # only show which logins work

Facebook: paste one Graph API Explorer user token (all Pages ticked). Instagram: for each account that is logged
out the browser opens, you press Allow and paste the address you land on. Pastes are hidden, nothing secret is
printed. Each account is checked against its expected name, saved in .env, the settings table and the GitHub
Actions secrets, and its lock is removed. Logins that already work are skipped.
"""
from __future__ import annotations

import getpass
import logging
import subprocess
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import ig_connect  # noqa: E402
import meta_page_env  # noqa: E402

KEYS = ["tentongues", "escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan",
        "islamheritage", "aishift", "leomia", "pets"]
EXPLORER = "https://developers.facebook.com/tools/explorer/"
SCOPES = ("instagram_business_basic,instagram_business_manage_messages,instagram_business_manage_comments,"
          "instagram_business_content_publish,instagram_business_manage_insights")


def fb_works(env, key) -> bool:
    pid, tok = env.get(f"META_PAGE_ID_{key.upper()}"), env.get(f"META_ACCESS_TOKEN_{key.upper()}")
    if not (pid and tok):
        return False
    r = requests.get(f"https://graph.facebook.com/v21.0/{pid}", params={"fields": "name", "access_token": tok}, timeout=30).json()
    return bool(r.get("name"))


def ig_works(env, db, key) -> bool:
    tok = db.setting(f"ig_token_{key}") or env.get(f"IG_ACCESS_TOKEN_{key.upper()}")
    if not tok:
        return False
    r = requests.get("https://graph.instagram.com/v21.0/me", params={"fields": "username", "access_token": tok}, timeout=30).json()
    return bool(r.get("username"))


def set_secrets(keys) -> None:
    """Copy the new tokens to GitHub Actions. Prints secret names only."""
    if subprocess.run(["bash", str(ROOT / "scripts" / "set_channel_secrets.sh"), *keys], cwd=ROOT).returncode:
        print("GitHub secrets were NOT all saved. Run again: bash scripts/set_channel_secrets.sh", *keys)


def unlock(db, key) -> None:
    db.set_setting(f"ig_locked_{key}", False)
    try:
        from pipeline.publish import jarvis
        jarvis.todo(f"ig-locked-{key}", action="done")
    except Exception:
        pass


def facebook(db) -> None:
    env = dotenv_values(ROOT / ".env")
    dead = [k for k in KEYS if not fb_works(env, k)]
    if not dead:
        print("Facebook: all Pages already work."); return
    print(f"\nFACEBOOK: {len(dead)} Pages are logged out. The Graph API Explorer opens now.\n"
          "Pick the app, press Generate Access Token, tick ALL Pages, then copy the token.")
    webbrowser.open(EXPLORER)
    argv, sys.argv = sys.argv, ["meta_page_env.py", "--all"]
    try:
        meta_page_env.main()
    except SystemExit as e:  # it also stops for old Pages that are not connected any more
        if isinstance(e.code, str):
            print(e.code)
    finally:
        sys.argv = argv
    env = dotenv_values(ROOT / ".env")
    ok = [k for k in dead if fb_works(env, k)]
    for k in ok:
        db.set_setting(f"fb_login_refused_at_{k}", "")
    if ok:
        set_secrets(ok)
    if len(ok) == len(dead):
        try:
            from pipeline.publish import jarvis
            jarvis.todo("fb-tokens-2026-12-19", action="done")
        except Exception:
            pass
    print("Facebook connected:", ", ".join(ok) or "none", "| still logged out:", ", ".join(k for k in dead if k not in ok) or "none")


def instagram(db) -> None:
    from pipeline.common import Channel
    env = dotenv_values(ROOT / ".env")
    app_id, secret = env.get("IG_APP_ID"), env.get("IG_APP_SECRET")
    if not (app_id and secret):
        print("IG_APP_ID / IG_APP_SECRET missing in .env"); return
    url = (f"https://www.instagram.com/oauth/authorize?client_id={app_id}&redirect_uri={ig_connect.REDIRECT}"
           f"&response_type=code&scope={SCOPES}")
    for key in KEYS:
        if ig_works(env, db, key):
            print(f"Instagram {key}: already works.")
            unlock(db, key)
            continue
        handle = (Channel(key).cfg.get("instagram_handle") or "").lstrip("@").lower()
        print(f"\nINSTAGRAM @{handle} ({key})\nFirst switch to @{handle} on instagram.com in your browser.")
        answer = input("Press Enter to open the Allow page, s to skip, q to stop: ").strip().lower()
        if answer == "q":
            return
        if answer == "s":
            continue
        webbrowser.open(url)
        try:
            token, user_id, username = ig_connect.exchange(
                getpass.getpass("Press Allow, then paste the full address you land on (hidden): ").strip(), app_id, secret)
        except RuntimeError as e:
            print(e, "- not changed, run the script again for this one."); continue
        if username.lower() != handle:
            print(f"That was @{username}, not @{handle}. Nothing saved; switch account and run the script again."); continue
        ig_connect.save(key.upper(), token, user_id)
        db.set_setting(f"ig_token_{key}", token)  # this copy wins over the secret
        db.set_setting(f"ig_token_refreshed_{key}", datetime.now(timezone.utc).isoformat())
        set_secrets([key])
        unlock(db, key)
        print(f"@{username} connected and switched back on.")


def main() -> int:
    load_dotenv(ROOT / ".env")
    from pipeline.db import DB
    logging.disable(logging.INFO)  # no request lines between the questions
    db = DB()
    if "--check" not in sys.argv:
        facebook(db)
        instagram(db)
    env = dotenv_values(ROOT / ".env")
    print("\nchannel            Facebook  Instagram")
    for k in KEYS:
        print(f"{k:18} {'ok' if fb_works(env, k) else 'OUT':9} {'ok' if ig_works(env, db, k) else 'OUT'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
