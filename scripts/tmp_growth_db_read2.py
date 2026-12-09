"""Read-only DB queries part 2: words/qa state, failed shorts detail, settings."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()

# content rows for the failed shorts
ids = [
    "futurework-2026-11-30-short-am-i-going-to-be-fired-by-ai-how-corpora",
    "escapevelocity-2026-11-30-short-nasa-spacecraft-becomes-first-to-enter-j",
    "tradewinds-2026-11-30-short-america-is-making-a-freaking-fortune-in",
    "tradewinds-2026-12-01-short-european-gas-prices-hit-100-mwh-for-the",
    "escapevelocity-2026-12-01-short-the-jwst-may-have-found-where-heavy-blac",
]
rows = d.select("content", in_={"id": ids})
print("failed short content rows:", len(rows))
for r in rows:
    print("  %s | status=%s | script=%s | media_url=%s" % (
        r.get("id"), r.get("status"), bool(r.get("script")), str(r.get("media_url"))[:40]))

# tentongues words state
tt = d.select("content", match={"channel": "tentongues"}, order="id", desc=True, limit=40)
print("\nlatest tentongues content rows:")
for r in tt[:15]:
    print("  %s | %s | %s | created=%s" % (
        r.get("id"), r.get("kind"), r.get("status"), str(r.get("created_at"))[:19]))

# settings of interest
for key in [
    "bank_mode_enabled", "banked_release_per_day", "words_bank_fill_enabled",
    "cross_mentions_enabled", "yt_description_links_enabled", "yt_playlists_enabled",
    "reels_follow_youtube", "fb_article_posts_enabled", "compress_schedule_enabled",
    "media_prune_enabled", "stockpile_delete_released", "production_backlog_brake_enabled",
    "community_post_LyoDev4J_g8",
]:
    print("setting %-36s = %s" % (key, d.setting(key, "<absent>")))
