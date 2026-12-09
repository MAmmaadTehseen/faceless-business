"""Stock footage from Pixabay and/or Pexels (both free), NASA's public image library and
Wikimedia Commons (public domain / CC0 only). Order: Pixabay video, Pexels video, Pixabay
photo, Pexels photo (Ken Burns), then a renderer-owned branded card. Explicit dry runs use
placeholders."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

import requests

from .common import DATA_DIR, log
from .footage_match import meaningful_words

CACHE = DATA_DIR / "cache" / "pexels"
API = "https://api.pexels.com"
MAX_CANDIDATES = 12  # one 4x3 labelled contact sheet per shot (pipeline/footage_match.py)
SPACE_WORDS = frozenset("space spacecraft rocket asteroid planet orbit mars moon lunar nasa esa satellite "
                        "galaxy telescope cosmos star stars comet probe mission launch shuttle iss astronaut "
                        "dimorphos dart hera artemis voyager starlink spacex rocketry nebula".split())
# Sprint 6 (item 2e): a generic User-Agent with NO personal data (no owner name, no contact
# address), per the Wikimedia API policy.
COMMONS_UA = "FacelessContentPipeline/1.0 (automated media research bot)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Words that name a specific real thing (person, spacecraft, place, company, object); a query
# naming one puts Commons (and NASA for the space set) first in the candidate order.
NAMED_QUERY_MIN = 1


class Footage:
    def __init__(self, placeholder: bool = False, providers: list[str] | None = None):
        self.providers = providers or ["pixabay", "pexels"]
        self.key = os.getenv("PEXELS_API_KEY")
        self.pb_key = os.getenv("PIXABAY_API_KEY")
        self.placeholder = placeholder or not (self.key or self.pb_key)
        if self.placeholder:
            log.warning("footage: placeholder mode (no PIXABAY_API_KEY or PEXELS_API_KEY)")
        self.used: set[int] = set()
        CACHE.mkdir(parents=True, exist_ok=True)

    def _get(self, path: str, **params) -> dict:
        for attempt in range(3):
            r = requests.get(f"{API}{path}", headers={"Authorization": self.key}, params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError("Pexels rate limited")

    def clip(self, query: str, min_sec: float, orientation: str = "landscape", mood: str = "calm") -> Path | None:
        """Return footage or None so the renderer can try its next candidate query.

        Kept for callers that only want a file (placeholder path, direct local use). The
        renderer's matched path uses candidates() + FootageMatch.pick() instead.
        """
        if self.placeholder:
            return self._placeholder(query, min_sec, orientation)
        cands = self.candidates(query, min_sec, orientation)
        for cand in cands:
            try:
                path = self.materialize(cand, min_sec, orientation)
            except Exception as e:
                log.warning("clip: materialize failed for %r candidate %s: %s", query, cand.get("id"), e)
                continue
            if path:
                return path
        return None

    # ---------- candidate model (sprint 1: pictures must match the words) ----------
    def candidates(self, query: str, min_sec: float, orientation: str = "landscape") -> list[dict]:
        """Up to 12 search results across the existing providers, with text + preview + download info.

        Sprint 2 item D: each provider's own relevance order is preserved (their first hits are
        the ones their search judged most relevant); minimum duration and orientation act as
        filters/tie-breaks, never a re-sort by duration. Round-robin interleaving keeps one busy
        provider (NASA returns 20 hits) from crowding out the others. When "nasa" is a provider
        and the query is space-flavoured, NASA fills at least half of the sheet. Errors inside one
        provider never hide another provider's results.

        Each candidate: {id, text, preview, kind, media, asset?, meta?}. `kind` is "video" (mp4
        download), "photo" (still + Ken Burns), "nasa_video"/"nasa_photo" or
        "commons_video"/"commons_photo"; `meta` carries the licence attribution the render
        report records (title, author, licence, source URL).

        Sprint 6 (item 2e): a query naming a person, spacecraft, place, company or object puts
        the ARCHIVE providers first (Commons always, NASA for the space set) - their
        public-domain archive has the real named thing stock libraries lack.
        """
        if self.placeholder:
            return []
        groups: list[list[dict]] = []
        named = self.names_real_subject(query)
        space = bool("nasa" in self.providers) and bool(meaningful_words(query) & SPACE_WORDS)
        if named and "commons" in self.providers:
            for fetcher in (self._commons_video_candidates, self._commons_image_candidates):
                try:
                    groups.append(fetcher(query, min_sec, orientation))
                except Exception as e:
                    log.warning("commons candidates failed for %r: %s", query, e)
        if "nasa" in self.providers:
            for fetcher in (self._nasa_candidates, self._nasa_image_candidates):
                try:
                    groups.append(fetcher(query, min_sec, orientation))
                except Exception as e:
                    log.warning("nasa candidates failed for %r: %s", query, e)
        if self.pb_key:
            for fetcher in (self._pixabay_video_candidates, self._pixabay_photo_candidates):
                try:
                    groups.append(fetcher(query, min_sec, orientation))
                except Exception as e:
                    log.warning("pixabay candidates failed for %r: %s", query, e)
        if self.key:
            for fetcher in (self._pexels_video_candidates, self._pexels_photo_candidates):
                try:
                    groups.append(fetcher(query, min_sec, orientation))
                except Exception as e:
                    log.warning("pexels candidates failed for %r: %s", query, e)
        archive_kinds = ("nasa", "commons")
        if space or named:
            groups.sort(key=lambda g: 0 if g and str(g[0].get("kind", "")).startswith(archive_kinds) else 1)
        out: list[dict] = []
        seen: set[str] = set()
        for i in range(max((len(g) for g in groups), default=0)):
            for group in groups:
                if i < len(group) and group[i]["id"] not in seen:
                    seen.add(group[i]["id"])
                    out.append(group[i])
                    if len(out) >= MAX_CANDIDATES:
                        return out
        if space:  # archive providers keep at least half the sheet for space/named queries after filtering
            nasa = [c for c in out if str(c.get("kind", "")).startswith(archive_kinds)]
            if len(nasa) * 2 < MAX_CANDIDATES and nasa:
                others = [c for c in out if not str(c.get("kind", "")).startswith(archive_kinds)]
                out = (nasa + others)[:MAX_CANDIDATES]
        return out

    # ---------- named-subject detection (sprint 6 item 2e) ----------

    _SPACECRAFT_WORDS = frozenset("""dart dimorphos hera artemis voyager starlink falcon starship dragon
        cassini juno lucy psyche osiris osirisrex parker jwst webb hubble chandra curiosity perseverance
        spirit opportunity insight tgo tianwen chango chang'e luna apollo soyuz ariane vulcan atlas
        sls orion euclid plato spirit opportunity genius""".split())
    _GENERIC_HINTS = frozenset("""photo video image picture footage clip shot scene background abstract
        closeup closeup wide panorama timelapse slowmo motion style concept generic empty room desk
        office city street night day people person man woman hands typing computer laptop screen
        keyboard phone dark light blue red green technology data code digital modern future old new
        news report story topic the a an of with for and in on at to under over during while""".split())

    def names_real_subject(self, query: str) -> bool:
        """Sprint 6 (item 2e): True when the query names a person, spacecraft, place, company
        or object specific enough that an archive (Commons, NASA) is likelier than a stock
        library to hold the real picture. Heuristic: the query carries a capitalised word
        (not sentence-initial only) or a known spacecraft/mission name, minus generic search
        glue words."""
        words = [w.strip(".,:;()") for w in str(query or "").split() if w.strip(".,:;()")]
        if not words:
            return False
        low = {w.lower() for w in words}
        if low & self._SPACECRAFT_WORDS:
            return True
        content = [w for w in words if w.lower() not in self._GENERIC_HINTS]
        if not content:
            return False
        # a capitalised word that is not the query's first glue word = a proper noun
        return any(w[:1].isupper() and w.lower() not in self._GENERIC_HINTS for w in content)

    # ---------- Wikimedia Commons (public domain / CC0 only, sprint 6 item 2e) ----------

    def _commons_search(self, query: str, filetype: str) -> list[dict]:
        """One Commons search call. filetype: 'video' (WebM/Ogg) or 'bitmap' (images).

        Sprint 6 (item 2e): ONLY exact 'Public domain' or 'CC0' extmetadata licence values are
        accepted - everything else and every missing licence is rejected in code. width >= 1280
        for bitmaps; no SVG/GIF/PDF. title, author, licence and source URL are recorded into
        the candidate's `meta` for the render report."""
        params = {
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": f"filetype:{filetype} {query}", "gsrnamespace": 6, "gsrlimit": 20,
            "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata|mediatype",
        }
        r = requests.get(COMMONS_API, params=params,
                         headers={"User-Agent": COMMONS_UA}, timeout=30)
        r.raise_for_status()
        out: list[dict] = []
        for page in (r.json().get("query", {}).get("pages", {}) or {}).values():
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = str(info.get("mime") or "")
            if mime in ("image/svg+xml", "image/gif", "application/pdf"):
                continue
            title = str(page.get("title") or "")
            if title.lower().endswith((".svg", ".gif", ".pdf")):
                continue
            meta_data = info.get("extmetadata") or {}
            licence = str(meta_data.get("LicenseShortName", {}).get("value") or "").strip()
            if licence.lower() not in ("public domain", "cc0", "cc0 (creative commons zero)"):
                continue
            width = int(info.get("width") or 0)
            if filetype == "bitmap" and width < 1280:
                continue
            author = str(meta_data.get("Artist", {}).get("value") or "").strip()
            author = re.sub(r"<[^>]+>", "", author).strip() or "unknown"
            cid = "commons" + str(page.get("pageid") or hashlib.md5(title.encode()).hexdigest()[:12])
            if cid in self.used:
                continue
            url = str(info.get("url") or "")
            if not url:
                continue
            thumb = str((info.get("thumburl") or url)).replace("http://", "https://")
            # the kind comes from the FILE'S OWN mime (a filetype:video search can still return
            # a still on odd uploads); a video mime is a video candidate, anything else a photo
            is_video = mime in ("video/webm", "video/ogg", "video/mp4", "video/quicktime",
                                "video/x-matroska")
            kind = "commons_video" if is_video else "commons_photo"
            out.append({"id": cid, "kind": kind,
                        "text": f"{title} {licence} {author}"[:600],
                        "preview": {"url": thumb},
                        "media": {"url": url.replace("http://", "https://")},
                        "meta": {"title": title[:200], "author": author[:120],
                                 "licence": licence, "source_url": (info.get("descriptionurl") or "")[:300]}})
        return out

    def _commons_video_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        return self._commons_search(query, "video")

    def _commons_image_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        return self._commons_search(query, "bitmap")

    @staticmethod
    def _url_suffix(url: str, default: str) -> str:
        """A cache-file suffix from a download url: extension of the path, query strings stripped."""
        path = str(url).split("?", 1)[0].split("#", 1)[0]
        suffix = Path(path).suffix.lower()
        return suffix if 1 <= len(suffix) <= 5 and suffix.isalnum() or suffix == default else (suffix or default)

    def materialize(self, cand: dict, min_sec: float, orientation: str = "landscape") -> Path | None:
        """Download a chosen candidate and return the clip path, or None (e.g. an expired url).

        Marks the candidate used only on success, so a failed download never burns the slot
        (the same source may not repeat within one video). NASA candidates resolve their asset
        list here (sprint 2 item E): search-time previews come from the search item's links."""
        return self._materialize(cand, min_sec, orientation, moment=None)

    def materialize_moment(self, cand: dict, min_sec: float, orientation: str = "landscape",
                           moment: int = 1) -> Path | None:
        """Sprint 4 (A4/A5): a DIFFERENT moment of a source already used in this render.

        Long sources (NASA videos especially) put their title screens at the start, so every
        moment after the first skips the first 15% of the clip; moment N starts at
        15% + (N-1) * 20% of the source's duration, clamped so the cut still fits. The
        candidate is NOT re-marked used (it already is); the returned clip is a distinct time
        range, and a source with no room left for a new moment returns None."""
        return self._materialize(cand, min_sec, orientation, moment=max(1, int(moment)))

    def at_offset(self, src: Path, at_sec: float, min_sec: float, orientation: str = "landscape") -> Path | None:
        """Sprint 6 (item 2b): cut a clip starting at `at_sec` (an accepted, vision-checked
        moment of an already-downloaded source) instead of the file's head. The provider's
        preview thumbnail and the cut moment often show different things (an 'Earth view' pick
        showed a mission control room). Falls back to the head when the offset cannot yield a
        full clip."""
        src = Path(src)
        need = max(min_sec, 1.0)
        from .qa import probe
        try:
            duration = float(probe(src)["duration"])
        except Exception:  # noqa: BLE001 - an unprovable file is returned uncut
            return src
        start = max(0.0, min(float(at_sec), max(0.0, duration - need)))
        if start <= 0.01:
            return src
        w, h = self._dims(orientation)
        out = CACHE / f"{src.stem}_at{start:.2f}_{need:.2f}_{orientation[0]}.mp4"
        if out.exists() and out.stat().st_size > 0:
            return out
        partial = out.with_suffix(".part.mp4")
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src),
                            "-t", f"{need:.6f}", "-an", "-vf",
                            f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(partial)],
                           check=True, timeout=max(60, need * 10))
            partial.replace(out)
        except Exception as exc:  # noqa: BLE001 - a failed offset cut keeps the source as-is
            log.warning("footage: offset cut failed for %s at %.2fs: %s", src.name, start, exc)
            return src
        finally:
            partial.unlink(missing_ok=True)
        return out

    def _materialize(self, cand: dict, min_sec: float, orientation: str, moment: int | None) -> Path | None:
        # A moment cut reuses a source already marked used for this render (A5): the `used`
        # exclusion applies to fresh candidate picks, not to another moment of a long source.
        if not cand or not cand.get("id"):
            return None
        if moment is None and cand["id"] in self.used:
            return None
        kind = cand.get("kind")
        try:
            url = (cand.get("media") or {}).get("url")
            if not url and cand.get("asset"):
                # The search item links[] carried no direct file: resolve the asset now.
                kinds = ("mp4",) if kind in ("nasa_video",) else ("image",)
                url, _thumb = self._nasa_media(cand, kinds)
            if not url:
                return None
        except (KeyError, TypeError):
            return None
        stem = re.sub(r"[^A-Za-z0-9]+", "_", str(cand["id"]))[:60]
        try:
            if kind in ("video", "nasa_video", "commons_video"):
                path = self._download(url, stem + self._url_suffix(url, ".mp4"))
                if path.stat().st_size < 50_000:
                    return None
                if moment is not None:
                    return self._moment_clip(path, min_sec, orientation, moment)
                if kind == "commons_video":
                    # Commons WebM/Ogg files: normalise to mp4 (the concat demuxer needs
                    # uniform slots) through the same uniform re-encode the renderer applies.
                    path = self._normalise_video(path)
            elif kind in ("photo", "nasa_photo", "commons_photo"):
                img = self._download(url, stem + ".img")
                if img.stat().st_size < 30_000:
                    return None
                path = self._ken_burns(img, max(min_sec, 1.0), orientation)
            else:
                return None
        except Exception as e:
            log.warning("footage: materialize %s failed: %s", cand["id"], e)
            return None
        self.used.add(cand["id"])
        # Sprint 6 (item 2e): the licence attribution is recorded beside the file so the
        # render report can carry title/author/licence/source URL for every Commons clip.
        if cand.get("meta"):
            try:
                (CACHE / (stem + ".meta.json")).write_text(json.dumps(cand["meta"], ensure_ascii=False))
            except OSError:
                pass
        return path

    def _normalise_video(self, src: Path) -> Path:
        """Re-encode a non-mp4 download (Commons WebM/Ogg) to h264 mp4 with the renderer's
        uniform parameters; the cached original keeps its own extension."""
        if src.suffix.lower() in (".mp4",):
            return src
        out = CACHE / (src.stem + "_norm.mp4")
        if out.exists() and out.stat().st_size > 0:
            return out
        partial = out.with_suffix(".part.mp4")
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-an", "-vf",
                            "fps=30,format=yuv420p,setpts=N/(30*TB)",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                            "-video_track_timescale", "15360", str(partial)],
                           check=True, timeout=300)
            partial.replace(out)
        except Exception as exc:  # noqa: BLE001 - a failed normalisation keeps the original
            log.warning("footage: commons normalise failed for %s: %s", src.name, exc)
            return src
        finally:
            partial.unlink(missing_ok=True)
        return out

    def _moment_clip(self, src: Path, min_sec: float, orientation: str, moment: int) -> Path:
        """A distinct time range of an already-downloaded long source (A4): skip the first 15%
        (NASA title screens live there), then moment N starts at (N-1)*20% further in. Returns
        None when the source has no room for that moment."""
        from .qa import probe
        try:
            duration = probe(src)["duration"]
        except Exception as exc:  # noqa: BLE001 - a broken source cannot supply a moment
            log.warning("footage: moment probe failed for %s: %s", src.name, exc)
            return None
        need = max(min_sec, 1.0)
        if duration < need * 1.5:
            return None  # too short to hold a distinct second moment
        starts = [duration * (0.15 + 0.20 * k) for k in range(moment)]
        start = starts[moment - 1] if moment - 1 < len(starts) else None
        if start is None or start + need > duration:
            return None
        w, h = self._dims(orientation)
        out = CACHE / f"{src.stem}_m{moment}_{need:.2f}_{orientation[0]}.mp4"
        if out.exists() and out.stat().st_size > 0:
            return out
        partial = out.with_suffix(".part.mp4")
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src),
                            "-t", f"{need:.6f}", "-an", "-vf",
                            f"fps=30,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(partial)],
                           check=True, timeout=max(60, need * 10))
            partial.replace(out)
        except Exception as exc:  # noqa: BLE001 - ffmpeg failure: this moment is unusable
            log.warning("footage: moment cut failed for %s moment %d: %s", src.name, moment, exc)
            return None
        finally:
            partial.unlink(missing_ok=True)
        return out

    def fetch_preview(self, preview: dict) -> Path | None:
        """A candidate's thumbnail image (bounded download), or None."""
        url = (preview or {}).get("url")
        if not url:
            return None
        name = "pv_" + hashlib.md5(url.encode()).hexdigest()[:16] + self._url_suffix(url, ".jpg")
        return self._download(url, name)

    # ---------- NASA Image and Video Library (public domain) ----------
    def _nasa_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        """Search results with preview + media urls taken from the search item's links[].href.

        Sprint 2 item E: this used to make one /asset/<id> request per hit (~40 per query,
        NASA returns 20 hits x 2 media types); now the asset list is resolved only in
        materialize(), from cand["asset"]."""
        r = requests.get("https://images-api.nasa.gov/search", params={"q": query, "media_type": "video", "page_size": 20}, timeout=30)
        r.raise_for_status()
        out = []
        for it in r.json().get("collection", {}).get("items", []):
            data = (it.get("data") or [{}])[0]
            nid = data.get("nasa_id")
            if not nid or f"nasa{nid}" in self.used:
                continue
            links = [str(l.get("href") or "") for l in it.get("links") or []]
            preview = next((u for u in links if u.lower().endswith((".jpg", ".jpeg", ".png"))), None)
            mp4 = next((u for u in links if u.lower().endswith(".mp4")), None)
            if not preview:
                continue
            text = " ".join(str(data.get(k) or "") for k in ("title", "description") if data.get(k))[:600]
            out.append({"id": f"nasa{nid}", "kind": "nasa_video", "text": text,
                        "preview": {"url": preview.replace("http://", "https://")},
                        "media": {"url": mp4.replace("http://", "https://")} if mp4 else None,
                        "asset": f"https://images-api.nasa.gov/asset/{nid}"})
        return out

    def _nasa_image_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        r = requests.get("https://images-api.nasa.gov/search", params={"q": query, "media_type": "image", "page_size": 20}, timeout=30)
        r.raise_for_status()
        out = []
        for it in r.json().get("collection", {}).get("items", []):
            data = (it.get("data") or [{}])[0]
            nid = data.get("nasa_id")
            if not nid or f"nasaimg{nid}" in self.used:
                continue
            links = [str(l.get("href") or "") for l in it.get("links") or []]
            thumb = next((u for u in links if u.lower().endswith((".jpg", ".jpeg", ".png"))), None)
            if not thumb:
                continue
            text = " ".join(str(data.get(k) or "") for k in ("title", "description") if data.get(k))[:600]
            url = thumb.replace("http://", "https://")
            out.append({"id": f"nasaimg{nid}", "kind": "nasa_photo", "text": text,
                        "preview": {"url": url}, "media": {"url": url},
                        "asset": f"https://images-api.nasa.gov/asset/{nid}"})
        return out

    def _nasa_media(self, cand: dict, kinds: tuple[str, ...]) -> tuple[str | None, str | None]:
        """Resolve one candidate's asset list once (item E): (chosen media url, thumbnail url)."""
        try:
            assets = requests.get(cand["asset"], timeout=30).json().get("collection", {}).get("items", [])
        except Exception:
            return None, None
        hrefs = [str(a.get("href") or "") for a in assets]
        if "mp4" in kinds:
            mp4s = [u for u in hrefs if u.lower().endswith(".mp4")]
            pick = next((u for u in mp4s if "~medium" in u), None) \
                or next((u for u in mp4s if "~small" in u), None) or (mp4s[0] if mp4s else None)
            if not pick:
                return None, None
            thumb = next((u for u in hrefs if u.lower().endswith((".jpg", ".jpeg", ".png")) and "~medium" in u), None) \
                or next((u for u in hrefs if u.lower().endswith((".jpg", ".jpeg", ".png"))), None)
            return pick.replace("http://", "https://"), (thumb.replace("http://", "https://") if thumb else None)
        imgs = [u for u in hrefs if u.lower().endswith((".jpg", ".jpeg", ".png"))]
        pick = next((u for u in imgs if "~large" in u), None) or next((u for u in imgs if "~medium" in u), None) \
            or next((u for u in imgs if "~orig" in u), None)
        if not pick:
            return None, None
        return pick.replace("http://", "https://"), pick.replace("http://", "https://")

    # ---------- Pixabay ----------
    def _pb(self, path: str, **params) -> dict:
        for attempt in range(3):
            r = requests.get(f"https://pixabay.com/api/{path}", params={"key": self.pb_key, "safesearch": "true", **params}, timeout=30)
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError("Pixabay rate limited")

    def _pixabay_video_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        """Pixabay videos in the API's own relevance order (sprint 2 item D: no duration re-sort).

        Sprint 2 item C: Pixabay no longer returns picture_id, so every preview was None and all
        its videos were dropped by the matcher; the thumbnail now comes from
        videos.<size>.thumbnail (keys: url, width, height, size, thumbnail)."""
        data = self._pb("videos/", q=query[:100], per_page=20, video_type="film")
        want_landscape = orientation == "landscape"
        out = []
        for h in data.get("hits", []):
            key = f"pb{h['id']}"
            if key in self.used or h.get("duration", 0) < min(min_sec, 4):
                continue
            f = h["videos"].get("medium") or h["videos"].get("large") or h["videos"].get("small")
            if not f or not f.get("url"):
                continue
            is_landscape = (f.get("width") or 16) >= (f.get("height") or 9)
            if is_landscape != want_landscape:
                continue  # orientation is a filter, not a sort (item D)
            thumb = f.get("thumbnail") or h.get("picture_id") and f"https://i.vimeocdn.com/video/{h['picture_id']}_640.jpg"
            if not thumb:
                continue
            text = " ".join(str(h.get(k) or "") for k in ("tags", "description") if h.get(k))[:600]
            out.append({"id": key, "kind": "video", "text": text,
                        "preview": {"url": thumb},
                        "media": {"url": f["url"]}})
        return out

    def _pixabay_photo_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        data = self._pb("", q=query[:100], per_page=20, image_type="photo", orientation="horizontal" if orientation == "landscape" else "vertical", min_width=1280)
        out = []
        for h in data.get("hits", []):
            key = f"pbp{h['id']}"
            if key in self.used:
                continue
            text = " ".join(str(h.get(k) or "") for k in ("tags", "description") if h.get(k))[:600]
            out.append({"id": key, "kind": "photo", "text": text,
                        "preview": {"url": h.get("webformatURL")},
                        "media": {"url": h.get("largeImageURL")}})
        return out

    def _pexels_video_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        """Pexels videos in the API's relevance order; duration/orientation only filter (item D).

        Sprint 2: no [:5] truncation and no closest-duration sort - the matcher judges all of
        them and the sheet takes up to 12."""
        data = self._get("/videos/search", query=query, per_page=15, orientation=orientation, size="medium")
        out = []
        for v in data.get("videos", []):
            if f"v{v['id']}" in self.used or v["duration"] < min(min_sec, 4):
                continue
            files = [f for f in v["video_files"] if f.get("width") and f["width"] >= 1280 and f.get("file_type") == "video/mp4"]
            if not files:
                continue
            files.sort(key=lambda f: f["width"])
            f = files[0]
            out.append({"id": f"v{v['id']}", "kind": "video", "text": "",
                        "preview": {"url": v.get("image")},
                        "media": {"url": f["link"], "width": f["width"]}})
        return out

    def _pexels_photo_candidates(self, query: str, min_sec: float, orientation: str) -> list[dict]:
        data = self._get("/v1/search", query=query, per_page=10, orientation=orientation)
        out = []
        for ph in data.get("photos", []):
            if f"p{ph['id']}" in self.used:
                continue
            out.append({"id": f"p{ph['id']}", "kind": "photo", "text": ph.get("alt", ""),
                        "preview": {"url": ph["src"].get("large2x")},
                        "media": {"url": ph["src"]["large2x"]}})
        return out

    def _download(self, url: str, name: str) -> Path:
        path = CACHE / name
        if path.exists() and path.stat().st_size > 0:
            return path
        # Never let a failed response become a valid-looking cached download.
        partial = path.with_suffix(path.suffix + ".part")
        try:
            with requests.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(partial, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
            if not partial.stat().st_size:
                raise ValueError("empty footage download")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
        return path

    @staticmethod
    def _dims(orientation: str) -> tuple[int, int]:
        return (1920, 1080) if orientation == "landscape" else (1080, 1920)

    def _ken_burns(self, img: Path, sec: float, orientation: str) -> Path:
        """Sprint 3 item 0d: a still photo gets clearly visible motion. The old clip was a pure
        centre push (2.5% zoom a second); a zoom alone reads as a still to a scrolling viewer.
        Kept the proven zoom rate (it clears the freeze detector at every tested size) and
        added the card_clip-class sinusoidal diagonal drift, bounded inside the zoompan window's
        pan headroom so the pan can never saturate into a frozen tail. Cache key motion3."""
        w, h = self._dims(orientation)
        out = CACHE / f"{img.stem}_kb_motion3_{sec:.6f}_{orientation[0]}.mp4"
        if out.exists() and out.stat().st_size > 0:
            return out
        frames = int(sec * 30) + 1
        pre_w, pre_h = int(w * 1.3), int(h * 1.3)
        amp_x = max(2, pre_w // 40)
        amp_y = max(2, pre_h // 60)
        vf = (f"scale={pre_w}:{pre_h}:force_original_aspect_ratio=increase,crop={pre_w}:{pre_h},"
              f"zoompan=z='1+0.025*on/30':d={frames}:"
              f"x='iw/2-(iw/zoom/2)+{amp_x}*sin(on/19)':"
              f"y='ih/2-(ih/zoom/2)+{amp_y}*cos(on/23)':"
              f"s={w}x{h}:fps=30,format=yuv420p")
        partial = out.with_suffix(".part.mp4")
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(img), "-vf", vf, "-t", f"{sec:.6f}", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", str(partial)], check=True, timeout=max(60, sec * 10))
            partial.replace(out)
        finally:
            partial.unlink(missing_ok=True)
        return out

    def _placeholder(self, query: str, sec: float, orientation: str) -> Path:
        w, h = self._dims(orientation)
        hue = int(hashlib.md5(query.encode()).hexdigest()[:2], 16)
        out = CACHE / f"ph_{hashlib.md5(query.encode()).hexdigest()[:8]}_{int(sec)}_{orientation[0]}.mp4"
        if out.exists():
            return out
        color = f"0x{(hue*3)%256:02x}{(hue*7)%256:02x}{(hue*11)%256:02x}"
        label = query.replace("'", "").replace(":", "")
        vf = f"drawtext=text='{label}':fontcolor=white@0.6:fontsize={h//18}:x=(w-text_w)/2:y=(h-text_h)/2,format=yuv420p"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:r=30:d={sec:.2f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", str(out)], check=True)
        return out
