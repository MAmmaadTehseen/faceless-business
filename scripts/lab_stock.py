"""Stock of finished, already-checked lab Shorts on Google Drive (owner-approved 2026-12-15).

Every channel should post every day, even when that day's fresh Short fails its checks. A Short that passed every check
and the judge but is not posted (a stock-fill run) is banked here; when a channel reaches the end of its UTC day with
nothing posted, stock-post.yml posts the oldest usable stock Short through the normal publisher.

  python scripts/lab_stock.py need --channel KEY [--manual]          # fill wanted? else SKIP_CHANNEL=1 into $GITHUB_ENV
  python scripts/lab_stock.py plan [--manual]                         # which fill workflows to dispatch ($GITHUB_OUTPUT)
  python scripts/lab_stock.py bank --channel KEY --style S --rid RID --run RUN [--review N] [--lab lab-src/lab]
  python scripts/lab_stock.py use --channel KEY --out DIR [--any-time] [--check]   # claim + download + verify
  python scripts/lab_stock.py mark --channel KEY --id ID --status used|failed|ready [--note TEXT]
  python scripts/lab_stock.py list [--channel KEY] | status | expire [--prune]

Storage: Drive (pipeline/drive.py: drive.file scope, GDRIVE_REFRESH_TOKEN + the YouTube client) folder
Faceless Stock/<channel>/<id>/ = final.mp4, data.json (engine output), result.json (checks + judge), sheet.jpg if any,
and manifest.json (sha256 of every file) uploaded last. Index: setting lab_stock_<key> = {"items": [...],
"fills": {"YYYY-MM-DD": n}}, one key per channel so parallel matrix jobs never overwrite each other.
Item status: ready -> posting -> used | failed; ready -> expired (older than fresh_until, default 30 days).

Settings: lab_stock_enabled (default false; the cron runs of stock-fill/stock-post do nothing until it is true),
lab_stock_target (default 3; a number or {"<key>": n, "default": n}), lab_stock_fill_max_per_day (default 2 fill
attempts per channel per UTC day), lab_stock_post_after_hour_utc (default 22). lab_paused and hold mode stop both
filling and posting. Checks and judge thresholds are the engines' own and are never changed here.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

ROOT_FOLDER = "Faceless Stock"
FRESH_DAYS = 30
RECENT_TOPIC_DAYS = 14
DAILY = ("tentongues", "escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan",
         "islamheritage")                        # daily-shorts.yml
NEW = ("aishift", "leomia", "pets")             # daily-new-channels.yml
CHANNELS = DAILY + NEW
FILES = ("final.mp4", "data.json", "result.json", "sheet.jpg")
KEEP_ITEMS = 100


def client():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def drive():
    from pipeline.drive import Drive
    return Drive()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def setting(sb, key, default):
    rows = sb.table("settings").select("value").eq("key", key).execute().data
    if not rows:
        return default
    v = rows[0]["value"]
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def save(sb, key, value) -> None:
    sb.table("settings").upsert({"key": key, "value": value}, on_conflict="key").execute()


def per_channel(value, channel: str, default):
    if isinstance(value, dict):
        return value.get(channel, value.get("default", default))
    return default if value is None else value


def target(sb, channel: str) -> int:
    return int(per_channel(setting(sb, "lab_stock_target", 3), channel, 3))


def load(sb, channel: str) -> dict:
    v = setting(sb, f"lab_stock_{channel}", None) or {}
    return {"items": list(v.get("items") or []), "fills": dict(v.get("fills") or {})}


def store(sb, channel: str, index: dict) -> None:
    today = _now().date()
    fills = {d: n for d, n in index["fills"].items() if d >= (today - timedelta(days=7)).isoformat()}
    live = [i for i in index["items"] if i.get("status") in ("ready", "posting")]
    done = [i for i in index["items"] if i.get("status") not in ("ready", "posting")]
    save(sb, f"lab_stock_{channel}", {"items": done[-KEEP_ITEMS:] + live, "fills": fills})


def slug(d: dict) -> str:
    """Same slug publish_lab_short.py puts in the content id (<channel>-<date>-lab-<slug>)."""
    return re.sub(r"[^a-z0-9]+", "-", (d.get("word") or d.get("topic") or d.get("id") or "short").lower()).strip("-")[:40]


def _when(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def expire(items: list[dict], now: datetime) -> int:
    """ready items past fresh_until (or 30 days after created_at) become expired."""
    n = 0
    for i in items:
        if i.get("status") != "ready":
            continue
        until = _when(i.get("fresh_until")) or ((_when(i.get("created_at")) or now) + timedelta(days=FRESH_DAYS))
        if now >= until:
            i.update(status="expired", expired_at=now.isoformat(), note="older than its fresh_until")
            n += 1
    return n


def ready(items: list[dict]) -> list[dict]:
    return sorted((i for i in items if i.get("status") == "ready"), key=lambda i: i.get("created_at") or "")


def hold_on() -> bool:
    import lab_hold
    return lab_hold.hold_on()


def blocked(sb, enabled_needed: bool) -> str:
    """Why stock must not run now ('' = free to go). lab_paused and hold mode always stop it."""
    if setting(sb, "lab_paused", False) is True:
        return "lab_paused is true"
    if hold_on():
        return "hold mode is on (nothing is posted or banked as postable)"
    if enabled_needed and setting(sb, "lab_stock_enabled", False) is not True:
        return "lab_stock_enabled is not true"
    return ""


def _env(line: str) -> None:
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(line + "\n")


def _out(**kv) -> None:
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("".join(f"{k}={v}\n" for k, v in kv.items()))


def need(sb, channel: str, manual: bool, count: bool = True) -> tuple[bool, str]:
    """A fill attempt is wanted: below target and under today's attempt cap. count=True books the attempt."""
    why = blocked(sb, enabled_needed=not manual)
    if why:
        return False, why
    index, now = load(sb, channel), _now()
    expired = expire(index["items"], now)
    have, want = len(ready(index["items"])), target(sb, channel)
    if have >= want:
        if expired and count:
            store(sb, channel, index)
        return False, f"{channel}: stock full ({have} of {want} ready)"
    day = now.date().isoformat()
    cap = int(per_channel(setting(sb, "lab_stock_fill_max_per_day", 2), channel, 2))
    if index["fills"].get(day, 0) >= cap:
        return False, f"{channel}: {cap} stock fill attempts already today"
    if count:
        index["fills"][day] = index["fills"].get(day, 0) + 1
        store(sb, channel, index)
    return True, f"{channel}: stock {have} of {want} ready, filling"


