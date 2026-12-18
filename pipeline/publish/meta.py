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
import re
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
    return bool(_current.env("META_IG_USER_ID") and _ig_tok()) and not ig_blocked()


# ---------- Instagram safety (2026-12-11: 5 of 7 new accounts locked for automated activity) ----------

class IgSkip(RuntimeError):
    """Instagram deliberately not called (pause, post limit, publishing quota). Not a failure: no
    failed row, no retry burned; a later sync posts the Reel if it is still fresh."""


class IgLocked(RuntimeError):
    """The account is locked/checkpointed (setting ig_locked_<key>). No Instagram call until the owner clears it."""


# Graph errors that mean "a human must act in the Instagram app": 190 invalid session (subcodes 459
# checkpointed, 460 password changed, 464 unconfirmed user), 9 / 368 action blocked or temporarily blocked,
# 2207050 account inactive/checkpointed/restricted, 2207051 behaviour block (seen after bursts of posts).
LOCK_CODES = {190, 9, 368}
LOCK_SUBCODES = {459, 460, 464, 2207050, 2207051}
LOCK_TEXT = re.compile(r"checkpoint|session has been invalidated|changed (the|their) password|action (is |was )?blocked|"
                       r"temporarily blocked|account (is |has been )?(restricted|suspended|disabled)", re.I)
IG_LOCK_URL = "https://www.instagram.com/"

_ig_db_cache: dict = {}


def _ig_db():
    """Settings database for the Instagram guards, or None when no database is configured."""
    if os.getenv("SUPABASE_URL"):
        if "db" not in _ig_db_cache:  # one Supabase client per process
            from ..db import DB
            _ig_db_cache["db"] = DB()
        return _ig_db_cache["db"]
    if os.getenv("DB_BACKEND"):
        from ..db import DB
        return DB()
    return None


def _graph_error(obj) -> dict | None:
    """The Graph `error` object from a JSON body, an error dict or an HTTPError carrying the response."""
    if isinstance(obj, BaseException):
        resp = getattr(obj, "response", None)
        if resp is None:
            return {"message": str(obj)}
        try:
            obj = resp.json()
        except Exception:
            return {"message": str(obj)}
    if not isinstance(obj, dict):
        return None
    err = obj.get("error", obj if ("code" in obj or "error_subcode" in obj) else None)
    if isinstance(err, str):
        return {"message": err}
    return err if isinstance(err, dict) else None


def lock_reason(obj) -> str | None:
    """Short reason when `obj` (JSON body, error dict, exception or text) is an account lock, else None."""
    err = {"message": obj} if isinstance(obj, str) else _graph_error(obj)
    if not err:
        return None

    def num(v):
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0
    code, sub = num(err.get("code")), num(err.get("error_subcode"))
    text = " ".join(str(err.get(k) or "") for k in ("message", "error_user_title", "error_user_msg")).strip()
    if code in LOCK_CODES or sub in LOCK_SUBCODES or LOCK_TEXT.search(text):
        label = (f"code {code}" + (f"/{sub}" if sub else "")) if code else "lock"
        return f"{label}: {text}"[:200]
    return None


def ig_locked(key: str | None = None) -> dict | None:
    """The lock record from setting ig_locked_<key> ({at, reason}), or None. Unreadable settings count
    as locked, like ig_paused. The owner clears it by deleting the setting or setting it to false."""
    key = key or _current.key
    try:
        db = _ig_db()
        if db is None:
            return None
        v = db.setting(f"ig_locked_{key}")
    except Exception as e:
        log.warning("instagram: could not read ig_locked_%s (%s); treating as locked", key, type(e).__name__)
        return {"reason": "settings unreadable", "transient": True}
    if not v:
        return None
    return v if isinstance(v, dict) else {"reason": str(v)}


def ig_blocked(key: str | None = None) -> bool:
    """Paused (instagram_paused) or locked (ig_locked_<key>): no Instagram call at all."""
    return ig_paused(key) or bool(ig_locked(key))


def mark_locked(reason: str, key: str | None = None) -> None:
    """Record the lock, which stops every Instagram call for the channel, and send the owner one Jarvis to-do."""
    key = key or _current.key
    was = ig_locked(key)
    if was and not was.get("transient"):
        return
    from datetime import datetime, timezone
    log.error("instagram: %s LOCKED (%s); all Instagram calls stop until the owner clears ig_locked_%s", key, reason, key)
    try:
        db = _ig_db()
        if db is not None:
            db.set_setting(f"ig_locked_{key}", {"at": datetime.now(timezone.utc).isoformat(), "reason": reason[:200]})
    except Exception as e:
        log.warning("instagram: could not save ig_locked_%s (%s)", key, type(e).__name__)
    try:
        from . import jarvis
        cfg = getattr(_current, "cfg", None)
        handle = str(cfg.get("instagram_handle") or key) if isinstance(cfg, dict) and _current.key == key else str(key)
        text = (f"Instagram @{handle.lstrip('@')} is locked ({reason[:60]}). Clear the check in the Instagram app, "
                f"then delete setting ig_locked_{key}.")
        tkey = f"ig-locked-{key}"
        jarvis.todo(tkey, text, channel=str(key), url=IG_LOCK_URL)
        jarvis.todo(tkey, action="reopen")  # a to-do ticked off after an earlier lock comes back
    except Exception:
        pass


