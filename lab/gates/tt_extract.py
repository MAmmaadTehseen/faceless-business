"""Read-only: real Ten Tongues word lists from published lab Shorts (Supabase SELECT) + daily artifacts. argv[1] = cases dir,
argv[2] = output JSON. Also lists the LunaRoute gateway's model ids (no keys printed)."""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

out = {"words": {}, "models": None}


def add(word, langs, src):
    word = (word or "").strip().lower()
    if not word or len(langs) < 3:
        return
    cur = out["words"].setdefault(word, {"word": word, "languages": {}, "sources": []})
    for L in langs:
        if L.get("name") and L.get("native"):
            cur["languages"].setdefault(L["name"], {"name": L["name"], "native": L["native"], "guide": L.get("guide", "")})
    cur["sources"].append(src)


# 1) artifacts (lab/chant/<id>.json written by the chant engine)
for p in Path(sys.argv[1]).glob("*/chant/tentongues-*.json"):
    try:
        d = json.loads(p.read_text())
        add(d.get("word"), d.get("languages", []), f"artifact:{p.stem}")
    except Exception:
        pass

# 2) published Shorts in Supabase (SELECT only)
try:
    from supabase import create_client
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    rows, start = [], 0
    while True:
        got = (sb.table("content").select("id,status,topic,description,qa_notes").eq("channel", "tentongues")
               .like("id", "%-lab-%").range(start, start + 999).execute().data)
        rows += got
        if len(got) < 1000:
            break
        start += 1000
    out["supabase_rows"] = len(rows)
    pat = re.compile(r"^([A-Za-z]+): (.+?)(?: \(pronounced roughly (.+)\))?$")
    for r in rows:
        qa = r.get("qa_notes")
        try:
            qa = json.loads(qa) if isinstance(qa, str) else (qa or {})
        except Exception:
            qa = {}
        inp = ((qa.get("lab") or {}).get("article_input") or {})
        langs = []
        for f in inp.get("facts", []):
            m = pat.match(f.get("claim", ""))
            if m:
                langs.append({"name": m.group(1), "native": m.group(2), "guide": m.group(3) or ""})
        if langs:
            add(inp.get("word") or r.get("topic"), langs, f"supabase:{r['id']}:{r.get('status')}")
        else:
            out.setdefault("no_input", []).append({"id": r["id"], "status": r.get("status"), "topic": r.get("topic"),
                                                   "description": (r.get("description") or "").split("\n")[0][:300]})
except Exception as e:
    out["supabase_error"] = f"{type(e).__name__}: {str(e)[:200]}"

# 3) gateway model list
try:
    base = os.environ.get("LUNAROUTE_BASE_URL") or "https://gw.lunaroute.com"
    req = urllib.request.Request(base.rstrip("/") + "/v1/models", headers={
        "x-api-key": os.environ.get("LUNAROUTE_API_KEY", ""), "anthropic-version": "2023-06-01", "user-agent": "shorts-lab"})
    with urllib.request.urlopen(req, timeout=30) as r:
        js = json.loads(r.read())
    out["models"] = [m.get("id") for m in js.get("data", [])]
except Exception as e:
    out["models_error"] = f"{type(e).__name__}: {str(e)[:200]}"

out["words"] = sorted(({**v, "languages": list(v["languages"].values())} for v in out["words"].values()), key=lambda x: x["word"])
Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(len(out["words"]), "words;", "models:", out.get("models"), out.get("models_error"), out.get("supabase_error"),
      "rows", out.get("supabase_rows"), "no_input", len(out.get("no_input", [])))
