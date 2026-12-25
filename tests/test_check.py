"""What anybody can check: the record against itself, against the public list, against the chain, against a second validator."""

import dataclasses
import datetime as dt
import json
import re
import shutil

import numpy as np
import pytest
from test_validator import FIRST, FakeChain, Ocean, lock, quiet, run_once, when, world  # noqa: F401

from lastping import runner, validator
from lastping.check import OtherRules, compare, verify, whole
from lastping.config import RULES
from lastping.locks import seal
from lastping.record import Record
from lastping.sources import Reports


def test_too_slow_has_to_be_true(world, monkeypatch):
    """The limit is a multiple of what our own formula takes, so an old laptop can check it as well as a server.
    And the seconds that the validator wrote down play no part in it."""
    record, ocean, chain, good = world
    real, said, times = validator.predict, [], {}
    chain.now = [lock("alice", good, -1, 20, 100)]
    monkeypatch.setattr(validator, "predict", lambda path, x, **k: dataclasses.replace(real(path, x), seconds=1000.0) if path.read_bytes() != good
                        else (_ for _ in ()).throw(validator.TooSlow("whatever")))
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    monkeypatch.setattr(runner, "predict", lambda path, x, seconds=60.0: dataclasses.replace(
        real(path, x), seconds=times["laptop"] * (times["alice"] if path.read_bytes() == good else 1.0)))
    for laptop in 0.3, 9.0:
        times.update(laptop=laptop, alice=1.2)
        assert verify(record, FIRST, None, said.append) == ["alice-100: too slow, as the validator says"]
        assert any("alice-100 takes 1.2 times as long as strong here, 4 times are allowed" in x for x in said)
        times["alice"] = 4.4                                                     # a file that really is slow
        assert verify(record, FIRST, None, quiet) == []
    monkeypatch.setattr(runner, "predict", lambda path, x, seconds=60.0: real(path, x) if path.read_bytes() != good
                        else (_ for _ in ()).throw(validator.TooSlow("needs more than 60 seconds")))
    assert verify(record, FIRST, None, quiet) == []
    note = record.night(FIRST)
    record.write(f"nights/{FIRST}/night.json", {**note, "broken": {"alice-100": "a map holds a value that is not a number"}})
    assert verify(record, FIRST, None, quiet) == ["alice-100: the validator says it gave no valid answer, here it gives one"]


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
    for other in note["fingerprint"], seal("somebody else", note["fingerprint"]):          # like a lock, it is worth nothing under another key
        chain.marks[0] = when(0, 12.5), f"lastping1:{FIRST}:{other}"
        assert verify(record, FIRST, None, quiet, chain) == ["the fingerprint was on the chain before anybody knew the truth"]
    chain.marks[0] = marks[0]
    record.write(f"nights/{FIRST}/night.json", {k: v for k, v in note.items() if k != "on_chain"})
    assert verify(record, FIRST, None, quiet, chain) == []                       # what the record says about it does not matter


def test_a_record_may_go_on_from_the_one_of_another_validator(world):
    """A second validator starts with a copy of the public record, and signs with a hotkey of its own from then on."""
    record, ocean, chain, _ = world
    for day in range(6):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    record.append("payments.jsonl", {**record.lines("payments.jsonl")[-1], "at": "2027-01-07T12:30:00Z", "ok": False, "hotkey": "second"})
    assert verify(record, FIRST, None, quiet, chain) == []


@pytest.mark.parametrize("answer, words", [({"ok": True}, "the payment sent at"), ({"ok": True, "rehearsal": True}, "the shares worked out at"),
                                           ({"ok": False, "note": "no connection"}, "the shares worked out at")])
def test_only_what_was_sent_is_called_a_payment(world, answer, words):
    record, ocean, chain, _ = world
    chain.set_weights = lambda w: answer
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said = []
    assert [verify(record, FIRST + dt.timedelta(days=day), None, said.append) for day in (0, 4)] == [[], []]
    assert sum(words in x for x in said) == sum("sent at" in x or "worked out at" in x for x in said) == 2      # one of them before the first result


