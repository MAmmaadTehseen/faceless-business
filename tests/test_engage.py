"""Comment engine: threads, holds, topic suggestions, retries, budget, Islam Heritage drafts-only. All mocked."""
import pytest

from pipeline import engage, sync
from pipeline.common import Channel
from pipeline.db import DB
from pipeline.publish import meta, youtube


class FakeClaude:
    provider = "anthropic"
    calls = []
    answer = {}

    def __init__(self, db, channel=None):
        self.db, self.channel = db, channel

    def run(self, step, prompt, **kw):
        FakeClaude.calls.append({"step": step, "prompt": prompt, **kw})
        self.db.insert("costs", {"step": "engage", "channel": self.channel.key, "model": "x", "usd": 0.01})
        return {"replies": [{"id": i, "skip": False, "hold": False, "suggested_topic": "", **v}
                            for i, v in FakeClaude.answer.items()]}, 0.01


@pytest.fixture
def env(monkeypatch):
    db = DB()
    FakeClaude.calls, FakeClaude.answer = [], {}
    sent = []
    monkeypatch.setattr(engage, "Claude", FakeClaude)
    monkeypatch.setattr(youtube, "use_channel", lambda ch: None)
    monkeypatch.setattr(meta, "use_channel", lambda ch: None)
    monkeypatch.setattr(youtube, "reply", lambda pid, t: sent.append(("youtube", pid, t)) or "r1")
    monkeypatch.setattr(meta, "ig_reply", lambda pid, t: sent.append(("instagram", pid, t)) or "r2")
    monkeypatch.setattr(meta, "fb_reply", lambda pid, t: sent.append(("facebook", pid, t)) or "r3")
    monkeypatch.setattr(meta, "fb_like", lambda pid: True)
    db.set_setting("auto_reply", {"youtube": True, "instagram": True, "facebook": True})
    return db, sent


def _video(db, channel="escapevelocity", platform="youtube", n=1):
    db.insert("content", {"id": f"{channel}-v{n}", "channel": channel, "kind": "short", "topic": "mars", "title": "Why Mars is red", "status": "published"})
    return db.insert("publications", {"content_id": f"{channel}-v{n}", "platform": platform, "platform_id": f"vid{n}", "status": "live"})["id"]


def _comment(db, pub, pcid, text, platform="youtube", **kw):
    return db.insert("comments", {"publication_id": pub, "platform": platform, "platform_comment_id": pcid, "text": text,
                                  "posted_at": kw.pop("posted_at", "2026-12-04T10:00:00Z"), "reply_status": kw.pop("reply_status", "new"), **kw})["id"]


def _row(db, cid):
    return db.one("comments", {"id": cid})


def test_reply_sent_and_prompt_requires_concrete_thought(env):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Why is it red though?")
    FakeClaude.answer = {cid: {"reply": "Iron oxide dust. It coats almost everything."}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [("youtube", "c1", "Iron oxide dust. It coats almost everything.")]
    assert _row(db, cid)["reply_status"] == "sent"
    p = FakeClaude.calls[0]["prompt"]
    assert "Short. Usually one sentence" in p and "Great question" in p


def test_hardship_is_held_for_owner_even_if_model_misses_it(env):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "I got laid off this week, scary video")
    FakeClaude.answer = {cid: {"reply": "Sorry to hear that. Take care."}}
    engage.engage_channel(db, Channel("escapevelocity"))
    row = _row(db, cid)
    assert sent == [] and row["reply_status"] == "drafted" and row["flagged"] and "hold" in row["flag_reason"]


