"""Free retries of the daily lab Shorts (owner 2026-12-14): 5 a day per channel, pass mark 70 only for retries 4 and 5;
the Claude fact check and final judge stay on every retry, paid from the day's share."""
import json
import sys
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lab_budget  # noqa: E402
import lab_hold  # noqa: E402
import lab_retry as R  # noqa: E402

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


class Query:
    def __init__(self, db, table):
        self.db, self.table, self.f, self.up, self.ins = db, table, [], None, None

    def select(self, *_): return self
    def limit(self, *_): return self
    def range(self, a, b): self.f.append(lambda r, a=a: a == 0); return self
    def eq(self, k, v): self.f.append(lambda r: r.get(k) == v); return self
    def gte(self, k, v): self.f.append(lambda r: r.get(k) >= v); return self

    def like(self, k, pat):
        import re
        rx = re.compile("^" + re.escape(pat.replace("\\_", "_")).replace("%", ".*") + "$")
        self.f.append(lambda r: bool(rx.match(str(r.get(k))))); return self

    def upsert(self, row, **_): self.up = row; return self
    def insert(self, rows): self.ins = rows; return self

    def execute(self):
        if self.up:
            self.db["settings"][self.up["key"]] = json.loads(json.dumps(self.up["value"]))
            return Namespace(data=[])
        if self.ins:
            self.db[self.table] += self.ins
            return Namespace(data=[])
        rows = ([{"key": k, "value": v} for k, v in self.db["settings"].items()] if self.table == "settings" else self.db[self.table])
        return Namespace(data=[r for r in rows if all(f(r) for f in self.f)])


@pytest.fixture
def db(monkeypatch, tmp_path):
    d = {"settings": {}, "publications": [], "costs": []}
    sb = Namespace(table=lambda t: Query(d, t))
    for m in (R, lab_budget, lab_hold):
        monkeypatch.setattr(m, "client", lambda: sb)
    monkeypatch.setattr(R, "_now", lambda: d.get("now", NOW))
    monkeypatch.setattr(lab_budget, "_now", lambda: d.get("now", NOW))
    d["out"], d["env"] = tmp_path / "out", tmp_path / "env"
    monkeypatch.setenv("GITHUB_OUTPUT", str(d["out"]))
    monkeypatch.setenv("GITHUB_ENV", str(d["env"]))
    return d


def nxt(d, backfill=False):
    d["out"].write_text("")
    R.cmd_next(Namespace(backfill=backfill))
    return dict(x.split("=", 1) for x in d["out"].read_text().splitlines())


def start(d, rid):
    d["env"].write_text("")
    return R.cmd_start(Namespace(id=rid)), d["env"].read_text()


def fail(tmp_path, ch, run, **res):
    p = tmp_path / f"{ch}{run}.json"
    p.write_text(json.dumps({"pass": False, "judge": {"score": 72, "blocking": [], "notes": "thin visuals"}, "topic": "T", **res}))
    R.cmd_fail(Namespace(channel=ch, style="explain", result=p, run=run, no_queue=False))


def live(d, ch, at=NOW):
    d["publications"].append({"content_id": f"{ch}-2026-12-14-lab-x", "platform": "youtube", "status": "live", "published_at": at.isoformat()})


def test_five_retries_with_70_on_the_last_two(db, tmp_path):
    fail(tmp_path, "hiddenpowers", "1")
    marks, topics = [], []
    for _ in range(5):
        o = nxt(db)
        topics.append(o["topic"])
        code, env = start(db, o["retry_id"])
        assert code == 0
        marks.append(env.strip())
        R.cmd_done(Namespace(id=o["retry_id"], passed=False))
    assert marks == ["LAB_PASS_SCORE=75"] * 3 + ["LAB_PASS_SCORE=70"] * 2
    assert topics == ["T", "", "", "", ""]
    assert nxt(db) == {} and nxt(db, backfill=True).get("channel") != "hiddenpowers"
    db["now"] = NOW + timedelta(days=1)      # a new day starts at 75 again
    db["settings"][R.QUEUE] = []
    for ch in R.EXPLAIN:
        if ch != "hiddenpowers":
            live(db, ch, db["now"])
    o = nxt(db, backfill=True)
    assert o["channel"] == "hiddenpowers" and "75" in start(db, o["retry_id"])[1]


def test_pass_stops_and_posted_channel_leaves_the_queue(db, tmp_path):
    fail(tmp_path, "hiddenpowers", "1")
    o = nxt(db)
    start(db, o["retry_id"])
    R.cmd_done(Namespace(id=o["retry_id"], passed=True))
    assert db["settings"][R.QUEUE] == [] and nxt(db) == {}
    fail(tmp_path, "worldinnumbers", "2")
    o = nxt(db)
    live(db, "worldinnumbers")               # posted by hand meanwhile
    assert start(db, o["retry_id"])[0] == 3 and db["settings"][R.QUEUE] == []


def test_one_in_flight_and_fair_order(db, tmp_path):
    fail(tmp_path, "hiddenpowers", "1")
    db["now"] = NOW + timedelta(minutes=1)
    fail(tmp_path, "worldinnumbers", "2")
    a = nxt(db)
    assert a["channel"] == "hiddenpowers" and nxt(db) == {}      # second slot while one is dispatched: nothing
    start(db, a["retry_id"])
    assert nxt(db) == {}
    R.cmd_done(Namespace(id=a["retry_id"], passed=False))
    assert nxt(db)["channel"] == "worldinnumbers"                # fewest tries first


