import dataclasses
import datetime as dt
import hashlib
import threading
import types

import numpy as np
import pytest
from test_runner import simple

from lastping import check, runner, validator
from lastping.chain import TooEarly
from lastping.check import verify
from lastping.config import RULES
from lastping.geo import move_km
from lastping.line import in_order
from lastping.locks import BadLock, lock_text, seal
from lastping.record import Record
from lastping.sources import Grid, Reports, SourceNotReady, midnight
from lastping.validator import to_weights

FIRST = dt.date(2027, 1, 2)
N = 80


def when(day, hour):
    return midnight(FIRST) + dt.timedelta(days=day, hours=hour)


class Ocean:
    """80 buoys near the equator that drift about 14 km east a day, each on its own crooked way. Each one is heard every hour, and half an hour after midnight."""

    late = ()

    def __init__(self):
        r = np.random.default_rng(4)
        self.h = np.arange(-160, 24 * 22)
        way = np.cumsum(r.normal([0.6, 0.0], 0.8, (N, len(self.h), 2)), 1)
        self.lat, self.lon = move_km(0.0, r.uniform(-180, 180, (N, 1)), way[..., 0], way[..., 1])

    def reports(self, night):
        if night in self.late:
            raise SourceNotReady(str(night))
        a = (night - FIRST).days * 24 - 23
        k = np.flatnonzero((self.h >= a) & (self.h < a + 24))
        k, late = np.r_[k, k[-1]], np.r_[np.zeros(len(k)), 0.5]
        code = np.repeat([f"{i:04d}" for i in range(N)], len(k))
        t = np.tile(midnight(FIRST).timestamp() + (self.h[k] + late) * 3600.0, N)
        return Reports(code, t, self.lat[:, k].ravel(), self.lon[:, k].ravel())

    def track_reports(self, night, days=6):
        return Reports.join([self.reports(night - dt.timedelta(days=k)) for k in range(days)])

    def grid(self, *a, **k):
        return Grid(np.zeros((2, 10, 10), "f4") + 1, -90, 20, 0, 36, "https://example.org/map", "00")

    wind = current = satellite = grid


class FakeChain:
    def __init__(self, web):
        self.now, self.sent, self.at, self.marks, self.web, self.clock = [], [], [], [], web, when(0, 6.5)
        self.members = {"owner": 0, "alice": 3, "copycat": 4}

    def fetch(self, url):
        if url not in self.web:
            raise BadLock("the server answered 404")
        return self.web[url]

    def locks(self, until, seen=()):
        there = {x["hotkey"]: x for x in sorted(self.now, key=lambda x: x["block"]) if x["locked_at"] < until.timestamp()}
        return [dict(x) for x in there.values() if (x["hotkey"], x["block"]) not in seen]

    def uids(self, block=None):
        return dict(self.members)

    def owner_uid(self, block=None):
        return 0

    def opened(self):
        return 0

    def set_weights(self, w):
        self.sent.append(w)
        self.at.append(self.clock)
        return {"ok": True, "extrinsic": f"{len(self.sent)}-1", "hotkey": "owner"}

    def last_block_before(self, moment):
        return 1

    def last_vote(self, hotkey, block=None):
        """Every vote is a block of its own here."""
        block = len(self.sent) if block is None else block
        return block, self.at[block - 1]

    def weights(self, block=None):
        block = len(self.sent) if block is None else block
        return {0: self.sent[block - 1]} if block else {}

    down, hotkey = False, "owner"

    def publish_fingerprint(self, night, value):
        if self.down:
            return {"ok": False, "note": "no connection", "hotkey": "owner"}
        self.marks.append((self.clock, f"lastping1:{night}:{seal('owner', value)}"))
        return {"ok": True, "extrinsic": f"{len(self.marks)}-1", "hotkey": "owner", "at": self.clock.isoformat()}

    def fingerprint(self, hotkey, before=None):
        """The last thing this hotkey had written before a moment."""
        if before and before > self.clock:
            raise TooEarly(f"the chain has not reached {before:%Y-%m-%d %H:%M} UTC yet")
        return next((text for at, text in reversed(self.marks) if not before or at < before), None) if hotkey == "owner" else None


