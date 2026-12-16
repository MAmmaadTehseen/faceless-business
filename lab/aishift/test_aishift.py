"""Offline tests for the AI Shift Today watcher + engine rules (no network, no model calls).

  .venv/bin/python -m pytest -q lab/aishift/test_aishift.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import daily as AD  # noqa: E402
import sources as S  # noqa: E402

RSS = """<?xml version="1.0"?><rss><channel>
<item><title><![CDATA[Bringing dots to more people in ChatGPT]]></title><link>https://openai.com/index/dots/</link>
<description>Dots are rolling out to Plus users.</description><pubDate>Wed, 02 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>v1.2.0</title>
<link rel="alternate" href="https://github.com/openai/codex/releases/tag/v1.2.0"/><updated>2026-12-03T10:00:00Z</updated>
<content type="html">&lt;p&gt;Added resume&lt;/p&gt;</content></entry></feed>"""
CHANGELOG = """<article class="x"><div><span class="Changelog__postDate text-caption">Dec 1, 2026</span><h2 class="h"><a href="/changelog/watch">Claude is now available on Apple Watch</a></h2>
<div class="text-rich-text Changelog__summary"><p>Ask Claude from your wrist.</p></div><a href="/changelog?product=claude">Claude</a></div></article>"""
SECTIONS = """<h2 id="december-4-2026">December 4, 2026</h2><ul><li>We launched X in beta.</li></ul><h2 id="x">Other</h2>
<h3>December 3, 2026</h3><p>Fixed Y.</p>"""
CCMD = """**2.1.337**

December 4, 2026

**Added**

* Added picture cards for mods
* Added /plugin install <git address>

**2.1.336**

December 3, 2026

