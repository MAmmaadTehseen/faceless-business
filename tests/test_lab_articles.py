"""Lab Short articles: inputs, validation, repair, assembly and the YouTube link (all mocked)."""
import json

from pipeline import lab_articles as la

FACTS = [
    {"claim": "The Eiffel Tower is 330 metres tall.", "source_name": "Britannica", "source_url": "https://www.britannica.com/topic/Eiffel-Tower"},
    {"claim": "It opened in 1889 for the World's Fair.", "source_name": "Wikipedia: Eiffel Tower", "source_url": "https://en.wikipedia.org/wiki/Eiffel_Tower"},
    {"claim": "About 7 million people visit it each year.", "source_name": "Wikipedia: Eiffel Tower", "source_url": "https://en.wikipedia.org/wiki/Eiffel_Tower"},
]
INP = {"style": "explain", "topic": "Eiffel Tower", "title": "The Eiffel Tower in 3 numbers", "description": "", "facts": FACTS, "narration": []}


def para(n, extra=""):
    return " ".join(["word"] * n) + extra


def good_article():
    return {"title": "How Tall the Eiffel Tower Really Is", "slug": "eiffel-tower-height-explained",
            "meta_description": "The Eiffel Tower stands 330 metres tall and opened in 1889.",
            "excerpt": "A short look at the tower's height and its 1889 opening.",
            "intro": para(70, " It is 330 metres tall, says [Britannica](https://www.britannica.com/topic/Eiffel-Tower)."),
            "sections": [{"heading": "The Height", "body": para(100)},
                         {"heading": "The Opening", "body": para(100, " It opened in 1889 ([Wikipedia](https://en.wikipedia.org/wiki/Eiffel_Tower)).")}],
            "closing": para(40)}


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


def test_good_article_passes():
    assert la.validation_errors(good_article(), INP, "worldinnumbers") == []


def test_new_numbers_links_and_length_are_rejected():
    art = good_article()
    art["closing"] = para(40, " Building it cost 7,800,000 francs, see [x](https://example.com/a).")
    errs = " ".join(la.validation_errors(art, INP, "worldinnumbers"))
    assert "7800000" in errs and "example.com" in errs
    art = good_article()
    art["sections"] = art["sections"][:1]
    art["sections"][0]["body"] = "short"
    errs = " ".join(la.validation_errors(art, INP, "worldinnumbers"))
    assert "total words" in errs and "2-4 sections" in errs


def test_islam_rules():
    art = good_article()
    art["closing"] = para(38, " This is halal for Sunni Muslims.")
    errs = " ".join(la.validation_errors(art, INP, "islamheritage"))
    assert "halal" in errs and "sunni" in errs
    assert la.validation_errors(art, INP, "worldinnumbers") == []


def test_dashes_are_fixed_in_code():
    art = la.fix_dashes({"a": "Paris — France", "b": ["1889–1890"]})
    assert art == {"a": "Paris, France", "b": ["1889-1890"]}


def test_repair_once_then_give_up():
    bad = good_article()
    bad["closing"] = "too short"
    cli = Cli([bad, good_article()])
    art, errs = la.generate(cli, la.Channel("worldinnumbers"), INP, "cid")
    assert art and not errs and len(cli.calls) == 2
    assert "Fix ALL" in cli.calls[1][1] and cli.calls[0][2]["thinking"] == {"type": "disabled"}
    cli = Cli([bad, bad])
    art, errs = la.generate(cli, la.Channel("worldinnumbers"), INP, "cid")
    assert art is None and errs


def test_inputs_from_explain_and_chant_data():
    explain = {"title": "T", "topic": "x", "description": "Short text.\n\nSources:\n- a", "facts": FACTS,
               "beats": [{"say": "Hello."}], "quran": {"ref": "Surah 96:1", "text": "Read in the name of your Lord."}}
    got = la.input_from_data(explain, "explain")
    assert got["description"] == "Short text." and got["narration"] == ["Hello."]
    assert got["facts"][-1]["source_url"] == "https://quran.com/96/1"
    chant = {"word": "fish", "title": "Fish in 5", "languages": [{"name": "French", "native": "poisson", "guide": "pwa-SON"}]}
    got = la.input_from_data(chant, "chant")
    assert got["facts"][0]["claim"].startswith("French: poisson") and "wiktionary.org/wiki/fish" in got["facts"][0]["source_url"]


def test_assemble_adds_embed_sources_and_channel_links():
    body = la.assemble(good_article(), INP, la.Channel("islamheritage"))
    assert "{{YOUTUBE}}" in body and "## Sources" in body and body.count("en.wikipedia.org/wiki/Eiffel_Tower") >= 2
    assert "/c/islamheritage" in body and "qualified local scholar" in body


def test_write_one_saves_and_links(monkeypatch):
    db = FakeDB()
    row = {"id": "worldinnumbers-2026-12-06-lab-eiffel", "channel": "worldinnumbers", "title": "T",
           "qa_notes": json.dumps({"lab": {"article_input": INP}})}
    db.tables["content"].append(row)
    db.tables["publications"].append({"content_id": row["id"], "platform": "youtube", "platform_id": "abcdefghijk",
                                      "status": "live", "privacy": "public"})
    monkeypatch.setattr("pipeline.article.ping_indexnow", lambda slug: None)
    assert la.write_one(db, row, cli=Cli([good_article()])) == "saved"
    saved = db.one("articles", {"id": row["id"]})
    assert saved["slug"] == "eiffel-tower-height-explained" and saved["youtube_id"] == "abcdefghijk"
    assert len(saved["slug"]) <= 60 and saved["published_at"]
    # A second Short with the same slug gets a suffix.
    assert la.unique_slug(db, "eiffel-tower-height-explained", "x") == "eiffel-tower-height-explained-2"


def test_write_one_skips_private_or_inputless():
    db = FakeDB()
    row = {"id": "x-lab-y", "channel": "worldinnumbers", "qa_notes": None}
    assert la.write_one(db, row, cli=Cli([])) == "no_input"
    row["qa_notes"] = {"lab": {"article_input": INP}}
    db.tables["publications"].append({"content_id": "x-lab-y", "platform": "youtube", "platform_id": "v",
                                      "status": "live", "privacy": "unlisted"})
    assert la.write_one(db, row, cli=Cli([])) == "not_public"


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
    assert body["snippet"]["description"].endswith("Read the article: https://hub.ammaad.online/a/my-story")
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
    monkeypatch.setattr(la, "add_youtube_link", lambda db, cid: "linked")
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