class Shared(FakeChain):
    """One chain with two validators. `me` is the one whose turn it is."""

    def __init__(self, web):
        super().__init__(web)
        self.members, self.votes, self.me = {"owner": 0, "second": 1, "alice": 3}, [], "owner"

    @property
    def hotkey(self):
        return self.me

    def set_weights(self, w):
        self.votes.append((self.me, w, self.clock))
        return {"ok": True, "extrinsic": f"{len(self.votes)}-1", "hotkey": self.me}

    def publish_fingerprint(self, night, value):
        self.marks.append((self.me, self.clock, f"lastping1:{night}:{seal(self.me, value)}"))
        return {"ok": True, "extrinsic": f"{len(self.marks)}-1", "hotkey": self.me, "at": self.clock.isoformat()}

    def fingerprint(self, hotkey, before=None):
        return next((text for who, at, text in reversed(self.marks) if who == hotkey and (not before or at < before)), None)

    def last_vote(self, hotkey, block=None):
        return next(((k, at) for k, (who, _, at) in reversed(list(enumerate(self.votes, 1))) if who == hotkey and (block is None or k <= block)), (0, None))

    def weights(self, block=None):
        votes = {me: self.last_vote(me, block)[0] for me in dict.fromkeys(who for who, _, _ in self.votes)}
        return {self.members[me]: self.votes[k - 1][1] for me, k in votes.items() if k}


@pytest.fixture
def world(tmp_path, monkeypatch):
    files = tmp_path / "files"
    files.mkdir()
    simple(files / "starter.onnx", (1, 0, 0, 25, 25, 0))
    simple(files / "plain.onnx", (1, 0, 0, 30, 30, 0))
    simple(files / "strong.onnx", (1, 0, 0, 24, 24, 0))
    monkeypatch.setattr(validator, "BASE_FILES", files)
    monkeypatch.setattr(validator, "BASES", ("starter", "plain", "strong"))
    for part in validator, check:
        monkeypatch.setattr(part, "MIN_CASES", 60)
    monkeypatch.setattr(validator, "MAX_PACE", 1000.0)                 # these files are so small that a hiccup counts more than their work
    good = simple(tmp_path / "good.onnx", (1, 5, 0, 24, 24, 0)).read_bytes()
    return Record(tmp_path / "record"), Ocean(), FakeChain({"https://example.org/good": good}), good


def lock(hotkey, body, day, hour, block, url="https://example.org/good"):
    return {"hotkey": hotkey, "text": lock_text(hotkey, hashlib.sha256(body).hexdigest(), url), "block": block, "index": 1,
            "locked_at": when(day, hour).timestamp()}


def quiet(*a):
    pass


def run_once(now, record, sources, chain=None, log=print):
    if chain:
        chain.clock = now
    return validator.run_once(now, record, sources, chain, log)


def snapshot(record):
    return {str(p.relative_to(record.root)): p.read_bytes() for p in record.root.rglob("*")
            if p.is_file() and p.name not in ("line.json", "payments.jsonl")}


def test_many_slow_servers_are_asked_at_the_same_time(world):
    """Otherwise a crowd of them could hold the job for hours."""
    record, ocean, chain, good = world
    crowd, together = threading.Barrier(8, timeout=5), []

    def fetch(url):
        together.append(crowd.wait())
        raise BadLock("too slow")

    chain.fetch, chain.now = fetch, [lock(f"miner{k}", good, -1, 5, k) for k in range(8)]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert sorted(together) == list(range(8)) and {e["note"] for e in record.entries() if e["status"] == "void"} == {"too slow"}


