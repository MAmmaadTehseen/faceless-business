"""Read-only: last 30 days of lab verify/judge spend from the costs table (SELECT only). Writes JSON to argv[1]."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from supabase import create_client

sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
rows, start = [], 0
while True:
    got = (sb.table("costs").select("at,step,channel,model,usd,content_id").gte("at", since).like("step", "lab\\_%")
           .order("at").range(start, start + 999).execute().data)
    rows += got
    if len(got) < 1000:
        break
    start += 1000
agg: dict = {}
for r in rows:
    k = f"{r['step']}|{r.get('model')}|{'tentongues' if r.get('channel') == 'tentongues' else 'explain'}"
    a = agg.setdefault(k, {"usd": 0.0, "calls": 0})
    a["usd"] += float(r.get("usd") or 0)
    a["calls"] += 1
days = sorted({r["at"][:10] for r in rows})
runs = {}
for r in rows:   # one run = one channel + one insert timestamp (minute)
    runs.setdefault("tentongues" if r.get("channel") == "tentongues" else "explain", set()).add((r.get("channel"), r["at"][:16]))
out = {"since": since, "rows": len(rows), "first_day": days[0] if days else None, "last_day": days[-1] if days else None,
       "days": len(days), "by_step_model_style": {k: {"usd": round(v["usd"], 4), "calls": v["calls"]} for k, v in sorted(agg.items())},
       "runs": {k: len(v) for k, v in runs.items()}, "total_usd": round(sum(float(r.get("usd") or 0) for r in rows), 4)}
open(sys.argv[1], "w").write(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
