"""Lab Short articles: inputs, validation, repair, assembly and the YouTube link (all mocked)."""
import json

from pipeline import lab_articles as la

FACTS = [
    {"claim": "The Eiffel Tower is 330 metres tall.", "source_name": "Britannica", "source_url": "https://www.britannica.com/topic/Eiffel-Tower"},
    {"claim": "It opened in 1889 for the World's Fair.", "source_name": "Wikipedia: Eiffel Tower", "source_url": "https://en.wikipedia.org/wiki/Eiffel_Tower"},
    {"claim": "About 7 million people visit it each year.", "source_name": "Wikipedia: Eiffel Tower", "source_url": "https://en.wikipedia.org/wiki/Eiffel_Tower"},
]
INP = {"style": "explain", "topic": "Eiffel Tower", "title": "The Eiffel Tower in 3 numbers", "description": "", "facts": FACTS, "narration": []}


SOURCES = [
    {"id": "S1", "name": "Britannica", "url": "https://www.britannica.com/topic/Eiffel-Tower",
     "text": "Checked facts: The Eiffel Tower is 330 metres tall. It was built for the 1889 World's Fair in Paris."},
    {"id": "S2", "name": "Wikipedia: Eiffel Tower", "url": "https://en.wikipedia.org/wiki/Eiffel_Tower",
     "text": "Checked facts: It opened in 1889. About 7 million people visit it each year. It is made of wrought iron."},
]


def para(n, extra="", sources=("S1",)):
    return {"text": " ".join(["Word"] * n) + "." + extra, "sources": list(sources)}


def good_article():
    return {"title": "How Tall the Eiffel Tower Really Is", "slug": "eiffel-tower-height-explained",
            "meta_description": "The Eiffel Tower stands 330 metres tall and opened in 1889.",
            "excerpt": "A look at the tower's height and its 1889 opening.",
            "intro": para(90, " It is 330 metres tall."),
            "sections": [{"heading": "Background", "paragraphs": [para(120, " It opened in 1889.", ("S2",))]},
                         {"heading": "How It Was Built", "paragraphs": [para(120, " It is made of wrought iron.", ("S2",))]},
                         {"heading": "The Numbers", "paragraphs": [para(120, " About 7 million people visit it each year.", ("S2",))]},
                         {"heading": "What People Get Wrong", "paragraphs": [para(120)]}],
            "faqs": [{"question": f"Question {i}?", "answer": " ".join(["Answer"] * 40) + ".", "sources": ["S1"]} for i in range(3)],
            "closing": " ".join(["Closing"] * 40) + "."}


class Cli:
    def __init__(self, outputs):
        self.outputs, self.calls = list(outputs), []

    def run(self, step, prompt, thinking=None, **kw):
        kw["thinking"] = thinking
        self.calls.append((step, prompt, kw))
        return self.outputs.pop(0), 0.0


class FakeDB:
    def __init__(self):
        self.tables = {"articles": [], "content": [], "publications": []}
        self.settings = {}

    def one(self, table, match):
        return next((r for r in self.tables[table] if all(r.get(k) == v for k, v in match.items())), None)

    def upsert(self, table, row, on):
        self.tables[table] = [r for r in self.tables[table] if r.get(on) != row.get(on)] + [row]
        return row

    def update(self, table, match, fields):
        for r in self.tables[table]:
            if all(r.get(k) == v for k, v in match.items()):
                r.update(fields)

    def select(self, table, match=None, **kw):
        return [r for r in self.tables[table] if all(r.get(k) == v for k, v in (match or {}).items())]

    def setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings[key] = value


def test_good_article_structure_passes():
    assert la.structure_errors(good_article()) == []
    assert 750 <= la.word_count(good_article()) <= 1250


def test_structure_needs_myth_section_faqs_and_length():
    art = good_article()
    art["sections"][3]["heading"] = "More Facts"
    art["faqs"] = art["faqs"][:1]
    art["sections"] = art["sections"][:3]
    errs = " ".join(la.structure_errors(art))
    assert "get wrong" in errs and "3-5 FAQs" in errs and "4-6 sections" in errs and "total words" in errs


