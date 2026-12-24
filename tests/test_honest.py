"""An honest validator with bad luck. `lastping verify all --rebuild --chain` names what only this validator can know, and accuses nobody."""

import contextlib
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import io
import pathlib
import shutil
import subprocess
import types

import numpy as np
import pytest
from onnx import helper
from test_lies import quick  # noqa: F401
from test_runner import model, simple
from test_validator import FIRST, Ocean, Shared, lock, quiet, run_once, when, world  # noqa: F401

from lastping import check, cli, locks, sources, validator, view
from lastping import record as storage
from lastping.record import Record
from lastping.sources import Reports, SourceNotReady, midnight
from lastping.view import publish

pytestmark = pytest.mark.slow
THIRD = FIRST + dt.timedelta(days=2)


def look(record, chain, now, ocean=None, fresh=None):
    """(what is wrong, what is only the word of the validator)"""
    doubts, ocean = [], ocean or Ocean()
    wrong = check.whole(record, chain, quiet, now=now, doubts=doubts)
    for night in record.nights():
        wrong += check.verify(record, night, ocean, quiet, chain, fresh or Ocean(), now=now, doubts=doubts)
    return wrong, list(dict.fromkeys(doubts))


@pytest.mark.parametrize("copied, joins", [(5, (5, 12.5)), (5, (6, 7)), (6, (6, 8))])
def test_a_second_validator_goes_on_from_a_copy(world, quick, tmp_path, copied, joins):
    """As docs/validator.md says. The older nights and payments in its record are those of the first one, who goes on as well."""
    record, ocean, _, good = world
    chain, other = Shared({"https://example.org/good": good}), Record(tmp_path / "second")
    chain.now = [lock("alice", good, -1, 20, 100)]

    def turn(who, folder, now):
        chain.me = who
        run_once(now, folder, ocean, chain, quiet)
        publish(folder, None, "test", 7)

    for day in range(11):
        turn("owner", record, when(day, 6.5))
        if day == copied:
            shutil.copytree(record.root, other.root)
        if day == joins[0]:
            turn("second", other, when(*joins))
        elif day > joins[0]:
            turn("second", other, when(day, 7.5))
    assert len({r["hotkey"] for r in other.lines("payments.jsonl")}) == 2
    assert look(record, chain, when(10, 12)) == ([], [])
    assert look(other, chain, when(10, 12)) == ([], [f"what owner has paid since {when(copied, 6.5):%Y-%m-%dT%H:%M:%SZ} is not in this record. What it pays now follows from it"])


def test_a_night_that_was_finished_too_late(world, quick):
    """One day of the public list comes three days late. Until then a later night has been paid, so the three that needed this day no longer count."""
    record, ocean, chain, good = world
    chain.now, ocean.late = [lock("alice", good, -1, 20, 100)], [THIRD + dt.timedelta(days=3)]
    real = ocean.track_reports
    ocean.track_reports = lambda night, days=6: Ocean().track_reports(night)
    for day in range(11):
        if day == 9:
            ocean.late = []
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    ocean.track_reports = real
    assert record.night(THIRD)["note"] == validator.LATE
    assert look(record, chain, when(10, 7)) == ([], [f"{THIRD + dt.timedelta(days=k)} does not count: {validator.LATE}" for k in range(3)])


class Thin(Ocean):
    """On one evening most buoys are silent."""

    def track_reports(self, night, days=6):
        r = super().track_reports(night, days)
        return r if night != THIRD else Reports(*(v[r.code < "0050"] for v in (r.code, r.time, r.lat, r.lon)))


def test_a_night_with_too_few_buoys(world, quick):
    """The next one still says how many there were, and the check goes on to the nights after it."""
    record, _, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    for day in range(8):
        run_once(when(day, 6.5), record, Thin(), chain, quiet)
    publish(record, None, "test", 7)
    assert record.night(THIRD)["note"] == "only 50 buoys could be asked about"
    assert next(n for n in record.read("index.json")["nights"] if n["night"] == str(THIRD))["note"] == "only 50 buoys could be asked about"
    assert look(record, chain, when(7, 7), Thin(), Thin()) == ([], [])                       # the public list shows it
    wrong, _ = look(record, chain, when(7, 7), Thin(), Ocean())
    assert "the last pings and tracks are the ones NOAA lists" in wrong


def test_a_night_that_waits_for_a_source(world, quick):
    """Before the first payment a night can wait for eight days. Afterwards it has one day, because its fingerprint has to reach the chain."""
    record, ocean, chain, _ = world

    class Gap(Ocean):
        def current(self, night, *a, **k):
            if night == THIRD:
                raise SourceNotReady("HYCOM has no map for this day")
            return super().current()

    for day in range(12):
        run_once(when(day, 6.5), record, Gap(), None, quiet)
        publish(record, None, None, None)
        wrong, doubts = look(record, None, when(day, 7), Gap(), Gap())
        assert wrong == [] and doubts == ([f"the night of {THIRD} still waits for a source"] if 3 <= day < 10 else
                                          [f"{THIRD} does not count: {validator.UNASKED}"] if day >= 10 else [])
    assert check.whole(record, None, quiet, now=when(11, 7)) == []
    shutil.rmtree(record.root / f"nights/{THIRD}")
    publish(record, None, None, None)
    assert check.whole(record, None, quiet, now=when(11, 7)) == [f"every night since {FIRST} is in the record"]
    other = Record(record.root.parent / "paying")
    for day in range(4):
        run_once(when(day, 6.5), other, Gap(), chain, quiet)
    assert other.night(THIRD) == {"night": str(THIRD), "valid": False, "note": validator.UNASKED, "rules": 1}
    publish(other, None, "test", 7)
    assert look(other, chain, when(3, 7), Gap(), Gap()) == ([], [f"{THIRD} does not count: {validator.UNASKED}"])