def test_model_hold_flag_keeps_draft(env):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Can I email you privately?")
    FakeClaude.answer = {cid: {"reply": "Draft.", "hold": True}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and _row(db, cid)["reply_status"] == "drafted"


def test_islam_heritage_never_sends_and_gets_scholar_rules(env):
    db, sent = env
    pub = _video(db, "islamheritage")
    cid = _comment(db, pub, "c1", "Is music haram?")
    FakeClaude.answer = {cid: {"reply": "Please ask a qualified local scholar."}}
    engage.engage_channel(db, Channel("islamheritage"))
    assert sent == [] and _row(db, cid)["reply_status"] == "drafted"
    extra = FakeClaude.calls[0]["system_extra"]
    assert "local scholar" in extra and "sects" in extra and "politics" in extra


def test_topic_suggestion_lab_channel_goes_to_setting(env):
    db, _ = env
    pub = _video(db, "worldinnumbers")
    cid = _comment(db, pub, "c1", "Do one on how many trees are on Earth!")
    FakeClaude.answer = {cid: {"reply": "Great idea, it is on our list. About three trillion, by one estimate.",
                               "suggested_topic": "How many trees are on Earth"}}
    engage.engage_channel(db, Channel("worldinnumbers"))
    items = db.setting("topic_suggestions_worldinnumbers")
    assert [i["topic"] for i in items] == ["How many trees are on Earth"] and items[0]["status"] == "new"


def test_topic_suggestion_long_channel_goes_to_topic_queue(env):
    db, _ = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Please cover Europa's ocean")
    FakeClaude.answer = {cid: {"reply": "Noted. Europa likely hides more water than Earth.", "suggested_topic": "Europa's hidden ocean"}}
    engage.engage_channel(db, Channel("escapevelocity"))
    q = db.select("topic_queue", {"channel": "escapevelocity"})
    assert len(q) == 1 and q[0]["added_by"] == "comment" and q[0]["priority"] == 5


def test_followup_answers_under_root_with_thread_context(env):
    db, sent = env
    pub = _video(db)
    _comment(db, pub, "root1", "Suola.", reply_status="sent", reply_text="Suola is Finnish for salt. Learning it?",
             posted_at="2026-12-01T00:00:00Z")
    cid = _comment(db, pub, "root1.r2", "Opiskelen suomea!")
    FakeClaude.answer = {cid: {"reply": "Hienoa! Finnish has 15 cases."}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [("youtube", "root1", "Hienoa! Finnish has 15 cases.")]
    assert '"thread"' in FakeClaude.calls[0]["prompt"] and "Learning it?" in FakeClaude.calls[0]["prompt"]


def test_thread_stops_after_three_of_our_replies(env):
    db, sent = env
    pub = _video(db)
    _comment(db, pub, "root1", "a", reply_status="sent", reply_text="x")
    _comment(db, pub, "root1.r1", "b", reply_status="sent", reply_text="y")
    _comment(db, pub, "root1.r2", "c", reply_status="sent", reply_text="z")
    cid = _comment(db, pub, "root1.r3", "d")
    FakeClaude.answer = {cid: {"reply": "friendly"}}  # not hostile: a friendly thread ends at three
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and _row(db, cid)["reply_status"] == "skipped"


def test_failed_send_is_retried_at_most_three_times(env, monkeypatch):
    db, _ = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Nice")
    FakeClaude.answer = {cid: {"reply": "Thanks. Mars dust is finer than flour."}}
    tries = []
    monkeypatch.setattr(youtube, "reply", lambda pid, t: tries.append(pid) or (_ for _ in ()).throw(RuntimeError("quota")))
    ch = Channel("escapevelocity")
    for _ in range(5):
        engage.engage_channel(db, ch)
    assert len(tries) == 3 and len(FakeClaude.calls) == 1  # retries reuse the draft, no new model call
    assert _row(db, cid)["reply_status"] == "failed"
    monkeypatch.setattr(youtube, "reply", lambda pid, t: "ok")
    db.set_setting("reply_attempts", {})
    engage.engage_channel(db, ch)
    assert _row(db, cid)["reply_status"] == "sent"


def test_monthly_budget_stops_drafting(env):
    db, sent = env
    pub = _video(db)
    db.set_setting("engage_budget_usd", 0.5)
    db.insert("costs", {"step": "engage", "channel": "escapevelocity", "model": "x", "usd": 0.6})
    cid = _comment(db, pub, "c1", "Hello")
    engage.engage_channel(db, Channel("escapevelocity"))
    assert FakeClaude.calls == [] and _row(db, cid)["reply_status"] == "new"


def test_engage_model_is_the_default_reply_model(env, monkeypatch):
    db, _ = env
    monkeypatch.delenv("LLM_MODEL_REPLY", raising=False)
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)
    seen = []
    orig = FakeClaude.run
    def run(self, *a, **k):
        seen.append(getattr(self, "explicit_model", None))
        return orig(self, *a, **k)
    monkeypatch.setattr(FakeClaude, "run", run)
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Hi")
    FakeClaude.answer = {cid: {"reply": "Hello. Mars has the tallest volcano."}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert seen == [engage.ENGAGE_MODEL] == ["claude-opus-5-5"]


def test_sync_stores_followups_only_in_our_threads():
    db = DB()
    pub = {"id": 1}
    comments = [
        {"platform_comment_id": "own", "text": "Full video: ...", "is_own": True},
        {"platform_comment_id": "own.v1", "text": "thanks for the link", "is_own": False},
        {"platform_comment_id": "top", "text": "great", "is_own": False},
        {"platform_comment_id": "top.v2", "text": "viewer to viewer", "is_own": False},
        {"platform_comment_id": "top2", "text": "q", "is_own": False},
        {"platform_comment_id": "top2.me", "text": "our answer", "is_own": True},
        {"platform_comment_id": "top2.v3", "text": "follow-up", "is_own": False},
    ]
    sync.store_comments(db, pub, "youtube", comments)
    stored = {r["platform_comment_id"] for r in db.select("comments")}
    assert stored == {"own.v1", "top", "top2", "top2.v3"}


def test_meta_reply_raises_on_api_error(monkeypatch):
    class R:
        def json(self):
            return {"error": {"message": "bad token"}}
    monkeypatch.setattr(meta.requests, "post", lambda *a, **k: R())
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setattr(meta, "_tok", lambda: "t")
    with pytest.raises(RuntimeError):
        meta.ig_reply("1", "x")
    with pytest.raises(RuntimeError):
        meta.fb_reply("1", "x")


def test_ig_and_fb_comments_flatten_replies(monkeypatch):
    monkeypatch.setattr(meta, "_current", Channel("escapevelocity"))
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "999")
    monkeypatch.setenv("META_PAGE_ID_ESCAPEVELOCITY", "555")
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")
    monkeypatch.setattr(meta, "_tok", lambda: "t")

    class R:
        def __init__(self, d): self.d = d
        def json(self): return self.d
    ig = {"data": [{"id": "1", "text": "hi", "username": "v", "replies": {"data": [
        {"id": "2", "text": "ours", "from": {"id": "999"}}, {"id": "3", "text": "more", "username": "v"}]}}]}
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: R(ig))
    got = meta.ig_comments("m")
    assert [(c["platform_comment_id"], c["is_own"]) for c in got] == [("1", False), ("1.2", True), ("1.3", False)]
    fb = {"data": [{"id": "a", "message": "hi", "from": {"id": "7"}, "comments": {"data": [{"id": "b", "message": "x", "from": {"id": "555"}}]}}]}
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: R(fb))
    got = meta.fb_comments("v")
    assert [(c["platform_comment_id"], c["is_own"]) for c in got] == [("a", False), ("a.b", True)]


