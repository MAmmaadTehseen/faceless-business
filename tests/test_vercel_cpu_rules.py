"""Vercel CPU rules (AGENTS.md), checked in the two apps' source so a later change cannot undo them quietly.

Vercel Hobby gives 4 h of CPU per 30 days for all projects together; the account was paused on
2026-12-12. These checks read source text only (no Node needed).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "dashboard/src"
HUB = ROOT / "hub/src"


def _sources(base: Path):
    return [p for p in sorted(base.rglob("*")) if p.suffix in (".ts", ".tsx") and ".test." not in p.name]


def test_no_revalidate_under_one_hour_in_the_hub():
    low = []
    for path in _sources(HUB):
        text = path.read_text()
        for m in re.finditer(r"revalidate\s*[:=]\s*(\d[\d_]*)", text):
            if int(m.group(1).replace("_", "")) < 3600:
                low.append(f"{path.relative_to(ROOT)}: {m.group(0)}")
        for m in re.finditer(r"s-maxage=(\d+)", text):
            if int(m.group(1)) < 3600:
                low.append(f"{path.relative_to(ROOT)}: {m.group(0)}")
    assert not low, "Hub pages may rebuild at most once an hour:\n" + "\n".join(low)


def test_hub_timers_stay_long():
    """Freshness comes from POST /api/revalidate; timers are a safety net and must stay long."""
    floors = {"app/a/[slug]/page.tsx": 7 * 86400, "app/a/[slug]/opengraph-image.tsx": 30 * 86400,
              "app/page.tsx": 6 * 3600, "app/c/[channel]/page.tsx": 6 * 3600, "app/c/[channel]/page/[n]/page.tsx": 6 * 3600,
              "app/sitemap.ts": 6 * 3600, "app/feed.xml/route.ts": 6 * 3600, "app/c/[channel]/feed.xml/route.ts": 6 * 3600}
    for rel, floor in floors.items():
        m = re.search(r"export const revalidate = (\d+)", (HUB / rel).read_text())
        assert m and int(m.group(1)) >= floor, rel


def test_no_short_lived_cache_inside_hub_pages():
    """A page is cached only as long as the shortest-lived cache it reads: one `revalidate: 3600` inside a
    helper made every article page expire hourly instead of weekly (found 2026-12-23)."""
    short = []
    for path in _sources(HUB / "lib") + _sources(HUB / "components"):
        for m in re.finditer(r"revalidate\s*:\s*(\d[\d_]*)", path.read_text()):
            if int(m.group(1).replace("_", "")) < 604800:
                short.append(f"{path.relative_to(ROOT)}: {m.group(0)}")
    assert not short, short
    assert "revalidate:WEEK" in (HUB / "lib/article-image.ts").read_text()


def test_hub_pages_never_read_the_query_string_or_request():
    """searchParams, cookies() or headers() in a page makes it render on every visit."""
    bad = [str(p.relative_to(ROOT)) for p in _sources(HUB / "app") if "/api/" not in p.as_posix()
           and re.search(r"\bsearchParams\b|\bcookies\(\)|\bheaders\(\)|force-dynamic", p.read_text())]
    assert not bad, bad


def test_hub_queries_are_not_keyed_on_the_current_time():
    """A "published before now" filter inside the query makes every read unique, so nothing is ever cached."""
    text = (HUB / "lib/articles.ts").read_text()
    assert ".lte('published_at'" not in text and "unstable_cache" in text


def test_hub_has_no_middleware():
    assert not list(HUB.glob("middleware.*")), "middleware runs (and bills CPU) on every request, static pages included"


def test_tracker_sends_at_most_one_heartbeat_a_minute():
    text = (ROOT / "hub/public/t.js").read_text()
    intervals = [int(n) for n in re.findall(r"setInterval\([^;]*?,(\d+)\)", text)]
    assert intervals and min(intervals) >= 60000, intervals
    assert "send('scroll'" not in text, "scroll depth travels in the leave summary, not as separate requests"


def test_both_revalidate_endpoints_need_the_token_and_render_nothing():
    for path in (DASH / "app/api/revalidate/route.ts", HUB / "app/api/revalidate/route.ts"):
        text = path.read_text()
        assert "CACHE_TOKEN" in text and "401" in text and "revalidateTag(" in text, path
        assert "export async function POST" in text and "export async function GET" not in text, path
        assert "fetch(" not in text and "revalidatePath(" not in text, path
    assert "timingSafeEqual" in (HUB / "app/api/revalidate/route.ts").read_text()
    assert "timingSafeEqual" in (DASH / "lib/jarvis-summary.ts").read_text()   # authorized(), used by the dashboard route


def test_dashboard_refresh_only_marks_data_stale():
    text = (DASH / "lib/cache.ts").read_text()
    body = text[text.index("export function refreshData"):]
    assert "revalidateTag(DATA_TAG)" in body and "fetch(" not in body and "after(" not in body
    assert not (DASH / "app/api/warm").exists()
    assert "/api/warm" not in (DASH / "middleware.ts").read_text()


def test_live_stream_is_off_on_vercel():
    route = (DASH / "app/api/live/route.ts").read_text()
    gate = route.index("process.env.VERCEL")
    assert "status: 204" in route[gate:gate + 200] and gate < route.index("new ReadableStream")
    live = (DASH / "components/LiveRuns.tsx").read_text()
    assert "if (!stream) { loadOnce(); return; }" in live
    assert "stream={!process.env.VERCEL}" in (DASH / "app/page.tsx").read_text()


def test_dashboard_links_do_not_prefetch():
    missing = []
    for path in _sources(DASH):
        for m in re.finditer(r"<Link\b[^>]{0,200}", path.read_text()):
            if "prefetch={false}" not in m.group(0):
                missing.append(f"{path.relative_to(ROOT)}: {m.group(0)[:70]}")
    assert not missing, "Every dashboard page is dynamic; a prefetch renders a page nobody opened:\n" + "\n".join(missing)


def test_dashboard_polling_goes_through_the_visibility_aware_hook():
    """setInterval + fetch in a component polls even in a hidden tab; usePoll (lib/poll.ts) stops then and
    never runs faster than once a minute on Vercel. The local-only recap tool is exempt (never on Vercel)."""
    bad = []
    for path in _sources(DASH):
        rel = path.relative_to(DASH).as_posix()
        if rel.startswith("app/recap/") or rel in ("lib/poll.ts", "lib/live.ts", "app/api/live/route.ts"):
            continue
        text = path.read_text()
        if "setInterval(" in text and "fetch(" in text:
            bad.append(rel)
    assert not bad, bad
    poll = (DASH / "lib/poll.ts").read_text()
    assert "Math.max(60_000" in poll and "document.hidden" in poll


def test_vercel_builds_production_only_and_skips_unchanged_folders():
    for app in ("dashboard", "hub"):
        cmd = json.loads((ROOT / app / "vercel.json").read_text())["ignoreCommand"]
        assert cmd.startswith('[ "$VERCEL_ENV" = production ] || exit 0;'), app
        assert len(cmd) <= 256, f"{app}: Vercel rejects an ignoreCommand over 256 characters"
        assert "git diff --quiet" in cmd and "VERCEL_GIT_PREVIOUS_SHA" in cmd, app
    assert "../channels" in json.loads((ROOT / "hub/vercel.json").read_text())["ignoreCommand"]