def cmd_need(a) -> int:
    ok, why = need(client(), a.channel, a.manual)
    print(why)
    if not ok:
        _env("SKIP_CHANNEL=1")
    return 0


def cmd_plan(a) -> int:
    """For stock-fill.yml: dispatch each fill workflow only when one of its channels wants stock (nothing booked)."""
    sb = client()
    wanted = [c for c in (a.channels.split(",") if a.channels else CHANNELS)
              if c and need(sb, c, a.manual, count=False)[0]]
    print("stock wanted for: " + (", ".join(wanted) or "none"))
    _out(shorts="1" if any(c in DAILY for c in wanted) else "", new="1" if any(c in NEW for c in wanted) else "")
    return 0


def cmd_bank(a) -> int:
    lab = Path(a.lab)
    src = lab / "out" / f"{a.style}-{a.rid}"
    paths = {"final.mp4": src / "final.mp4", "data.json": lab / a.style / f"{a.rid}.json",
             "result.json": src / "result.json", "sheet.jpg": src / "sheet.jpg"}
    res = json.loads(paths["result.json"].read_text())
    if res.get("pass") is not True:
        raise SystemExit(f"refusing to bank {a.rid}: result.json did not pass")
    d = json.loads(paths["data.json"].read_text())
    from pipeline.drive import digest
    now = _now()
    item_id = a.rid
    fresh = _when(d.get("fresh_until") or res.get("fresh_until")) or now + timedelta(days=FRESH_DAYS)
    files = {}
    dv = drive()
    root = dv.folder(ROOT_FOLDER)
    folder = dv.folder(item_id, dv.folder(a.channel, root))
    stage = Path(a.stage) / item_id
    stage.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        p = paths[name]
        if not p.exists():
            if name == "sheet.jpg":
                continue
            raise SystemExit(f"refusing to bank {a.rid}: {p} missing")
        shutil.copyfile(p, stage / name)
        files[name] = {"sha256": digest(stage / name), "size": (stage / name).stat().st_size,
                       "id": dv.upload(stage / name, folder)}
    judge = res.get("judge") or {}
    manifest = {"id": item_id, "channel": a.channel, "style": a.style, "rid": a.rid, "run_id": str(a.run),
                "created_at": now.isoformat(), "fresh_until": fresh.isoformat(), "review_first": int(a.review),
                "title": d.get("title", ""), "topic": d.get("word") or d.get("topic") or d.get("title") or "",
                "slug": slug(d), "description": d.get("description", ""), "hashtags": d.get("hashtags", []),
                "score": judge.get("score"), "judge": judge,
                "facts": [{k: f.get(k) for k in ("claim", "source_name", "source_url")}
                          for f in d.get("facts", []) if isinstance(f, dict)],
                "files": files}
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    manifest_sha = digest(stage / "manifest.json")
    manifest_id = dv.upload(stage / "manifest.json", folder)   # last: a folder without a manifest is incomplete
    sb = client()
    index = load(sb, a.channel)
    index["items"] = [i for i in index["items"] if i.get("id") != item_id]
    index["items"].append({"id": item_id, "channel": a.channel, "style": a.style, "run_id": str(a.run),
                           "title": manifest["title"], "topic": manifest["topic"], "slug": manifest["slug"],
                           "score": manifest["score"], "created_at": manifest["created_at"],
                           "fresh_until": manifest["fresh_until"], "drive_folder_id": folder,
                           "manifest_id": manifest_id, "manifest_sha256": manifest_sha,
                           "review_first": int(a.review), "status": "ready"})
    store(sb, a.channel, index)
    print(f"::notice::STOCK: banked {a.channel} '{manifest['title']}' (judge {manifest['score']}) as {item_id}; "
          f"{len(ready(index['items']))} ready")
    _out(banked="1", id=item_id)
    return 0


