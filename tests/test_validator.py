import dataclasses
import datetime as dt
import hashlib
import json
import threading

import numpy as np
import pytest
from test_runner import simple

from lastping import validator
from lastping.geo import move_km
from lastping.line import in_order
from lastping.locks import BadLock, lock_text
from lastping.record import Record
from lastping.sources import Grid, Reports, SourceNotReady, midnight
from lastping.validator import to_weights, verify

FIRST = dt.date(2027, 1, 2)
N = 80


def when(day, hour):
    return midnight(FIRST) + dt.timedelta(days=day, hours=hour)


class Ocean:
    """80 buoys near the equator that drift about 14 km east a day, each on its own crooked way."""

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
        code = np.repeat([f"{i:04d}" for i in range(N)], len(k))
        t = np.tile(midnight(FIRST).timestamp() + self.h[k] * 3600.0, N)
        return Reports(code, t, self.lat[:, k].ravel(), self.lon[:, k].ravel())

    def track_reports(self, night, days=6):
        return Reports.join([self.reports(night - dt.timedelta(days=k)) for k in range(days)])

    def grid(self, *a, **k):
        return Grid(np.zeros((2, 10, 10), "f4") + 1, -90, 20, 0, 36, "https://example.org/map", "00")

    wind = current = satellite = grid


class FakeChain:
    def __init__(self, web):
        self.now, self.sent, self.marks, self.web, self.clock = [], [], [], web, when(0, 6.5)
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

    def set_weights(self, w):
        self.sent.append(w)
        return {"ok": True, "extrinsic": f"{len(self.sent)}-1", "hotkey": "owner"}

    def vote(self, hotkey, block):
        names = {uid: name for name, uid in self.members.items()}
        return {names[u]: v for u, v in self.sent[block - 1].items()} if hotkey == "owner" else {}

    down = False

    def publish_fingerprint(self, night, value):
        if self.down:
            return {"ok": False, "note": "no connection", "hotkey": "owner"}
        self.marks.append((self.clock, f"lastping1:{night}:{value}"))
        return {"ok": True, "extrinsic": f"{len(self.marks)}-1", "hotkey": "owner"}

    def fingerprint(self, hotkey, before):
        """The last thing this hotkey had written before a moment."""
        return next((text for at, text in reversed(self.marks) if at < before), None) if hotkey == "owner" else None


@pytest.fixture
def world(tmp_path, monkeypatch):
    files = tmp_path / "files"
    files.mkdir()
    simple(files / "starter.onnx", (1, 0, 0, 25, 25, 0))
    simple(files / "plain.onnx", (1, 0, 0, 30, 30, 0))
    simple(files / "strong.onnx", (1, 0, 0, 24, 24, 0))
    monkeypatch.setattr(validator, "BASE_FILES", files)
    monkeypatch.setattr(validator, "BASES", ("starter", "plain", "strong"))
    monkeypatch.setattr(validator, "MIN_CASES", 60)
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
    assert chain.sent[-1] == {3: share, 0: pytest.approx(1 - share)}
    assert chain.sent[0] == {0: 1.0}
    assert len(chain.marks) == 10
    chain.members.pop("copycat")
    for day in range(10, 18):
        line = run_once(when(day, 6.5), record, ocean, chain, quiet)
    answers = record.night(FIRST + dt.timedelta(days=10))["answers"]
    assert "alice-100" in answers and "copycat-200" not in answers
    v = line["verdicts"]["copycat-200"]
    assert v["status"] == "failed" and v["note"] == "no valid answer for 5 nights, the last on 2027-01-16: the miner has left the subnet"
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