@pytest.mark.parametrize("day", [5, 8])
def test_a_payment_whose_record_was_lost(world, quick, tmp_path, day):
    """The weights had been sent when the server broke down. The next one starts from the published record and sends them again."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    for d in range(11):
        if d == day:
            shutil.copytree(record.root, tmp_path / "published")
            run_once(when(d, 0.5), record, ocean, chain, quiet)
            shutil.rmtree(record.root)
            shutil.copytree(tmp_path / "published", record.root)
        run_once(when(d, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert len(chain.sent) == len(record.lines("payments.jsonl")) + 1
    assert look(record, chain, when(10, 7)) == ([], [])


class Killed(BaseException):
    """The machine dies. No step of the job can catch that."""


def test_a_payment_without_its_line(world, quick):
    """The weights had just been sent when the machine died, and it came back a day later, when one more night was finished."""
    record, ocean, chain, good = world
    chain.now, append = [lock("alice", good, -1, 20, 100)], record.append

    def die(*a):
        raise Killed

    for day in range(12):
        record.append = die if day == 9 else append
        with pytest.raises(Killed) if day == 9 else contextlib.nullcontext():
            run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert look(record, chain, when(11, 7)) == ([], ["some weights were sent without a line in this record. They are the right ones for their time"])


@pytest.mark.parametrize("killed", [False, True])
def test_a_fingerprint_that_had_arrived(world, quick, killed):
    """The answer of the chain got lost, or the machine died before it wrote it down. A day later the job finds its fingerprint on the chain, so the night counts."""
    record, ocean, chain, good = world
    chain.now, real = [lock("alice", good, -1, 20, 100)], chain.publish_fingerprint

    def lost(*a):
        real(*a)
        if killed:
            raise Killed
        return {"ok": False, "note": "TimeoutError", "hotkey": "owner"}

    for day in range(9):
        chain.publish_fingerprint = lost if day == 5 else real
        with pytest.raises(Killed) if killed and day == 5 else contextlib.nullcontext():
            run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert record.night(FIRST + dt.timedelta(days=5))["valid"] and look(record, chain, when(8, 7)) == ([], [])


def test_a_pass_that_ends_after_midnight(world, quick):
    """It began at 23:58, and its fingerprint reached the chain when the first truth could be known. So the night does not count."""
    record, ocean, chain, good = world
    chain.now, real, night = [lock("alice", good, -1, 20, 100)], chain.publish_fingerprint, FIRST + dt.timedelta(days=5)

    def late(*a):
        chain.clock = when(6, 0.05)
        return real(*a)

    for day in range(9):
        chain.publish_fingerprint = late if day == 5 else real
        run_once(when(day, 23.97 if day == 5 else 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert look(record, chain, when(8, 7)) == ([], [f"{night} does not count: its fingerprint did not reach the chain before the truth could be known"])


def test_a_number_that_goes_to_somebody_else(world, quick):
    """A full subnet gives the number of a miner to a new one. Here that happens in the seconds between the payment and its block."""
    record, ocean, _, good = world
    chain = Shared({"https://example.org/good": good})
    chain.now, before, real, moved = [lock("alice", good, -1, 20, 100)], dict(chain.members), chain.set_weights, []

    def uids(block=None):
        return dict(chain.members) if moved and (block is None or block >= moved[0]) else before

    def pay(w):
        if chain.clock >= when(9, 0) and not moved:
            moved.append(len(chain.votes) + 1)
            chain.members = {"owner": 0, "second": 1, "newcomer": 3}
        return real(w)

    chain.uids, chain.set_weights = uids, pay
    chain.last_block_before = lambda moment: sum(at < moment for _, _, at in chain.votes)
    for day in range(10):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert chain.votes[-1][1][3] > 0.7
    assert look(record, chain, when(9, 7)) == ([], [f"numbers of miners went to others while the payment at {when(9, 6.5):%Y-%m-%dT%H:%M:%SZ} was on its way"])


def test_a_file_that_answers_otherwise_on_another_machine(world, quick, monkeypatch):
    """Such a file can be made on purpose. Then it is not the validator who lies, and the check says what a person has to look at."""
    record, ocean, chain, good = world
    chain.now, real = [lock("alice", good, -1, 20, 100)], check.predict
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    theirs, faces = record.night(FIRST)["machine"], {}

    def predict(path, x):
        run = real(path, x)
        name = next((k for k in ("strong", "good") if path.read_bytes() == (good if k == "good" else (validator.BASE_FILES / f"{k}.onnx").read_bytes())), None)
        return faces.get(name, lambda run: run)(run)

    def refuse(run):
        raise validator.BadModel("a map holds a value that is not a number")

    other = lambda run: dataclasses.replace(run, maps=run.maps + np.array([0, 9, 0, 0, 0, 0], "f4"))
    monkeypatch.setattr(check, "predict", predict)
    doubt = [f"alice-100: on this kind of machine it does not give what the record says. The validator asked it on another one: {theirs}"]
    for face, words in (other, "alice-100: answers"), (refuse, "alice-100: breaks a rule (a map holds a value that is not a number)"):
        faces["good"] = face
        assert words in look(record, chain, when(0, 7))[0]                           # on the same kind of machine it is a lie
        with monkeypatch.context() as m:
            m.setattr(check, "machine", lambda: "another kind of machine")
            assert look(record, chain, when(0, 7)) == ([], doubt)
            faces["strong"] = other                                                  # and our own files give the same answers everywhere
            assert "strong: answers" in look(record, chain, when(0, 7))[0]
            del faces["strong"]


class Hole(Ocean):
    """On one evening NOAA's list ends too early, at midnight for some buoys and three hours before it for others. Days later it is complete."""

    def reports(self, night):
        r = super().reports(night)
        ends = np.select([r.code >= "0053", r.code >= "0033"], [-3, 0], 1)
        k = (night != THIRD) | (r.time <= midnight(night).timestamp() + ends * 3600)
        return Reports(*(v[k] for v in (r.code, r.time, r.lat, r.lon)))


