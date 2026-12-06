"""Owner-run: finish connecting an Instagram account (Instagram API with Instagram Login).

After allowing our app in the browser, Instagram lands on https://faceless.ammaad.online/login?code=...
Paste that whole address at the hidden prompt. This exchanges the code for a long-lived (60-day) token,
reads the account's user id, and writes IG_ACCESS_TOKEN_<KEY> + META_IG_USER_ID_<KEY> into .env.
Nothing secret is printed.

    .venv/bin/python scripts/ig_connect.py islamheritage
"""
from __future__ import annotations

import getpass
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
REDIRECT = "https://faceless.ammaad.online/login"


def set_env(lines: list[str], name: str, value: str) -> list[str]:
    out, done = [], False
    for line in lines:
        if line.startswith(f"{name}="):
            out.append(f"{name}={value}"); done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{name}={value}")
    return out


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__); return 2
    key = sys.argv[1].upper()
    env = dotenv_values(ROOT / ".env")
    app_id, secret = env.get("IG_APP_ID"), env.get("IG_APP_SECRET")
    if not (app_id and secret):
        print("IG_APP_ID / IG_APP_SECRET missing in .env"); return 1
    url = getpass.getpass("Paste the full address from the browser (hidden): ").strip()
    code = (parse_qs(urlparse(url).query).get("code") or [url])[0]
    code = re.sub(r"#_$", "", code)
    r = requests.post("https://api.instagram.com/oauth/access_token", data={
        "client_id": app_id, "client_secret": secret, "grant_type": "authorization_code",
        "redirect_uri": REDIRECT, "code": code}, timeout=30).json()
    short = r.get("access_token")
    if not short:
        print("Code exchange failed:", (r.get("error_message") or r.get("error") or "unknown")[:120]); return 1
    r = requests.get("https://graph.instagram.com/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": secret, "access_token": short}, timeout=30).json()
    token = r.get("access_token")
    if not token:
        print("Long-lived token exchange failed"); return 1
    me = requests.get("https://graph.instagram.com/v21.0/me", params={"fields": "user_id,username", "access_token": token}, timeout=30).json()
    if not me.get("user_id"):
        print("Could not read the account"); return 1
    path = ROOT / ".env"
    lines = path.read_text().splitlines()
    lines = set_env(lines, f"IG_ACCESS_TOKEN_{key}", token)
    lines = set_env(lines, f"META_IG_USER_ID_{key}", str(me["user_id"]))
    path.write_text("\n".join(lines) + "\n")
    print(f"Connected @{me.get('username')} -> IG_ACCESS_TOKEN_{key} + META_IG_USER_ID_{key} saved in .env (60 days, sync refreshes it).")
    print(f"Next: bash scripts/set_channel_secrets.sh {key.lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