def recent_slugs(sb, channel: str, now: datetime, days: int = RECENT_TOPIC_DAYS) -> set[str]:
    """Slugs of this channel's lab Shorts on YouTube (not failed) in the last `days` days, from the content ids."""
    rows = (sb.table("publications").select("content_id,status").eq("platform", "youtube")
            .like("content_id", f"{channel}-%-lab-%").execute().data)
    since = (now - timedelta(days=days)).date().isoformat()
    out = set()
    for r in rows:
        m = re.match(rf"^{re.escape(channel)}-(\d{{4}}-\d{{2}}-\d{{2}})-lab-(.+)$", str(r.get("content_id")))
        if m and r.get("status") != "failed" and m.group(1) >= since:
            out.add(m.group(2))
    return out


def pick(sb, channel: str, now: datetime, any_time: bool) -> tuple[dict | None, dict, str]:
    """The oldest usable ready item, or None with the reason."""
    why = blocked(sb, enabled_needed=True)
    if why:
        return None, {}, why
    after = int(setting(sb, "lab_stock_post_after_hour_utc", 22))
    if not any_time and now.hour < after:
        return None, {}, f"{channel}: too early ({now:%H:%M} UTC; stock posts after {after}:00 so fresh runs and retries go first)"
    import lab_budget
    if lab_budget.posted_today(sb, channel, now):
        return None, {}, f"{channel}: already posted today"
    index = load(sb, channel)
    changed = expire(index["items"], now)
    recent = recent_slugs(sb, channel, now)
    hit = None
    for i in ready(index["items"]):
        if i.get("slug") in recent:
            print(f"{channel}: skipping {i['id']} (topic '{i.get('topic')}' was posted in the last {RECENT_TOPIC_DAYS} days)")
            continue
        hit = i
        break
    if changed and not hit:
        store(sb, channel, index)
    return hit, index, ("" if hit else f"{channel}: no usable stock ({len(ready(index['items']))} ready)")


def fetch(item: dict, out: Path, dv=None) -> dict:
    """Download the manifest (checked against the index) and every file (checked against the manifest)."""
    from pipeline.drive import digest
    dv = dv or drive()
    out.mkdir(parents=True, exist_ok=True)
    dv.download(item["manifest_id"], out / "manifest.json", item["manifest_sha256"])
    m = json.loads((out / "manifest.json").read_text())
    if m.get("id") != item["id"]:
        raise RuntimeError(f"manifest of {item['id']} names {m.get('id')}")
    for name, f in m["files"].items():
        dv.download(f["id"], out / name, f["sha256"])
        if digest(out / name) != f["sha256"]:
            raise RuntimeError(f"{name} checksum mismatch")
    data = out / "lab" / m["style"] / f"{m['rid']}.json"   # path keeps /<style>/ for publish_lab_short's style guess
    data.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(out / "data.json", data)
    args = ["--channel", m["channel"], "--video", "final.mp4", "--data", f"lab/{m['style']}/{m['rid']}.json",
            "--result", "result.json", "--review-first", str(int(m.get("review_first") or 0))]
    (out / "publish_args.json").write_text(json.dumps({"id": item["id"], "args": args}, indent=1))
    return m


def cmd_use(a) -> int:
    sb, now = client(), _now()
    item, index, why = pick(sb, a.channel, now, a.any_time)
    if not item:
        print(why)
        return 0
    if a.check:   # light pre-check before the heavy installs: nothing claimed
        print(f"{a.channel}: would post {item['id']} '{item.get('title')}'")
        _out(found="1", id=item["id"])
        return 0
    token = uuid.uuid4().hex
    item.update(status="posting", claim=token, posting_at=now.isoformat())
    store(sb, a.channel, index)
    again = next((i for i in load(sb, a.channel)["items"] if i.get("id") == item["id"]), {})
    if again.get("claim") != token:
        print(f"{a.channel}: {item['id']} was claimed by another run")
        return 0
    try:
        fetch(item, Path(a.out))
    except Exception as e:  # nothing was posted: put it back for the next slot
        mark(sb, a.channel, item["id"], "ready", f"download failed: {type(e).__name__}: {str(e)[:200]}")
        raise
    print(f"::notice::STOCK: posting {a.channel} '{item.get('title')}' (judge {item.get('score')}, banked "
          f"{str(item.get('created_at'))[:10]}) because nothing fresh was posted today")
    _out(found="1", id=item["id"])
    return 0


