"""An honest validator with bad luck. `lastping verify all --rebuild --chain` names what only this validator can know, and accuses nobody."""

import contextlib
import dataclasses
import datetime as dt
import hashlib
import shutil

import numpy as np
import pytest
from test_lies import quick  # noqa: F401
from test_runner import simple
from test_validator import FIRST, Ocean, Shared, lock, quiet, run_once, when, world  # noqa: F401

from lastping import check, validator
from lastping import record as storage
from lastping.package import Package
from lastping.record import Record
from lastping.sources import Reports, SourceNotReady, midnight
from lastping.view import publish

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
    assert other.night(THIRD) == {"night": str(THIRD), "valid": False, "note": validator.UNASKED}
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
            m.setattr(check, "machine", lambda: "Linux x86_64 AVX2 FMA3, onnxruntime 1.32.0")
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
    monkeypatch.setattr(validator, "MIN_CASES", 40)
    for day in range(8):
        run_once(when(day, 18.5), record, Hole(), chain, quiet)
    publish(record, None, "test", 7)
    assert record.night(THIRD)["cases"] == 53
    hole = "The copy of its list in this record had a hole that evening"
    assert look(record, chain, when(7, 19), Hole()) == ([], [
        f"27 places that NOAA lists today were not known 48 hours after {FIRST}. {hole}",
        f"27 places that NOAA lists today were not known 24 hours after {FIRST + dt.timedelta(days=1)}. {hole}",
        f"27 buoys that NOAA lists today were not asked about on {THIRD}. {hole}"])
    wrong, _ = look(record, chain, when(7, 19))                                                       # a copy without a hole is no excuse
    assert "the last pings and tracks are the ones NOAA lists" in wrong and "the places after 48 hours are the ones NOAA lists" in wrong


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


@pytest.mark.parametrize("change, wrong, doubt", [
    (0.0, [], None), (0.09, [], "NOAA replaces its satellite maps after some days, so for older nights the copies in the record have to be believed"),
    (0.5, ["the satellite map is the one NOAA publishes"], None)])
def test_a_satellite_map_that_was_replaced(world, quick, change, wrong, doubt):
    """NOAA does that some days later, and then the old map is nowhere but in the record. A map of another day differs much more."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    today = Ocean()
    today.satellite = lambda *a, **k: dataclasses.replace(today.grid(), values=today.grid().values + np.float32(change))
    found, doubts = look(record, chain, when(0, 7), ocean, today)
    assert found == wrong and doubts == [x for x in [doubt] if x]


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


def test_midnight_and_package_are_what_the_tests_think():
    assert midnight(FIRST) == when(0, 0) and Package.sha256 is not None