def test_the_whole_story(world):
    """A better file is locked, examined for five nights, paid; its copy is not."""
    record, ocean, chain, good = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    chain.now = [lock("alice", good, 0, 20, 100), lock("copycat", good, 1, 3, 200)]
    states = []
    for day in range(1, 10):
        for hour in (6.5, 18.5):
            line = run_once(when(day, hour), record, ocean, chain, quiet)
        states.append({k[:5]: v["status"] for k, v in line["verdicts"].items() if v["status"] != "base"})
    assert states[:2] == [{"alice": "waiting"}, {"alice": "waiting", "copyc": "waiting"}]       # each from the first midnight after its lock
    assert states[-1] == {"alice": "champion", "copyc": "waiting"} and line["verdicts"]["copycat-200"]["ratio"] == 1
    v = line["verdicts"]["alice-100"]
    assert v["days"] == [str(FIRST + dt.timedelta(days=k)) for k in range(1, 6)]       # nights that began after the lock
    assert v["against"] == "strong" and v["ratio"] < 0.98
    # night 1-5 are complete when the 72 h truth of night 5 is frozen, on day 8 at 06:00
    assert states.index({"alice": "champion", "copyc": "waiting"}) == 7
    share = line["shares"]["alice-100"]
    assert 0 < share < 1 and list(line["shares"]) == ["alice-100"]
    assert line["reached"]["less"] == pytest.approx(1 - v["ratio"], abs=0.01) and line["reached"]["night"] in line["nights"][-3:]
    assert chain.sent[-1] == {3: share, 0: pytest.approx(1 - share)}
    assert chain.sent[0] == {0: 1.0}
    assert len(chain.marks) == 10
    chain.members.pop("copycat")
    for day in range(10, 20):
        line = run_once(when(day, 6.5), record, ocean, chain, quiet)
    asked = lambda day: record.night(FIRST + dt.timedelta(days=day))["answers"]
    assert "alice-100" in asked(12) and "copycat-200" in asked(11) and "copycat-200" not in asked(12)            # every file has ten nights
    v = line["verdicts"]["copycat-200"]
    assert v["status"] == "failed" and v["note"] == "no valid answer for 5 nights, the last on 2027-01-18: the miner has left the subnet"
    assert verify(record, FIRST + dt.timedelta(days=5), ocean, quiet) == []
    assert verify(record, FIRST + dt.timedelta(days=9), ocean, quiet) == []


def test_what_stands_on_the_chain_at_midnight_counts(world, tmp_path):
    """The chain keeps only the newest lock of a hotkey. One validator looks four times a day, the other one comes a day late: same list."""
    record, ocean, chain, good = world
    more = {f"https://example.org/{k}": simple(tmp_path / f"{k}.onnx", (1, k, 0, 24, 24, 0)).read_bytes() for k in (1, 2, 3)}
    chain.web.update(more)
    chain.now = [lock("alice", body, 0, 7 + 6 * k, 100 + k, url) for k, (url, body) in enumerate(more.items())]
    for day, hour in (0, 6.5), (0, 12.5), (0, 18.5), (1, 0.5), (1, 6.5):
        run_once(when(day, hour), record, ocean, chain, quiet)
    late = Record(tmp_path / "late")
    late.write("start.json", {"first_night": str(FIRST)})
    run_once(when(1, 23), late, ocean, chain, quiet)
    for r in record, late:
        assert [(e["key"], e["status"]) for e in r.entries()[3:]] == [("alice-102", "ok")] and len(list((r.root / "files").iterdir())) == 4