* Fixed a crash
"""


def test_parsers():
    r = S.parse_rss(RSS)
    assert r[0]["title"] == "Bringing dots to more people in ChatGPT" and r[0]["published"] == "2026-12-02"
    a = S.parse_rss(ATOM)
    assert a[0]["url"].endswith("v1.2.0") and a[0]["published"] == "2026-12-03" and "Added resume" in a[0]["summary"]
    c = S.parse_claude_changelog(CHANGELOG, "https://claude.com/changelog")
    assert c == [{"url": "https://claude.com/changelog/watch", "title": "Claude is now available on Apple Watch",
                  "summary": "Ask Claude from your wrist.", "published": "2026-12-01", "tags": ["claude"]}]
    d = S.parse_dated_sections(SECTIONS, "https://platform.claude.com/docs/en/release-notes/overview")
    assert [x["published"] for x in d] == ["2026-12-04", "2026-12-03"] and d[0]["url"].endswith("#december-4-2026")
    assert "beta" in d[0]["summary"]
    m = S.parse_cc_changelog(CCMD, "https://code.claude.com/docs/en/changelog")
    assert m[0]["version"] == "2.1.337" and m[0]["added"] == 2 and m[0]["published"] == "2026-12-04"
    gh = S.parse_github_api(json.dumps([{"html_url": "https://github.com/openai/codex/releases/tag/x", "tag_name": "x", "name": "",
                                         "body": "Added a", "published_at": "2026-12-01T00:00:00Z", "prerelease": False},
                                        {"html_url": "https://github.com/openai/codex/releases/tag/y", "tag_name": "y",
                                         "body": "", "published_at": "2026-12-01T00:00:00Z", "prerelease": True}]))
    assert len(gh) == 1 and gh[0]["title"] == "x"


def test_robots():
    txt = "User-agent: ClaudeBot\nDisallow: /\n\nUser-agent: *\nDisallow: /*.atom$\nAllow: /topics/*?q=*\nDisallow: /search\n"
    assert not S.robots_allows(txt, "https://github.com/openai/codex/releases.atom")
    assert S.robots_allows(txt, "https://github.com/openai/codex/releases")
    assert not S.robots_allows(txt, "https://github.com/search?q=x")
    assert S.robots_allows("", "https://x.com/anything")
    assert S.robots_allows("User-agent: *\nDisallow: /a\nAllow: /a/b\n", "https://h/a/b/c")


def test_official_and_dedupe():
    assert S.official("https://claude.com/changelog/x") == "Anthropic"
    assert S.official("https://help.openai.com/en/articles/1") == "OpenAI Help Center"
    assert S.official("https://github.com/openai/codex/releases/tag/x") == "OpenAI on GitHub"
    assert S.official("https://github.com/someone/fork") is None
    assert S.official("https://openai.com.evil.example/x") is None and S.official("http://openai.com/x") is None
    assert S.official("https://techcrunch.com/x") is None
    assert S.item_id("https://openai.com/index/a/?utm_source=rss") == S.item_id("https://openai.com/index/a")
    assert S.norm_title("Introducing the new Projects!") == S.norm_title("Projects is now available")


def test_poll_dedupes_and_respects_interval(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "STATE", tmp_path)
    monkeypatch.setattr(S, "FEEDS", [{"id": "a", "kind": "rss", "url": "https://openai.com/news/rss.xml", "org": "OpenAI", "weight": 1},
                                     {"id": "b", "kind": "rss", "url": "https://openai.com/other.xml", "org": "OpenAI", "weight": 1}])
    calls = []

    def fake(url, meta):
        calls.append(url)
        return 200, RSS
    assert len(S.poll(fetch=fake, now=10**9)) == 1          # same item on two feeds = one item
    assert S.poll(fetch=fake, now=10**9 + 60) == [] and len(calls) == 2   # not due again for 6 h
    S.poll(fetch=fake, now=10**9 + 7 * 3600)
    assert len(calls) == 4


def test_score():
    base = {"title": "Claude is now available on Apple Watch", "summary": "", "weight": 1.3, "published": "2026-12-01"}
    assert S.score(base, "2026-12-06") > 1
    assert S.score({**base, "title": "Anthropic prices initial public offering"}, "2026-12-06") < 0.3
    assert S.score({**base, "published": "2026-10-01"}, "2026-12-06") == 0
    rel = {"title": "v1.2.3", "summary": "Fixed bugs", "weight": 0.5, "published": "2026-12-05", "release": True}
    assert S.score(rel, "2026-12-06") < 0.05


PAGE = ("Claude is now available on Apple Watch. Ask Claude a question from your wrist and get a short answer. "
        "The watch app is rolling out to Pro and Max plans over the next week. It supports 12 languages.")
URL = "https://claude.com/changelog/watch"


def F(claim, quote, url=URL):
    return {"claim": claim, "quote": quote, "source_url": url}


def test_fact_rules():
    ok = [F("You can now use Claude on an Apple Watch.", "Claude is now available on Apple Watch"),
          F("You ask from your wrist and get a short answer.", "Ask Claude a question from your wrist and get a short answer"),
          F("The watch app is rolling out to Pro and Max plans.", "The watch app is rolling out to Pro and Max plans")]
    assert AD.fact_errors(ok, PAGE, {URL}) == []
    bad = [F("It works in 20 languages.", "It supports 12 languages"),                                  # number not in quote
           F("The watch app is free for everyone.", "The watch app is rolling out to Pro and Max plans"),  # free/everyone, stage dropped
           F("Claude watch app is out.", "Claude is now on every watch"),                               # quote not on page
           F("Available in the US.", "Claude is now available on Apple Watch", "https://example.com/x")]
    errs = " | ".join(AD.fact_errors(bad, PAGE, {URL}))
    for want in ("number 20", "'free'", "'everyone'", "must say 'rolling out'", "not on the official page", "source_url",
                 "country or region"):
        assert want in errs, (want, errs)
    assert any("speculation" in e for e in AD.fact_errors([F("This will replace phones soon.", "Claude is now available on Apple Watch")] * 3, PAGE, {URL}))


def test_pick_rules():
    used = {"keywords": ["WATCH"], "slugs": ["claude-apple-watch"]}
    good = {"picks": [{"n": 1, "angle": "news", "keyword": "WRIST", "slug": "claude-on-apple-watch", "topic": "t"}]}
    assert AD.pick_errors(good, 3, used) == []
    bad = {"picks": [{"n": 4, "angle": "story", "keyword": "CLAUDE", "slug": "Claude Watch", "topic": "t"},
                     {"n": 1, "angle": "news", "keyword": "WATCH", "slug": "claude-apple-watch", "topic": "t"}]}
    e = " | ".join(AD.pick_errors(bad, 3, used))
    for want in ("n must be", "company or product name", "angle", "slug 'Claude Watch'", "used recently", "already exists"):
        assert want in e, (want, e)


def beats_fixture():
    return {"id": "aishift-test", "channel": "aishift", "channel_name": "AI Shift Today", "hook_title": "Claude on your wrist?",
            "title": "Claude on Apple Watch: what it does", "description": "x", "hashtags": ["#shorts"], "quran": None,
            "sources": [{"name": "Anthropic: watch", "url": URL, "publisher": "Anthropic, 1 Dec 2026"}],
            "icons": {"watch": {"shapes": [{"t": "circle", "cx": 100, "cy": 100, "r": 80, "fill": "#FFFFFF"}]}},
            "beats": [{"say": "Claude now works on your Apple Watch.", "visual": {"type": "hook", "icon": "watch", "badge": "BETA"}},
                      {"say": "It supports 12 languages, so you can ask in the one you speak at home.",
                       "visual": {"type": "bignum", "value": "12", "label": "languages supported"}},
                      {"say": "Anthropic's own page says the watch app is rolling out to Pro and Max plans.",
                       "visual": {"type": "quote", "text": "The watch app is rolling out to Pro and Max plans", "ref": "Anthropic changelog"}},
                      {"say": "You ask a question from your wrist and get a short answer back.",
                       "visual": {"type": "icon", "icon": "watch", "label": "Ask from your wrist"}},
                      {"say": "Open the Claude app on your watch to try it.",
                       "visual": {"type": "takeaway", "text": "Ask Claude from your wrist"}}]}


def test_layout_word_badge_and_ig_variant():
    d = beats_fixture()
    assert AD.EB.layout_errors(json.loads(json.dumps(d))) == []
    assert AD.beat_rule_errors(d) == []
    ig = AD.ig_variant(d, "WRIST")
    assert ig["id"] == "aishift-test-ig" and ig["beats"][-1]["say"].endswith("Comment Wrist for the link.")
    assert "Follow" not in ig["beats"][-1]["say"] and ig["beats"][-1]["visual"] == d["beats"][-1]["visual"]
    assert ig["endcard_line"] == "Comment WRIST for the link"
    import endcard
    ec = endcard.layout("aishift", "", 600, 700, line=ig["endcard_line"])
    assert " ".join(t["t"] for t in ec["texts"] if t["id"].startswith("ec_q")) == "Comment WRIST for the link"
    assert AD.EB.layout_errors(json.loads(json.dumps(ig))) == []
    other = json.loads(json.dumps(d))
    other["channel"] = "worldinnumbers"
    assert any("hook.badge" in e for e in AD.EB.data_errors(other))   # other channels still need a number badge


def test_views_sprint_rules():
    d = beats_fixture()
    f = json.loads(json.dumps(d))
    f["beats"][-1]["say"] += " Follow for AI updates."
    assert any("no 'Follow for" in e for e in AD.EB.layout_errors(f))
    h = json.loads(json.dumps(d))
    h["beats"][0]["say"] = "Anthropic released Claude 4.5 for Apple Watch."
    e = " | ".join(AD.beat_rule_errors(h))
    assert "benefit first" in e and "version number" in e, e
    r = json.loads(json.dumps(d))
    r["beats"][3]["say"] = "It supports 12 languages, so you can ask anything."
    assert any("said twice" in x for x in AD.beat_rule_errors(r))
    import sources
    dev = {"title": "New API endpoint and SDK headers for developers", "summary": "", "weight": 1.0, "published": "2026-12-16"}
    app = {"title": "ChatGPT can now edit photos on your phone", "summary": "", "weight": 1.0, "published": "2026-12-16"}
    assert sources.score(app, "2026-12-16") > 2 * sources.score(dev, "2026-12-16")
    assert sources.score(app, "2026-12-16", ["chatgpt photo editing"]) > sources.score(app, "2026-12-16")


def test_beat_rules():
    d = beats_fixture()
    d["beats"][1]["visual"] = {"type": "icon", "icon": "watch", "label": "x"}
    d["beats"][2]["visual"] = {"type": "map", "countries": ["Japan"], "label": "x", "place": None}
    d["icons"] = {"logo": {"what": "the Claude logo"}}
    d["title"] = "This game-changer will replace phones"
    e = " | ".join(AD.beat_rule_errors(d))
    assert "'map'" in e and "no logos" in e and "speculation" in e and "beat 2: use a quote" in e


def test_evergreen_urls_are_official():
    for t in json.loads((HERE / "evergreen.json").read_text())["topics"]:
        assert S.official(t["url"]), t["url"]
        assert len(t["topic"]) <= 70


def test_go_row():
    d = beats_fixture()
    d.update({"topic": "Claude on Apple Watch", "facts": [{"claim": "c1", "quote": "q1", "source_url": URL, "source_name": "Anthropic"}] * 3,
              "aishift": {"keyword": "WRIST", "slug": "claude-on-apple-watch", "item_url": URL, "item_title": "Claude is now available on Apple Watch",
                          "source_date": "2026-12-01", "as_of": "2026-12-06", "not_affiliated": AD.NOT_AFFILIATED}})
    g = AD.go_row(d)
    assert g["slug"] == "claude-on-apple-watch" and g["summary"] == ["c1"] * 3 and g["official_links"][0]["url"] == URL
    assert len(g["official_links"]) == 1 and g["sources"][0]["quote"] == "q1" and "not affiliated" in g["not_affiliated"]


def test_beats_cannot_overstate_facts():
    d = beats_fixture()
    facts = [{"claim": "The watch app is rolling out to Pro and Max plans.", "quote": "The watch app is rolling out to Pro and Max plans"},
             {"claim": "It supports 12 languages.", "quote": "It supports 12 languages"}]
    assert AD.beat_rule_errors(d, facts) == []
    d["beats"][2]["visual"]["text"] = "Available on every Claude plan"
    e = " | ".join(AD.beat_rule_errors(d, facts))
    assert "'everyone'" in e and "copy words from one fact's quote" in e


def test_description_tail_survives_repair_split():
    t = AD.description_tail("Anthropic", "2026-12-01", URL, "6 Dec 2026", "https://hub.ammaad.online/go/x")
    assert t.startswith("\n\nSources:") and URL in t and "hub." not in t   # no link to the unbuilt go/ page; the channel footer carries NOT_AFFILIATED
    assert ("Body." + t).split("\n\nSources:")[0] == "Body."


def test_quote_card_paraphrase_is_replaced_by_the_real_words():
    facts = [{"claim": "x", "quote": "Start a new voice conversation or approve actions, like asking what to make for dinner while you walk."}]
    assert AD.verbatim_quote("approve actions, like asking", facts) == "approve actions, like asking"
    assert AD.verbatim_quote("You can start a voice conversation or approve actions", facts) == "Start a new voice conversation or approve actions"
    assert AD.verbatim_quote("It costs nothing on any plan", facts) is None
    o = {"beats": [{"say": "s", "visual": {"type": "quote", "text": "Start voice conversations or approve actions", "ref": "Anthropic"}}]}
    AD.fix_quote_cards(o, facts)
    assert o["beats"][0]["visual"]["text"] == "Start a new voice conversation or approve actions"


def test_candidates_rotate_companies(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "STATE", tmp_path)
    seen = {"a": {"id": "a", "org": "Anthropic", "title": "Claude app gets new feature", "weight": 1.3, "published": "2026-12-05", "used": "x"},
            "b": {"id": "b", "org": "Anthropic", "title": "Claude adds memory", "weight": 1.3, "published": "2026-12-05"},
            "c": {"id": "c", "org": "OpenAI", "title": "ChatGPT adds memory", "weight": 1.0, "published": "2026-12-05"}}
    (tmp_path / "seen.json").write_text(json.dumps(seen))
    assert [x["id"] for x in S.candidates(5, "2026-12-06")] == ["b", "c"]
    assert [x["id"] for x in S.candidates(5, "2026-12-06", recent=["a"])] == ["c", "b"]