def test_a_payment_that_the_chain_refused_is_not_called_sent(world):
    """A new subnet takes no weights in its first 100 blocks. The record says so, and nobody has to call that a payment."""
    record, ocean, chain, _ = world
    chain.set_weights, real = (lambda w: {"ok": False, "note": "the rate limit is 100 blocks", "hotkey": "owner"}), chain.set_weights
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    chain.set_weights = real
    run_once(when(0, 12.5), record, ocean, chain, quiet)
    said = []
    assert verify(record, FIRST, None, said.append, chain) == []
    assert [x for x in said if "rate limit" in x] == ["-     the chain did not take the payment at 2027-01-02T06:30:00Z, and the record says why: the rate limit is 100 blocks"]
    assert [x for x in said if "was sent to the chain" in x] == ["ok    the payment at 2027-01-02T12:30:00Z was sent to the chain"]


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
    assert verify(record, FIRST + dt.timedelta(days=4), ocean, quiet) == [f"the weights of the payment at {rows[-1]['at']}"]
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


class Corrected(Ocean):
    """What the public list says later: some buoys were somewhere else."""

    def __init__(self, moved, km=7.6, until=10 ** 9):
        super().__init__()
        self.lat[:moved] = np.where(self.h < until, self.lat[:moved] + km / 111.2, self.lat[:moved])


@pytest.mark.parametrize("fresh, wrong, words", [
    (Corrected(0), [], ["80 of 80 to the last digit"]),
    (Corrected(2), [], ["78 of 80 to the last digit, not 0000, 0001"]),                        # NOAA corrects a few positions later
    (Corrected(5), ["the last pings and tracks are the ones NOAA lists", *[f"the places after {h} hours are the ones NOAA lists" for h in (24, 48, 72)]],
     ["75 of 80 to the last digit"])])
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
    doubts, last = [], FIRST + dt.timedelta(days=8)
    check, all_of_it = lambda night: verify(record, night, None, quiet, chain), lambda: whole(record, chain, quiet, doubts=doubts)
    assert check(FIRST) == [] and check(last) == [] and all_of_it() == []
    assert doubts == ["copycat-200: void, because the server answered 404"]      # only the miner and the validator can know that
    entries, sent = record.entries(), dict(chain.sent[-1])
    record.write("entries.json", [e for e in entries if e["key"] != "copycat-200"])
    assert check(FIRST) == check(last) == ["every lock that stood on the chain at this midnight is in the record"]
    record.write("entries.json", [{**e, "locked_at": e["locked_at"] - 3600} if e["key"] == "alice-100" else e for e in entries])
    assert all_of_it() == ["alice-100 is in the record as it is on the chain"]
    record.write("entries.json", [*entries, {**entries[-1], "key": "friend-9", "hotkey": "friend", "block": 9}])
    assert all_of_it() == ["friend-9 stood on the chain at midnight"]
    record.write("entries.json", entries)
    assert sent[3] > 0
    chain.sent[-1] = {3: sent[3] / 2, 0: 1 - sent[3] / 2}
    assert check(last) == all_of_it() == [f"the chain holds these weights since {when(8, 6.5):%Y-%m-%dT%H:%M:%SZ}"]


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
    for moved, words in (Corrected(1, 0.4), "no file that counts moves by more than 0.00%"), (Corrected(1, 60, 30), "no file that counts moves by more than 0."), (Corrected(2, 60, 30), "did better"):
        said = []
        assert verify(record, FIRST, ocean, said.append, fresh=moved) == [] and any(words in x for x in said), said