def test_the_file_is_fetched_soon_after_midnight(world):
    """So there is a second try before the night is asked at six o'clock."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, 0, 20, 100)]
    run_once(when(0, 23.5), record, ocean, chain, quiet)
    assert [e["key"] for e in record.entries()] == ["starter", "plain", "strong"]
    run_once(when(1, 0.4), record, ocean, chain, quiet)
    assert record.entries()[-1]["status"] == "ok" and not record.night(FIRST + dt.timedelta(days=1))


def test_a_file_shown_to_one_validator_only_is_taken_from_its_record(world, tmp_path):
    """Otherwise a miner could make honest validators disagree for ever, by giving the file to some of them only."""
    first, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 0.4), first, ocean, chain, quiet)
    key, sha = first.entries()[-1]["key"], first.entries()[-1]["sha256"]
    chain.web.clear()                                                   # from now on the miner's server knows nobody

    def second(name, *others):
        record = Record(tmp_path / name)
        record.write("start.json", {"first_night": str(FIRST)})
        chain.clock = when(0, 6.5)
        validator.run_once(when(0, 6.5), record, ocean, chain, quiet, others)
        return record.entries()[-1]

    assert second("alone")["status"] == "void"
    away = types.SimpleNamespace(entries=lambda: (_ for _ in ()).throw(ConnectionError("no answer")))
    found = second("beside", away, first)
    assert (found["key"], found["sha256"], found["status"]) == (key, sha, "ok")
    first.root.joinpath(f"files/{sha}.onnx").write_bytes(b"another file")
    assert second("careful", first)["status"] == "void"                 # the seal on the chain decides, not the colleague


def test_a_night_waits_until_its_locks_are_read(world):
    """A validator that asked without them would send other weights than the rest."""
    record, ocean, chain, good = world
    chain.now, real, said = [lock("alice", good, -1, 20, 100)], chain.locks, []
    chain.locks = lambda *a: (_ for _ in ()).throw(ConnectionError("no answer"))
    run_once(when(0, 6.5), record, ocean, chain, said.append)
    assert not record.night(FIRST) and len(chain.sent) == 1 and any("no answer" in x for x in said)
    chain.locks = real
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    assert "alice-100" in record.night(FIRST)["answers"]


def test_a_lock_between_midnight_and_the_payment_takes_nothing_back(world):
    """The fifth night of a file is known at six in the morning. A lock of three o'clock is seen a day later. It must not push out what has been
    paid meanwhile: its miner could sell the same step again and again, each time under another name."""
    record, ocean, chain, good = world
    chain.now, paid = [lock("alice", good, day, hour, 100 + k) for k, (day, hour) in enumerate([(-1, 20), (0, 12), (1, 12), (7, 3)])], []
    for day in range(11):
        for hour in 0.8, 6.8, 18.8:
            line = run_once(when(day, hour), record, ocean, chain, quiet)
            paid.append(line["shares"].get("alice-100", 0) > 0)
    assert paid.index(True) == 3 * 7 + 1 and all(paid[paid.index(True):])
    assert not any(verify(record, n, None, quiet, chain) for n in record.nights())


def test_a_file_that_comes_late_changes_nothing_that_was_paid(world):
    """While a night waits for a source, its miners can still bring their files. Their locks count all the same from the first midnight on."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, day, 20, 100 + k, f"https://example.org/{k}") for k, day in enumerate([-1, 0, 1, 6])]
    chain.web.update({f"https://example.org/{k}": good for k in range(3)})
    real, late, seen = ocean.current, FIRST + dt.timedelta(days=7), set()
    ocean.current = lambda night, *a, **k: (_ for _ in ()).throw(SourceNotReady("late")) if night == late and len(chain.web) < 6 else real(night)
    for day, hour in [*[(d, 6.8) for d in range(8)], (7, 12.8), (7, 18.8)]:
        if hour > 12:
            chain.web["https://example.org/3"] = chain.web["https://example.org/more"] = good
        seen.add(run_once(when(day, hour), record, ocean, chain, quiet)["verdicts"]["alice-100"]["status"])
    assert record.entries()[-1]["status"] == "ok" and seen == {"waiting", "failed"}