def test_owner_approved_reply_is_sent_even_on_islam_heritage(env):
    db, sent = env
    pub = _video(db, "islamheritage")
    cid = _comment(db, pub, "root9.r1", "Jazakallah", reply_status="approved", draft_reply="Wa iyyakum. Thank you for watching.")
    engage.engage_channel(db, Channel("islamheritage"), draft=False)
    row = _row(db, cid)
    assert sent == [("youtube", "root9", "Wa iyyakum. Thank you for watching.")] and FakeClaude.calls == []
    assert row["reply_status"] == "sent" and row["reply_text"] == "Wa iyyakum. Thank you for watching."


def test_approved_reply_retries_then_fails_and_is_never_redrafted(env, monkeypatch):
    db, _ = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "Hi", reply_status="approved", draft_reply="Edited by owner.")
    tries = []
    monkeypatch.setattr(youtube, "reply", lambda pid, t: tries.append(t) or (_ for _ in ()).throw(RuntimeError("down")))
    ch = Channel("escapevelocity")
    engage.engage_channel(db, ch)
    assert _row(db, cid)["reply_status"] == "approved" and FakeClaude.calls == []
    engage.engage_channel(db, ch); engage.engage_channel(db, ch); engage.engage_channel(db, ch)
    assert len(tries) == 3 and _row(db, cid)["reply_status"] == "failed"
    assert _row(db, cid)["draft_reply"] == "Edited by owner." and FakeClaude.calls == []


def test_humanize_strips_ai_tells():
    h = engage.humanize
    assert h("Great question! Mars is red because of rust \u2014 iron oxide dust.", "youtube") == "Mars is red because of rust, iron oxide dust."
    assert h("Thanks for watching! One. Two. Three.", "instagram") == "One. Two."
    assert h("Haha yes \U0001F604", "youtube") == "Haha yes"
    assert h("Haha yes \U0001F604", "instagram") == "Haha yes \U0001F604"