def test_scrub_drops_unknown_numbers_links_and_islam_breaches():
    art = good_article()
    art["sections"][0]["paragraphs"][0]["text"] += " It cost 7,800,000 francs. See [this](https://example.com/x) page today."
    art["sections"][1]["paragraphs"][0]["text"] += " Sunni scholars say it is halal. The hadith says so."
    dropped = la.scrub(art, SOURCES, INP, "islamheritage")
    text = json.dumps(art)
    assert "7,800,000" not in text and "example.com" not in text and "See this page today." in text
    assert "halal" not in text and "hadith" not in text
    assert any(d.startswith("number") for d in dropped) and any(d.startswith("islam") for d in dropped)
    art = good_article()
    art["closing"] += " Surah 2 says so."
    la.scrub(art, SOURCES, INP, "islamheritage")
    assert "Surah" not in art["closing"]


def test_dashes_are_fixed_in_code():
    art = la.fix_dashes({"a": "Paris \u2014 France", "b": ["1889\u20131890"]})
    assert art == {"a": "Paris, France", "b": ["1889-1890"]}


def test_check_drops_unsupported_sentences():
    art = good_article()
    art["sections"][1]["paragraphs"][0]["text"] += " Gustave built it alone in a week."
    n = la.drop_unsupported(art, [{"p": "P3", "sentence": "Gustave built it alone in a week."},
                                  {"p": "P99", "sentence": "Not in the article at all, nothing to remove."}])
    assert n == 1 and "Gustave" not in json.dumps(art)


def test_generate_writes_repairs_checks_and_drops(monkeypatch):
    short = good_article()
    short["faqs"] = []
    bad = good_article()
    bad["intro"]["text"] += " It was painted gold in 1999."
    cli = Cli([short, bad, {"unsupported": [{"p": "P1", "sentence": "Word word."}]}])
    art, errs, sources = la.generate(cli, la.Channel("worldinnumbers"), INP, "cid", sources=SOURCES)
    assert art and not errs and [c[0] for c in cli.calls] == ["lab_article", "lab_article", "lab_article_check"]
    assert "1999" not in json.dumps(art) and "Fix ALL" in cli.calls[1][1]
    assert "SUPPLIED SOURCES" in cli.calls[0][1] and "wrought iron" in cli.calls[0][1]
    assert cli.calls[0][2]["thinking"] == {"type": "disabled"}


def test_generate_refuses_when_the_check_removes_too_much():
    every = [{"p": f"P{i}", "sentence": "x"} for i in range(1, 9)]
    art = good_article()
    unsupported = [{"p": "P2", "sentence": art["sections"][0]["paragraphs"][0]["text"]},
                   {"p": "P3", "sentence": art["sections"][1]["paragraphs"][0]["text"]},
                   {"p": "P4", "sentence": art["sections"][2]["paragraphs"][0]["text"]}] + every
    cli = Cli([good_article(), {"unsupported": unsupported}])
    art, errs, _ = la.generate(cli, la.Channel("worldinnumbers"), INP, "cid", sources=SOURCES)
    assert art is None and errs


def test_research_uses_short_sources_and_wikipedia(monkeypatch):
    pages = {"Eiffel Tower": "Lead about the tower.\n\n" + "The Eiffel Tower is wrought iron lattice. " * 20,
             "Gustave Eiffel": "Gustave Eiffel was an engineer. " * 20, "Paris": "Paris is a city. " * 20}
    monkeypatch.setattr(la, "_wiki_extract", lambda lang, title: pages.get(title, ""))
    monkeypatch.setattr(la, "wiki_search", lambda q, n=3: ["Eiffel Tower", "Gustave Eiffel", "Paris"])
    monkeypatch.setattr(la, "fetch_text", lambda url: "Britannica page text about the Eiffel Tower. " * 5 if "britannica" in url else pages["Eiffel Tower"])
    got = la.research(INP)
    assert [s["id"] for s in got] == ["S1", "S2", "S3", "S4"]
    assert got[0]["text"].startswith("Checked facts: The Eiffel Tower is 330 metres tall.")
    assert got[2]["url"] == "https://en.wikipedia.org/wiki/Gustave_Eiffel" and got[3]["name"] == "Wikipedia: Paris"


def test_html_text_strips_scripts_and_tags():
    html = "<html><script>var x=1</script><nav>menu</nav><p>First &amp; best.</p><p>Second <b>para</b>.</p></html>"
    assert la._html_text(html) == "First & best.\n\nSecond para ."