def test_a_night_is_marked_when_the_locks_of_its_last_midnight_are_read(world):
    """Who is still in the race depends on them. Without them a file could be paid that three newer ones had pushed out."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, day, 12, 100 + k) for k, day in enumerate([-1, 0, 1, 6])]
    real, down = chain.locks, midnight(FIRST) + dt.timedelta(days=7)
    chain.locks = lambda until, seen=(): (_ for _ in ()).throw(ConnectionError("no answer")) if until == down else real(until, seen)
    for day in range(8):
        line = run_once(when(day, 6.8), record, ocean, chain, quiet)
    assert max(record.scores()) == FIRST + dt.timedelta(days=3) and line["shares"] == {}
    chain.locks = real
    line = run_once(when(7, 12.8), record, ocean, chain, quiet)
    assert max(record.scores()) == FIRST + dt.timedelta(days=4) and line["verdicts"]["alice-100"]["status"] == "failed" and line["shares"] == {}


def test_a_night_that_began_without_the_chain_is_asked_again_with_its_locks(world):
    """On the day on which a subnet opens the job learns its number after it has asked. Somebody may have locked a file before."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, None, quiet)
    assert "alice-100" not in record.night(FIRST)["files"]
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    note = record.night(FIRST)
    assert "alice-100" in note["answers"] and note["on_chain"]["ok"] and chain.marks[0][1].endswith(seal("owner", note["fingerprint"]))
    run_once(when(0, 18.5), record, ocean, chain, quiet)
    assert record.night(FIRST) == note and verify(record, FIRST, None, quiet, chain) == []


