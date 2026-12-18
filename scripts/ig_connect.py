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


def exchange(url: str, app_id: str, secret: str) -> tuple[str, str, str]:
    """The address Instagram redirected to -> (60-day token, user id, username). Raises RuntimeError with a safe message."""
    code = (parse_qs(urlparse(url).query).get("code") or [url])[0]
    code = re.sub(r"#_$", "", code)
    r = requests.post("https://api.instagram.com/oauth/access_token", data={
        "client_id": app_id, "client_secret": secret, "grant_type": "authorization_code",
        "redirect_uri": REDIRECT, "code": code}, timeout=30).json()
    short = r.get("access_token")
    if not short:
        raise RuntimeError(f"Code exchange failed: {str(r.get('error_message') or r.get('error') or 'unknown')[:120]}")
    r = requests.get("https://graph.instagram.com/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": secret, "access_token": short}, timeout=30).json()
    token = r.get("access_token")
    if not token:
        raise RuntimeError("Long-lived token exchange failed")
    me = requests.get("https://graph.instagram.com/v21.0/me", params={"fields": "user_id,username", "access_token": token}, timeout=30).json()
    if not me.get("user_id"):
        raise RuntimeError("Could not read the account")
    return token, str(me["user_id"]), str(me.get("username") or "")


def save(key: str, token: str, user_id: str) -> None:
    path = ROOT / ".env"
    lines = set_env(path.read_text().splitlines(), f"IG_ACCESS_TOKEN_{key}", token)
    path.write_text("\n".join(set_env(lines, f"META_IG_USER_ID_{key}", user_id)) + "\n")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__); return 2
    key = sys.argv[1].upper()
    env = dotenv_values(ROOT / ".env")
    app_id, secret = env.get("IG_APP_ID"), env.get("IG_APP_SECRET")
    if not (app_id and secret):
        print("IG_APP_ID / IG_APP_SECRET missing in .env"); return 1
    try:
        token, user_id, username = exchange(getpass.getpass("Paste the full address from the browser (hidden): ").strip(), app_id, secret)
    except RuntimeError as e:
        print(e); return 1
    save(key, token, user_id)
    print(f"Connected @{username} -> IG_ACCESS_TOKEN_{key} + META_IG_USER_ID_{key} saved in .env (60 days, sync refreshes it).")
    print(f"Next: bash scripts/set_channel_secrets.sh {key.lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