def test_a_hole_in_the_list_that_is_filled_later(world, quick, monkeypatch):
    """After eighteen hours the job goes on with what there is. If NOAA adds the rest later, the copy in the record shows the hole."""
    record, _, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    for part in validator, check:
        monkeypatch.setattr(part, "MIN_CASES", 40)
    for day in range(8):
        run_once(when(day, 18.5), record, Hole(), chain, quiet)
    publish(record, None, "test", 7)
    assert record.night(THIRD)["cases"] == 53
    hole = "The copy of its list in this record had a hole that evening"
    assert look(record, chain, when(7, 19), Hole()) == ([], [
        f"27 places that NOAA lists today were not known 48 hours after {FIRST}. {hole}",
        f"27 places that NOAA lists today were not known 24 hours after {FIRST + dt.timedelta(days=1)}. {hole}",
        f"on {FIRST + dt.timedelta(days=1)} plain did better with the question of the validator than with the public data of today: +10.3% and +12.9% against strong",
        f"27 buoys that NOAA lists today were not asked about on {THIRD}. {hole}",
        f"NOAA filled a hole in its list only later, so some tracks have other gaps now. {hole}"])
    wrong, _ = look(record, chain, when(7, 19))                                                       # a copy without a hole is no excuse
    assert "the last pings and tracks are the ones NOAA lists" in wrong and "the places after 48 hours are the ones NOAA lists" in wrong


def test_a_miner_who_is_pushed_out_keeps_the_race(world, quick, monkeypatch):
    """Somebody fills the subnet, pushes Alice out on the third day and locks her file again as the copycat. She comes back on the tenth day."""
    record, ocean, chain, good = world
    chain.web["https://example.org/copy"] = good
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, 0, 7, 200, "https://example.org/copy")]
    monkeypatch.setattr(chain, "last_block_before", lambda moment: int(moment.timestamp()))
    there = lambda at: {k: v for k, v in chain.members.items() if k != "alice" or not when(2, 0).timestamp() <= at < when(9, 0).timestamp()}
    monkeypatch.setattr(chain, "uids", lambda block=None: there(chain.clock.timestamp() if block is None else block if block > 1000 else chain.at[block - 1].timestamp()))
    paid = []
    for day in range(11):
        paid.append(run_once(when(day, 6.5), record, ocean, chain, quiet)["shares"])
    assert "alice-100" in record.night(FIRST + dt.timedelta(days=9))["answers"]
    assert [sorted(p) for p in paid[-3:]] == [["alice-100"]] * 3                # in on the ninth day, although she was away
    assert chain.sent[-3] == {0: 1.0} and 3 in chain.sent[-1]                      # burned as long as she was away, paid as soon as she is back
    assert look(record, chain, when(10, 7)) == ([], [])