def test_whoever_can_still_get_in_by_a_late_night_is_asked(world):
    """Three newer locks end the race of a file. But a night that waits for its truth may have brought it in before."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, day, 12, 100 + k) for k, day in enumerate([-1, 0, 1, 7])]
    real, ready = ocean.reports, []
    ocean.reports = lambda night: (_ for _ in ()).throw(SourceNotReady("late")) if night == FIRST + dt.timedelta(days=7) and not ready else real(night)
    ocean.track_reports = lambda night, days=6: Reports.join([real(night - dt.timedelta(days=k)) for k in range(days)])
    for day in range(10):
        line = run_once(when(day, 6.8), record, ocean, chain, quiet)
    assert max(record.scores()) == FIRST + dt.timedelta(days=3) and line["verdicts"]["alice-100"]["status"] == "waiting"
    assert all("alice-100" in record.night(n)["answers"] for n in record.nights())
    ready.append(True)
    line = run_once(when(9, 12.8), record, ocean, chain, quiet)
    assert line["verdicts"]["alice-100"]["status"] == "champion"


def test_one_slow_night_does_not_throw_a_file_out(world, monkeypatch):
    record, ocean, chain, good = world
    real = validator.predict
    monkeypatch.setattr(validator, "predict", lambda path, x, **k: real(path, x) if "2027-01-03" not in str(now) or path.read_bytes() != good
                        else (_ for _ in ()).throw(validator.BadModel("too slow")))
    chain.now = [lock("alice", good, 0, 20, 100)]
    for day in range(0, 11):
        now = when(day, 6.5)
        line = run_once(now, record, ocean, chain, quiet)
        v = line["verdicts"].get("alice-100")
        if day == 6:
            assert v["status"] == "waiting" and v["note"] == "no valid answer on 2027-01-03: too slow" and v["days"] == ["2027-01-04", "2027-01-05"]
    assert v["status"] == "champion" and v["days"][0] == "2027-01-04" and v["note"] == ""


def test_a_slow_file_is_tried_three_times(world, monkeypatch):
    """A machine can be busy for a moment. That must not cost anybody a night."""
    record, ocean, chain, good = world
    real, tries = validator.predict, []

    def busy(path, x, seconds=60):
        if path.read_bytes() != good:
            return real(path, x)
        tries.append(seconds)
        if len(tries) % 3:
            raise validator.TooSlow("needs more than 5 seconds")
        return real(path, x)

    monkeypatch.setattr(validator, "predict", busy)
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert "alice-100" in record.night(FIRST)["answers"] and len(tries) == 3


def test_our_own_formula_sets_the_pace_and_runs_again_beside_a_slow_file(world, monkeypatch):
    """Five seconds are nothing on one machine and a lot on another. Four times as long as our formula is the same everywhere."""
    record, ocean, chain, good = world
    real, limits, ours = validator.predict, [], iter([1.25, 2.0, 1.5])
    strong = (validator.BASE_FILES / "strong.onnx").read_bytes()

    def clock(path, x, seconds=60):
        if path.read_bytes() == good:
            limits.append(seconds)
            raise validator.TooSlow("whatever")
        run = real(path, x)
        return dataclasses.replace(run, seconds=next(ours)) if path.read_bytes() == strong else run

    monkeypatch.setattr(validator, "MAX_PACE", 4.0)
    monkeypatch.setattr(validator, "predict", clock)
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert limits == [5.0, 8.0, 6.0]
    assert record.night(FIRST)["broken"] == {"alice-100": "takes more than 4 times as long as strong"}


def test_a_clock_with_large_steps_calls_no_file_slow(world, monkeypatch):
    """Windows counts the time of a program in steps of a 64th of a second. A small question takes none of them or one, and four times nothing is nothing."""
    record, ocean, chain, good = world
    real, step = validator.predict, 1 / 64

    def clock(path, x, seconds=60):
        run = dataclasses.replace(real(path, x), seconds=step if path.read_bytes() == good else 0.0)
        if run.seconds > seconds:
            raise validator.TooSlow(f"needs more than {seconds:g} seconds")
        return run

    monkeypatch.setattr(validator, "predict", clock)
    monkeypatch.setattr(runner, "predict", clock)
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert "alice-100" in record.night(FIRST)["answers"]
    assert runner.pace(record.file(record.night(FIRST)["files"]["alice-100"]), validator.BASE_FILES / "strong.onnx", record.package(FIRST).inputs)[0] < 1


def test_an_own_buoy_does_not_win_a_night(world):
    """Somebody tows a buoy to a place that only the own file knows."""
    record, ocean, chain, _ = world
    for day in 0, 4:
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    xy, maps = record.truth(FIRST).copy(), record.maps(FIRST, "strong").astype(float)
    xy[0], sly = 90.0, maps.copy()
    sly[0, :, 0] = [1, 90, 90, 1, 1, 0]
    ours = validator.loss(maps, xy)
    gain = validator.grade(maps, xy, ours)["score"] - validator.grade(sly, xy, ours)["score"]
    assert gain == pytest.approx(3 / N, rel=0.05) and np.nanmean(ours - validator.loss(sly, xy)) > 2.5 * gain


def test_whatever_breaks_in_a_night_the_payment_goes_out(world):
    record, ocean, chain, _ = world
    real, said = ocean.current, []
    ocean.current = lambda *a, **k: 1 / 0
    line = run_once(when(0, 6.5), record, ocean, chain, said.append)
    assert chain.sent == [{0: 1.0}] and line["burned"] == 1 and not record.night(FIRST)
    assert any("ZeroDivisionError" in x for x in said)
    ocean.current = real
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    assert record.night(FIRST)["cases"] == N


def test_a_night_waits_while_our_own_file_does_not_run(world, monkeypatch):
    """That is a fault of the machine, not of the night. The starter must answer every night: it is the measure for all."""
    record, ocean, chain, _ = world
    real = validator.predict
    monkeypatch.setattr(validator, "predict", lambda *a: (_ for _ in ()).throw(validator.BadModel("the machine is ill")))
    said = []
    run_once(when(0, 6.5), record, ocean, chain, said.append)
    assert not record.night(FIRST) and len(chain.sent) == 1 and any("the machine is ill" in x for x in said)
    monkeypatch.setattr(validator, "predict", real)
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    assert set(record.night(FIRST)["answers"]) == {"starter", "plain", "strong"}


def test_refused_weights_are_not_called_sent(world):
    record, ocean, chain, _ = world
    chain.set_weights = lambda w: {"ok": False, "note": "no permit"}
    said = []
    line = run_once(when(0, 6.5), record, ocean, chain, said.append)
    assert line["trouble"] == ["the chain did not take the weights: no permit"] and not any("weights sent" in x for x in said)
    chain.set_weights = lambda w: {"ok": True}
    assert run_once(when(0, 12.5), record, ocean, chain, quiet)["trouble"] == []
    ocean.late = [FIRST + dt.timedelta(days=k) for k in range(1, 9)]
    assert run_once(when(1, 12.5), record, ocean, chain, quiet)["trouble"] == []
    assert run_once(when(2, 18.5), record, ocean, chain, quiet)["trouble"] == ["no night has been asked since 2027-01-02"]


def test_a_chain_that_does_not_answer_costs_only_the_payment(world):
    record, ocean, chain, _ = world
    chain.owner_uid = lambda: (_ for _ in ()).throw(ConnectionError("no connection"))
    line = run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert line["trouble"] == ["the chain did not answer, so nothing was paid: ConnectionError: no connection"]
    assert chain.sent == [] and record.lines("payments.jsonl") == [] and record.night(FIRST)["cases"] == N
    assert set(record.read("line.json")["verdicts"]) == {"starter", "plain", "strong"}


def test_every_night_and_every_payment_names_the_version_of_the_rules(world, monkeypatch):
    """A night that was asked, one with too few buoys, one that nobody could ask any more, and the payment of each day."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    with monkeypatch.context() as m:
        m.setattr(validator, "MIN_CASES", N + 1)
        run_once(when(1, 6.5), record, ocean, chain, quiet)
    ocean.late = [FIRST + dt.timedelta(days=2)]
    run_once(when(2, 6.5), record, ocean, chain, quiet)
    ocean.late = ()
    run_once(when(3, 6.5), record, ocean, chain, quiet)
    notes = [record.night(n) for n in record.nights()]
    assert [n.get("note") for n in notes] == [None, f"only {N} buoys could be asked about", validator.UNASKED, None]
    assert [x["rules"] for x in notes + record.lines("payments.jsonl")] == [RULES] * 8


