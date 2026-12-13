"""Read-only live views/watch snapshot of lab Shorts: growth_live.py <since ISO> <out jsonl>."""
import json, sys
from datetime import datetime, timezone
from collections import defaultdict
from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import youtube
sys.path.insert(0, "scripts")
from shorts_scoreboard import ig_watch, safe_error, _t
db = DB(); now = datetime.now(timezone.utc)
cs = db.sb.table("content").select("id,channel,title,created_at,qa_notes").like("id", "%-lab-%").gte("created_at", sys.argv[1]).execute().data
ids = {c["id"]: c for c in cs}
pubs = []
L = list(ids)
for i in range(0, len(L), 80):
    pubs += db.sb.table("publications").select("content_id,platform,platform_id,published_at,publish_at").in_("content_id", L[i:i+80]).execute().data
by = defaultdict(list)
for p in pubs:
    if p["platform_id"] and p["platform"] in ("youtube", "instagram"): by[(ids[p["content_id"]]["channel"], p["platform"])].append(p)
out = []
for (ch, plat), ps in by.items():
    st = {}
    if plat == "youtube":
        youtube.use_channel(Channel(ch)); st = youtube.stats([p["platform_id"] for p in ps])
    for p in ps:
        t0 = _t(p["published_at"] or p["publish_at"])
        r = {"at": now.isoformat(), "channel": ch, "cid": p["content_id"], "platform": plat,
             "age_h": round((now - t0).total_seconds() / 3600, 1) if t0 else None, "t0": str(t0)}
        if plat == "youtube": r.update(st.get(p["platform_id"], {}))
        else:
            try: r.update(ig_watch(ch, p["platform_id"]))
            except Exception as e: r["error"] = safe_error(e)
        out.append(r)
with open(sys.argv[2], "a") as f:
    for r in out: f.write(json.dumps(r) + "\n")
print(len(out), "rows")