def test_inputs_from_explain_and_chant_data():
    explain = {"title": "T", "topic": "x", "description": "Short text.\n\nSources:\n- a", "facts": FACTS,
               "beats": [{"say": "Hello."}], "quran": {"ref": "Surah 96:1", "text": "Read in the name of your Lord."}}
    got = la.input_from_data(explain, "explain")
    assert got["description"] == "Short text." and got["narration"] == ["Hello."]
    assert got["facts"][-1]["source_url"] == "https://quran.com/96/1"
    chant = {"word": "fish", "title": "Fish in 5", "languages": [{"name": "French", "native": "poisson", "guide": "pwa-SON"}]}
    got = la.input_from_data(chant, "chant")
    assert got["facts"][0]["claim"].startswith("French: poisson") and "wiktionary.org/wiki/fish" in got["facts"][0]["source_url"]


def test_assemble_cites_and_adds_embed_sources_and_channel_links():
    body = la.assemble(good_article(), INP, la.Channel("islamheritage"), SOURCES)
    assert "{{YOUTUBE}}" in body and "## Sources and Further Reading" in body
    assert "([Britannica](https://www.britannica.com/topic/Eiffel-Tower))" in body
    assert "/c/islamheritage" in body and "qualified local scholar" in body


def _db_with_short():
    db = FakeDB()
    row = {"id": "worldinnumbers-2026-12-06-lab-eiffel", "channel": "worldinnumbers", "title": "T",
           "qa_notes": json.dumps({"lab": {"article_input": INP}})}
    db.tables["content"].append(row)
    db.tables["publications"].append({"content_id": row["id"], "platform": "youtube", "platform_id": "abcdefghijk",
                                      "status": "live", "privacy": "public"})
    return db, row


def test_write_one_saves_faqs_and_keeps_slug_on_rewrite(monkeypatch):
    db, row = _db_with_short()
    monkeypatch.setattr("pipeline.article.ping_indexnow", lambda slug: None)
    monkeypatch.setattr(la, "research", lambda inp: SOURCES)
    assert la.write_one(db, row, cli=Cli([good_article(), {"unsupported": []}])) == "saved"
    saved = db.one("articles", {"id": row["id"]})
    assert saved["slug"] == "eiffel-tower-height-explained" and saved["youtube_id"] == "abcdefghijk"
    assert len(saved["faqs"]) == 3 and la.is_current(saved)
    first_published = saved["published_at"]
    art = good_article()
    art["slug"] = "a-different-slug"
    assert la.write_one(db, row, cli=Cli([art, {"unsupported": []}])) == "saved"
    again = db.one("articles", {"id": row["id"]})
    assert again["slug"] == "eiffel-tower-height-explained" and again["published_at"] == first_published
    assert la.unique_slug(db, "eiffel-tower-height-explained", "x") == "eiffel-tower-height-explained-2"


def test_write_one_skips_private_or_inputless():
    db = FakeDB()
    row = {"id": "x-lab-y", "channel": "worldinnumbers", "qa_notes": None}
    assert la.write_one(db, row, cli=Cli([])) == "no_input"
    row["qa_notes"] = {"lab": {"article_input": INP}}
    db.tables["publications"].append({"content_id": "x-lab-y", "platform": "youtube", "platform_id": "v",
                                      "status": "live", "privacy": "unlisted"})
    assert la.write_one(db, row, cli=Cli([])) == "not_public"


def test_run_rewrites_first_version_articles_after_new_ones(monkeypatch):
    db, row = _db_with_short()
    old = dict(row, id="worldinnumbers-2026-12-01-lab-old")
    db.tables["content"].insert(0, old)
    db.tables["articles"].append({"id": old["id"], "slug": "old", "published_at": "x", "body_md": "## Sources\n\n- a"})
    monkeypatch.setattr(la, "candidates", lambda db: db.tables["content"])
    order = []
    monkeypatch.setattr(la, "write_one", lambda db, r, dry_run=False: order.append(r["id"]) or "saved")
    monkeypatch.setattr(la, "promote", lambda db, cid, stats: None)
    assert la.run(db, limit=1) == {"saved": 1} and order == [row["id"]]
    assert la.run(db, limit=5) == {"saved": 1, "rewrite_saved": 1}


class FakeYT:
    def __init__(self, desc):
        self.desc, self.updates = desc, []

    def videos(self):
        return self

    def list(self, **kw):
        return type("R", (), {"execute": lambda s: {"items": [{"snippet": {"title": "t", "categoryId": "27", "description": self.desc, "thumbnails": {}}}]}})()

    def update(self, part, body):
        self.updates.append(body)
        return type("R", (), {"execute": lambda s: {}})()