def mark(sb, channel: str, item_id: str, status: str, note: str = "") -> bool:
    index = load(sb, channel)
    hit = False
    for i in index["items"]:
        if i.get("id") == item_id:
            i.update(status=status, **{f"{status}_at": _now().isoformat()}, **({"note": note} if note else {}))
            i.pop("claim", None)
            hit = True
    if hit:
        store(sb, channel, index)
    return hit


def cmd_mark(a) -> int:
    if not mark(client(), a.channel, a.id, a.status, a.note or ""):
        print(f"::warning::no stock item {a.id} for {a.channel}")
        return 0
    print(f"lab_stock_{a.channel}: {a.id} -> {a.status}")
    return 0


def status_line(sb) -> str:
    parts = []
    for c in CHANNELS:
        index = load(sb, c)
        expire(index["items"], _now())
        r = ready(index["items"])
        stuck = sum(1 for i in index["items"] if i.get("status") == "posting")
        parts.append(f"{c} {len(r)}/{target(sb, c)}" + (f" ({stuck} posting)" if stuck else ""))
    on = "on" if setting(sb, "lab_stock_enabled", False) is True else "off"
    return f"stock ({on}): " + ", ".join(parts)


def cmd_status(_a) -> int:
    print(status_line(client()))
    return 0


def cmd_list(a) -> int:
    sb = client()
    for c in ([a.channel] if a.channel else CHANNELS):
        for i in load(sb, c)["items"]:
            print(f"{c:16} {i.get('status', ''):8} {str(i.get('created_at', ''))[:10]} {i.get('score')!s:>4} "
                  f"{i['id']}  {i.get('title', '')[:70]}")
    return 0


def cmd_expire(a) -> int:
    """Mark old ready items expired; --prune also deletes the Drive folders of used and expired items."""
    sb, now = client(), _now()
    dv = drive() if a.prune else None
    for c in ([a.channel] if a.channel else CHANNELS):
        index = load(sb, c)
        n = expire(index["items"], now)
        gone = 0
        if dv:
            for i in index["items"]:
                if i.get("status") in ("used", "expired") and i.get("drive_folder_id") and not i.get("drive_deleted"):
                    dv.delete_folder(i["drive_folder_id"])
                    i["drive_deleted"] = True
                    gone += 1
        if n or gone:
            store(sb, c, index)
            print(f"{c}: {n} expired, {gone} Drive folders deleted")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("need")
    n.add_argument("--channel", required=True, choices=CHANNELS)
    n.add_argument("--manual", action="store_true", help="manual dispatch: lab_stock_enabled not required")
    p = sub.add_parser("plan")
    p.add_argument("--channels", default="")
    p.add_argument("--manual", action="store_true")
    b = sub.add_parser("bank")
    for k in ("--channel", "--style", "--rid", "--run"):
        b.add_argument(k, required=True)
    b.add_argument("--review", default="0")
    b.add_argument("--lab", default="lab-src/lab")
    b.add_argument("--stage", default="stock-stage")
    u = sub.add_parser("use")
    u.add_argument("--channel", required=True, choices=CHANNELS)
    u.add_argument("--out", required=True)
    u.add_argument("--any-time", action="store_true", help="manual dispatch: skip the end-of-day hour window")
    u.add_argument("--check", action="store_true", help="only report whether an item would be posted (no claim)")
    m = sub.add_parser("mark")
    m.add_argument("--channel", required=True, choices=CHANNELS)
    m.add_argument("--id", required=True)
    m.add_argument("--status", required=True, choices=("ready", "used", "failed", "expired"))
    m.add_argument("--note")
    ls = sub.add_parser("list")
    ls.add_argument("--channel", choices=CHANNELS)
    sub.add_parser("status")
    e = sub.add_parser("expire")
    e.add_argument("--channel", choices=CHANNELS)
    e.add_argument("--prune", action="store_true", help="also delete Drive folders of used/expired items")
    a = ap.parse_args()
    return {"need": cmd_need, "plan": cmd_plan, "bank": cmd_bank, "use": cmd_use, "mark": cmd_mark, "list": cmd_list,
            "status": cmd_status, "expire": cmd_expire}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