def _ig_guard() -> None:
    key = _current.key
    if ig_paused(key):
        raise IgSkip(f"instagram paused for {key} (setting instagram_paused)")
    lock = ig_locked(key)
    if lock:
        raise IgLocked(f"instagram locked for {key} since {lock.get('at', '?')}: {lock.get('reason', '')}"[:300])


def _ig_call(method: str, url: str, **kwargs):
    """Every Instagram Graph request goes through here: refused while paused/locked, and a lock-type
    error in the response records ig_locked_<key> and raises IgLocked. Returns the requests response."""
    _ig_guard()
    kwargs.setdefault("timeout", 30)
    resp = getattr(requests, method)(url, **kwargs)
    try:
        body = resp.json()
    except Exception:
        body = None
    reason = lock_reason(body) if isinstance(body, dict) and body.get("error") else None
    if reason:
        mark_locked(reason)
        raise IgLocked(f"instagram locked for {_current.key}: {reason}")
    return resp


def _account_setting(db, name: str, default, key: str) -> float:
    """A number, or {channel key: number, "default": number} for per-account values."""
    v = db.setting(name, default) if db is not None else default
    if isinstance(v, dict):
        v = v.get(key, v.get("default", default))
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(default)


def _ts(v):
    from datetime import datetime, timezone
    if not v:
        return None
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def ig_post_block_reason(db=None, key: str | None = None, now=None) -> str | None:
    """Why the account may not post a Reel now, or None. Counts the channel's live Instagram publications
    (published_at, else status_changed_at; there is no created_at): at most ig_max_posts_per_day
    (default 1) per 24 h and at least ig_min_gap_hours (default 4) since the last one."""
    from datetime import datetime, timedelta, timezone
    key = key or _current.key
    db = db if db is not None else _ig_db()
    if db is None:
        return "no database to check Instagram post limits"
    now = now or datetime.now(timezone.utc)
    max_day = _account_setting(db, "ig_max_posts_per_day", 1, key)
    gap_h = _account_setting(db, "ig_min_gap_hours", 4, key)
    rows = db.select("publications", {"platform": "instagram", "status": "live"}, order="published_at", desc=True, limit=300)
    times = []
    for r in rows:
        if not str(r.get("content_id") or "").startswith(f"{key}-"):
            continue
        # published_at is the posting time; status_changed_at (set on insert/status change) is the fallback.
        t = _ts(r.get("published_at")) or _ts(r.get("status_changed_at"))
        if t:
            times.append(t)
    day = [t for t in times if now - t < timedelta(hours=24)]
    if max_day <= 0 or len(day) >= max_day:
        return f"{len(day)} Reel(s) in the last 24 h (ig_max_posts_per_day={max_day:g})"
    if times and now - max(times) < timedelta(hours=gap_h):
        return f"last Reel {(now - max(times)).total_seconds() / 3600:.1f} h ago (ig_min_gap_hours={gap_h:g})"
    return None


def _publishing_limit_block(db, key: str) -> str | None:
    """Meta's own count of API posts in the last 24 h (content_publishing_limit). Usage at our daily cap
    (a post our database missed, e.g. an 'error' that went through) or half of Meta's quota skips."""
    ig = _current.env("META_IG_USER_ID")
    body = _ig_call("get", f"{IG}/{ig}/content_publishing_limit",
                    params={"fields": "quota_usage,config", "access_token": _ig_tok()}).json()
    if not isinstance(body, dict) or body.get("error"):
        return "content_publishing_limit unreadable"
    data = body.get("data")
    if not isinstance(data, list) or not data:
        log.warning("instagram: content_publishing_limit returned no data for %s", key)
        return None
    usage = int(data[0].get("quota_usage") or 0)
    total = int(((data[0].get("config") or {}).get("quota_total")) or 100)
    log.info("instagram[%s]: content_publishing_limit %d/%d", key, usage, total)
    cap = _account_setting(db, "ig_max_posts_per_day", 1, key)
    if usage >= cap or usage * 2 >= total:
        return f"Meta publishing quota {usage}/{total} in 24 h (cap {cap:g})"
    return None


def _norm_caption(t) -> str:
    return re.sub(r"[\W_]+", " ", str(t or "").casefold()).strip()


