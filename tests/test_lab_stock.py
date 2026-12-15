"""Stock of checked lab Shorts on Google Drive (owner 2026-12-15): bank, need, use, expiry, guards. Drive and Supabase
are in-memory fakes; nothing reads .env or touches the network."""
import hashlib
import json
import re
import sys
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lab_stock as S  # noqa: E402

NOW = datetime(2026, 12, 15, 22, 30, tzinfo=timezone.utc)


class Query:
    def __init__(self, db, table):
        self.db, self.table, self.f, self.up = db, table, [], None

    def select(self, *_): return self
    def limit(self, *_): return self
    def eq(self, k, v): self.f.append(lambda r: r.get(k) == v); return self

    def like(self, k, pat):
        rx = re.compile("^" + re.escape(pat.replace("\\_", "_")).replace("%", ".*") + "$")
        self.f.append(lambda r: bool(rx.match(str(r.get(k))))); return self

    def upsert(self, row, **_): self.up = row; return self

    def execute(self):
        if self.up:
            self.db["settings"][self.up["key"]] = json.loads(json.dumps(self.up["value"]))
            return Namespace(data=[])
        rows = ([{"key": k, "value": v} for k, v in self.db["settings"].items()] if self.table == "settings"
                else self.db[self.table])
        return Namespace(data=[r for r in rows if all(f(r) for f in self.f)])


class FakeDrive:
    def __init__(self):
        self.files, self.folders, self.deleted, self.n = {}, {}, [], 0

    def folder(self, name, parent=None):
        return self.folders.setdefault((name, parent), f"folder-{len(self.folders)}")

    def upload(self, path, parent):
        self.n += 1
        fid = f"file-{self.n}"
        self.files[fid] = Path(path).read_bytes()
        return fid

    def download(self, file_id, target, checksum):
        data = self.files[file_id]
        if hashlib.sha256(data).hexdigest() != checksum:
            raise RuntimeError("Drive download checksum mismatch")
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_bytes(data)
        return Path(target)

    def delete_folder(self, folder_id):
        self.deleted.append(folder_id)


@pytest.fixture
def env(monkeypatch, tmp_path):
    d = {"settings": {"lab_stock_enabled": True}, "publications": [], "hold": False, "now": NOW}
    sb = Namespace(table=lambda t: Query(d, t))
    dv = FakeDrive()
    monkeypatch.setattr(S, "client", lambda: sb)
    monkeypatch.setattr(S, "drive", lambda: dv)
    monkeypatch.setattr(S, "_now", lambda: d["now"])
    monkeypatch.setattr(S, "hold_on", lambda: d["hold"])
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setenv("GITHUB_ENV", str(tmp_path / "env"))
    (tmp_path / "out").write_text("")
    (tmp_path / "env").write_text("")
    monkeypatch.chdir(tmp_path)
    d.update(sb=sb, drive=dv, tmp=tmp_path)
    return d


def outputs(d):
    return dict(x.split("=", 1) for x in (d["tmp"] / "out").read_text().splitlines() if x)


def make(d, rid, *, passed=True, style="explain", topic="Why Bees Dance", **extra):
    lab = d["tmp"] / "lab-src" / "lab"
    out = lab / "out" / f"{style}-{rid}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "final.mp4").write_bytes(b"video-" + rid.encode())
    (out / "sheet.jpg").write_bytes(b"jpg")
    (out / "result.json").write_text(json.dumps({"pass": passed, "judge": {"score": 81, "blocking": []}}))
    (lab / style).mkdir(parents=True, exist_ok=True)
    (lab / style / f"{rid}.json").write_text(json.dumps({"title": f"{topic}?", "topic": topic, "description": "d",
                                                         "hashtags": ["#bees"], "facts": [
                                                             {"claim": "c", "source_name": "s", "source_url": "u"}],
                                                         **extra}))


def bank(d, ch, rid, review="0", style="explain"):
    S.cmd_bank(Namespace(channel=ch, style=style, rid=rid, run=rid.split("-")[-1], review=review,
                         lab=str(d["tmp"] / "lab-src" / "lab"), stage=str(d["tmp"] / "stage")))


def use(d, ch, any_time=False, check=False):
    (d["tmp"] / "out").write_text("")
    S.cmd_use(Namespace(channel=ch, out=str(d["tmp"] / "stock"), any_time=any_time, check=check))
    return outputs(d)


def items(d, ch):
    return d["settings"].get(f"lab_stock_{ch}", {}).get("items", [])