def test_a_late_source_leaves_nothing_half_done(world):
    record, ocean, chain, _ = world
    ocean.late = [FIRST]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert not record.night(FIRST) and not list((record.root).glob("nights/*/*"))
    ocean.late = ()
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    assert record.night(FIRST)["cases"] == N
    assert [e.key for e in in_order(record.locks())] == ["starter", "plain", "strong"]


def test_running_twice_changes_nothing(world):
    record, ocean, chain, _ = world
    run_once(when(3, 6.5), record, ocean, chain, quiet)
    first = snapshot(record)
    run_once(when(3, 6.6), record, ocean, chain, quiet)
    assert snapshot(record) == first


def test_a_killed_job_goes_on_where_it_stopped(world, tmp_path, monkeypatch):
    record, ocean, chain, _ = world
    real, calls = validator.predict, []

    def dies(path, inputs):
        calls.append(path)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(path, inputs)

    monkeypatch.setattr(validator, "predict", dies)
    with pytest.raises(KeyboardInterrupt):
        run_once(when(0, 6.5), record, ocean, chain, quiet)
    run_once(when(0, 6.6), record, ocean, chain, quiet)
    assert len(calls) == 4                                                   # the first answer was kept
    other = Record(tmp_path / "other")
    run_once(when(0, 6.5), other, ocean, chain, quiet)
    assert other.night(FIRST)["fingerprint"] == record.night(FIRST)["fingerprint"]