def test_a_check_of_an_old_night_goes_on_without_its_sources(world):
    record, ocean, chain, _ = world
    for day in (0, 4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    gone, said = Ocean(), []
    gone.late = [FIRST - dt.timedelta(days=k) for k in range(-9, 9)]
    assert verify(record, FIRST, gone, said.append) == [] and any("cannot be built again now" in x for x in said)
    assert any("starter: score" in x for x in said)


def test_a_truth_that_never_comes_is_noticed(world):
    """Whoever does not like a night could leave it open for ever."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    run_once(when(2, 6.5), record, ocean, chain, quiet)
    assert verify(record, FIRST, None, quiet, now=when(4, 12)) == []
    assert verify(record, FIRST, None, quiet, now=when(6, 12)) == ["the truth of this night is not overdue"]


def test_two_validators_with_their_own_downloads_are_compared(world, tmp_path):
    """Each one downloads for itself, so one of them misses some buoys and reads others half a kilometre away."""
    record, ocean, chain, good = world
    other, theirs = Record(tmp_path / "second"), FakeChain(chain.web)
    chain.now = theirs.now = [lock("alice", good, 0, 20, 100)]
    for day in range(11):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        run_once(when(day, 6.7), other, Hidden(0, 2) if day % 2 else Corrected(3, 0.5), theirs, quiet)
    said = []
    r = compare(record, other, said.append)
    assert r["nights"] == 8 and 0 < r["lead"] < 0.02 and r["share"] < 0.03 and r["same_line"]
    assert any("80 and 80 buoys, 80 of them the same" in x for x in said) and any("alice-100" in x and "%" in x for x in said)
    assert compare(record, Record(tmp_path / "nothing"), quiet)["nights"] == 0


def test_other_rules_are_called_neither_right_nor_wrong(world, tmp_path):
    """Whatever night somebody asks for: the line and the shares follow from all of them."""
    record, ocean, chain, _ = world
    for day in (0, 1):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said, other = [], Record(shutil.copytree(record.root, tmp_path / "newer"))
    other.write(f"nights/{FIRST}/night.json", {**other.night(FIRST), "rules": RULES + 1})
    newer = f"the night of {FIRST} in the record at {re.escape(str(other.root))} was made with version {RULES + 1} "
    for look in (lambda: verify(other, FIRST, None, said.append, chain),
                 lambda: verify(other, FIRST + dt.timedelta(days=1), None, said.append),
                 lambda: whole(other, chain, said.append),
                 lambda: compare(record, other, said.append),
                 lambda: compare(other, record, said.append)):
        with pytest.raises(OtherRules, match=newer):
            look()
    assert said == []


def test_what_names_no_version_was_made_with_the_first_one(world):
    """All records that are older than the field, and one that goes on after it."""
    record, ocean, chain, _ = world
    for day in range(5):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    for night in record.nights()[:3]:
        record.write(f"nights/{night}/night.json", {k: v for k, v in record.night(night).items() if k != "rules"})
    rows = record.lines("payments.jsonl")
    for row in rows[:3]:
        del row["rules"]
    (record.root / "payments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert whole(record, chain, quiet) == []
    assert [verify(record, night, None, quiet, chain) for night in record.nights()] == [[]] * 5


def test_a_night_that_nobody_can_read_stays_wrong(world):
    """The question for its version must not hide that."""
    record, ocean, chain, _ = world
    run_once(when(0, 6.5), record, ocean, chain, quiet)
    path = record.root / f"nights/{FIRST}/night.json"
    for text in '{"rules": 2, ', '["rules", 2]', "2":
        path.write_text(text)
        assert any("can be read" in x for x in whole(record, None, quiet))


def test_payments_that_nobody_can_read_do_not_stop_a_comparison(world, tmp_path):
    """It works with the nights alone. The check needs the payments, and it says itself that it cannot read them."""
    record, ocean, chain, _ = world
    for day in range(4):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    said, other = [], Record(shutil.copytree(record.root, tmp_path / "damaged"))
    before = compare(record, other, said.append)
    with open(other.root / "payments.jsonl", "a") as f:
        f.write('{"rules": \n')
    again = []
    assert compare(record, other, again.append) == before and before["nights"] and again == said
    with pytest.raises(ValueError, match="line 5 of payments.jsonl cannot be read"):
        whole(other, None, quiet)


def test_a_number_that_no_browser_can_read_is_never_written(tmp_path):
    record = Record(tmp_path)
    for write in record.write, record.append:
        with pytest.raises(ValueError):
            write("x.json", {"score": float("nan")})
    assert not record.has("x.json")