def test_facebook_ignores_daily_cap_and_drafts_past_comment_budget(env):
    db, sent = env
    yt_pub = _video(db, n=1)
    fb_pub = _video(db, platform="facebook", n=2)
    db.set_setting("max_replies_per_day", 0)
    db.insert("costs", {"step": "engage", "channel": "escapevelocity", "model": "x", "usd": 7.5})  # past the $7 mark
    y = _comment(db, yt_pub, "y1", "nice")
    f = _comment(db, fb_pub, "f1", "first!", platform="facebook")
    FakeClaude.answer = {f: {"reply": "Ha, welcome!"}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [("facebook", "f1", "Ha, welcome!")]
    assert _row(db, y)["reply_status"] == "new"            # YouTube waits for next month's budget
    assert '"youtube"' not in FakeClaude.calls[0]["prompt"]
    assert "reply to EVERY comment" in FakeClaude.calls[0]["prompt"]


def test_facebook_stops_at_the_total_comment_budget(env):
    db, sent = env
    fb_pub = _video(db, platform="facebook", n=2)
    db.insert("costs", {"step": "engage", "channel": "escapevelocity", "model": "x", "usd": 10})
    f = _comment(db, fb_pub, "f1", "hi", platform="facebook")
    engage.engage_channel(db, Channel("escapevelocity"))
    assert FakeClaude.calls == [] and _row(db, f)["reply_status"] == "new"


# Hostile-but-harmless comebacks (owner 2026-12-05).
GARBAGE = "The number of people who don't care about your AI garbage"


def test_comeback_sent_once_and_marked(env):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", GARBAGE, author="@sam")
    FakeClaude.answer = {cid: {"reply": "Big number, yet here you are. Mars is still red, by the way.", "hostile": True}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert len(sent) == 1 and _row(db, cid)["flag_reason"] == "roast" and not _row(db, cid).get("flagged")
    assert "Destroy their WORDS and their ACTIONS" in FakeClaude.calls[0]["prompt"]


def test_we_always_get_the_last_word_in_a_roast_thread(env):
    db, sent = env
    pub = _video(db)
    for i in range(4):  # far past MAX_TURNS
        _comment(db, pub, "root1" if i == 0 else f"root1.r{i}", "trash", reply_status="sent",
                 reply_text="burn", flag_reason="roast", reply_sent_at="2026-01-01T00:00:00Z")
    cid = _comment(db, pub, "root1.r9", "you're the trash", posted_at="2026-12-04T11:00:00Z")
    FakeClaude.answer = {cid: {"reply": "Five replies deep in a video you don't care about. Dedication.", "hostile": True}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [("youtube", "root1", "Five replies deep in a video you don't care about. Dedication.")]
    item = [x for x in __import__("json").loads(FakeClaude.calls[0]["prompt"].split("Comments:\n", 1)[1])]
    assert item[0]["roast_thread"] is True and item[0]["thread"]


def test_roast_thread_loop_guard_waits_for_tomorrow(env):
    db, sent = env
    pub = _video(db)
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    for i in range(engage.ROAST_THREAD_DAILY):
        _comment(db, pub, "root1" if i == 0 else f"root1.r{i}", "x", reply_status="sent", reply_text="y",
                 flag_reason="roast", reply_sent_at=now)
    cid = _comment(db, pub, "root1.r99", "again", posted_at="2026-12-04T11:00:00Z")
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and FakeClaude.calls == [] and _row(db, cid)["reply_status"] == "new"


def test_long_friendly_thread_only_answers_if_they_turn_hostile(env):
    db, sent = env
    pub = _video(db)
    for i in range(3):
        _comment(db, pub, "root1" if i == 0 else f"root1.r{i}", "q", reply_status="sent", reply_text="a")
    cid = _comment(db, pub, "root1.r5", "cool thanks", posted_at="2026-12-04T11:00:00Z")
    FakeClaude.answer = {cid: {"reply": "Anytime."}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and _row(db, cid)["reply_status"] == "skipped"


def test_youtube_reply_waits_when_quota_is_full_then_sends(env, monkeypatch):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "nobody cares")
    FakeClaude.answer = {cid: {"reply": "You cared enough to type it.", "hostile": True}}
    monkeypatch.setattr(engage, "reserve", lambda *a, **k: False)
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and _row(db, cid)["reply_status"] == "queued"
    monkeypatch.setattr(engage, "reserve", lambda *a, **k: True)
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [("youtube", "c1", "You cared enough to type it.")] and _row(db, cid)["reply_status"] == "sent"
    assert len(FakeClaude.calls) == 1


def test_roast_prompt_keeps_the_video_out_unless_they_mention_it(env):
    db, _ = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", "nobody cares")
    FakeClaude.answer = {cid: {"reply": "Yet here you are.", "hostile": True}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert "Do NOT bring up the video's topic or facts unless their comment mentions" in FakeClaude.calls[0]["prompt"]


@pytest.mark.parametrize("comment,reply", [
    ("this is garbage, I hope you die", "Mars disagrees."),                 # threat in comment
    ("AI garbage, I lost my job to this", "Mars is still red though."),       # hardship
    ("trash video, check my channel instead", "Nice try."),                   # spam
    ("nobody cares", "You're clueless, but Mars is still red."),              # personal jab in reply
    ("nobody cares", "Damn, tough crowd."),                                   # profanity in reply
])
def test_comeback_guards_skip(env, comment, reply):
    db, sent = env
    pub = _video(db)
    cid = _comment(db, pub, "c1", comment, author="@x")
    FakeClaude.answer = {cid: {"reply": reply, "hostile": True}}
    engage.engage_channel(db, Channel("escapevelocity"))
    assert sent == [] and _row(db, cid)["reply_status"] == "skipped"


def test_no_comebacks_on_islam_heritage(env):
    db, sent = env
    pub = _video(db, channel="islamheritage")
    cid = _comment(db, pub, "c1", "boring history nobody cares about")
    FakeClaude.answer = {cid: {"reply": "And yet you watched to the end!", "hostile": True}}
    engage.engage_channel(db, Channel("islamheritage"))
    p = FakeClaude.calls[0]["prompt"]
    assert "Never sarcasm here" in p and "Destroy their WORDS" not in p
    assert sent == [] and _row(db, cid)["reply_status"] == "skipped"


def test_translations_saved_for_non_english_comment_and_reply(env):
    db, sent = env
    pub = _video(db)
    es = _comment(db, pub, "c1", "¿Cuarentena significa cuarenta? ¡Increíble!")
    en = _comment(db, pub, "c2", "Nice one")
    FakeClaude.answer = {
        es: {"reply": "Sí, viene de cuarenta días.", "comment_en": "Quarantine means forty? Amazing!",
             "reply_en": "Yes, it comes from forty days."},
        en: {"reply": "Thanks!", "comment_en": "", "reply_en": ""},
    }
    engage.engage_channel(db, Channel("escapevelocity"))
    t = db.setting(engage.TRANSLATIONS_KEY)
    assert t == {str(es): {"comment_en": "Quarantine means forty? Amazing!", "reply_en": "Yes, it comes from forty days."}}
    assert "comment_en / reply_en" in FakeClaude.calls[0]["prompt"]


def test_translations_keep_newest(env, monkeypatch):
    db, _ = env
    monkeypatch.setattr(engage, "TRANSLATIONS_KEEP", 2)
    engage.save_translations(db, {1: {"comment_en": "a"}, 2: {"comment_en": "b"}})
    engage.save_translations(db, {3: {"comment_en": "c", "reply_en": ""}})
    assert db.setting(engage.TRANSLATIONS_KEY) == {"2": {"comment_en": "b", "reply_en": None},
                                                    "3": {"comment_en": "c", "reply_en": None}}


def test_ig_reply_listed_twice_is_returned_once_as_ours(monkeypatch):
    monkeypatch.setattr(meta, "_current", Channel("escapevelocity"))
    monkeypatch.setenv("META_IG_USER_ID_ESCAPEVELOCITY", "999")
    monkeypatch.setattr(meta, "_ig_tok", lambda: "t")

    class R:
        def json(self):
            return {"data": [{"id": "2", "text": "ours", "timestamp": "t2", "from": {"id": "999", "username": "me"}, "parent_id": "1"},
                             {"id": "1", "text": "hi", "timestamp": "t1", "from": {"id": "7", "username": "v"},
                              "replies": {"data": [{"id": "2", "text": "ours", "timestamp": "t2"}]}}]}
    monkeypatch.setattr(meta.requests, "get", lambda *a, **k: R())
    assert [(c["platform_comment_id"], c["author"], c["is_own"]) for c in meta.ig_comments("m")] == [("1", "v", False), ("1.2", "me", True)]
