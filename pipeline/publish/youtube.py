"""YouTube Data API v3: upload, thumbnail, update title/thumbnail, analytics, comments."""
from __future__ import annotations

import os
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from ..common import log

SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.force-ssl",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]


from ..common import Channel

_current = Channel()


def use_channel(channel: Channel) -> None:
    """Select which channel's refresh token subsequent calls use."""
    global _current, _channel_cache
    _current = channel
    _channel_cache = {}


def _token() -> str | None:
    return _current.env("YT_REFRESH_TOKEN")


def synthetic_media() -> bool:
    """YouTube's altered/synthetic disclosure. Off by default: a generic TTS narrator over real stock
    footage is not a realistic fake. Channels using a cloned real voice or face set `synthetic_media: true`."""
    return bool((getattr(_current, "cfg", None) or {}).get("synthetic_media", False))


def _creds() -> Credentials:
    return Credentials(None, refresh_token=_token(), token_uri="https://oauth2.googleapis.com/token",
                       client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"], scopes=SCOPES)


class YouTubeAuthExpired(RuntimeError):
    pass


_auth_failed: set[str] = set()


def auth_error(channel=None):
    key = (channel or _current).key
    return f"YouTube login expired for {key}; re-authorise"


def is_auth_failure(exc):
    return isinstance(exc, (RefreshError, YouTubeAuthExpired)) or "invalid_grant" in str(exc)


def mark_auth_failed():
    if _current.key not in _auth_failed:
        _auth_failed.add(_current.key)
        log.error(auth_error())


def auth_failed(channel=None):
    return (channel or _current).key in _auth_failed


class _Guarded:
    """Guard every request, including resumable chunks and read APIs."""
    def __init__(self, target):
        self.target = target

    def __getattr__(self, name):
        attr = getattr(self.target, name)
        if not callable(attr):
            return attr
        def call(*args, **kwargs):
            if auth_failed():
                raise YouTubeAuthExpired(auth_error())
            try:
                result = attr(*args, **kwargs)
            except Exception as exc:
                if is_auth_failure(exc):
                    mark_auth_failed()
                    raise YouTubeAuthExpired(auth_error()) from None
                raise
            return result if name in ("execute", "next_chunk") else _Guarded(result)
        return call


def yt():
    if auth_failed():
        raise YouTubeAuthExpired(auth_error())
    return _Guarded(build("youtube", "v3", credentials=_creds(), cache_discovery=False))


def yt_analytics():
    if auth_failed():
        raise YouTubeAuthExpired(auth_error())
    return _Guarded(build("youtubeAnalytics", "v2", credentials=_creds(), cache_discovery=False))


def configured() -> bool:
    return bool(os.getenv("YT_CLIENT_ID") and os.getenv("YT_CLIENT_SECRET") and _token())


QUOTA_REASONS = {"uploadLimitExceeded", "rateLimitExceeded", "quotaExceeded"}


def error_details(exc):
    """Extract safe API diagnostics without logging requests or credentials."""
    status = getattr(getattr(exc, "resp", None), "status", None)
    response = getattr(exc, "response", None)
    data = {}
    try:
        data = json.loads(getattr(exc, "content", b"{}"))
        if response is not None:
            status = response.status_code
            data = response.json()
    except (ValueError, TypeError, AttributeError):
        pass
    error = data.get("error", {}) if isinstance(data, dict) else {}
    if not isinstance(error, dict):
        error = {}
    reasons = [e.get("reason") for e in error.get("errors", []) if isinstance(e, dict) and e.get("reason")]
    reason = ",".join(reasons) or error.get("type") or error.get("status") or type(exc).__name__
    details = {"error": type(exc).__name__, "http_status": status, "reason": reason, "message": str(exc)[:300]}
    if error.get("code") is not None:
        details["code"] = error["code"]
    if error.get("error_subcode") is not None:
        details["subcode"] = error["error_subcode"]
    return details


def upload(video: Path, title: str, description: str, tags: list[str], privacy: str = "private",
           publish_at: datetime | None = None, thumbnail: Path | None = None, is_short: bool = False, category_id: str = "28") -> dict:
    body = {
        "snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15], "categoryId": category_id,
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        # Explicit, because the channel's Studio upload defaults otherwise apply: on 2026-11-25 136 of
        # 146 FW/TW/EV uploads were not embeddable (hub embeds blocked) and hid their view count.
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": synthetic_media(),
                   "embeddable": True, "publicStatsViewable": True},
    }
    if publish_at and privacy == "private":
        body["status"]["publishAt"] = publish_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = yt().videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        try:
            status, resp = req.next_chunk()
        except Exception as exc:
            if not is_auth_failure(exc):
                log.error("youtube upload API error: %s", json.dumps(error_details(exc)))
            raise
    vid = resp["id"]
    thumbnail_failed = False
    if thumbnail and thumbnail.exists():
        try:
            set_thumbnail(vid, thumbnail)
        except Exception as e:  # thumbnails need a verified phone on the channel
            thumbnail_failed = True
            log.error("thumbnail set failed for %s; auto frame is live until sync retries it. Verify the channel's phone in Studio: %s",
                      vid, json.dumps(error_details(e)))
    log.info("youtube: uploaded %s as %s (%s)", vid, privacy, "short" if is_short else "long")
    return {"id": vid, "url": f"https://youtu.be/{vid}" if not is_short else f"https://youtube.com/shorts/{vid}", "thumbnail_failed": thumbnail_failed}