def find_recent_reel(*texts, hours: int = 72, limit: int = 15) -> dict | None:
    """A Reel already on the account whose caption contains the first line of one of `texts`, posted in the
    last `hours`. Retries call this first: Meta sometimes returns an error for a post that went up."""
    from datetime import datetime, timedelta, timezone
    needles = []
    for t in texts:
        lines = str(t or "").strip().splitlines()
        first = _norm_caption(lines[0]) if lines else ""
        if len(first) >= 12:
            needles.append(first[:80])
    if not needles:
        return None
    ig = _current.env("META_IG_USER_ID")
    body = _ig_call("get", f"{IG}/{ig}/media", params={"fields": "id,caption,permalink,timestamp", "limit": limit,
                                                       "access_token": _ig_tok()}).json()
    if not isinstance(body, dict) or body.get("error"):
        raise RuntimeError("instagram recent media unreadable")
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    for m in body.get("data") or []:
        t = _ts(m.get("timestamp"))
        if t and t < since:
            continue
        cap = _norm_caption(m.get("caption"))[:400]
        if any(n in cap for n in needles):
            return {"id": m["id"], "url": m.get("permalink")}
    return None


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
    if ig_blocked(channel.key):
        return False
    r = _ig_call("get", f"{IG}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": tok}).json()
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
        r = _publish_response(_ig_call("get", f"{IG}/{container_id}", params={"fields": "status_code,status", "access_token": _ig_tok()}))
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


def publish_instagram_reel(video: Path, caption: str, thumb_offset_ms: int = 2000, db=None) -> dict:
    """Publish a local file as a Reel through a temporary public link.

    Raises IgSkip (quiet, not a failure) while paused or over the per-account limits
    (ig_max_posts_per_day, ig_min_gap_hours, Meta's content_publishing_limit), and IgLocked while
    the account is locked; a lock-type error during the post records ig_locked_<key>."""
    _ig_guard()
    key = _current.key
    db = db if db is not None else _ig_db()
    why = ig_post_block_reason(db, key) or _publishing_limit_block(db, key)
    if why:
        log.info("instagram[%s]: Reel skipped, %s", key, why)
        raise IgSkip(f"instagram post limit for {key}: {why}")
    ig = _current.env("META_IG_USER_ID")
    with _temporary_media_url(Path(video)) as url:
        r = _publish_response(_ig_call("post", f"{IG}/{ig}/media", data={"media_type": "REELS", "video_url": url,
                                                  "caption": caption[:2200], "share_to_feed": "true",
                                                  "thumb_offset": thumb_offset_ms, "access_token": _ig_tok()}, timeout=60))
        if "id" not in r:
            raise RuntimeError(f"instagram container failed: {r}")
        _wait_container(r["id"])
    p = _publish_response(_ig_call("post", f"{IG}/{ig}/media_publish", data={"creation_id": r["id"], "access_token": _ig_tok()}, timeout=60))
    if "id" not in p:
        raise RuntimeError(f"instagram publish failed: {p}")
    try:
        perm = _publish_response(_ig_call("get", f"{IG}/{p['id']}", params={"fields": "permalink", "access_token": _ig_tok()})).get("permalink")
    except Exception:
        # The Reel is up: a missing permalink (even a lock, already recorded) must not become a 'failed' row.
        perm = None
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
    r = _ig_call("get", f"{IG}/{media_id}", params={"fields": "like_count,comments_count", "access_token": _ig_tok()}).json()
    if "error" in r:
        # A locked or expired account must not be recorded as zero views (it erased real totals).
        raise RuntimeError("instagram insights unavailable: " + str(r["error"].get("message", ""))[:120])
    views = None
    try:
        ins = _ig_call("get", f"{IG}/{media_id}/insights", params={"metric": "views", "access_token": _ig_tok()}).json()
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
    """Top-level comments and their replies. Reply ids are `<top id>.<reply id>` (thread root first).

    The API lists a reply twice: flat with `parent_id` and its author, and again inside the parent's `replies`
    without an author. Each comment is returned once and the copy that names the author wins; otherwise our
    own replies would look like viewer comments."""
    fields = "id,text,username,timestamp,from,parent_id"
    r = _ig_call("get", f"{IG}/{media_id}/comments", params={"fields": f"{fields},replies{{{fields}}}", "limit": 50,
                                                             "access_token": _ig_tok()}).json()
    if r.get("error"):
        raise RuntimeError(f"instagram comments failed: {r['error'].get('message', r['error'])}")
    flat = {}
    for c in r.get("data", []):
        for x in [c] + [{**x, "parent_id": c["id"]} for x in (c.get("replies") or {}).get("data", [])]:
            old = flat.get(x["id"], {})
            flat[x["id"]] = {**old, **{k: v for k, v in x.items() if v}}
    out = []
    for c in flat.values():
        root = c.get("parent_id")
        out.append({"platform_comment_id": f"{root}.{c['id']}" if root else c["id"],
                    "author": c.get("username") or (c.get("from") or {}).get("username"), "text": c.get("text", ""),
                    "posted_at": c.get("timestamp"), "is_own": _is_own_ig(c)})
    return sorted(out, key=lambda c: "." in c["platform_comment_id"])


def fb_comments(video_id: str) -> list[dict]:
    """Top-level comments and their replies. Reply ids are `<top id>.<reply id>` (thread root first)."""
    fields = "id,message,from,created_time,comments{id,message,from,created_time}"
    r = requests.get(f"{G}/{video_id}/comments", params={"fields": fields, "limit": 50, "access_token": _tok()}, timeout=30).json()
    if r.get("error"):
        raise RuntimeError(f"facebook comments failed: {r['error'].get('message', r['error'])}")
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
    r = _ig_call("post", f"{IG}/{comment_id}/replies", data={"message": text[:2200], "access_token": _ig_tok()}).json()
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