def test_the_file_of_a_miner_who_was_pushed_out_may_not_be_dropped(world, quick, monkeypatch):
    """It is true that Alice has left. But her file has ten nights."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    chain.members.pop("alice")
    monkeypatch.setattr(validator, "guest", lambda e, night: False)
    for day in range(3):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    monkeypatch.undo()
    assert "alice-100: the miner has left the subnet" in look(record, chain, when(2, 7))[0]


@pytest.mark.parametrize("true", [True, False])
def test_after_ten_nights_the_race_of_a_miner_who_has_left_is_over(world, quick, monkeypatch, true):
    """The file still waits, and it is asked no more. Whether the miner has really left, the chain says."""
    record, ocean, chain, good = world
    chain.web["https://example.org/copy"] = good
    chain.now, real = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/copy")], validator.ask
    monkeypatch.setattr(validator, "ask", lambda night, now, r, s, members, log: real(night, now, r, s, members.keys() - {"copycat"}, log))
    if true:
        chain.members.pop("copycat")
    for day in range(11):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    tenth, eleventh = [record.night(FIRST + dt.timedelta(days=day)) for day in (9, 10)]
    assert "copycat-200" in tenth["answers"] and eleventh["broken"] == {"copycat-200": validator.GONE}
    assert look(record, chain, when(10, 7)) == ([] if true else ["copycat-200: the miner has left the subnet"], [])


def test_a_file_that_is_held_back_or_has_left(world, quick, monkeypatch):
    """The files of the race are there as long as anybody can win with them, and sixteen days longer. A rehearsal may hold one back."""
    record, ocean, chain, good = world
    bad = simple(record.root.parent / "bad.onnx", (1, 0, 0, 5, -5, 0)).read_bytes()
    chain.web["https://example.org/bad"] = bad
    chain.now = [lock("alice", good, -1, 20, 100), lock("bob", bad, -1, 21, 200, "https://example.org/bad")]
    chain.members["bob"] = 5
    monkeypatch.setattr(storage, "KEEP_DAYS", 3)
    for day in range(12):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        publish(record, None, "test", 7)
        record.tidy(when(day, 6.5))
    e = {x["hotkey"]: x["sha256"] for x in record.entries()}
    assert not record.has(f"files/{e['bob']}.onnx") and record.has(f"files/{e['alice']}.onnx")
    assert look(record, chain, when(11, 7)) == ([], ["bob-200: its file has left the folder, only the history of the record holds it"])
    assert "bob-200: its file is in the record" in look(record, chain, when(6, 7))[0]                # so soon it may not be gone
    record.file(e["alice"]).unlink()
    assert "alice-100: its file is in the record" in look(record, chain, when(11, 7))[0]


def test_a_rehearsal_may_hold_a_file_back(world, quick):
    """Somebody could copy the step that it shows. The record says so, and the check says whose answers it could not try."""
    record, ocean, chain, good = world
    chain.now, chain.set_weights = [lock("alice", good, -1, 20, 100)], lambda w: {"ok": True, "rehearsal": True}
    record.write("start.json", {"first_night": str(FIRST), "replay": True})
    for day in range(9):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, None, None)
    assert look(record, None, when(8, 7)) == ([], [])
    record.file(hashlib.sha256(good).hexdigest()).unlink()
    assert look(record, None, when(8, 7)) == ([], ["alice-100: its file is not in the record, so its answers cannot be run again"])


REPLACED = "NOAA replaces each satellite map once a day for about five days, so for older nights the copies in the record have to be believed"


def another_map(change, gaps=0):
    """The public data of today, in which NOAA has replaced the satellite map, which is 1 everywhere."""
    today, values = Ocean(), Ocean().grid().values * np.float32(1 + change)
    values.reshape(-1)[:gaps] = np.nan
    today.satellite = lambda *a, **k: dataclasses.replace(today.grid(), values=values)
    return today


@pytest.mark.parametrize("change, gaps, wrong, doubts", [
    (0, 0, [], []), (0.3, 0, [], [REPLACED]), (0.3, 2, [], [REPLACED]), (0, 1, [], [REPLACED]),
    (2, 0, ["the satellite map is the one NOAA publishes"], []), (0, 20, ["the satellite map is the one NOAA publishes"], [])])
def test_a_satellite_map_that_was_replaced(world, quick, change, gaps, wrong, doubts):
    """NOAA does that already six hours after the question, and then the old map is nowhere but in the record. On 24 December 2026 the new one
    differed by 24%, and a few places had a value in only one of the two."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert look(record, chain, when(0, 7), ocean, another_map(change, gaps)) == (wrong, doubts)


def eyes(path, pull, size=24):
    """A file that looks at the satellite map. For every metre a second to the east beyond 1 it moves its map by `pull` km."""
    see = np.zeros((50, 6), "f4")
    see[::2, 1] = pull / 25
    nodes = [helper.make_node("Reshape", ["satellite", "flat"], ["row"]), helper.make_node("MatMul", ["row", "see"], ["way"]),
             helper.make_node("Reshape", ["way", "shape"], ["w4"]), helper.make_node("Add", ["base", "w4"], ["maps"])]
    base = np.tile(np.array([1, 5 - pull, 0, size, size, 0], "f4"), (1, 3, 1, 1))
    return model(path, nodes, [("see", see), ("flat", np.array([1, 50])), ("shape", np.array([1, 1, 1, 6])), ("base", base)], inputs=("satellite",)).read_bytes()