def test_bank_writes_manifest_files_and_index(env):
    make(env, "hiddenpowers-101")
    bank(env, "hiddenpowers", "hiddenpowers-101")
    [it] = items(env, "hiddenpowers")
    assert it["status"] == "ready" and it["slug"] == "why-bees-dance" and it["score"] == 81
    assert it["fresh_until"] == (NOW + timedelta(days=30)).isoformat()
    manifest = json.loads(env["drive"].files[it["manifest_id"]])
    assert set(manifest["files"]) == {"final.mp4", "data.json", "result.json", "sheet.jpg"}
    for f in manifest["files"].values():
        assert hashlib.sha256(env["drive"].files[f["id"]]).hexdigest() == f["sha256"]
    assert hashlib.sha256(env["drive"].files[it["manifest_id"]]).hexdigest() == it["manifest_sha256"]
    assert ("Faceless Stock", None) in env["drive"].folders
    assert outputs(env)["banked"] == "1"


def test_bank_keeps_engine_fresh_until(env):
    make(env, "worldinnumbers-7", fresh_until="2026-12-20T00:00:00+00:00")
    bank(env, "worldinnumbers", "worldinnumbers-7")
    assert items(env, "worldinnumbers")[0]["fresh_until"] == "2026-12-20T00:00:00+00:00"


def test_bank_refuses_a_failed_short(env):
    make(env, "hiddenpowers-102", passed=False)
    with pytest.raises(SystemExit):
        bank(env, "hiddenpowers", "hiddenpowers-102")
    assert items(env, "hiddenpowers") == [] and env["drive"].files == {}


def test_use_posts_oldest_ready_and_verifies(env):
    for rid, topic in (("islamheritage-1", "Old Topic"), ("islamheritage-2", "New Topic")):
        make(env, rid, topic=topic)
        bank(env, "islamheritage", rid, review="10")
        env["now"] += timedelta(minutes=1)
    out = use(env, "islamheritage")
    assert out == {"found": "1", "id": "islamheritage-1"}
    args = json.loads((env["tmp"] / "stock" / "publish_args.json").read_text())["args"]
    assert args == ["--channel", "islamheritage", "--video", "final.mp4", "--data", "lab/explain/islamheritage-1.json",
                    "--result", "result.json", "--review-first", "10"]
    assert (env["tmp"] / "stock" / "final.mp4").read_bytes() == b"video-islamheritage-1"
    assert (env["tmp"] / "stock" / "lab" / "explain" / "islamheritage-1.json").exists()
    st = {i["id"]: i["status"] for i in items(env, "islamheritage")}
    assert st == {"islamheritage-1": "posting", "islamheritage-2": "ready"}
    S.cmd_mark(Namespace(channel="islamheritage", id="islamheritage-1", status="used", note=None))
    assert {i["id"]: i["status"] for i in items(env, "islamheritage")}["islamheritage-1"] == "used"
    assert "claim" not in items(env, "islamheritage")[0]


def test_check_only_claims_nothing(env):
    make(env, "pets-1", style="toon")
    bank(env, "pets", "pets-1", style="toon")
    assert use(env, "pets", check=True)["found"] == "1"
    assert items(env, "pets")[0]["status"] == "ready"


@pytest.mark.parametrize("case", ["disabled", "paused", "hold", "early", "posted"])
def test_use_guards(env, case):
    make(env, "aishift-1")
    bank(env, "aishift", "aishift-1")
    if case == "disabled":
        env["settings"]["lab_stock_enabled"] = False
    elif case == "paused":
        env["settings"]["lab_paused"] = True
    elif case == "hold":
        env["hold"] = True
    elif case == "early":
        env["now"] = NOW.replace(hour=15)
    else:
        env["publications"].append({"content_id": "aishift-2026-12-15-lab-something", "platform": "youtube", "status": "live"})
    assert use(env, "aishift") == {}
    assert items(env, "aishift")[0]["status"] == "ready"


def test_any_time_skips_only_the_hour_window(env):
    env["now"] = NOW.replace(hour=9)
    make(env, "leomia-1", style="toon")
    bank(env, "leomia", "leomia-1", style="toon")
    assert use(env, "leomia", any_time=True)["found"] == "1"


def test_expired_and_recent_topics_are_skipped(env):
    make(env, "escapevelocity-1", topic="Voyager Golden Record")
    bank(env, "escapevelocity", "escapevelocity-1")
    env["now"] += timedelta(days=1)
    make(env, "escapevelocity-2", topic="Mars Moons")
    bank(env, "escapevelocity", "escapevelocity-2")            # topic posted 5 days ago
    make(env, "escapevelocity-3", topic="Saturn Rings")
    env["now"] += timedelta(minutes=1)
    bank(env, "escapevelocity", "escapevelocity-3")
    env["now"] = NOW + timedelta(days=30, hours=1)   # -1 is past its 30 days, -2/-3 are not
    env["publications"].append({"content_id": f"escapevelocity-{(env['now'] - timedelta(days=5)):%Y-%m-%d}-lab-mars-moons",
                                "platform": "youtube", "status": "live"})
    assert use(env, "escapevelocity")["id"] == "escapevelocity-3"
    st = {i["id"]: i["status"] for i in items(env, "escapevelocity")}
    assert st == {"escapevelocity-1": "expired", "escapevelocity-2": "ready", "escapevelocity-3": "posting"}