def update_title(video_id: str, title: str) -> None:
    v = yt().videos().list(part="snippet", id=video_id).execute()["items"][0]
    v["snippet"]["title"] = title[:100]
    yt().videos().update(part="snippet", body={"id": video_id, "snippet": v["snippet"]}).execute()


def set_thumbnail(video_id: str, path: Path) -> None:
    yt().thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()


def stats(video_ids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(video_ids), 50):
        chunk = video_ids[i:i + 50]
        res = yt().videos().list(part="statistics,status", id=",".join(chunk)).execute()
        for it in res.get("items", []):
            s = it["statistics"]
            out[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                             "comments": int(s.get("commentCount", 0)), "privacy": it["status"]["privacyStatus"]}
    return out


def analytics(video_ids: list[str], days: int = 28) -> dict[str, dict]:
    """CTR, impressions, avg view duration per video from the Analytics API."""
    if not video_ids:
        return {}
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=days)
    try:
        res = yt_analytics().reports().query(
            ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
            metrics="views,averageViewDuration,averageViewPercentage,likes,subscribersGained",
            dimensions="video", filters="video==" + ",".join(video_ids[:200]),
        ).execute()
    except Exception as e:
        if not is_auth_failure(e):
            log.warning("analytics query failed: %s", e)
        return {}
    cols = [c["name"] for c in res.get("columnHeaders", [])]
    out = {}
    for row in res.get("rows", []):
        d = dict(zip(cols, row))
        # The Analytics API has no impressions/CTR (Studio only). ctr column stores average view percentage (0-1) instead.
        avp = d.get("averageViewPercentage")
        out[d["video"]] = {"avg_view_duration_sec": d.get("averageViewDuration"), "impressions": None,
                           "ctr": (avp / 100.0) if avp is not None else None}
    return out


def comments(video_id: str, max_results: int = 50) -> list[dict]:
    """Top-level comments plus the replies inside each thread (same 1-unit call).

    Reply ids from YouTube are `<top id>.<reply id>`, so `thread_root(id)` recovers the top-level
    comment a reply belongs to; engage answers follow-ups under that top-level comment.
    """
    try:
        res = yt().commentThreads().list(part="snippet,replies", videoId=video_id, maxResults=max_results, order="time", textFormat="plainText").execute()
    except Exception as e:
        if not is_auth_failure(e):
            log.warning("comments fetch failed for %s: %s", video_id, e)
        return []
    me = _my_channel_id()
    out = []
    for it in res.get("items", []):
        out.extend(thread_rows(it, me))
    return out


def thread_rows(item: dict, me: str) -> list[dict]:
    """One commentThreads item -> the top-level comment plus its replies (`<top id>.<reply id>`)."""
    def row(c, parent=None):
        s = c["snippet"]
        return {"platform_comment_id": c["id"] if parent is None or "." in c["id"] else f"{parent}.{c['id']}",
                "author": s.get("authorDisplayName"), "text": s.get("textDisplay", ""), "posted_at": s.get("publishedAt"),
                "is_own": s.get("authorChannelId", {}).get("value") == me}

    top = item["snippet"]["topLevelComment"]
    out = [row(top)]
    replies = item.get("replies", {}).get("comments", [])
    total = int(item["snippet"].get("totalReplyCount") or 0)
    if total > len(replies):
        try:  # commentThreads carries at most 5 replies; read the rest (1 unit) only for longer threads
            replies = yt().comments().list(part="snippet", parentId=top["id"], maxResults=100, textFormat="plainText").execute().get("items", [])
        except Exception as e:
            log.warning("reply fetch failed for %s: %s", top["id"], e)
    out.extend(row(r, top["id"]) for r in replies)
    return out


def channel_threads(max_results: int = 50) -> list[tuple[str, list[dict]]]:
    """Newest comment threads across ALL of the selected channel's videos in one 1-unit call:
    [(video id, rows)], rows as in `comments()`."""
    me = _my_channel_id()
    res = yt().commentThreads().list(part="snippet,replies", allThreadsRelatedToChannelId=me, maxResults=max_results,
                                     order="time", textFormat="plainText").execute()
    return [(it["snippet"].get("videoId"), thread_rows(it, me)) for it in res.get("items", [])]


def thread_replies(root_id: str) -> list[dict]:
    """Replies under one top-level comment (1 unit), as `<root>.<reply>` rows."""
    me = _my_channel_id()
    res = yt().comments().list(part="snippet", parentId=root_id, maxResults=100, textFormat="plainText").execute()
    return [{"platform_comment_id": r["id"] if "." in r["id"] else f"{root_id}.{r['id']}",
             "author": r["snippet"].get("authorDisplayName"), "text": r["snippet"].get("textDisplay", ""),
             "posted_at": r["snippet"].get("publishedAt"),
             "is_own": r["snippet"].get("authorChannelId", {}).get("value") == me} for r in res.get("items", [])]


def thread_root(comment_id: str) -> str:
    return comment_id.split(".", 1)[0]


_channel_cache: dict = {}


def _my_channel_id() -> str:
    if "id" not in _channel_cache:
        res = yt().channels().list(part="id", mine=True).execute()
        _channel_cache["id"] = res["items"][0]["id"]
    return _channel_cache["id"]


def reply(parent_comment_id: str, text: str) -> str:
    res = yt().comments().insert(part="snippet", body={"snippet": {"parentId": parent_comment_id, "textOriginal": text[:9000]}}).execute()
    return res["id"]