def _link_setup(monkeypatch, desc, quota=True):
    from pipeline.publish import youtube, quota as q
    db = FakeDB()
    db.tables["articles"].append({"id": "c-lab-1", "slug": "my-story", "channel": "hiddenpowers", "published_at": "x"})
    db.tables["publications"].append({"content_id": "c-lab-1", "platform": "youtube", "platform_id": "vid12345678"})
    yt = FakeYT(desc)
    monkeypatch.setattr(youtube, "use_channel", lambda ch: None)
    monkeypatch.setattr(youtube, "yt", lambda: yt)
    monkeypatch.setattr(q, "reserve", lambda db, units: quota)
    return db, yt


def test_youtube_link_once_without_status(monkeypatch):
    db, yt = _link_setup(monkeypatch, "Sources:\n- a")
    assert la.add_youtube_link(db, "c-lab-1") == "linked"
    body = yt.updates[0]
    assert "status" not in body and "thumbnails" not in body["snippet"]
    assert body["snippet"]["description"] == "Read more: https://hub.ammaad.online/a/my-story\n\nSources:\n- a"
    assert la.add_youtube_link(db, "c-lab-1") == "done" and len(yt.updates) == 1


def test_youtube_link_gated_and_quota(monkeypatch):
    db, yt = _link_setup(monkeypatch, "d", quota=False)
    assert la.add_youtube_link(db, "c-lab-1") == "quota" and not yt.updates
    db.settings["lab_article_links_enabled"] = False
    assert la.add_youtube_link(db, "c-lab-1") == "disabled"


def test_chant_fallback_from_description():
    row = {"topic": "moon", "title": "Moon in 5", "description": "A chant of moon. Spanish luna (LOO-na), French lune (LUUN), "
           "Italian luna (LOO-na), Hindi चाँद (CHAAND), and Japanese 月 (TSOO-kee).\n\n#shorts"}
    got = la.chant_input_from_description(row)
    assert [f["claim"].split(":")[0] for f in got["facts"]] == ["Spanish", "French", "Italian", "Hindi", "Japanese"]
    row["description"] = "Spanish: sol (SOHL), French: soleil (so-LAY), Italian: sole (SOH-leh)."
    assert la.chant_input_from_description(row)["facts"][1]["claim"].startswith("French: soleil")


def test_run_fetches_missing_inputs_then_writes(monkeypatch):
    db = FakeDB()
    row = {"id": "hiddenpowers-2026-12-06-lab-bee", "channel": "hiddenpowers", "title": "Bee", "qa_notes": None}
    db.tables["content"].append(row)
    db.tables["publications"].append({"content_id": row["id"], "platform": "youtube", "platform_id": "abcdefghijk",
                                      "status": "live", "privacy": "public"})
    monkeypatch.setattr(la, "candidates", lambda db: db.tables["content"])
    fetched = []

    def fake_fetch(folder):
        fetched.append(folder)
        (folder / "daily-hiddenpowers-1" / "explain").mkdir(parents=True)
        (folder / "daily-hiddenpowers-1" / "explain" / "hiddenpowers-1.json").write_text(json.dumps({"title": "Bee", "facts": FACTS}))
        return 1
    monkeypatch.setattr(la, "fetch_artifact_data", fake_fetch)
    monkeypatch.setattr(la, "write_one", lambda db, r, dry_run=False: "saved" if la.article_input(r) else "no_input")
    monkeypatch.setattr(la, "promote", lambda db, cid, stats: stats.update(link_linked=1))
    assert la.run(db) == {"saved": 1, "link_linked": 1} and fetched


def test_chant_fallback_without_guides():
    row = {"topic": "dog", "title": "Dog", "description": "Say dog. Spanish: perro, French: chien, Italian: cane, "
           "Hindi: कुत्ता (kutta), and Japanese: 犬 (inu)."}
    claims = [f["claim"] for f in la.chant_input_from_description(row)["facts"]]
    assert claims[0] == "Spanish: perro" and claims[3].startswith("Hindi: कुत्ता (pronounced roughly kutta")
    assert claims[4].startswith("Japanese: 犬")