def test_one_slow_night_does_not_throw_a_file_out(world, monkeypatch):
    record, ocean, chain, good = world
    real = validator.predict
    monkeypatch.setattr(validator, "predict", lambda path, x: real(path, x) if "2027-01-03" not in str(now) or path.read_bytes() != good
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

    def busy(path, x):
        if path.read_bytes() != good:
            return real(path, x)
        tries.append(1)
        if len(tries) % 3:
            raise validator.TooSlow("needs more than 5 seconds")
        return real(path, x)

    monkeypatch.setattr(validator, "predict", busy)
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert "alice-100" in record.night(FIRST)["answers"] and len(tries) == 3


def test_too_slow_has_to_be_true(world, monkeypatch):
    """The five seconds are a rule for the validator's machine, and whoever checks may have an old laptop. So the pace of the other files tells."""
    record, ocean, chain, good = world
    real, said, asked = validator.predict, [], []
    chain.now = [lock("alice", good, -1, 20, 100)]
    monkeypatch.setattr(validator, "predict", lambda path, x, **k: real(path, x) if path.read_bytes() != good
                        else (_ for _ in ()).throw(validator.TooSlow("needs more than 5 seconds")))
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    monkeypatch.setattr(validator, "predict", lambda path, x, seconds=5.0: asked.append(seconds) or real(path, x, seconds=seconds))
    assert verify(record, FIRST, None, said.append) == ["alice-100: too slow, as the validator says"] and min(asked) >= 30
    assert any("at the pace of the other files" in x for x in said)
    monkeypatch.setattr(validator, "predict", lambda path, x, seconds=5.0: (r := real(path, x)) and dataclasses.replace(r, seconds=r.seconds * (1 if path.read_bytes() != good else 1e4)))
    assert verify(record, FIRST, None, quiet) == []                              # a file that really is slow
    note = record.night(FIRST)
    record.write(f"nights/{FIRST}/night.json", {**note, "broken": {"alice-100": "a map holds a value that is not a number"}})
    assert verify(record, FIRST, None, quiet) == ["alice-100: the validator says it gave no valid answer, here it gives one"]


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


def test_a_late_source_leaves_nothing_half_done(world):
    record, ocean, chain, _ = world
    ocean.late = [FIRST]
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert not record.night(FIRST) and not list((record.root).glob("nights/*/*"))
    ocean.late = ()
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    assert record.night(FIRST)["cases"] == N
    assert [e.key for e in in_order(record.on_the_line())] == ["starter", "plain", "strong"]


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


def test_the_fingerprint_reaches_the_chain_before_the_truth(world):
    record, ocean, chain, _ = world
    chain.down = True
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    assert record.night(FIRST)["on_chain"]["ok"] is False
    chain.down = False
    run_once(when(0, 12.5), record, ocean, chain, quiet)                     # tried again as long as nobody knows the truth
    assert record.night(FIRST)["on_chain"]["ok"] and len(chain.marks) == 1
    run_once(when(0, 18.5), record, ocean, chain, quiet)
    assert len(chain.marks) == 1
    for day in range(1, 6):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    assert verify(record, FIRST, None, quiet, chain) == []
    marks, note = list(chain.marks), record.night(FIRST)
    chain.marks[0] = when(1, 0.5), marks[0][1]
    assert verify(record, FIRST, None, quiet, chain) == ["the fingerprint was on the chain before anybody knew the truth"]
    chain.marks[0] = when(0, 12.5), marks[1][1]
    assert verify(record, FIRST, None, quiet, chain) == ["the fingerprint was on the chain before anybody knew the truth"]
    chain.marks[0] = marks[0]
    record.write(f"nights/{FIRST}/night.json", {k: v for k, v in note.items() if k != "on_chain"})
    assert verify(record, FIRST, None, quiet, chain) == []                       # what the record says about it does not matter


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
    assert verify(record, lost, None, quiet, chain) == ["the chain holds no fingerprint of a night that does not count"]


@pytest.mark.parametrize("answer, words", [({"ok": True}, "the payment sent at"), ({"ok": True, "rehearsal": True}, "the shares worked out at"),
                                           ({"ok": False, "note": "no connection"}, "the shares worked out at")])
def test_only_what_was_sent_is_called_a_payment(world, answer, words):
    record, ocean, chain, _ = world
    chain.set_weights = lambda w: answer
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said, last = [], record.lines("payments.jsonl")[-1]["nights"][-1]
    assert verify(record, dt.date.fromisoformat(last), None, said.append) == []
    assert [x for x in said if words in x] and sum("sent at" in x or "worked out at" in x for x in said) == 1


def test_verify_finds_what_was_changed(world):
    record, ocean, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    folder = record.root / "nights" / str(FIRST)
    assert verify(record, FIRST, ocean, quiet) == []
    scores = (folder / "scores.json").read_text()
    s = json.loads(scores)
    s["starter"]["score"] -= 0.01
    record.write(f"nights/{FIRST}/scores.json", s)
    assert verify(record, FIRST, ocean, quiet) == ["starter: score"]
    for changed, words in (({**s, "ghost": s["plain"]}, "scores for the files that answered, and for no others"),
                           ({**json.loads(scores), "plain": {**s["plain"], "swept_km2": [1.0, 2.0, 3.0]}}, "plain: score")):
        record.write(f"nights/{FIRST}/scores.json", {**changed, "starter": json.loads(scores)["starter"]})
        assert verify(record, FIRST, ocean, quiet) == [words]
    (folder / "scores.json").write_text(scores)
    rows = record.lines("payments.jsonl")
    record.append("payments.jsonl", {**rows[-1], "weights": {"99": 1.0}, "to": {"99": "friend"}})
    assert verify(record, FIRST, ocean, quiet) == [f"the weights of the payment at {rows[-1]['at']}"]
    (record.root / "payments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    m = record.maps(FIRST, "plain")
    record.save_arrays(f"nights/{FIRST}/maps/plain.npz", maps=m + np.float32(0.5))
    said = []
    assert "plain: answers" in verify(record, FIRST, ocean, said.append)
    assert any("up to 0.5 km" in x for x in said)
    record.save_arrays(f"nights/{FIRST}/maps/plain.npz", maps=m)
    t = record.arrays(f"nights/{FIRST}/truth-24.npz")
    record.save_arrays(f"nights/{FIRST}/truth-24.npz", xy=t["xy"] + np.float32(1), reason=t["reason"])
    assert "the places after 24 hours" in verify(record, FIRST, ocean, quiet)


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


class Corrected(Ocean):
    """What the public list says later: some buoys were somewhere else."""

    def __init__(self, moved, km=7.6, until=10 ** 9):
        super().__init__()
        self.lat[:moved] = np.where(self.h < until, self.lat[:moved] + km / 111.2, self.lat[:moved])


@pytest.mark.parametrize("fresh, wrong, words", [
    (Corrected(0), [], ["80 of 80 buoys were on this way", "80 of 80 places after 72 hours"]),
    (Corrected(2), [], ["78 of 80 buoys", "0000 (8 km", "0001 (8 km"]),                        # NOAA corrects a few positions later
    (Corrected(5), ["the last pings and tracks are the ones NOAA lists", *[f"the places after {h} hours are the ones NOAA lists" for h in (24, 48, 72)]],
     ["75 of 80 buoys"])])
def test_the_public_list_is_compared_buoy_by_buoy(world, fresh, wrong, words):
    """Without this a dishonest validator could shift buoys in its own copy of the reports, and every other check would stay green."""
    record, ocean, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said = []
    assert verify(record, FIRST, ocean, said.append, fresh=fresh) == wrong
    assert all(any(w in x for x in said) for w in words), said


def test_a_list_that_ended_is_said_not_judged(world):
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    gone, said = Ocean(), []
    gone.late = [FIRST - dt.timedelta(days=k) for k in range(9)]
    assert verify(record, FIRST, ocean, said.append, fresh=gone) == []
    assert any("cannot be compared" in x for x in said)


def test_verify_compares_locks_and_payments_with_the_chain(world):
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/gone")]
    for day in range(9):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said, last = [], FIRST + dt.timedelta(days=5)
    check = lambda night: verify(record, night, None, said.append, chain)
    assert check(FIRST) == [] and check(last) == []
    assert any("copycat-200: void, because the server answered 404" in x for x in said)
    entries, sent = record.entries(), dict(chain.sent[-1])
    record.write("entries.json", [e for e in entries if e["key"] != "copycat-200"])
    assert check(FIRST) == check(last) == ["the lock of copycat in block 200 is in the record"]
    record.write("entries.json", [{**e, "locked_at": e["locked_at"] - 3600} if e["key"] == "alice-100" else e for e in entries])
    assert check(FIRST) == ["the lock of alice in block 100 is in the record as it is on the chain"]
    record.write("entries.json", [*entries, {**entries[-1], "key": "friend-9", "hotkey": "friend", "block": 9}])
    assert check(FIRST) == ["friend-9 stood on the chain at midnight"]
    record.write("entries.json", entries)
    assert sent[3] > 0
    chain.sent[-1] = {3: sent[3] / 2, 0: 1 - sent[3] / 2}
    assert check(last) == [f"the chain holds these weights since {when(8, 6.5):%Y-%m-%dT%H:%M:%SZ}"]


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


class Hidden(Ocean):
    """The public list. The record was made from a copy without some of the buoys, or without some of the places."""

    def __init__(self, before=0, after=0):
        super().__init__()
        self.before, self.after = before, after

    def reports(self, night):
        r, cut = super().reports(night), self.before if night <= FIRST else self.after
        return Reports(*(v[r.code >= f"{cut:04d}"] for v in (r.code, r.time, r.lat, r.lon)))


@pytest.mark.parametrize("ours, wrong, words", [
    (Hidden(15), ["the last pings and tracks are the ones NOAA lists"], "15 more are on its list"),
    (Hidden(0, 15), [f"the places after {h} hours are the ones NOAA lists" for h in (24, 48, 72)], "15 more are on its list")])
def test_what_was_left_out_is_noticed(world, ours, wrong, words):
    """Whoever can leave buoys away can choose who wins."""
    record, _, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ours, chain, quiet)
    said = []
    found = verify(record, FIRST, None, said.append, fresh=Ocean())
    assert [x for x in found if "NOAA lists" in x] == wrong and any(words in x for x in said), said


def test_places_that_change_a_result_are_noticed(world):
    """A few corrected places are normal. They must not move any file against the others."""
    record, ocean, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    assert verify(record, FIRST, None, quiet, fresh=Corrected(1, 0.4)) == []
    assert "the scores that NOAA's places give today" in verify(record, FIRST, None, quiet, fresh=Corrected(1, 60, 30))


def test_a_check_of_an_old_night_goes_on_without_its_sources(world):
    record, ocean, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    gone, said = Ocean(), []
    gone.late = [FIRST - dt.timedelta(days=k) for k in range(-9, 9)]
    assert verify(record, FIRST, gone, said.append) == [] and any("cannot be built again now" in x for x in said)
    assert any("starter: score" in x for x in said)