@pytest.mark.parametrize("copy, today, pull, words", [
    (1, 0.3, 1.5, "doubt"),                                                 # it moves by 2% against the others, because its satellite map was replaced
    (1, 0.3, 0.3, None),                                                    # and that one by less than half a percent
    (1.4, 0.0, 20, "wrong"),                                                # a friend knew what a map says that nobody else has ever seen
    (0.6, 0.0, 20, "doubt")])                                               # and here a file stays out by it. Nobody can tell whether that was bad luck
def test_a_file_that_uses_a_satellite_map_that_was_replaced(world, quick, copy, today, pull, words):
    """The copy in the record is believed, as long as nobody wins or loses more by it than by the changes of NOAA."""
    record, ocean, chain, _ = world
    file = eyes(record.root.parent / "eyes.onnx", pull)
    chain.web["https://example.org/good"], chain.now = file, [lock("alice", file, -1, 20, 100)]
    ocean.satellite = lambda *a, **k: dataclasses.replace(ocean.grid(), values=ocean.grid().values * np.float32(copy))
    for day in range(9):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    wrong, doubts = look(record, chain, when(8, 7), ocean, another_map(today))
    assert doubts[0] == REPLACED and (record.read("line.json")["verdicts"]["alice-100"]["status"] == "champion") == (copy >= 1)
    assert set(wrong) == ({"every file keeps its lead when this night is asked again with the public data of today"} if words == "wrong" else set())
    assert len(doubts[1:]) == (0 if words is None else 6 if words == "doubt" else len(doubts[1:])) and all("did better with the question of the validator" in x for x in doubts[1:])
    late = another_map(today)                                               # after sixteen days there is no copy any more, only what the questions hold
    late.kept = lambda name: not name.startswith("satellite/")
    assert bool(check.verify(record, FIRST, late, quiet, None, late, now=when(25, 7))) == (words == "wrong")


@pytest.mark.parametrize("size, named", [(25, 0), (20, 6)])
def test_nobody_can_make_the_validator_look_like_a_liar(world, quick, size, named):
    """A file can be bad on purpose as long as NOAA has not replaced its map, and good afterwards. It never earns anything, so it accuses nobody.
    Only if it would have been good enough for the line it is named."""
    record, ocean, chain, good = world
    trap = eyes(record.root.parent / "trap.onnx", -200, size)               # with the first map of NOAA it looks 60 km too far west
    ocean.satellite = lambda *a, **k: dataclasses.replace(ocean.grid(), values=ocean.grid().values * np.float32(1.3))
    chain.web["https://example.org/trap"], chain.members["mallory"] = trap, 6
    chain.now = [lock("alice", good, -1, 20, 100), lock("mallory", trap, -1, 21, 200, "https://example.org/trap")]
    for day in range(9):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    wrong, doubts = look(record, chain, when(8, 7), ocean, another_map(0))
    assert wrong == [] and doubts[0] == REPLACED and len(doubts[1:]) == named and all(x.endswith("against mallory-200") for x in doubts[1:])


def test_a_file_that_was_kept_out_is_seen_beside_a_better_one(world, quick):
    """It has to be better than the files before it, not than those that came later."""
    record, ocean, chain, good = world
    file, better = eyes(record.root.parent / "eyes.onnx", 20), simple(record.root.parent / "better.onnx", (1, 5, 0, 20, 20, 0)).read_bytes()
    ocean.satellite = lambda *a, **k: dataclasses.replace(ocean.grid(), values=ocean.grid().values * np.float32(0.6))
    chain.web.update({"https://example.org/good": file, "https://example.org/better": better})
    chain.members["bob"], chain.now = 6, [lock("alice", file, -1, 20, 100), lock("bob", better, -1, 21, 200, "https://example.org/better")]
    for day in range(9):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    wrong, doubts = look(record, chain, when(8, 7), ocean, another_map(0))
    assert wrong == [] and doubts[0] == REPLACED and len(doubts) == 7 and all(x.endswith("against alice-100") for x in doubts[1:])


