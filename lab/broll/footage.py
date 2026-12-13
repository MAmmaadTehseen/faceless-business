"""lab/broll/footage.py: real moving b-roll for explain Shorts (EV sprint 1, 2026-12-10).

Sources (no paid stock): NASA Image and Video Library (images-api.nasa.gov, no key) first, then
Pixabay videos (PIXABAY_API_KEY). NASA media are generally free to use; we avoid the NASA insignia,
identifiable people as endorsers, and third-party-credited items (descriptions naming another owner).

A candidate is one source video. Each candidate is sampled at a few MOMENTS (NASA videos often open
with title cards and talking heads, so a thumbnail alone lies). Frames are read straight from the
remote mp4 with ffmpeg range requests: nothing is downloaded whole.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

UA = {"User-Agent": "faceless-lab-broll/1.0"}
NASA = "https://images-api.nasa.gov"
THIRD_PARTY = re.compile(r"©|copyright|courtesy of (?!nasa)|all rights reserved|getty|reuters|associated press|\bAP photo", re.I)


def _get(url: str, timeout: float = 25) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _https(u: str) -> str:
    return "https://" + u[len("http://"):] if u.startswith("http://") else u


# ------------------------------------------------------------------ search
def nasa_videos(query: str, limit: int = 6) -> list[dict]:
    try:
        d = _get(f"{NASA}/search?" + urllib.parse.urlencode({"q": query, "media_type": "video"}))
    except Exception as e:
        print(f"nasa search failed {query!r}: {e}", flush=True)
        return []
    out = []
    for it in d.get("collection", {}).get("items", []):
        meta = (it.get("data") or [{}])[0]
        text = f"{meta.get('title', '')} {meta.get('description', '')} {meta.get('secondary_creator', '')}"
        if THIRD_PARTY.search(text):
            continue
        out.append({"src": "nasa", "id": meta.get("nasa_id"), "title": meta.get("title", "")[:90]})
        if len(out) >= limit:
            break
    for c in out:
        try:
            hrefs = [_https(x["href"]) for x in _get(f"{NASA}/asset/{urllib.parse.quote(c['id'])}")["collection"]["items"]]
        except Exception:
            hrefs = []
        mp4 = [h for h in hrefs if h.endswith(".mp4")]
        pick = next((h for tag in ("~small.mp4", "~mobile.mp4", "~medium.mp4", "~orig.mp4") for h in mp4 if h.endswith(tag)), None)
        c["url"] = pick or (mp4[0] if mp4 else None)
    return [c for c in out if c.get("url")]


def pixabay_videos(query: str, limit: int = 5) -> list[dict]:
    key = os.getenv("PIXABAY_API_KEY")
    if not key:
        return []
    try:
        d = _get("https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
            {"key": key, "q": query[:100], "per_page": 10, "safesearch": "true"}))
    except Exception as e:
        print(f"pixabay search failed {query!r}: {type(e).__name__}", flush=True)
        return []
    out = []
    for h in d.get("hits", [])[:limit]:
        v = h.get("videos", {})
        best = v.get("medium") or v.get("small") or v.get("large") or {}
        if best.get("url"):
            out.append({"src": "pixabay", "id": str(h["id"]), "title": h.get("tags", "")[:90], "url": best["url"],
                        "duration": float(h.get("duration") or 0)})
    return out


# ------------------------------------------------------------------ probing and frames
def duration(url: str) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", url],
                       capture_output=True, text=True, timeout=60)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return 0.0


def frame(url: str, t: float, dst: Path) -> Path | None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return dst
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", url, "-frames:v", "1",
                        "-vf", "scale=480:-2", str(dst)], capture_output=True, timeout=90)
    return dst if p.returncode == 0 and dst.exists() else None


def moments(c: dict, cache: Path, n: int = 3) -> list[dict]:
    """Up to n sampled moments of a candidate: [{cand, t, img}], skipping the first 12 % (title cards)."""
    dur = c.get("duration") or duration(c["url"])
    c["duration"] = dur
    if dur < 3:
        return []
    out = []
    for k in range(n):
        t = dur * (0.15 + 0.7 * (k + 0.5) / n)
        name = hashlib.sha1(f"{c['url']}@{t:.1f}".encode()).hexdigest()[:16] + ".jpg"
        img = frame(c["url"], t, cache / name)
        if img:
            out.append({"cand": c, "t": round(t, 2), "img": img})
    return out


def contact_sheet(tiles: list[dict], dst: Path, cols: int = 4, tw: int = 360) -> Path:
    """Labelled grid (1..N) for the vision picker."""
    th = int(tw * 9 / 16)
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 34)), (12, 12, 16))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    d = ImageDraw.Draw(sheet)
    for i, tile in enumerate(tiles):
        x, y = (i % cols) * tw, (i // cols) * (th + 34)
        try:
            im = Image.open(tile["img"]).convert("RGB")
            im.thumbnail((tw, th))
            sheet.paste(im, (x + (tw - im.width) // 2, y + 34 + (th - im.height) // 2))
        except Exception:
            pass
        d.rectangle([x, y, x + tw - 1, y + 33], fill=(30, 30, 40))
        d.text((x + 8, y + 3), str(i + 1), fill=(255, 220, 0), font=font)
    dst.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dst, quality=85)
    return dst


# ------------------------------------------------------------------ cutting
def cut(url: str, start: float, seconds: float, focus_x: float, dst: Path) -> Path:
    """A portrait 1080x1920 30 fps clip: cover-scale, crop around focus_x (0 left .. 1 right), no audio."""
    fx = min(1.0, max(0.0, focus_x))
    vf = ("scale=w='if(gt(a,1080/1920),-2,1080)':h='if(gt(a,1080/1920),1920,-2)',"
          f"crop=1080:1920:x='(iw-1080)*{fx:.3f}':y='(ih-1920)/2',fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, start):.2f}", "-i", url, "-t", f"{seconds:.2f}",
                    "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(dst)],
                   check=True, timeout=300)
    return dst
