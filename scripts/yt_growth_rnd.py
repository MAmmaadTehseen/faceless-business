"""YouTube Shorts growth study (read-only): our last N days of Shorts vs niche benchmarks.

Runs on GitHub Actions (.github/workflows/yt-growth.yml). Never writes to Supabase, settings or videos:
Supabase is read with plain REST GETs, YouTube with list/report calls only, LunaRoute only classifies text.

    python scripts/yt_growth_rnd.py --out out/yt-growth [--days 30] [--searches 10] [--unit-cap 1500]
        [--previous prev/stats.json] [--lab-src lab-src]

Quota: every Data API call is counted against --unit-cap (search.list = 100, list calls = 1) and the
study stops spending before the cap. Searches are skipped when today's production ledger (quota_log)
already shows heavy use. Analytics API reports use no Data API units; they are capped per channel.
Outputs: <out>/report.md (tables + automatic findings + proposed experiments) and <out>/stats.json.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

CHANNELS = ["tentongues", "escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers",
            "whereitallbegan", "islamheritage"]
SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]
# Benchmark queries: (niche label, our channel, query). At most --searches of them run, in this order.
QUERIES = [
    ("space facts", "escapevelocity", "space facts"),
    ("world comparisons", "worldinnumbers", "country comparison"),
    ("how things work", "howitworksdrawn", "how it works"),
    ("animal superpowers", "hiddenpowers", "animal superpowers"),
    ("word origins / history", "whereitallbegan", "origin of everyday things"),
    ("Islamic history", "islamheritage", "islamic history"),
    ("learn languages word", "tentongues", "how to say in different languages"),
    ("space comparisons", "escapevelocity", "planet size comparison"),
    ("word origins / history", "whereitallbegan", "word origins etymology"),
    ("learn languages word", "tentongues", "learn a new word every day language"),
    ("animal superpowers", "hiddenpowers", "animal facts you didn't know"),
    ("how things work", "howitworksdrawn", "how does it work animation"),
]
# Weekly targets (the owner's goal is 10,000 views per Short on YouTube).
TARGETS = {"views_per_short": 10_000, "median_views_72h": 1_000, "avg_view_pct": 85.0, "engaged_ratio": 0.6,
           "shorts_feed_share": 0.8, "hit_rate_10k": 0.10}
HOOK_TYPES = ["question", "surprising_number", "myth_bust", "you_pov", "comparison", "list_countdown",
              "story", "challenge_quiz", "statement_label", "other"]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def iso_seconds(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def ts(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return st.median(xs) if xs else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def fmt(x, nd=0, pct=False):
    if x is None:
        return "-"
    if pct:
        return f"{x * 100:.{nd}f}%"
    if isinstance(x, float):
        return f"{x:,.{nd}f}"
    return f"{x:,}"


# ----------------------------------------------------------------------------- quota
class Units:
    def __init__(self, cap: int):
        self.cap, self.used, self.calls = cap, 0, Counter()

    def spend(self, kind: str, units: int) -> bool:
        if self.used + units > self.cap:
            log(f"unit cap reached: skipping {kind} ({self.used}+{units} > {self.cap})")
            return False
        self.used += units
        self.calls[kind] += 1
        return True


# ----------------------------------------------------------------------------- supabase (GET only)
class Supa:
    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"
        key = os.environ["SUPABASE_SERVICE_KEY"]
        self.h = {"apikey": key, "Authorization": f"Bearer {key}"}

    def get(self, table: str, params: dict, page: int = 1000) -> list[dict]:
        out, off = [], 0
        while True:
            p = dict(params, limit=page, offset=off)
            r = requests.get(self.url + table, headers=self.h, params=p, timeout=60)
            if r.status_code >= 400:
                raise RuntimeError(f"supabase GET {table}: HTTP {r.status_code}")
            rows = r.json()
            out += rows
            if len(rows) < page:
                return out
            off += page

    def in_list(self, table: str, col: str, values: list[str], select: str, extra: dict | None = None) -> list[dict]:
        out = []
        for i in range(0, len(values), 40):
            chunk = ",".join('"' + v.replace('"', '') + '"' for v in values[i:i + 40])
            out += self.get(table, dict({"select": select, col: f"in.({chunk})"}, **(extra or {})))
        return out


# ----------------------------------------------------------------------------- youtube
def clients(key: str):
    tok = os.getenv(f"YT_REFRESH_TOKEN_{key.upper()}")
    if not tok:
        return None, None
    c = Credentials(None, refresh_token=tok, token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"], scopes=SCOPES)
    return (build("youtube", "v3", credentials=c, cache_discovery=False),
            build("youtubeAnalytics", "v2", credentials=c, cache_discovery=False))


def our_channel(key: str, yt, ya, units: Units, since: datetime, sb: Supa | None, an_cap: int) -> dict:
    if not units.spend("channels.list", 1):
        return {}
    me = yt.channels().list(part="snippet,contentDetails,statistics", mine=True).execute()["items"][0]
    info = {"key": key, "id": me["id"], "title": me["snippet"]["title"],
            "subs": int(me["statistics"].get("subscriberCount", 0)), "videos": int(me["statistics"].get("videoCount", 0))}
    uploads = me["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token, pages = [], None, 0
    while pages < 8:
        if not units.spend("playlistItems.list", 1):
            break
        res = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        pages += 1
        items = res.get("items", [])
        ids += [i["contentDetails"]["videoId"] for i in items]
        dates = [ts(i["contentDetails"].get("videoPublishedAt")) for i in items]
        dates = [d for d in dates if d]
        token = res.get("nextPageToken")
        if not token or (dates and max(dates) < since - timedelta(days=3)):
            break
    if sb:   # the uploads playlist is known to drop public items; add ids the pipeline recorded
        try:
            pubs = sb.get("publications", {"select": "platform_id,content_id,published_at,publish_at",
                                           "platform": "eq.youtube", "status": "eq.live",
                                           "content_id": f"like.{key}-*", "published_at": f"gte.{since.isoformat()}"})
            ids += [p["platform_id"] for p in pubs if p.get("platform_id")]
        except Exception as e:  # noqa: BLE001
            log(f"{key}: publications read failed: {type(e).__name__}")
    ids = list(dict.fromkeys(ids))
    vids = []
    for i in range(0, len(ids), 50):
        if not units.spend("videos.list", 1):
            break
        res = yt.videos().list(part="snippet,statistics,status,contentDetails", id=",".join(ids[i:i + 50])).execute()
        for it in res.get("items", []):
            if it["status"]["privacyStatus"] != "public":
                continue
            pub = ts(it["snippet"]["publishedAt"])
            dur = iso_seconds(it["contentDetails"]["duration"])
            if dur > 180 or pub < since:
                continue
            s = it["statistics"]
            vids.append({"channel": key, "id": it["id"], "title": it["snippet"]["title"], "published": pub.isoformat(),
                         "hour_utc": pub.hour, "hour_pkt": (pub.hour + 5) % 24, "weekday": pub.strftime("%a"),
                         "seconds": dur, "views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                         "comments": int(s.get("commentCount", 0)),
                         "age_days": round((datetime.now(timezone.utc) - pub).total_seconds() / 86400, 2),
                         "tags": len(it["snippet"].get("tags", []) or []),
                         "has_shorts_tag": "#shorts" in (it["snippet"]["title"] + it["snippet"].get("description", "")).lower()})
    info["n_public_shorts"] = len(vids)
    if not vids:
        return {"info": info, "videos": [], "traffic": {}}
    # Analytics per video
    today = datetime.now(timezone.utc).date()
    start = (since - timedelta(days=1)).date().isoformat()
    metrics_full = "views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,comments,shares"
    metrics_min = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,shares"
    by_id = {v["id"]: v for v in vids}
    an_calls = 0
    for i in range(0, len(vids), 150):
        chunk = [v["id"] for v in vids[i:i + 150]]
        res = None
        for metrics in (metrics_full, metrics_min):
            try:
                an_calls += 1
                res = ya.reports().query(ids="channel==MINE", startDate=start, endDate=today.isoformat(), metrics=metrics,
                                         dimensions="video", filters="video==" + ",".join(chunk), maxResults=200).execute()
                break
            except Exception as e:  # noqa: BLE001
                log(f"{key}: analytics {metrics[:30]}.. failed: {str(e)[:160]}")
        if not res:
            continue
        cols = [c["name"] for c in res.get("columnHeaders", [])]
        for row in res.get("rows", []):
            d = dict(zip(cols, row))
            v = by_id.get(d.pop("video"))
            if v:
                v.update({f"an_{k}": val for k, val in d.items()})
    # channel-level traffic sources for Shorts in the window
    traffic = {}
    for filt in ({},):   # creatorContentType==SHORTS is rejected for this report (checked 2026-12-10): all content
        try:
            an_calls += 1
            res = ya.reports().query(ids="channel==MINE", startDate=start, endDate=today.isoformat(), metrics="views",
                                     dimensions="insightTrafficSourceType", **filt).execute()
            traffic = {r[0]: r[1] for r in res.get("rows", [])}
            break
        except Exception as e:  # noqa: BLE001
            msg = getattr(e, "reason", None) or str(e).split("returned")[-1]
            log(f"{key}: channel traffic {filt or 'all content'} failed: {str(msg)[:200]}")
    # per-video traffic (top and bottom by views) and retention curves (top 4 / bottom 4)
    ranked = sorted(vids, key=lambda v: -v["views"])
    pick = ranked[:6] + [v for v in ranked[6:] if v["views"] >= 20][-6:]
    for v in pick:
        if an_calls >= an_cap:
            break
        try:
            an_calls += 1
            res = ya.reports().query(ids="channel==MINE", startDate=start, endDate=today.isoformat(), metrics="views",
                                     dimensions="insightTrafficSourceType", filters=f"video=={v['id']}").execute()
            t = {r[0]: r[1] for r in res.get("rows", [])}
            tot = sum(t.values()) or 0
            v["traffic"] = t
            v["shorts_feed_share"] = round(t.get("SHORTS", 0) / tot, 3) if tot else None
        except Exception as e:  # noqa: BLE001
            log(f"{key}: video traffic failed: {str(e)[:120]}")
    for v in ranked[:4] + [x for x in ranked[4:] if x["views"] >= 30][-4:]:
        if an_calls >= an_cap:
            break
        try:
            an_calls += 1
            res = ya.reports().query(ids="channel==MINE", startDate=start, endDate=today.isoformat(),
                                     metrics="audienceWatchRatio,relativeRetentionPerformance",
                                     dimensions="elapsedVideoTimeRatio", filters=f"video=={v['id']}").execute()
            curve = [(r[0], r[1], r[2]) for r in res.get("rows", [])]
            if curve:
                def at(ratio):
                    return min(curve, key=lambda c: abs(c[0] - ratio))
                three = min(1.0, 3 / max(v["seconds"], 1))
                v["ret_3s"] = round(at(three)[1], 3)
                v["ret_50"] = round(at(0.5)[1], 3)
                v["ret_end"] = round(at(1.0)[1], 3)
                v["rel_perf_mid"] = round(at(0.5)[2], 3)
        except Exception as e:  # noqa: BLE001
            log(f"{key}: retention failed: {str(e)[:120]}")
    info["analytics_calls"] = an_calls
    return {"info": info, "videos": vids, "traffic": traffic}


def enrich_from_supabase(sb: Supa, vids: list[dict], lab_voices: dict) -> None:
    ids = [v["id"] for v in vids]
    pubs = sb.in_list("publications", "platform_id", ids, "id,platform_id,content_id,published_at,publish_at",
                      {"platform": "eq.youtube"})
    pub_by_vid = {p["platform_id"]: p for p in pubs}
    cids = [p["content_id"] for p in pubs]
    content = {c["id"]: c for c in sb.in_list("content", "id", cids, "id,channel,kind,title,qa_notes,duration_sec,topic")}
    mets = sb.in_list("metrics", "publication_id", [str(p["id"]) for p in pubs],
                      "publication_id,captured_at,views", {"order": "captured_at.asc"})
    snaps = defaultdict(list)
    for m in mets:
        snaps[m["publication_id"]].append((ts(m["captured_at"]), m.get("views") or 0))
    for v in vids:
        try:
            _enrich_one(v, pub_by_vid, content, snaps, lab_voices)
        except Exception as e:  # noqa: BLE001
            log(f"enrich {v['id']}: {type(e).__name__}: {str(e)[:120]}")


def _enrich_one(v, pub_by_vid, content, snaps, lab_voices):
    if True:
        p = pub_by_vid.get(v["id"])
        v["style"] = "unknown"
        v["voice"] = lab_voices.get(v["channel"])
        if not p:
            return
        cid = p["content_id"]
        v["content_id"] = cid
        c = content.get(cid) or {}
        lab = "-lab-" in cid
        v["style"] = ("chant" if v["channel"] == "tentongues" else "explain") if lab else f"old-{c.get('kind', '?')}"
        try:
            q = json.loads(c.get("qa_notes") or "{}") if isinstance(c.get("qa_notes"), str) else (c.get("qa_notes") or {})
        except ValueError:
            q = {}
        q = q if isinstance(q, dict) else {}
        labq = q.get("lab") if isinstance(q.get("lab"), dict) else {}
        inp = labq.get("article_input") if isinstance(labq.get("article_input"), dict) else {}
        nar = inp.get("narration") if isinstance(inp.get("narration"), list) else []
        if nar:
            v["first_line"] = str(nar[0])[:240]
            v["beats"] = len(nar)
            v["words"] = sum(len(str(x).split()) for x in nar)
        elif inp.get("style") == "chant":
            v["first_line"] = f"[chant] {inp.get('word', '')}: " + (inp.get("description") or "")[:160]
            v["beats"] = len(inp.get("facts") or []) or None
        j = labq.get("judge")
        if isinstance(j, dict):
            v["judge_score"] = j.get("score") or j.get("total")
        elif isinstance(j, (int, float)):
            v["judge_score"] = j
        pub = ts(v["published"])
        for h in (24, 72):
            best = None
            for t, views in snaps.get(p["id"], []):
                if pub + timedelta(hours=h - 7) <= t <= pub + timedelta(hours=h + 3):
                    best = views
            v[f"views_{h}h"] = best


def lab_voices(lab_src: Path) -> dict:
    out = {"tentongues": "per-language Kokoro/Piper (chant)"}
    for key in CHANNELS:
        f = lab_src / "lab" / "explain" / "channels" / key / "channel.json"
        if f.exists():
            try:
                out[key] = (json.loads(f.read_text()).get("voice") or {}).get("kokoro")
            except ValueError:
                pass
    return out


# ----------------------------------------------------------------------------- features
NUM = re.compile(r"\d")


def title_features(t: str) -> dict:
    words = t.split()
    low = t.lower()
    return {"chars": len(t), "words": len(words), "has_number": bool(NUM.search(t)), "question": "?" in t,
            "exclaim": "!" in t, "you": bool(re.search(r"\byou(r)?\b", low)),
            "caps_word": any(w.isupper() and len(w) > 2 and w.isalpha() for w in words),
            "emoji": bool(re.search(r"[\U0001F300-\U0001FAFF☀-➿]", t)),
            "hashtag": "#" in t, "starts_wh": bool(re.match(r"(why|how|what|who|where|when|which)\b", low)),
            "superlative": bool(re.search(r"\b(most|biggest|largest|smallest|fastest|deadliest|strongest|oldest|richest|"
                                          r"longest|only|never|first|last|world'?s)\b", low)),
            "vs": bool(re.search(r"\bvs\.?\b|versus|compared", low))}


def rule_hook(text: str) -> str:
    low = (text or "").lower().strip()
    if not low:
        return "other"
    if re.search(r"\b(vs\.?|versus|compared|bigger than|smaller than)\b", low):
        return "comparison"
    if re.match(r"(top )?\d+ ", low) or re.search(r"\b(top \d+|\d+ (things|facts|ways|reasons))\b", low):
        return "list_countdown"
    if "?" in low or re.match(r"(why|how|what|who|where|when|which|did|do|can|is|are)\b", low):
        return "question"
    if re.search(r"\b(myth|actually|wrong|lie|not what you think|isn'?t)\b", low):
        return "myth_bust"
    if re.search(r"\byou(r)?\b", low):
        return "you_pov"
    if NUM.search(low):
        return "surprising_number"
    return "statement_label"


def luna_classify(items: list[dict], kind: str) -> dict[str, dict]:
    """items: [{id, title, first_line?, channel?}] -> {id: {hook_type, topic_type, faceless_guess}} via LunaRoute glm-5.3."""
    key = os.getenv("LUNAROUTE_API_KEY")
    if not key or not items:
        return {}
    base = (os.getenv("LUNAROUTE_BASE_URL") or "https://gw.lunaroute.com").rstrip("/").removesuffix("/v1")
    out = {}
    for i in range(0, len(items), 60):
        chunk = items[i:i + 60]
        lines = [{"i": n, "title": x.get("title", "")[:120], "opening": (x.get("first_line") or "")[:200],
                  "channel": x.get("channel_title", "")[:60]} for n, x in enumerate(chunk)]
        prompt = (
            "Classify each YouTube Short. Return JSON only: a list of objects "
            '{"i": int, "hook_type": str, "topic_type": str, "faceless_guess": str}. '
            f"hook_type is one of {HOOK_TYPES}, judged from the opening line if given, else from the title. "
            "topic_type: a 1-3 word topic family (e.g. 'animal ability', 'planet scale', 'country ranking', "
            "'object origin', 'word translation', 'historic figure', 'machine mechanism'). "
            "faceless_guess: 'faceless_animated', 'faceless_stock', 'presenter_face' or 'unclear', a guess from the "
            "title and channel name only." + (" Items are our own Shorts." if kind == "ours" else "") +
            "\nItems:\n" + json.dumps(lines, ensure_ascii=False))
        try:
            r = requests.post(base + "/v1/messages", timeout=(10, 300),
                              headers={"LUNAROUTE-API-KEY": key, "anthropic-version": "2023-06-01",
                                       "Content-Type": "application/json"},
                              json={"model": "glm-5.3", "max_tokens": 12000, "stream": False,
                                    "thinking": {"type": "disabled"},
                                    "messages": [{"role": "user", "content": prompt}]})
            if r.status_code != 200:
                log(f"lunaroute HTTP {r.status_code}")
                continue
            text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
            m = re.search(r"\[.*\]", text, re.S)
            for row in json.loads(m.group(0)) if m else []:
                n = row.get("i")
                if isinstance(n, int) and 0 <= n < len(chunk):
                    ht = row.get("hook_type") if row.get("hook_type") in HOOK_TYPES else "other"
                    out[chunk[n]["id"]] = {"hook_type": ht, "topic_type": str(row.get("topic_type", ""))[:40],
                                           "faceless_guess": str(row.get("faceless_guess", ""))[:20]}
        except Exception as e:  # noqa: BLE001
            log(f"lunaroute classify failed: {type(e).__name__}: {str(e)[:120]}")
    return out


def spearman(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 6:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    a, b = ranks([p[0] for p in pairs]), ranks([p[1] for p in pairs])
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return round(num / den, 3) if den else None


# ----------------------------------------------------------------------------- benchmark
def benchmark(yt, units: Units, n_searches: int, since: datetime, quota_ok: bool) -> dict:
    if not quota_ok or n_searches <= 0:
        return {"skipped": True, "videos": [], "channels": {}}
    found = {}
    # Weekly runs use a few searches: rotate through the query list by ISO week so every niche is covered.
    start = (datetime.now(timezone.utc).isocalendar()[1] * n_searches) % len(QUERIES) if n_searches < len(QUERIES) else 0
    for label, ours, q in (QUERIES[start:] + QUERIES[:start])[:n_searches]:
        if not units.spend("search.list", 100):
            break
        try:
            res = yt.search().list(part="snippet", q=q, type="video", videoDuration="short", order="viewCount",
                                   publishedAfter=since.strftime("%Y-%m-%dT%H:%M:%SZ"), maxResults=50,
                                   relevanceLanguage="en", safeSearch="moderate").execute()
        except Exception as e:  # noqa: BLE001
            log(f"search '{q}' failed: {str(e)[:160]}")
            continue
        for rank, it in enumerate(res.get("items", [])):
            vid = it["id"].get("videoId")
            if vid and vid not in found:
                found[vid] = {"id": vid, "niche": label, "ours": ours, "query": q, "rank": rank,
                              "channel_id": it["snippet"]["channelId"], "channel_title": it["snippet"]["channelTitle"]}
    ids = list(found)
    for i in range(0, len(ids), 50):
        if not units.spend("videos.list", 1):
            break
        res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        for it in res.get("items", []):
            v = found[it["id"]]
            pub = ts(it["snippet"]["publishedAt"])
            s = it["statistics"]
            v.update({"title": it["snippet"]["title"], "published": pub.isoformat(), "hour_utc": pub.hour,
                      "seconds": iso_seconds(it["contentDetails"]["duration"]), "views": int(s.get("viewCount", 0)),
                      "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0)),
                      "age_days": round((datetime.now(timezone.utc) - pub).total_seconds() / 86400, 2),
                      "lang": it["snippet"].get("defaultAudioLanguage") or it["snippet"].get("defaultLanguage"),
                      "desc_first": (it["snippet"].get("description") or "").split("\n")[0][:160]})
    vids = [v for v in found.values() if v.get("seconds") and v["seconds"] <= 180]
    chans = {}
    cids = list(dict.fromkeys(v["channel_id"] for v in vids))
    for i in range(0, len(cids), 50):
        if not units.spend("channels.list", 1):
            break
        res = yt.channels().list(part="snippet,statistics,contentDetails", id=",".join(cids[i:i + 50])).execute()
        for it in res.get("items", []):
            s = it["statistics"]
            created = ts(it["snippet"]["publishedAt"])
            chans[it["id"]] = {"title": it["snippet"]["title"], "subs": int(s.get("subscriberCount", 0) or 0),
                               "videos": int(s.get("videoCount", 0) or 0), "views": int(s.get("viewCount", 0) or 0),
                               "created": created.isoformat(),
                               "age_days": (datetime.now(timezone.utc) - created).days,
                               "uploads": it["contentDetails"]["relatedPlaylists"]["uploads"]}
    # posting cadence: uploads in the last 30 days for the channels behind the 10k-1M view Shorts (max 20 calls)
    band = sorted((v for v in vids if 10_000 <= v["views"] <= 1_000_000), key=lambda v: -v["views"])
    seen = []
    for v in band:
        if v["channel_id"] in seen or v["channel_id"] not in chans:
            continue
        if len(seen) >= 20 or not units.spend("playlistItems.list", 1):
            break
        seen.append(v["channel_id"])
        try:
            res = yt.playlistItems().list(part="contentDetails", playlistId=chans[v["channel_id"]]["uploads"],
                                          maxResults=50).execute()
            dates = [ts(i["contentDetails"].get("videoPublishedAt")) for i in res.get("items", [])]
            dates = [d for d in dates if d]
            recent = [d for d in dates if d >= since]
            chans[v["channel_id"]]["uploads_30d"] = len(recent) if len(recent) < 50 else "50+"
            if len(dates) >= 2:
                span = (max(dates) - min(dates)).total_seconds() / 86400
                chans[v["channel_id"]]["per_day_last50"] = round((len(dates) - 1) / span, 2) if span else None
        except Exception as e:  # noqa: BLE001
            log(f"cadence failed: {str(e)[:120]}")
    for v in vids:
        c = chans.get(v["channel_id"], {})
        v["channel_subs"] = c.get("subs")
        v["views_per_sub"] = round(v["views"] / c["subs"], 2) if c.get("subs") else None
    return {"skipped": False, "videos": vids, "channels": chans}


def todays_ledger(sb: Supa | None) -> int | None:
    if not sb:
        return None
    day = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    try:
        rows = sb.get("quota_log", {"select": "day,units,uploads", "day": f"eq.{day}"})
        return int(rows[0]["units"]) if rows else 0
    except Exception as e:  # noqa: BLE001
        log(f"quota_log read failed: {type(e).__name__}")
        return None


# ----------------------------------------------------------------------------- analysis + report
def summarize_group(vs: list[dict]) -> dict:
    return {"n": len(vs), "median_views": med([v["views"] for v in vs]),
            "median_seconds": med([v["seconds"] for v in vs]),
            "median_avg_pct": med([v.get("an_averageViewPercentage") for v in vs]),
            "median_avd": med([v.get("an_averageViewDuration") for v in vs]),
            "engaged_ratio": med([(v["an_engagedViews"] / v["an_views"]) if v.get("an_engagedViews") is not None and v.get("an_views") else None for v in vs]),
            "like_rate": med([v["likes"] / v["views"] if v["views"] else None for v in vs]),
            "subs_per_1k": med([v.get("an_subscribersGained", 0) / v["views"] * 1000 if v["views"] else None for v in vs]),
            "shorts_feed_share": med([v.get("shorts_feed_share") for v in vs]),
            "title_chars": med([v["tf"]["chars"] for v in vs]),
            "has_number": mean([1.0 if v["tf"]["has_number"] else 0.0 for v in vs]),
            "question_title": mean([1.0 if v["tf"]["question"] else 0.0 for v in vs]),
            "you_title": mean([1.0 if v["tf"]["you"] else 0.0 for v in vs]),
            "superlative": mean([1.0 if v["tf"]["superlative"] else 0.0 for v in vs]),
            "beats": med([v.get("beats") for v in vs]), "words": med([v.get("words") for v in vs]),
            "hooks": Counter(v.get("hook_type", "other") for v in vs).most_common(4),
            "hours": Counter(v["hour_utc"] for v in vs).most_common(3)}


def analyse(ours: list[dict]) -> dict:
    mature = [v for v in ours if v["age_days"] >= 2]
    by_ch = defaultdict(list)
    for v in mature:   # channel + style: old-style and lab Shorts on one channel are different products
        by_ch[(v["channel"], v.get("style"))].append(v)
    for ch, vs in by_ch.items():   # channel-normalised score so big and small channels mix
        m = med([v["views"] for v in vs]) or 1
        for v in vs:
            v["rel_score"] = round(v["views"] / max(m, 1), 3)
    top, rest = [], []
    for ch, vs in by_ch.items():
        vs = sorted(vs, key=lambda v: -v["views"])
        k = max(1, round(len(vs) * 0.2))
        top += vs[:k]
        rest += vs[k:]
    corr = {}
    y = [math.log1p(v.get("rel_score", 0)) for v in mature]
    feats = {"seconds": lambda v: v["seconds"], "avg_view_pct": lambda v: v.get("an_averageViewPercentage"),
             "avd": lambda v: v.get("an_averageViewDuration"), "hour_utc": lambda v: v["hour_utc"],
             "title_chars": lambda v: v["tf"]["chars"], "has_number": lambda v: int(v["tf"]["has_number"]),
             "question_title": lambda v: int(v["tf"]["question"]), "you_title": lambda v: int(v["tf"]["you"]),
             "superlative": lambda v: int(v["tf"]["superlative"]), "beats": lambda v: v.get("beats"),
             "words": lambda v: v.get("words"), "judge_score": lambda v: v.get("judge_score"),
             "like_rate": lambda v: v["likes"] / v["views"] if v["views"] else None,
             "engaged_ratio": lambda v: (v["an_engagedViews"] / v["an_views"]) if v.get("an_engagedViews") is not None and v.get("an_views") else None}
    for name, f in feats.items():
        corr[name] = spearman([f(v) for v in mature], y)
    hooks = defaultdict(list)
    for v in mature:
        hooks[v.get("hook_type", "other")].append(v.get("rel_score", 0))
    hours = defaultdict(list)
    for v in mature:
        hours[v["hour_utc"] // 3 * 3].append(v.get("rel_score", 0))
    lengths = defaultdict(list)
    for v in mature:
        b = "<=20s" if v["seconds"] <= 20 else "21-30s" if v["seconds"] <= 30 else "31-45s" if v["seconds"] <= 45 else "46-60s" if v["seconds"] <= 60 else ">60s"
        lengths[b].append(v)
    styles = {}
    for (ch, style), vs in sorted(by_ch.items(), key=lambda kv: str(kv[0])):
        styles[f"{ch}/{style}"] = summarize_group(vs)
    return {"top": summarize_group(top), "rest": summarize_group(rest), "corr": corr, "styles": styles,
            "hook_rel": {k: (len(x), med(x)) for k, x in hooks.items()},
            "hour_rel": {k: (len(x), med(x)) for k, x in sorted(hours.items())},
            "length": {k: {"n": len(x), "median_views": med([v["views"] for v in x]),
                           "median_avg_pct": med([v.get("an_averageViewPercentage") for v in x]),
                           "median_rel": med([v.get("rel_score") for v in x])} for k, x in lengths.items()},
            "n_mature": len(mature), "top_ids": [v["id"] for v in top]}


def bench_analyse(bv: list[dict]) -> dict:
    bands = {"<10k": lambda v: v["views"] < 10_000, "10k-100k": lambda v: 10_000 <= v["views"] < 100_000,
             "100k-1M": lambda v: 100_000 <= v["views"] < 1_000_000, ">=1M": lambda v: v["views"] >= 1_000_000}
    out = {}
    for name, f in bands.items():
        vs = [v for v in bv if f(v)]
        out[name] = {"n": len(vs), "median_seconds": med([v["seconds"] for v in vs]),
                     "median_title_chars": med([v["tf"]["chars"] for v in vs]),
                     "has_number": mean([1.0 if v["tf"]["has_number"] else 0.0 for v in vs]),
                     "question": mean([1.0 if v["tf"]["question"] else 0.0 for v in vs]),
                     "you": mean([1.0 if v["tf"]["you"] else 0.0 for v in vs]),
                     "superlative": mean([1.0 if v["tf"]["superlative"] else 0.0 for v in vs]),
                     "vs": mean([1.0 if v["tf"]["vs"] else 0.0 for v in vs]),
                     "emoji": mean([1.0 if v["tf"]["emoji"] else 0.0 for v in vs]),
                     "hashtag": mean([1.0 if v["tf"]["hashtag"] else 0.0 for v in vs]),
                     "like_rate": med([v["likes"] / v["views"] if v["views"] else None for v in vs]),
                     "comment_rate_per_1k": med([v["comments"] / v["views"] * 1000 if v["views"] else None for v in vs]),
                     "median_subs": med([v.get("channel_subs") for v in vs]),
                     "views_per_sub": med([v.get("views_per_sub") for v in vs]),
                     "hooks": Counter(v.get("hook_type", "other") for v in vs).most_common(5),
                     "faceless": Counter(v.get("faceless_guess", "unclear") for v in vs).most_common(4),
                     "hours": Counter(v["hour_utc"] for v in vs).most_common(4)}
    return out


def experiments(ours, an, bench) -> list[str]:
    """Rule-based next experiments; the weekly loop re-derives these from fresh numbers."""
    ideas = []
    top, rest = an["top"], an["rest"]
    eng = [(v["an_engagedViews"] / v["an_views"]) for v in ours if v.get("an_engagedViews") is not None and v.get("an_views")]
    if eng and med(eng) < TARGETS["engaged_ratio"]:
        ideas.append(f"Swipe-away is the bottleneck: median engaged/views {med(eng):.0%} (target {TARGETS['engaged_ratio']:.0%}). "
                     "Test a new first 1.5 s (moving subject + on-screen question, no logo/title card) on half of each channel's Shorts.")
    plate = [v for v in ours if v.get("views_24h") and v["views"] >= 500 and v["age_days"] >= 3 and v["views_24h"] / v["views"] > 0.8]
    if len(plate) >= 5:
        ideas.append(f"First-pool plateau: {len(plate)} Shorts got >80% of their views in 24 h and then stopped (around "
                     f"{fmt(med([v['views'] for v in plate]))} views). The next pool needs higher avg view % and loops; "
                     "test seamless loop endings and shorter cuts on these formats.")
    if top["median_avg_pct"] and rest["median_avg_pct"] and top["median_avg_pct"] - rest["median_avg_pct"] > 5:
        ideas.append(f"Retention gate: top 20% hold {top['median_avg_pct']:.0f}% avg view vs {rest['median_avg_pct']:.0f}% for the rest. "
                     "Add a pre-publish 'predicted hold' check (first-line hook score + length) and A/B two openings per channel.")
    best_len = max(an["length"].items(), key=lambda kv: (kv[1]["median_rel"] or 0) if kv[1]["n"] >= 3 else -1, default=None)
    if best_len and (best_len[1]["median_rel"] or 0) >= 1.15:   # ignore noise-level differences
        ideas.append(f"Length test: '{best_len[0]}' Shorts score best relative to their channel median "
                     f"(n={best_len[1]['n']}, rel {fmt(best_len[1]['median_rel'], 2)}). Run 2 weeks with half the Shorts "
                     "of each explain channel cut to that band.")
    hr = [(k, v) for k, v in an["hour_rel"].items() if v[0] >= 3]
    if len(hr) >= 2 and (max(v[1] or 0 for _, v in hr) >= 1.15):
        k, v = max(hr, key=lambda kv: kv[1][1] or 0)
        ideas.append(f"Time test: Shorts published {k:02d}-{k + 3:02d} UTC score {fmt(v[1], 2)}x channel median (n={v[0]}). "
                     "Rotate one daily slot per channel into that window for 2 weeks.")
    hk = [(k, v) for k, v in an["hook_rel"].items() if v[0] >= 3]
    if hk and max(v[1] or 0 for _, v in hk) >= 1.15:
        k, v = max(hk, key=lambda kv: kv[1][1] or 0)
        ideas.append(f"Hook test: '{k}' openings score {fmt(v[1], 2)}x channel median (n={v[0]}). "
                     "Alternate hook types per channel (ABAB by day) and compare avg view % at 72 h.")
    b = bench.get("10k-100k", {}) if bench else {}
    if b.get("n"):
        ideas.append(f"Title pattern: benchmark 10k-100k Shorts use numbers in {fmt(b['has_number'], 0, True)}, questions in "
                     f"{fmt(b['question'], 0, True)}, superlatives in {fmt(b['superlative'], 0, True)} of titles; median "
                     f"{fmt(b['median_title_chars'])} chars. Match the leading pattern on one channel for a week.")
    return ideas


def report(out: Path, chans: dict, ours: list[dict], an: dict, bv: list[dict], bch: dict, ba: dict, units: Units,
           ledger_before, prev: dict | None, run_url: str | None, days: int) -> str:
    now = datetime.now(timezone.utc)
    L = [f"# YouTube Shorts growth study, {now:%Y-%m-%d %H:%M} UTC", "",
         f"Window: Shorts published in the last {days} days (public, <=180 s). Read-only. "
         f"Data API units used by this run: **{units.used}** ({dict(units.calls)}). "
         f"Production ledger before the run: {ledger_before if ledger_before is not None else 'unknown'} units today (Pacific day).",
         *( [f"Run: {run_url}"] if run_url else []), "",
         f"Goal: {TARGETS['views_per_short']:,} views per Short. Weekly targets: {json.dumps(TARGETS)}", "",
         "## 1. Our channels", "",
         "| channel | subs | Shorts (30d) | lab Shorts | lab median views (>=2d) | lab avg view % | median views | median views 72h | best | >=10k | median avg view % | median AVD s | median engaged/views | Shorts-feed share (channel) | median length s |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    per = {}
    for key in CHANNELS:
        c = chans.get(key) or {}
        vs = [v for v in ours if v["channel"] == key]
        info = c.get("info", {})
        tr = c.get("traffic") or {}
        tot = sum(tr.values()) or 0
        best = max(vs, key=lambda v: v["views"]) if vs else None
        per[key] = {"n": len(vs), "median_views": med([v["views"] for v in vs]),
                    "median_72h": med([v.get("views_72h") for v in vs]),
                    "lab_n": sum(1 for v in vs if v.get("style") in ("chant", "explain")),
                    "lab_median": med([v["views"] for v in vs if v.get("style") in ("chant", "explain") and v["age_days"] >= 2]),
                    "lab_avg_pct": med([v.get("an_averageViewPercentage") for v in vs if v.get("style") in ("chant", "explain")]),
                    "best": best and {"views": best["views"], "title": best["title"], "id": best["id"]},
                    "hit_10k": sum(v["views"] >= 10_000 for v in vs),
                    "avg_pct": med([v.get("an_averageViewPercentage") for v in vs]),
                    "avd": med([v.get("an_averageViewDuration") for v in vs]),
                    "engaged": med([(v["an_engagedViews"] / v["an_views"]) if v.get("an_engagedViews") is not None and v.get("an_views") else None for v in vs]),
                    "feed_share": (tr.get("SHORTS", 0) / tot) if tot else None,
                    "seconds": med([v["seconds"] for v in vs]), "subs": info.get("subs"),
                    "first24_share": med([v["views_24h"] / v["views"] for v in vs if v.get("views_24h") and v["views"] and v["age_days"] >= 3]),
                    "hit_rate_10k": (sum(v["views"] >= 10_000 for v in vs) / len(vs)) if vs else None}
        p = per[key]
        L.append(f"| {key} | {fmt(p['subs'])} | {p['n']} | {p['lab_n']} | {fmt(p['lab_median'])} | {fmt(p['lab_avg_pct'], 1)} | {fmt(p['median_views'])} | {fmt(p['median_72h'])} | "
                 f"{fmt(best['views']) if best else '-'} | {p['hit_10k']} | {fmt(p['avg_pct'], 1)} | {fmt(p['avd'], 1)} | "
                 f"{fmt(p['engaged'], 0, True)} | {fmt(p['feed_share'], 0, True)} | {fmt(p['seconds'])} |")
    L += ["", "Best Short per channel:"]
    for key in CHANNELS:
        b = per[key]["best"]
        if b:
            L.append(f"- {key}: {b['views']:,} views - \"{b['title']}\" (https://youtube.com/shorts/{b['id']})")
    L += ["", "Channel traffic sources (all content on the channel, views in window; SHORTS = Shorts feed):"]
    for key in CHANNELS:
        tr = (chans.get(key) or {}).get("traffic") or {}
        tot = sum(tr.values()) or 0
        if tot:
            top = sorted(tr.items(), key=lambda kv: -kv[1])[:5]
            L.append(f"- {key}: " + ", ".join(f"{k} {v / tot:.0%}" for k, v in top) + f" (total {tot:,})")
    L += ["", "### Targets (avg view % is lab Shorts only; '(below)' = under target)", "",
          "| channel | median views 72h (target 1,000) | avg view % lab (target 85) | engaged/views (target 60%) | Shorts-feed share (target 80%) | >=10k rate (target 10%) | share of views in first 24 h |",
          "|---|---|---|---|---|---|---|"]

    def mark(x, t, nd=0, pct=False):
        return "-" if x is None else (fmt(x, nd, pct) + ("" if x >= t else " (below)"))
    for key in CHANNELS:
        p = per[key]
        L.append(f"| {key} | {mark(p['median_72h'], TARGETS['median_views_72h'])} | {mark(p['lab_avg_pct'], TARGETS['avg_view_pct'], 1)} | "
                 f"{mark(p['engaged'], TARGETS['engaged_ratio'], 0, True)} | {mark(p['feed_share'], TARGETS['shorts_feed_share'], 0, True)} | "
                 f"{mark(p['hit_rate_10k'], TARGETS['hit_rate_10k'], 0, True)} | {fmt(p['first24_share'], 0, True)} |")
    if prev:
        L += ["", "### Week over week"]
        for key in CHANNELS:
            a, b = (prev.get("per_channel") or {}).get(key) or {}, per[key]
            L.append(f"- {key}: median views {fmt(a.get('median_views'))} -> {fmt(b['median_views'])}, "
                     f"avg view % {fmt(a.get('avg_pct'), 1)} -> {fmt(b['avg_pct'], 1)}, Shorts {a.get('n', '-')} -> {b['n']}")
    L += ["", "## 2. Winners vs losers (top 20% per channel+style by views, Shorts >= 2 days old)", "",
          f"Mature Shorts: {an['n_mature']}.", "",
          "| metric | top 20% | rest |", "|---|---|---|"]
    for k in ("n", "median_views", "median_seconds", "median_avg_pct", "median_avd", "engaged_ratio", "like_rate",
              "subs_per_1k", "shorts_feed_share", "title_chars", "has_number", "question_title", "you_title",
              "superlative", "beats", "words", "hooks", "hours"):
        a, b = an["top"].get(k), an["rest"].get(k)
        nd = 3 if k in ("engaged_ratio", "like_rate", "shorts_feed_share", "has_number", "question_title", "you_title", "superlative") else 1
        fa = a if isinstance(a, (list, tuple)) else fmt(a, nd)
        fb = b if isinstance(b, (list, tuple)) else fmt(b, nd)
        L.append(f"| {k} | {fa} | {fb} |")
    L += ["", "By channel and style (mature Shorts):", "",
          "| channel/style | n | median views | median len s | avg view % | AVD s | engaged/views | like rate | feed share | top hooks |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k, g in an["styles"].items():
        L.append(f"| {k} | {g['n']} | {fmt(g['median_views'])} | {fmt(g['median_seconds'])} | {fmt(g['median_avg_pct'], 1)} | "
                 f"{fmt(g['median_avd'], 1)} | {fmt(g['engaged_ratio'], 0, True)} | {fmt(g['like_rate'], 3)} | "
                 f"{fmt(g['shorts_feed_share'], 0, True)} | {g['hooks'][:3]} |")
    L += ["", "Rank correlation with log(views / channel median) (Spearman, mature Shorts):", ""]
    L += [f"- {k}: {v}" for k, v in sorted(an["corr"].items(), key=lambda kv: -abs(kv[1] or 0))]
    L += ["", "Hook type (median views as x channel median, n):", ""]
    L += [f"- {k}: {fmt(v[1], 2)}x (n={v[0]})" for k, v in sorted(an["hook_rel"].items(), key=lambda kv: -(kv[1][1] or 0))]
    L += ["", "Publish hour (UTC, 3-hour buckets; PKT = UTC+5):", ""]
    L += [f"- {k:02d}-{k + 3:02d}: {fmt(v[1], 2)}x (n={v[0]})" for k, v in an["hour_rel"].items()]
    L += ["", "Length bands:", ""]
    L += [f"- {k}: n={v['n']}, median views {fmt(v['median_views'])}, avg view % {fmt(v['median_avg_pct'], 1)}, rel {fmt(v['median_rel'], 2)}x"
          for k, v in sorted(an["length"].items())]
    L += ["", "### Top 15 Shorts", "", "| views | 72h | avg % | AVD | len | hour | ch | style | hook | title | opening |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in sorted(ours, key=lambda v: -v["views"])[:15]:
        L.append(f"| {v['views']:,} | {fmt(v.get('views_72h'))} | {fmt(v.get('an_averageViewPercentage'), 0)} | {fmt(v.get('an_averageViewDuration'), 0)} | "
                 f"{v['seconds']} | {v['hour_utc']} | {v['channel']} | {v.get('style')} | {v.get('hook_type')} | {v['title'][:60]} | {(v.get('first_line') or '')[:70]} |")
    L += ["", "### Bottom 15 Shorts (>= 2 days old)", "", "| views | avg % | len | ch | hook | title | opening |", "|---|---|---|---|---|---|---|"]
    for v in sorted([v for v in ours if v["age_days"] >= 2], key=lambda v: v["views"])[:15]:
        L.append(f"| {v['views']:,} | {fmt(v.get('an_averageViewPercentage'), 0)} | {v['seconds']} | {v['channel']} | {v.get('hook_type')} | {v['title'][:60]} | {(v.get('first_line') or '')[:70]} |")
    curves = [v for v in ours if v.get("ret_3s") is not None]
    if curves:
        L += ["", "### Retention curve samples (audienceWatchRatio; > 1 means re-watches)", "",
              "| views | ch | len | at 3 s | at 50% | at end | relative perf at 50% | title |", "|---|---|---|---|---|---|---|---|"]
        for v in sorted(curves, key=lambda v: -v["views"]):
            L.append(f"| {v['views']:,} | {v['channel']} | {v['seconds']} | {v['ret_3s']} | {v['ret_50']} | {v['ret_end']} | {v.get('rel_perf_mid')} | {v['title'][:50]} |")
    L += ["", "## 3. Niche benchmarks (search.list order=viewCount, last 30 days, Shorts)", ""]
    if not bv:
        L.append("Benchmark skipped (quota guard or --searches 0).")
    else:
        L += ["| band | n | median len s | title chars | number | question | 'you' | superlative | vs | emoji | hashtag | like rate | comments/1k | channel subs | views/sub | hooks | faceless guess | top hours UTC |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, b in ba.items():
            L.append(f"| {k} | {b['n']} | {fmt(b['median_seconds'])} | {fmt(b['median_title_chars'])} | {fmt(b['has_number'], 0, True)} | "
                     f"{fmt(b['question'], 0, True)} | {fmt(b['you'], 0, True)} | {fmt(b['superlative'], 0, True)} | {fmt(b['vs'], 0, True)} | "
                     f"{fmt(b['emoji'], 0, True)} | {fmt(b['hashtag'], 0, True)} | {fmt(b['like_rate'], 3)} | {fmt(b['comment_rate_per_1k'], 1)} | "
                     f"{fmt(b['median_subs'])} | {fmt(b['views_per_sub'], 2)} | {b['hooks']} | {b['faceless']} | {b['hours']} |")
        L += ["", "Per niche (Shorts in 10k-1M views):", ""]
        for label in dict.fromkeys(q[0] for q in QUERIES):
            vs = [v for v in bv if v["niche"] == label and 10_000 <= v["views"] <= 1_000_000]
            allv = [v for v in bv if v["niche"] == label]
            if not allv:
                continue
            L.append(f"- **{label}**: {len(allv)} Shorts found, {len(vs)} in band; median views (all) {fmt(med([v['views'] for v in allv]))}; "
                     f"band median length {fmt(med([v['seconds'] for v in vs]))} s; hooks {Counter(v.get('hook_type') for v in vs).most_common(3)}")
            for v in sorted(vs, key=lambda v: -v["views"])[:4]:
                c = bch.get(v["channel_id"], {})
                L.append(f"  - {v['views']:,} views, {v['seconds']} s, {c.get('subs', 0):,} subs, uploads 30d {c.get('uploads_30d', '-')}: "
                         f"\"{v['title'][:90]}\" ({v['channel_title']})")
        cad = [c for c in bch.values() if "uploads_30d" in c]
        if cad:
            nums = [c["uploads_30d"] if isinstance(c["uploads_30d"], int) else 50 for c in cad]
            L += ["", f"Posting cadence of {len(cad)} channels behind 10k-1M view Shorts: median {med(nums)} uploads in 30 days "
                      f"(min {min(nums)}, max {max(nums)}); median channel age {fmt(med([c['age_days'] for c in cad]))} days; "
                      f"median subs {fmt(med([c['subs'] for c in cad]))}."]
        small = [v for v in bv if v.get("channel_subs") is not None and v["channel_subs"] < 10_000 and v["views"] >= 10_000]
        L += [f"Small channels (< 10k subs) with a >= 10k-view Short in the sample: {len({v['channel_id'] for v in small})}."]
        for v in sorted(small, key=lambda v: -v["views"])[:8]:
            L.append(f"  - {v['views']:,} views, {v['channel_subs']:,} subs, {v['seconds']} s: \"{v['title'][:90]}\" ({v['channel_title']}, {v['niche']})")
    L += ["", "## 4. Proposed experiments (automatic)", ""]
    L += [f"{i + 1}. {x}" for i, x in enumerate(experiments(ours, an, ba))]
    L += ["", "## 5. Every Short (data)", "",
          "| published | ch | style | voice | views | 24h | 72h | likes | com | avg % | AVD | engaged | subs+ | feed | len | beats | hook | topic | title |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in sorted(ours, key=lambda v: (v["channel"], v["published"])):
        eng = (v["an_engagedViews"] / v["an_views"]) if v.get("an_engagedViews") is not None and v.get("an_views") else None
        L.append(f"| {v['published'][:16]} | {v['channel']} | {v.get('style')} | {v.get('voice') or '-'} | {v['views']:,} | {fmt(v.get('views_24h'))} | "
                 f"{fmt(v.get('views_72h'))} | {v['likes']} | {v['comments']} | {fmt(v.get('an_averageViewPercentage'), 0)} | "
                 f"{fmt(v.get('an_averageViewDuration'), 0)} | {fmt(eng, 0, True)} | {fmt(v.get('an_subscribersGained'))} | "
                 f"{fmt(v.get('shorts_feed_share'), 0, True)} | {v['seconds']} | {fmt(v.get('beats'))} | {v.get('hook_type')} | "
                 f"{v.get('topic_type') or '-'} | {v['title'][:70]} |")
    text = "\n".join(L) + "\n"
    (out / "report.md").write_text(text)
    (out / "stats.json").write_text(json.dumps({"at": now.isoformat(), "units": units.used, "per_channel": per,
                                                "analysis": an, "bench_bands": ba, "ours": ours, "bench": bv,
                                                "bench_channels": bch}, indent=1, default=str, ensure_ascii=False))
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="out/yt-growth")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--searches", type=int, default=10)
    ap.add_argument("--unit-cap", type=int, default=1500)
    ap.add_argument("--ledger-max", type=int, default=6000, help="skip searches when production already used this many units today")
    ap.add_argument("--analytics-cap", type=int, default=24, help="Analytics reports per channel")
    ap.add_argument("--previous")
    ap.add_argument("--lab-src", default="lab-src")
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    since = datetime.now(timezone.utc) - timedelta(days=a.days)
    units = Units(a.unit_cap)
    sb = Supa() if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY") else None
    ledger = todays_ledger(sb)
    log(f"production ledger today: {ledger}")
    voices = lab_voices(Path(a.lab_src))
    chans, ours, search_client = {}, [], None
    for key in CHANNELS:
        yt, ya = clients(key)
        if not yt:
            log(f"{key}: no refresh token, skipped")
            continue
        try:
            res = our_channel(key, yt, ya, units, since, sb, a.analytics_cap)
            chans[key] = res
            ours += res.get("videos", [])
            search_client = search_client or yt
            log(f"{key}: {len(res.get('videos', []))} public Shorts, units so far {units.used}")
        except Exception as e:  # noqa: BLE001
            log(f"{key}: failed: {type(e).__name__}: {str(e)[:200]}")
    if sb and ours:
        try:
            enrich_from_supabase(sb, ours, voices)
        except Exception as e:  # noqa: BLE001
            log(f"supabase enrich failed: {type(e).__name__}: {str(e)[:200]}")
    for v in ours:
        v["tf"] = title_features(v["title"])
    quota_ok = ledger is None or ledger < a.ledger_max
    if not quota_ok:
        log(f"production ledger {ledger} >= {a.ledger_max}: benchmark searches skipped")
    bench = benchmark(search_client, units, a.searches, since, quota_ok) if search_client else {"videos": [], "channels": {}}
    bv = bench["videos"]
    (out / "bench_raw.json").write_text(json.dumps(bench, default=str, ensure_ascii=False))
    (out / "ours_raw.json").write_text(json.dumps(ours, default=str, ensure_ascii=False))
    for v in bv:
        v["tf"] = title_features(v["title"])
    if not a.no_llm:
        cls = luna_classify([{"id": v["id"], "title": v["title"], "first_line": v.get("first_line")} for v in ours], "ours")
        cls.update(luna_classify([{"id": v["id"], "title": v["title"], "channel_title": v["channel_title"]} for v in bv], "bench"))
    else:
        cls = {}
    log(f"classified {len(cls)} items with LunaRoute")
    for v in ours + bv:
        c = cls.get(v["id"])
        v["hook_source"] = "glm-5.3" if c else "rules"
        v["hook_type"] = c["hook_type"] if c else rule_hook(v.get("first_line") or v["title"])
        if c:
            v["topic_type"] = c["topic_type"]
            v["faceless_guess"] = c["faceless_guess"]
    an = analyse(ours)
    ba = bench_analyse(bv) if bv else {}
    prev = None
    if a.previous and Path(a.previous).exists():
        try:
            prev = json.loads(Path(a.previous).read_text())
        except ValueError:
            prev = None
    run_url = (f"{os.getenv('GITHUB_SERVER_URL')}/{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}"
               if os.getenv("GITHUB_RUN_ID") else None)
    text = report(out, chans, ours, an, bv, bench.get("channels", {}), ba, units, ledger, prev, run_url, a.days)
    print(text[:6000])
    log(f"done: {len(ours)} Shorts, {len(bv)} benchmark Shorts, {units.used} Data API units")


if __name__ == "__main__":
    main()