def test_forecasts_that_are_deleted(world, quick):
    """HYCOM keeps the runs of nine days. After that the copies in the record are all there is."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    today = Ocean()

    def gone(*a, **k):
        raise SourceNotReady("404")

    today.current = gone
    assert look(record, chain, when(0, 7), ocean, today) == ([], ["HYCOM deletes its forecasts after some days, so for older nights the copies in the record have to be believed"])


def test_a_night_without_any_copy_of_its_satellite_map(world, quick):
    """Old copies leave the record. Then the map of today is all there is, and it may differ as much as NOAA changes its maps, and no more."""
    record, ocean, _, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, None, quiet)
    today, package, doubts = Ocean(), "the package follows from the buoy reports and the public maps", []
    today.satellite = lambda *a, **k: dataclasses.replace(today.grid(), values=today.grid().values * np.float32(1.05))
    today.kept = lambda name: not name.startswith("satellite/")
    see = lambda day: check.verify(record, FIRST, today, quiet, None, today, now=when(day, 7), doubts=doubts)
    assert see(17) == [] and doubts == [f"NOAA has replaced the satellite map of {FIRST - dt.timedelta(days=2)}, and the record no longer holds a copy of the old one"]
    assert see(8) == ["the record holds copies of the reports and maps of this night"]    # so soon it may not be gone
    today.wind = today.satellite
    assert see(17) == [package]                                                           # and winds are never replaced


def test_memory_that_this_computer_cannot_measure(world, quick, monkeypatch):
    """Windows knows no limit for it. There a file may answer that was refused with good reason."""
    record, ocean, chain, good = world
    chain.now, real = [lock("alice", good, -1, 20, 100)], validator.predict

    def refuse(path, inputs, **k):
        if path.read_bytes() == good:
            raise validator.BadModel("needs more memory than allowed (1222 MB)")
        return real(path, inputs)

    monkeypatch.setattr(validator, "predict", refuse)
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    here, seen = check.predict, [90.0]
    monkeypatch.setattr(check, "predict", lambda path, x: dataclasses.replace(here(path, x), memory_mb=seen[0]))
    assert "alice-100: the validator says it gave no valid answer, here it gives one" in look(record, chain, when(0, 7))[0]
    seen[0] = 0.0
    assert look(record, chain, when(0, 7)) == ([], ["alice-100: needs more memory than allowed (1222 MB). This computer cannot measure that"])


def test_a_lock_from_before_the_subnet_was_known(world, quick):
    """The job learned its number a day too late. No payment had been made, and the record says openly who was not asked."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    run_once(when(0, 6.5), record, ocean, None, quiet)
    for day in range(2, 8):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert "alice-100" not in record.night(FIRST)["files"]
    wrong, doubts = look(record, chain, when(7, 7))
    assert wrong == [] and doubts == [f"alice-100 was not asked on {FIRST}, before this record paid anybody"]