def test_a_night_without_a_fingerprint_in_time_does_not_count(world):
    """Its answers could have been made after the truth was known."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, None, quiet)                       # asked before there was a subnet
    run_once(when(1, 6.5), record, ocean, chain, quiet)
    chain.down = True
    run_once(when(2, 6.5), record, ocean, chain, quiet)
    chain.down = False
    for day in 3, 7:
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    lost = record.night(FIRST + dt.timedelta(days=2))
    assert not lost["valid"] and lost["note"] == "its fingerprint did not reach the chain before the truth could be known"
    assert [(d - FIRST).days for d in sorted(record.scores())] == [0, 1, 3]
    said = []
    assert verify(record, FIRST, None, said.append, chain) == [] and any("no fingerprint of this night" in x for x in said)
    assert verify(record, FIRST + dt.timedelta(days=2), None, quiet, chain) == []
    lost = FIRST + dt.timedelta(days=3)                                      # thrown away although it had been announced
    record.write(f"nights/{lost}/night.json", {**record.night(lost), "valid": False, "note": "it could not be asked in time"})
    (record.root / f"nights/{lost}/scores.json").unlink()
    assert "the chain holds no fingerprint of a night that does not count" in verify(record, lost, None, quiet, chain)


def test_a_file_that_never_arrives_is_void(world):
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100, "https://example.org/gone")]
    line = run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert "alice-100" not in line["verdicts"]
    e = record.entries()[-1]
    assert (e["status"], e["note"]) == ("void", "the server answered 404")


def test_someone_elses_lock_text_is_void(world):
    record, ocean, chain, good = world
    stolen = {**lock("alice", good, -1, 20, 100), "hotkey": "copycat"}
    chain.now = [stolen]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert record.entries()[-1]["status"] == "void"


def test_shares_of_the_unregistered_and_of_the_owner_are_burned():
    w, lost = to_weights({"a": 0.2, "b": 0.1, "c": 0.3, "d": 0.05}, {"a": "x", "b": "gone", "c": "own", "d": "x"},
                         {"x": 7, "own": 0}, 0)
    assert w == {7: pytest.approx(0.25), 0: pytest.approx(0.75)} and lost == ["b", "c"]


def test_a_night_with_few_known_places_does_not_count(world):
    """With the truth of a handful of buoys, luck would decide."""
    record, ocean, chain, _ = world
    real = ocean.reports
    ocean.reports = lambda night: (lambda r: Reports(*(v[r.code < "0050"] for v in (r.code, r.time, r.lat, r.lon))) if night == FIRST + dt.timedelta(days=2) else r)(real(night))
    for day in range(6):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    assert record.night(FIRST)["note"] == "only 50 of 80 buoys were heard again after 48 hours" and not record.night(FIRST)["valid"]
    assert FIRST not in record.scores()


def test_nothing_that_was_paid_changes_later(world):
    """A night that is finished after a later one does not count, and a payment is checked with the nights that were known then."""
    record, ocean, chain, _ = world
    late = FIRST + dt.timedelta(days=1)
    ocean.late = [late]
    for day in range(1, 6):
        run_once(when(day - 1, 6.5), record, ocean, None, quiet)
    ocean.late = ()
    real = ocean.track_reports
    ocean.track_reports = lambda night, days=6: (_ for _ in ()).throw(SourceNotReady("x")) if night == late and not ready else real(night, days)
    ready = False
    for day in range(5, 9):
        ready = day == 8
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    note = record.night(late)
    assert not note["valid"] and note["note"] == "it was finished after a later night"
    assert all(verify(record, n, None, quiet) == [] for n in record.scores())


def test_the_best_file_is_the_one_that_does_best_on_the_same_nights(tmp_path):
    """Right after a new champion the older nights know nothing of it."""
    record = Record(tmp_path)
    record.write("entries.json", [{"key": k, "hotkey": k, "locked_at": at, "block": n, "index": 0, "base": n < 2, "status": "ok"}
                                  for n, (k, at) in enumerate([("starter", 0.0), ("strong", 0.0), ("alice", when(8, -1).timestamp())])])
    for day in range(14):
        record.write(f"nights/{FIRST + dt.timedelta(days=day)}/scores.json",
                     {k: {"score": v} for k, v in {"starter": 9.0, "strong": 8.0, **({"alice": 7.9} if day >= 8 else {})}.items()})
    line = validator.standing(record)
    assert line["verdicts"]["alice"]["status"] == "champion" and line["best"] == "alice"
