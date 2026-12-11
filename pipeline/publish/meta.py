"""Instagram Reels + Facebook Reels via the Graph API.
Instagram publishes a local file through a short-lived GitHub release link. Durable media
copies (Shorts for fresh-runner restores, queued YouTube files, pending thumbnails) live on the
home-server store (pipeline/homelab_store.py), not Supabase Storage, whose free plan ran out 2026-11-29."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
from contextlib import contextmanager
import os
import time
from pathlib import Path

import requests

from ..common import log

G = "https://graph.facebook.com/v21.0"      # Facebook Pages (page token)
IG = "https://graph.instagram.com/v21.0"    # Instagram API with Instagram Login (user token, 60-day, refreshable)
MEDIA_REPO = os.environ.get("GITHUB_REPOSITORY") or "MAmmaadTehseen/faceless-business"
MEDIA_RELEASE = "ig-temp"


from ..common import Channel

_current = Channel()


def use_channel(channel: Channel) -> None:
    global _current
    _current = channel


def fb_configured() -> bool:
    return all(_current.env(k) for k in ("META_ACCESS_TOKEN", "META_PAGE_ID"))


_ig_paused_cache: dict = {}


def ig_paused(key: str | None = None) -> bool:
    """Setting `instagram_paused`: true pauses every Instagram account, a list pauses those channel
    keys. While paused nothing posts, replies or polls on Instagram (owner, 2026-12-11: new accounts
    were locked for automated activity). Read once per process; unreadable settings count as paused."""
    key = key or _current.key
    if "v" not in _ig_paused_cache:
        v = False
        if os.getenv("SUPABASE_URL") or os.getenv("DB_BACKEND"):
            try:
                from ..db import DB
                v = DB().setting("instagram_paused", False)
            except Exception as e:
                log.warning("instagram: could not read instagram_paused (%s); treating as paused", type(e).__name__)
                v = True
        _ig_paused_cache["v"] = v
    v = _ig_paused_cache["v"]
    return v is True or (isinstance(v, list) and key in v)


def ig_configured() -> bool:
    return bool(_current.env("META_IG_USER_ID") and _ig_tok()) and not ig_paused()


def configured() -> bool:
    return fb_configured() or ig_configured()


def _tok() -> str:
    return _current.env("META_ACCESS_TOKEN")


_ig_cache: dict[str, str] = {}


def _ig_tok() -> str | None:
    """Instagram user token: refreshed copy in the settings table wins over the env seed."""
    key = _current.key
    if key not in _ig_cache:
        tok = None
        if os.getenv("SUPABASE_URL") or os.getenv("DB_BACKEND"):
            try:
                from ..db import DB
                tok = DB().setting(f"ig_token_{key}")
            except Exception:
                tok = None
        _ig_cache[key] = tok or _current.env("IG_ACCESS_TOKEN") or ""
    return _ig_cache[key] or None


def refresh_ig_token(db, channel: Channel, min_age_days: int = 7) -> bool:
    """Instagram Login tokens last 60 days; refresh after 7 and store in settings so every job uses the new one."""
    use_channel(channel)
    tok = _ig_tok()
    if not tok:
        return False
    from datetime import datetime, timezone
    last = db.setting(f"ig_token_refreshed_{channel.key}")
    if last and (datetime.now(timezone.utc) - datetime.fromisoformat(last)).days < min_age_days:
        return False
    r = requests.get(f"{IG}/refresh_access_token", params={"grant_type": "ig_refresh_access_token", "access_token": tok}, timeout=30).json()
    if "access_token" not in r:
        log.warning("instagram token refresh failed for %s: %s", channel.key, r.get("error", {}).get("message", r))
        return False
    db.set_setting(f"ig_token_{channel.key}", r["access_token"])
    db.set_setting(f"ig_token_refreshed_{channel.key}", datetime.now(timezone.utc).isoformat())
    _ig_cache[channel.key] = r["access_token"]
    log.info("instagram: token refreshed for %s (expires in %s days)", channel.key, r.get("expires_in", 0) // 86400)
    return True


def public_url_for(video: Path, tag: str) -> str:
    """Deprecated former helper: the public Supabase `media` bucket is retired (2026-11-30).
    Kept only as a loud failure so stale callers cannot silently re-upload to Storage."""
    raise RuntimeError("public media URLs are retired; publish_instagram_reel takes a local file "
                       "and Short copies go to the homelab media store (see store_media)")


def store_media(key: str, path) -> str:
    """Copy a file to the home-server media store; returns the `homelab:<key>` reference.

    If the store is unreachable this raises, so uploads that need the file fail clearly;
    there is no Supabase fallback."""
    from .. import homelab_store
    return homelab_store.ref(homelab_store.store().put_media(key, path))


def fetch_media(ref_or_url: str, target) -> Path:
    """Fetch a `homelab:<key>` reference to a local path. Legacy http(s) URLs (dead Supabase
    copies, GitHub release assets) are downloaded with requests; failures propagate."""
    from .. import homelab_store
    target = Path(target)
    if homelab_store.is_key(ref_or_url):
        return homelab_store.store().get_media(homelab_store.key_of(ref_or_url), target)
    import requests
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    try:
        with requests.get(ref_or_url, stream=True, timeout=900) as r:
            r.raise_for_status()
            with open(temporary, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def delete_media(refs) -> int:
    """Delete `homelab:<key>` references from the store; legacy URLs are ignored."""
    from .. import homelab_store
    keys = [homelab_store.key_of(r) for r in refs if homelab_store.is_key(r)]
    return homelab_store.store().delete_media(keys) if keys else 0


def _github_release_url(video: Path, tag: str) -> str:
    """Legacy fallback (GitHub release asset). Retired with the Storage move: new queue media
    goes to the homelab store, which has no 50 MB object cap. Kept because old publication
    rows still carry release-asset URLs, so owners can look them up; it never runs in the pipeline."""
    raise RuntimeError("GitHub-release media hosting is retired; queue media lives on the homelab store")


def _publish_response(response):
    data = response.json()
    if not response.ok or (isinstance(data, dict) and data.get("error")):
        # Keep the response for structured status/reason extraction, never the URL/token.
        raise requests.HTTPError("Meta publishing API error", response=response)
    return data


def _wait_container(container_id: str, timeout: int = 600) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = _publish_response(requests.get(f"{IG}/{container_id}", params={"fields": "status_code,status", "access_token": _ig_tok()}, timeout=30))
        if r.get("status_code") == "FINISHED":
            return
        if r.get("status_code") == "ERROR":
            raise RuntimeError(f"meta container error: {r}")
        time.sleep(10)
    raise RuntimeError("meta container timed out")


@contextmanager
def _temporary_media_url(video: Path):
    """Short-lived public link for Instagram to download from; always removed afterwards.

    Instagram Login tokens reject resumable uploads ("The parameter video_url is required",
    checked 2026-12-02 on v21-v25), so Reels need a URL. A GitHub release asset costs no
    Supabase egress. Needs the gh CLI signed in (GH_TOKEN on runners).
    """
    with tempfile.TemporaryDirectory() as tmp:
        name = f"{uuid.uuid4().hex}.mp4"
        copy = Path(tmp) / name
        shutil.copyfile(video, copy)

        def gh(*args, check=True):
            return subprocess.run(["gh", *args, "--repo", MEDIA_REPO], capture_output=True, text=True,
                                  timeout=600, check=check)

        if gh("release", "view", MEDIA_RELEASE, check=False).returncode:
            gh("release", "create", MEDIA_RELEASE, "--prerelease", "--title", "Temporary media",
               "--notes", "Short-lived files for Instagram publishing; deleted after use.", check=False)
        try:
            gh("release", "upload", MEDIA_RELEASE, str(copy))
            yield f"https://github.com/{MEDIA_REPO}/releases/download/{MEDIA_RELEASE}/{name}"
        finally:
            if gh("release", "delete-asset", MEDIA_RELEASE, name, "-y", check=False).returncode:
                log.warning("instagram: temporary media %s was not deleted", name)


def publish_instagram_reel(video: Path, caption: str, thumb_offset_ms: int = 2000) -> dict:
    """Publish a local file as a Reel through a temporary public link."""
    if ig_paused():
        raise RuntimeError(f"instagram paused for {_current.key} (setting instagram_paused)")
    ig = _current.env("META_IG_USER_ID")
    with _temporary_media_url(Path(video)) as url:
        r = _publish_response(requests.post(f"{IG}/{ig}/media", data={"media_type": "REELS", "video_url": url,
                                                  "caption": caption[:2200], "share_to_feed": "true",
                                                  "thumb_offset": thumb_offset_ms, "access_token": _ig_tok()}, timeout=60))
        if "id" not in r:
            raise RuntimeError(f"instagram container failed: {r}")
        _wait_container(r["id"])
    p = _publish_response(requests.post(f"{IG}/{ig}/media_publish", data={"creation_id": r["id"], "access_token": _ig_tok()}, timeout=60))
    if "id" not in p:
        raise RuntimeError(f"instagram publish failed: {p}")
    perm = _publish_response(requests.get(f"{IG}/{p['id']}", params={"fields": "permalink", "access_token": _ig_tok()}, timeout=30)).get("permalink")
    log.info("instagram: reel %s", p["id"])
    return {"id": p["id"], "url": perm}


def publish_facebook_reel(video_path: Path, description: str, publish_at: "datetime | None" = None) -> dict:
    """Upload a Page Reel. With publish_at (10 min to 29 days ahead) Facebook publishes it at that time."""
    page = _current.env("META_PAGE_ID")
    s = _publish_response(requests.post(f"{G}/{page}/video_reels", data={"upload_phase": "start", "access_token": _tok()}, timeout=60))
    if "video_id" not in s:
        raise RuntimeError(f"facebook reel start failed: {s}")
    vid = s["video_id"]
    size = video_path.stat().st_size
    with open(video_path, "rb") as f:
        up = _publish_response(requests.post(f"https://rupload.facebook.com/video-upload/v21.0/{vid}",
                           headers={"Authorization": f"OAuth {_tok()}", "offset": "0", "file_size": str(size)}, data=f, timeout=600))
    if not up.get("success"):
        raise RuntimeError(f"facebook reel upload failed: {up}")
    data = {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
            "description": description[:5000], "access_token": _tok()}
    if publish_at is not None:
        data.update({"video_state": "SCHEDULED", "scheduled_publish_time": str(int(publish_at.timestamp()))})
    fin = _publish_response(requests.post(f"{G}/{page}/video_reels", data=data, timeout=60))
    if not fin.get("success"):
        raise RuntimeError(f"facebook reel finish failed: {fin}")
    log.info("facebook: reel %s", vid)
    return {"id": vid, "url": f"https://www.facebook.com/reel/{vid}"}


def publish_facebook_link_post(message: str, link: str) -> dict:
    """Plain Page feed post with a link preview (hub article shares)."""
    page = _current.env("META_PAGE_ID")
    r = _publish_response(requests.post(f"{G}/{page}/feed", data={"message": message[:5000], "link": link, "access_token": _tok()}, timeout=60))
    if "id" not in r:
        raise RuntimeError(f"facebook link post failed: {r}")
    post_id = r["id"]
    log.info("facebook: post %s", post_id)
    return {"id": post_id, "url": f"https://www.facebook.com/{post_id}"}


def ig_insights(media_id: str) -> dict:
    r = requests.get(f"{IG}/{media_id}", params={"fields": "like_count,comments_count", "access_token": _ig_tok()}, timeout=30).json()
    if "error" in r:
        # A locked or expired account must not be recorded as zero views (it erased real totals).
        raise RuntimeError("instagram insights unavailable: " + str(r["error"].get("message", ""))[:120])
    views = None
    try:
        ins = requests.get(f"{IG}/{media_id}/insights", params={"metric": "views", "access_token": _ig_tok()}, timeout=30).json()
        if "error" in ins:
            raise RuntimeError("instagram insights unavailable: " + str(ins["error"].get("message", ""))[:120])
        for m in ins.get("data", []):
            views = m.get("values", [{}])[0].get("value", 0)
    except requests.RequestException:
        pass
    if views is None:
        raise RuntimeError("instagram insights returned no views")
    return {"views": views, "likes": r.get("like_count", 0), "comments": r.get("comments_count", 0)}


FB_REEL_PLAY_METRICS = ("blue_reels_play_count", "fb_reels_total_plays")  # post_video_views makes the whole call fail on Reels


def fb_insights(video_id: str) -> dict:
    """Reel plays, likes and comments. The video object's `views` field is 0 for Reels; real plays come from
    video_insights, which needs the `read_insights` permission on the Page token. Without it, views stay at the
    object field (usually 0) and the sync log notes the missing permission once per video."""
    r = requests.get(f"{G}/{video_id}", params={"fields": "views,likes.summary(true),comments.summary(true)", "access_token": _tok()}, timeout=30).json()
    views = int(r.get("views") or 0)
    try:
        ins = requests.get(f"{G}/{video_id}/video_insights", params={"metric": ",".join(FB_REEL_PLAY_METRICS), "access_token": _tok()}, timeout=30).json()
        if ins.get("error"):
            log.warning("facebook insights unavailable for %s: %s", video_id, ins["error"].get("message", "")[:120])
        for m in ins.get("data", []):
            if m.get("name") in FB_REEL_PLAY_METRICS:
                value = (m.get("values") or [{}])[0].get("value", 0)
                if isinstance(value, dict):
                    value = sum(v for v in value.values() if isinstance(v, (int, float)))
                views = max(views, int(value or 0))
    except Exception as exc:
        log.warning("facebook insights failed for %s: %s", video_id, type(exc).__name__)
    return {"views": views, "likes": r.get("likes", {}).get("summary", {}).get("total_count", 0),
            "comments": r.get("comments", {}).get("summary", {}).get("total_count", 0)}


def _is_own_ig(c: dict) -> bool:
    me = str(_current.env("META_IG_USER_ID") or "")
    handle = (_current.cfg.get("instagram_handle") or "").lstrip("@").lower()
    who = c.get("from") or {}
    return bool((me and str(who.get("id")) == me) or (handle and (c.get("username") or who.get("username") or "").lower() == handle))


def ig_comments(media_id: str) -> list[dict]:
    """Top-level comments and their replies. Reply ids are `<top id>.<reply id>` (thread root first)."""
    fields = "id,text,username,timestamp,from,replies{id,text,username,timestamp,from}"
    r = requests.get(f"{IG}/{media_id}/comments", params={"fields": fields, "limit": 50, "access_token": _ig_tok()}, timeout=30).json()
    out = []
    for c in r.get("data", []):
        out.append({"platform_comment_id": c["id"], "author": c.get("username"), "text": c.get("text", ""),
                    "posted_at": c.get("timestamp"), "is_own": _is_own_ig(c)})
        for x in (c.get("replies") or {}).get("data", []):
            out.append({"platform_comment_id": f"{c['id']}.{x['id']}", "author": x.get("username"), "text": x.get("text", ""),
                        "posted_at": x.get("timestamp"), "is_own": _is_own_ig(x)})
    return out


def fb_comments(video_id: str) -> list[dict]:
    """Top-level comments and their replies. Reply ids are `<top id>.<reply id>` (thread root first)."""
    fields = "id,message,from,created_time,comments{id,message,from,created_time}"
    r = requests.get(f"{G}/{video_id}/comments", params={"fields": fields, "limit": 50, "access_token": _tok()}, timeout=30).json()
    page = str(_current.env("META_PAGE_ID") or "")
    own = lambda c: bool(page) and str((c.get("from") or {}).get("id")) == page
    out = []
    for c in r.get("data", []):
        out.append({"platform_comment_id": c["id"], "author": (c.get("from") or {}).get("name"), "text": c.get("message", ""),
                    "posted_at": c.get("created_time"), "is_own": own(c)})
        for x in (c.get("comments") or {}).get("data", []):
            out.append({"platform_comment_id": f"{c['id']}.{x['id']}", "author": (x.get("from") or {}).get("name"),
                        "text": x.get("message", ""), "posted_at": x.get("created_time"), "is_own": own(x)})
    return out


def ig_reply(comment_id: str, text: str) -> str:
    if ig_paused():
        raise RuntimeError(f"instagram paused for {_current.key} (setting instagram_paused)")
    r = requests.post(f"{IG}/{comment_id}/replies", data={"message": text[:2200], "access_token": _ig_tok()}, timeout=30).json()
    if not r.get("id"):
        raise RuntimeError(f"instagram reply failed: {r.get('error', r)}")
    return r["id"]


def fb_reply(comment_id: str, text: str) -> str:
    r = requests.post(f"{G}/{comment_id}/comments", data={"message": text[:8000], "access_token": _tok()}, timeout=30).json()
    if not r.get("id"):
        raise RuntimeError(f"facebook reply failed: {r.get('error', r)}")
    return r["id"]


def fb_like(comment_id: str) -> bool:
    r = requests.post(f"{G}/{comment_id}/likes", data={"access_token": _tok()}, timeout=30).json()
    return bool(r.get("success"))