def test_publish_script_saves_article_input(tmp_path, monkeypatch):
    import importlib.util
    monkeypatch.setenv("PUBLISH_NOW", "")   # the script sets PUBLISH_NOW=1 on import; monkeypatch restores it
    spec = importlib.util.spec_from_file_location("pls", "scripts/publish_lab_short.py")
    pls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pls)
    d = {"title": "T", "facts": FACTS, "beats": [{"say": "Hi.", "visual": {"type": "hook"}}], "icons": {"x": {"shapes": [1] * 5000}}}
    got = pls.article_input(d, tmp_path / "explain" / "x.json")
    assert got["facts"] == FACTS and got["narration"] == ["Hi."] and "icons" not in got
    assert pls.article_input({"languages": "bad"}, tmp_path / "chant" / "x.json") is None


def test_instagram_caption_points_to_bio_link_for_daily_shorts():
    from pipeline.publish.cross_promotion import instagram_caption, with_bio_link
    db = FakeDB()
    text, _ = instagram_caption(db, {"id": "hiddenpowers-2026-12-06-lab-bee"}, la.Channel("hiddenpowers"), "Hook\n\n#bees #shorts")
    assert text == "Hook\n\nFull story: link in bio\n\n#bees #shorts"
    assert with_bio_link(text) == text
    text, _ = instagram_caption(db, {"id": "futurework-2026-12-06-old"}, la.Channel("futurework"), "Hook")
    assert text == "Hook"


def test_facebook_link_appended_once(monkeypatch):
    from pipeline.publish import meta
    db = FakeDB()
    db.tables["articles"].append({"id": "c-lab-1", "slug": "my-story", "channel": "hiddenpowers", "published_at": "x"})
    db.tables["publications"].append({"content_id": "c-lab-1", "platform": "facebook", "platform_id": "999", "status": "live"})
    monkeypatch.setattr(meta, "use_channel", lambda ch: None)
    monkeypatch.setattr(meta, "fb_configured", lambda: True)
    monkeypatch.setattr(meta, "_tok", lambda: "t")
    posts = []

    class R:
        ok = True

        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data
    monkeypatch.setattr(la.requests, "get", lambda url, params, timeout: R({"description": "Hook"}))
    monkeypatch.setattr(la.requests, "post", lambda url, data, timeout: posts.append(data) or R({"success": True}))
    assert la.add_facebook_link(db, "c-lab-1") == "linked"
    assert posts[0]["description"] == "Hook\n\nRead more: https://hub.ammaad.online/a/my-story"
    assert la.add_facebook_link(db, "c-lab-1") == "done" and len(posts) == 1


def test_comment_uses_first_comment_helper_when_present(monkeypatch):
    from pipeline.publish import first_comment
    db = FakeDB()
    db.tables["articles"].append({"id": "c-lab-1", "slug": "my-story", "channel": "hiddenpowers", "published_at": "x"})
    db.tables["publications"].append({"content_id": "c-lab-1", "platform": "youtube", "platform_id": "vid"})
    monkeypatch.delattr(first_comment, "add_read_more", raising=False)
    assert la.add_youtube_comment(db, "c-lab-1") == "unavailable"
    calls = []
    monkeypatch.setattr(first_comment, "add_read_more", lambda db, ch, vid, url: calls.append((ch.key, vid, url)) or "edited", raising=False)
    assert la.add_youtube_comment(db, "c-lab-1") == "edited"
    assert calls == [("hiddenpowers", "vid", "https://hub.ammaad.online/a/my-story")]


def test_run_posts_articles_to_facebook_pages(monkeypatch):
    from pipeline.publish import hub_share
    db = FakeDB()
    monkeypatch.setattr(la, "candidates", lambda db: [{"id": "a-lab-1", "channel": "hiddenpowers"},
                                                       {"id": "b-lab-1", "channel": "worldinnumbers"}])
    monkeypatch.setattr(la, "write_one", lambda db, r, dry_run=False: "no_input")
    monkeypatch.setattr(la, "fetch_artifact_data", lambda folder: 0)
    calls = []
    monkeypatch.setattr(hub_share, "backfill_articles", lambda db, ch, max_per_day: calls.append((ch.key, max_per_day)) or 1)
    stats = la.run(db)
    assert sorted(calls) == [("hiddenpowers", 2), ("worldinnumbers", 2)] and stats["fb_article_posts"] == 2
    db.settings["lab_fb_article_posts_per_day"] = 0
    calls.clear()
    la.run(db)
    assert calls == []