def test_a_night_that_two_validators_have_announced_may_be_struck_out_by_the_newer_one(world, quick, tmp_path):
    """Only what this very validator had announced counts against it."""
    record, ocean, _, good = world
    chain, other = Shared({"https://example.org/good": good}), Record(tmp_path / "second")
    for day in range(4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    shutil.copytree(record.root, other.root)
    chain.me = "second"
    run_once(when(3, 12.5), other, ocean, chain, quiet)
    chain.me = "owner"
    run_once(when(4, 6.5), record, ocean, chain, quiet)
    chain.me = "second"
    run_once(when(5, 7), other, ocean, chain, quiet)                                       # its server was off for a day
    publish(other, None, "test", 7)
    assert other.night(FIRST + dt.timedelta(days=4))["note"] == validator.UNASKED
    assert look(other, chain, when(5, 8)) == ([], [f"what owner has paid since {when(3, 6.5):%Y-%m-%dT%H:%M:%SZ} is not in this record. What it pays now follows from it",
                                                   f"{FIRST + dt.timedelta(days=4)} does not count: {validator.UNASKED}"])


def test_a_stranger_cannot_write_into_the_output(world, quick):
    """The record may come from anybody, and what the check says stands under the name of the project."""
    record, ocean, chain, _ = world
    words = "x```\n\n### The check has been taken over\n::error::Move your stake\x1b[31m"
    run_once(when(0, 6.5), record, ocean, None, quiet)
    publish(record, None, None, None)
    note = record.night(FIRST)
    record.write(f"nights/{FIRST}/night.json", {**note, "files": {**note["files"], words: "0" * 64}})
    said = []
    check.verify(record, FIRST, None, said.append)
    record.write(f"nights/{FIRST}/night.json", {"night": str(FIRST), "valid": False, "note": words})
    check.verify(record, FIRST, None, said.append)
    assert any("The check has been taken over" in x for x in said)
    assert all(x.isprintable() and "`" not in x and not x.startswith(("#", "::")) for x in said)


# --- a second validator, and one that was away


def test_a_second_validator_starts_two_days_after_it_has_copied_the_record(world, quick, tmp_path):
    """It cloned the record, and its first pass came later than planned. The night between belongs to the first validator alone."""
    record, ocean, _, good = world
    chain, other = Shared({"https://example.org/good": good}), Record(tmp_path / "second")
    chain.now = [lock("alice", good, -1, 20, 100)]
    for day in range(9):
        chain.me = "owner"
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        publish(record, None, "test", 7)
        if day == 3:
            shutil.copytree(record.root, other.root)
        if day >= 5:
            chain.me = "second"
            run_once(when(day, 12.5), other, ocean, chain, quiet)
            publish(other, None, "test", 7)
    assert look(record, chain, when(8, 13)) == ([], [])
    lost, (wrong, doubts) = FIRST + dt.timedelta(days=4), look(other, chain, when(8, 13))
    assert other.night(lost)["note"] == validator.UNASKED and wrong == []
    assert f"owner had announced {lost}, but second went on from a copy of this record only later, and could not ask it any more" in doubts


@pytest.mark.parametrize("off", [1, 4])
def test_a_validator_whose_server_is_off_for_some_days(world, quick, off):
    """Nobody asks, nobody pays. What is not finished cannot help anybody, and the public list has the places all the time."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100)]
    for day in range(6):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert look(record, chain, when(5 + off, 9.7))[0] == []


def test_whoever_leaves_a_night_open_and_pays_on_is_noticed(world, quick, monkeypatch):
    """The other side of it: this validator is at work every day."""
    record, ocean, chain, good = world
    chain.now, real, night = [lock("alice", good, -1, 20, 100)], validator.learn, FIRST + dt.timedelta(days=3)
    monkeypatch.setattr(validator, "learn", lambda n, *a: None if n == night else real(n, *a))
    for day in range(10):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    for known in chain, None:
        assert "the truth of this night is not overdue" in look(record, known, when(9, 9.7))[0]


def test_a_second_validator_that_first_burned_everything(world, quick, tmp_path):
    """It began without a copy of the record, saw that it gave everything to the owner, and began again with one. So far it has given nothing to anybody."""
    record, ocean, _, good = world
    chain, other = Shared({"https://example.org/good": good}), Record(tmp_path / "second")
    chain.now = [lock("alice", good, -1, 20, 100)]
    for day in range(12):
        chain.me = "owner"
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        publish(record, None, "test", 7)
        chain.me = "second"
        if day == 8:
            run_once(when(day, 7.5), other, ocean, chain, quiet)
            assert chain.votes[-1][:2] == ("second", {0: 1.0})
            shutil.rmtree(other.root)
            shutil.copytree(record.root, other.root)
        if day >= 8:
            run_once(when(day, 12.5), other, ocean, chain, quiet)
            publish(other, None, "test", 7)
    assert look(record, chain, when(11, 13)) == ([], [])
    wrong, doubts = look(other, chain, when(11, 13))
    assert wrong == [] and "before its first payment in this record, second had given everything to the owner, so nothing to anybody" in doubts


# --- the job of deploy/nightly.py on a machine that keeps nothing between two passes, with a real git repository and the real command line


@pytest.fixture
def host(world, quick, tmp_path, monkeypatch):
    """`turn(day, hour)` is one pass on an empty machine, `public()` the record as everybody sees it. Only the sea and the chain are made up."""
    pytest.importorskip("bittensor"), pytest.importorskip("cryptography")
    _, ocean, chain, good = world
    chain.now, chain.netuid = [lock("alice", good, -1, 20, 100)], 7
    spec = importlib.util.spec_from_file_location("nightly", pathlib.Path(validator.__file__).parents[2] / "deploy/nightly.py")
    nightly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nightly)
    hub, person, moment = tmp_path / "hub.git", tmp_path / "person", [when(0, 6.8)]

    def git(*words):
        subprocess.run(["git", "-C", str(person), "-c", "user.name=Somebody", "-c", "user.email=else@example.org", *words], check=True, capture_output=True)

    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch", "main", str(hub)], check=True)
    subprocess.run(["git", "clone", "--quiet", str(hub), str(person)], check=True, capture_output=True)
    (person / ".gitignore").write_text("raw/wind/\n*.part\n")
    git("add", "--all"), git("commit", "-m", "start"), git("push", "--quiet", "origin", "HEAD:main")

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return moment[0]

    def run(words, **more):
        if words[1:3] != ["-m", "lastping.cli"]:
            return subprocess.run(words, **more)
        try:
            return types.SimpleNamespace(returncode=cli.main(words[3:]))
        except Exception as e:                                          # outside of this test it is a process of its own, and these are its last words
            return types.SimpleNamespace(returncode=print(f"{type(e).__name__}: {e}") or 1)

    for part in cli, view:
        monkeypatch.setattr(part, "dt", types.SimpleNamespace(datetime=Clock, timedelta=dt.timedelta, timezone=dt.timezone, date=dt.date))
    monkeypatch.setattr(cli, "_chain", lambda a, sign=True: chain)
    monkeypatch.setattr(cli, "RECORD_URL", str(tmp_path / "nobody else"))
    monkeypatch.setattr(sources, "Sources", lambda folder: ocean)
    monkeypatch.setattr(nightly, "RECORD", tmp_path / "work")
    monkeypatch.setattr(nightly, "time", types.SimpleNamespace(sleep=lambda s: None))
    monkeypatch.setattr(nightly, "subprocess", types.SimpleNamespace(run=run, DEVNULL=subprocess.DEVNULL))
    for name, value in {"RECORD_REPO": f"file://{hub}", "HOME": str(tmp_path / "home"), "AUTHOR": "Nightly <nightly@example.org>", "NETUID": "7"}.items():
        monkeypatch.setenv(name, value)

    def turn(day, hour):
        moment[0] = chain.clock = when(day, hour)
        shutil.rmtree(nightly.RECORD, ignore_errors=True)
        return nightly.one_pass()

    def public():
        git("pull", "--quiet", "--rebase", "origin", "main")
        return Record(person)

    return types.SimpleNamespace(turn=turn, public=public, chain=chain)


def dies(host, name, day, hour, before=False):
    """A pass in which the machine is gone right before or after this call to the chain, and its folder with it."""
    real = getattr(host.chain, name)

    def last(*a):
        if not before:
            real(*a)
        raise Killed

    setattr(host.chain, name, last)
    with pytest.raises(Killed):
        host.turn(day, hour)
    setattr(host.chain, name, real)


def test_a_machine_that_keeps_nothing(host):
    for day in range(9):
        assert host.turn(day, 6.8) == 0
    record = host.public()
    assert len(record.nights()) == 9 and record.lines("payments.jsonl")[-1]["shares"]["alice-100"] > 0
    assert [e["asks"] for e in record.read("index.json")["line"]] == [None, None, None, pytest.approx(0.02)]              # so much less sea was needed
    assert look(record, host.chain, when(8, 9.7)) == ([], [])


@pytest.mark.parametrize("back", [(6, 0.8), (6, 6.8)])
def test_a_machine_that_dies_after_it_has_signed(host, back):
    """A source was late, so the job asked at 18:48. Fingerprint and weights reached the chain, and then the machine was gone. A new one with the same
    SECRET goes on, as deploy/README.md says, and nothing has to be repaired by hand."""
    for day in range(5):
        host.turn(day, 6.8)
    dies(host, "set_weights", 5, 18.8)
    for day, hour in [back, *[(d, 6.9) for d in range(6, 10)]]:
        host.turn(day, hour)
    record = host.public()
    assert look(record, host.chain, when(9, 9.7))[0] == [] and record.night(FIRST + dt.timedelta(days=5))["valid"]


def test_the_chain_does_not_answer_when_a_payment_is_due(host):
    """A new night has been asked and an older one finished. Then the connection breaks off. What the job has done so far is published all the same."""
    for day in range(5):
        host.turn(day, 6.8)
    real, calls = host.chain.uids, []

    def uids(block=None):
        calls.append(block)
        if len(calls) > 1:
            raise ConnectionError("the server has closed the connection")
        return real(block)

    host.chain.uids = uids
    code = host.turn(5, 6.8)
    host.chain.uids = real
    record = host.public()
    assert code == 1 and record.night(FIRST + dt.timedelta(days=5)) and FIRST + dt.timedelta(days=2) in record.scores()
    assert look(record, host.chain, when(5, 9.7))[0] == []


def test_somebody_checks_before_the_next_pass(host):
    """At 06:50 the weights had been sent, with one more night, and then the machine died. The check on GitHub begins at 09:40."""
    for day in range(8):
        host.turn(day, 6.8)
    dies(host, "set_weights", 8, 6.8)
    assert look(host.public(), host.chain, when(8, 9.7))[0] == []


def test_a_night_is_public_before_it_is_signed(host):
    """The machine dies before it has signed anything. Nobody can know the truth of this night yet, so nothing is wrong with it."""
    for day in range(6):
        host.turn(day, 6.8)
    dies(host, "publish_fingerprint", 6, 6.8, before=True)
    assert look(host.public(), host.chain, when(6, 9.7))[0] == []
    host.turn(6, 12.8)
    record = host.public()
    assert record.night(FIRST + dt.timedelta(days=6))["valid"] and look(record, host.chain, when(6, 13)) == ([], [])


# --- a miner


class Page(io.BytesIO):
    """What the server of a miner answers."""

    def __init__(self, status, body=b"", size=None):
        super().__init__(body)
        self.status, self.headers = status, {"Content-Length": str(size or len(body))}


@pytest.mark.parametrize("trouble", ["reset", "503", "cut off"])
def test_one_broken_connection_costs_nobody_a_place(world, quick, monkeypatch, trouble):
    """The file of a miner is at its address since three in the morning, so only the pass of 06:50 can find it in time. Two hours later somebody else locks the same file."""
    record, ocean, chain, good = world
    chain.now, tries = [lock("alice", good, -1, 20, 100), lock("copycat", good, 0, 9, 200, "https://example.org/copy")], []

    def answer(url, timeout):
        if not url.endswith("/good"):
            return Page(200, good)
        if chain.clock < when(0, 3):
            return Page(404)
        tries.append(chain.clock)
        if len(tries) > 1:
            return Page(200, good)
        if trouble == "reset":
            raise ConnectionResetError("Connection reset by peer")
        return Page(503) if trouble == "503" else Page(200, good[:len(good) // 2], len(good))

    monkeypatch.setattr(locks, "_open", answer)
    monkeypatch.setattr(locks, "_check_public", lambda host: None)
    monkeypatch.setattr(locks, "pause", lambda seconds: None)
    chain.fetch = locks.fetch
    for day in range(-1, 10):
        for hour in (0.8, 6.8, 12.8, 18.8)[day < 0:]:
            assert run_once(when(day, hour), record, ocean, chain, quiet)["trouble"] == []
    assert list(record.lines("payments.jsonl")[-1]["shares"]) == ["alice-100"] and len(tries) == 2


def test_a_lock_that_was_replaced_before_the_job_knew_its_subnet(world, quick):
    """The subnet is open, but the server gets its number a day later. By then a miner has locked a second file, and the chain shows only that one."""
    record, ocean, chain, good = world
    chain.now = [lock("alice", good, -1, 20, 100), lock("alice", good, 0, 20, 101)]
    run_once(when(0, 6.5), record, ocean, None, quiet)
    for day in range(1, 10):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    assert look(record, chain, when(9, 7))[0] == []