def test_crashing_runs_cannot_loop(db, tmp_path):
    fail(tmp_path, "hiddenpowers", "1")
    n = 0
    for i in range(12):                      # dispatched but never claimed or closed
        db["now"] = NOW.replace(hour=0) + timedelta(hours=1, minutes=i)
        n += bool(nxt(db))
        for e in db["settings"][R.QUEUE]:
            e["started"] = (db["now"] - timedelta(hours=4)).isoformat()
    assert n == 5


def test_backfill_only_empty_channels_and_kill_switches(db):
    for ch in R.EXPLAIN[1:]:
        live(db, ch)
    assert nxt(db) == {}
    assert nxt(db, backfill=True)["channel"] == R.EXPLAIN[0]
    db["settings"][R.QUEUE] = []
    for k, v in (("lab_paused", True), ("lab_free_retries_enabled", False)):
        db["settings"][k] = v
        assert nxt(db, backfill=True) == {}
        del db["settings"][k]


def test_blog_articles_and_free_retries_do_not_use_up_the_daily_short(db, monkeypatch, tmp_path):
    at = NOW.isoformat()
    db["costs"] = [{"at": at, "step": "lab_article", "channel": "worldinnumbers", "usd": 0},
                   {"at": at, "step": "lab_article_check", "channel": "worldinnumbers", "usd": 0}]
    sb = lab_budget.client()
    assert lab_budget.channel_runs_today(sb, "worldinnumbers", NOW) == 0
    c = tmp_path / "costs.json"
    c.write_text(json.dumps([{"step": "judge", "provider": "lunaroute", "model": "m", "usd": 0}]))
    lab_budget.log_costs("worldinnumbers", c, None, free=True)
    assert db["costs"][-1]["step"] == "labfree_judge" and lab_budget.channel_runs_today(sb, "worldinnumbers", NOW) == 0
    # the retry's paid Claude checks count in the day's spend, not as the channel's Short of the day
    c.write_text(json.dumps([{"step": "judge", "provider": "anthropic", "model": "claude-opus-5-5", "usd": 0.03}]))
    lab_budget.log_costs("worldinnumbers", c, None, free=True)
    assert db["costs"][-1]["step"] == "lab_gate_judge" and lab_budget.channel_runs_today(sb, "worldinnumbers", NOW) == 0
    assert lab_budget.day_spend(sb, NOW) == pytest.approx(0.03)
    lab_budget.log_costs("worldinnumbers", c, None)
    assert lab_budget.channel_runs_today(sb, "worldinnumbers", NOW) == 1


def test_stock_fill_checks_do_not_eat_todays_live_share(db, tmp_path):
    """16 Dec: the 03:00 stock fill's Claude checks (1.50 USD) counted in the day's share, so the live rounds
    skipped Hidden Powers all day. Stock is paid from the month's unspent money only."""
    sb = lab_budget.client()
    c = tmp_path / "costs.json"
    c.write_text(json.dumps([{"step": "judge", "provider": "anthropic", "model": "claude-opus-5-5", "usd": 0.03},
                             {"step": "facts", "provider": "lunaroute", "model": "m", "usd": 0}]))
    lab_budget.log_costs("hiddenpowers", c, None, stock=True)
    assert [r["step"] for r in db["costs"][-2:]] == ["lab_stock_judge", "labfree_facts"]
    assert lab_budget.day_spend(sb, NOW) == 0
    assert lab_budget.month_spend(sb, NOW) == pytest.approx(0.03)
    assert lab_budget.channel_runs_today(sb, "hiddenpowers", NOW) == 0


def test_retries_keep_the_claude_gates_and_wait_for_budget(db, tmp_path):
    db["settings"]["shorts_budget_usd"] = 75                       # 2.42 a day in December, 0.6 kept for Ten Tongues
    db["settings"]["lab_new_reserve_usd"] = 0                       # new-channel reserve tested in test_new_channels
    fail(tmp_path, "hiddenpowers", "1")
    db["costs"] = [{"at": NOW.isoformat(), "step": "lab_judge", "channel": "x", "usd": 1.75}]
    assert nxt(db) == {}                                           # 0.07 left: not enough for the Claude checks
    assert db["settings"][R.QUEUE][0]["state"] == "queued" and not db["settings"].get(R.ATTEMPTS)
    db["costs"][0]["usd"] = 1.5
    assert nxt(db)["channel"] == "hiddenpowers"
    db["env"].write_text("")
    lab_budget.check("pm", channel="hiddenpowers", free=True)
    assert "SKIP_CHANNEL" not in db["env"].read_text()
    db["costs"][0]["usd"] = 1.8
    lab_budget.check("pm", channel="hiddenpowers", free=True)
    assert "SKIP_CHANNEL=1" in db["env"].read_text()


def test_free_route_posts_and_hold_mode_still_wins(db, monkeypatch):
    monkeypatch.setenv("LAB_HOLD_MODE", "")
    db["env"].write_text("")
    lab_hold.cmd_env("explain", free=True)
    t = db["env"].read_text()
    assert "LAB_FREE=1" in t and "LAB_HOLD=1" not in t and "anthropic" not in t and "LAB_STEP_FACTS=lunaroute:" in t
    for gate in ("JUDGE", "VERIFY"):                               # Claude fact check + final judge keep their routes
        assert f"LAB_STEP_{gate}=" not in t and f"LAB_STEP_MAX_TOKENS_{gate}=" not in t and f"LAB_STEP_RETRIES_{gate}=" not in t
    db["env"].write_text("")
    lab_hold.cmd_env("explain")
    assert db["env"].read_text() == ""
    monkeypatch.setenv("LAB_HOLD_MODE", "true")
    lab_hold.cmd_env("explain", free=True)
    assert "LAB_HOLD=1" in db["env"].read_text() and "LAB_STEP_JUDGE=lunaroute:" in db["env"].read_text()   # hold: all free