def test_checksum_mismatch_puts_the_item_back(env):
    make(env, "tentongues-1", style="chant")
    bank(env, "tentongues", "tentongues-1", style="chant")
    manifest = json.loads(env["drive"].files[items(env, "tentongues")[0]["manifest_id"]])
    env["drive"].files[manifest["files"]["final.mp4"]["id"]] = b"tampered"
    with pytest.raises(RuntimeError):
        use(env, "tentongues")
    it = items(env, "tentongues")[0]
    assert it["status"] == "ready" and "download failed" in it["note"]


def test_need_target_cap_and_enable(env):
    env["settings"]["lab_stock_target"] = {"hiddenpowers": 1, "default": 3}
    env["settings"]["lab_stock_fill_max_per_day"] = 2
    sb = env["sb"]
    assert S.need(sb, "hiddenpowers", manual=False)[0] is True
    make(env, "hiddenpowers-1")
    bank(env, "hiddenpowers", "hiddenpowers-1")
    ok, why = S.need(sb, "hiddenpowers", manual=False)
    assert not ok and "full" in why
    assert S.need(sb, "pets", manual=False)[0] and S.need(sb, "pets", manual=False)[0]
    ok, why = S.need(sb, "pets", manual=False)
    assert not ok and "attempts" in why
    assert S.need(sb, "leomia", manual=False, count=False)[0] and "fills" not in env["settings"].get("lab_stock_leomia", {})
    env["settings"]["lab_stock_enabled"] = False
    assert not S.need(sb, "aishift", manual=False)[0]
    assert S.need(sb, "aishift", manual=True)[0]
    env["hold"] = True
    assert not S.need(sb, "aishift", manual=True)[0]


def test_cmd_need_and_plan_outputs(env):
    S.cmd_need(Namespace(channel="worldinnumbers", manual=True))
    assert "SKIP_CHANNEL" not in (env["tmp"] / "env").read_text()
    env["settings"]["lab_paused"] = True
    S.cmd_need(Namespace(channel="worldinnumbers", manual=True))
    assert "SKIP_CHANNEL=1" in (env["tmp"] / "env").read_text()
    env["settings"]["lab_paused"] = False
    S.cmd_plan(Namespace(channels="pets", manual=False))
    assert outputs(env) == {"shorts": "", "new": "1"}


def test_expire_prune_deletes_used_and_expired_folders(env):
    make(env, "hiddenpowers-1")
    bank(env, "hiddenpowers", "hiddenpowers-1")
    S.mark(env["sb"], "hiddenpowers", "hiddenpowers-1", "used")
    S.cmd_expire(Namespace(channel="hiddenpowers", prune=True))
    assert env["drive"].deleted == [items(env, "hiddenpowers")[0]["drive_folder_id"]]
    S.cmd_expire(Namespace(channel="hiddenpowers", prune=True))
    assert len(env["drive"].deleted) == 1
    assert S.status_line(env["sb"]).startswith("stock (on): tentongues 0/3")


def _wf(name):
    import yaml
    return yaml.safe_load((ROOT / ".github/workflows" / name).read_text())


def _steps(wf, job):
    return {s.get("name", s.get("uses", "")): s for s in wf["jobs"][job]["steps"]}


def test_fill_runs_never_post():
    ds = _steps(_wf("daily-shorts.yml"), "short")
    assert "!inputs.stock" in ds["Post publicly"]["if"]
    assert "!inputs.stock" in ds["Hold for owner review (hold mode)"]["if"]
    bank = ds["Bank to stock (Google Drive; never posted here)"]
    assert "inputs.stock" in bank["if"] and "env.LAB_HOLD != '1'" in bank["if"] and "lab_stock.py bank" in bank["run"]
    assert "!inputs.stock" in _wf("daily-shorts.yml")["jobs"]["retry"]["if"]
    assert "-stock" in _wf("daily-shorts.yml")["concurrency"]["group"]
    nc = _steps(_wf("daily-new-channels.yml"), "short")
    assert "!inputs.stock" in nc["Post publicly"]["if"]
    assert "lab_stock.py need" in nc["Already posted today? Paused? Budget?"]["run"]
    assert "-stock" in _wf("daily-new-channels.yml")["concurrency"]["group"]
    fill = _wf("stock-fill.yml")
    assert "publish_lab_short" not in json.dumps(fill)
    assert "stock=true" in json.dumps(fill)


def test_stock_post_marks_and_publishes_only_claimed_items():
    post = _steps(_wf("stock-post.yml"), "post")
    assert post["Post (normal publish step)"]["if"] == "steps.use.outputs.found == '1'"
    assert "publish_lab_short.py" in post["Post (normal publish step)"]["run"]
    assert "--check" in post["Anything to post? (enabled, not paused, not hold mode, nothing posted today, usable stock)"]["run"]
    keys = {m["channel"] for m in _wf("stock-post.yml")["jobs"]["post"]["strategy"]["matrix"]["include"]}
    assert keys == set(S.CHANNELS)
