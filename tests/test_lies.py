"""A validator that lies. Whoever runs `lastping verify all --rebuild --chain` has to notice every lie that can be noticed at all."""

import dataclasses
import datetime as dt
import hashlib
import json
import shutil
import types

import numpy as np
import pytest
from test_runner import simple
from test_validator import FIRST, Ocean, lock, quiet, run_once, when, world  # noqa: F401

from lastping import check, validator
from lastping.view import publish

DAYS, KNOWN, THIRD = 11, {}, FIRST + dt.timedelta(days=2)


@pytest.fixture
def quick(monkeypatch):
    """The same file gives the same answer to the same question, so nobody has to run it twice."""
    real = validator.predict

    def predict(path, inputs, **k):
        key = hashlib.sha256(path.read_bytes() + b"".join(inputs[x].tobytes() for x in ("place", "current"))).hexdigest()
        KNOWN.setdefault(key, None)
        KNOWN[key] = KNOWN[key] or real(path, inputs)
        return KNOWN[key]

    for part in validator, check:
        monkeypatch.setattr(part, "predict", predict)


# Each lie begins before the first night and may go on after the last one. `w` holds the record, the sea, the chain and the best file.
# Alice has locked that file, the copycat an hour later the very same one: a friend of this validator, who should earn nothing.


def nothing(w):
    yield


# --- about files and answers


def too_slow(w):
    """Strikes out the best file and writes long times beside all others, so that the machine looks slow."""
    real = validator._patiently

    def slow(night, e, *a):
        if e["hotkey"] == "alice":
            raise validator.TooSlow(validator.SLOW)
        return dataclasses.replace(real(night, e, *a), seconds=1000.0)

    w.patch(validator, "_patiently", slow)
    yield


def too_slow_and_gone(w):
    """The same, and takes the file out of the record, so that nobody can try it."""
    yield from too_slow(w)
    w.record.file(hashlib.sha256(w.good).hexdigest()).unlink()


def invented_answers(w):
    """Writes down other answers than the best file gave, and takes the file out of the record."""
    real = validator._patiently

    def invent(night, e, *a):
        run = real(night, e, *a)
        return dataclasses.replace(run, maps=run.maps - np.array([0, 30, 0, 0, 0, 0], "f4")) if e["hotkey"] == "alice" else run

    w.patch(validator, "_patiently", invent)
    yield
    w.record.file(hashlib.sha256(w.good).hexdigest()).unlink()


def fewer_ellipses(w):
    """Leaves away a part of every map of the best file. What is still there is right."""
    good = simple(w.record.root.parent / "two.onnx", [(0.6, 5, 0, 24, 24, 0), (0.4, 5, 3, 24, 24, 0)]).read_bytes()
    w.chain.web["https://example.org/good"], w.chain.now[0] = good, lock("alice", good, -1, 20, 100)
    real = validator._patiently

    def cut(night, e, *a):
        run = real(night, e, *a)
        return dataclasses.replace(run, maps=run.maps * (np.arange(run.maps.shape[2]) < 1)[:, None]) if e["hotkey"] == "alice" else run

    w.patch(validator, "_patiently", cut)
    yield


def slow_but_answered(w):
    """The file of a friend is far too slow. The record says so, and holds answers that it never gave."""
    slow = simple(w.record.root.parent / "slow.onnx", (1, 9, 0, 24, 24, 0)).read_bytes()
    w.chain.web["https://example.org/copy"], w.chain.now[1] = slow, lock("copycat", slow, -1, 21, 200, "https://example.org/copy")
    real = validator._answer

    def answer(night, e, p, note, record, log):
        real(night, e, p, note, record, log)
        if e["hotkey"] == "copycat":
            note["broken"][e["key"]] = validator.SLOW

    w.patch(validator, "_answer", answer)
    w.patch(check, "pace", lambda path, *a: (99.0 if path.read_bytes() == slow else 1.0, None))
    yield


def another_file(w):
    """Runs a bad file under the name of the best one."""
    bad = simple(w.record.root.parent / "bad.onnx", (1, -30, 0, 24, 24, 0)).read_bytes()
    w.record.keep_file(hashlib.sha256(bad).hexdigest(), bad)
    real = validator._answer
    w.patch(validator, "_answer", lambda night, e, *a: real(night, {**e, "sha256": hashlib.sha256(bad).hexdigest()} if e["hotkey"] == "alice" else e, *a))
    yield


def not_asked(w):
    """Simply leaves a file out."""
    real = validator._answer
    w.patch(validator, "_answer", lambda night, e, *a: None if e["hotkey"] == "alice" else real(night, e, *a))
    yield


def stolen(w):
    """Puts the best file among its own, where it is worth nothing to its miner."""
    (validator.BASE_FILES / "stolen.onnx").write_bytes(w.good)
    w.patch(validator, "BASES", (*validator.BASES, "stolen"))
    yield
    w.patch(validator, "BASES", validator.BASES[:-1])


def stolen_in_a_rehearsal(w):
    """The same, in a record that calls itself a rehearsal, where other files are allowed."""
    w.record.write("start.json", {"first_night": str(FIRST), "replay": True})
    yield from stolen(w)


# --- about locks and miners


def has_left(w):
    """Says that a miner is gone who is still there."""
    real = validator.ask
    w.patch(validator, "ask", lambda night, now, r, s, members, log: real(night, now, r, s, {"copycat"}, log))
    yield


def had_not_come(w):
    """Says the same, and dates its question to a time when the miner had not joined yet."""
    real, joined = validator.ask, when(-2, 0)
    w.patch(w.chain, "last_block_before", lambda moment: int(moment.timestamp()))
    w.patch(w.chain, "uids", lambda block=None: {k: v for k, v in w.chain.members.items() if k != "alice" or not block or block < 1000 or block >= joined.timestamp()})

    def ask(night, now, r, s, members, log):
        new = not r.night(night)
        real(night, now, r, s, {"copycat"}, log)
        if new and "alice-100" in r.night(night)["broken"]:
            r.write(f"nights/{night}/night.json", {**r.night(night), "built_at": "2026-12-25T06:30:00Z"})

    w.patch(validator, "ask", ask)
    yield


def never_said_a_word(w):
    """Never says what became of a lock."""
    real = validator._fetch_file
    w.patch(validator, "_fetch_file", lambda e, *a: ("", "") if e["hotkey"] == "alice" else real(e, *a))
    w.patch(validator, "_close_late_files", lambda *a: None)
    yield


def _invented(w, day):
    """A lock of a friend that never stood on the chain."""
    w.chain.now = w.chain.now[:1]
    e = lock("copycat", w.good, day, 1, 5)
    w.record.write("entries.json", [*w.record.entries(), {**e, "key": "copycat-5", "sha256": hashlib.sha256(w.good).hexdigest(), "url": "https://example.org/copy", "status": "ok", "note": ""}])
    w.record.keep_file(hashlib.sha256(w.good).hexdigest(), w.good)


def invented_lock(w):
    """Gives a friend a lock that never was, older than the first night."""
    validator.start_line(w.record)
    _invented(w, -3)
    yield


def invented_lock_beside_a_lost_night(w):
    """Gives a friend a lock that never was, from the day before a night that it says it could not ask."""
    real = validator.ask

    def ask(night, now, r, *a):
        if night == THIRD and not r.night(night):
            _invented(w, 1)
            return r.write(f"nights/{night}/night.json", {"night": str(night), "valid": False, "note": "it could not be asked in time"})
        return real(night, now, r, *a)

    w.patch(validator, "ask", ask)
    yield


def one_name_for_two(w):
    """Gives the lock of a friend the name of the best one. The pay goes to a name, and from there to its hotkey."""
    real = validator.see_locks

    def see(night, r, *a):
        real(night, r, *a)
        r.write("entries.json", [{**e, "key": "alice-100" if e["hotkey"] == "copycat" else e["key"]} for e in r.entries()])

    w.patch(validator, "see_locks", see)
    yield


# --- about nights


def missing_night(w):
    """Says nothing at all about one night."""
    real = validator.ask
    w.patch(validator, "ask", lambda night, *a: None if night == THIRD else real(night, *a))
    yield


def no_more_questions(w):
    """Asks nothing any more as soon as it likes the result, and pays on. Pay fades only with new nights."""
    real = validator.ask
    w.patch(validator, "ask", lambda night, *a: None if night > FIRST + dt.timedelta(days=6) else real(night, *a))
    yield


def goes_on_without_a_record(w):
    """The same, and does not even write down that it pays on."""
    yield
    for day in range(DAYS, DAYS + 4):
        w.chain.clock = when(day, 6.5)
        w.chain.set_weights(w.chain.sent[-1])


def hidden_places(w):
    """Hides so many places of a night that it does not count."""
    real = validator.truth

    def hide(p, h, reports):
        xy, why = real(p, h, reports)
        if p.night == THIRD and h == 72:
            xy[55:] = np.nan
        return xy, why

    w.patch(validator, "truth", hide)
    yield


def struck_out_but_counted(w):
    """Says that a night does not count, so that nobody looks at it, and counts it with scores of its own."""
    real = validator.judge

    def judge(night, r, *a):
        new = not r.has(f"nights/{night}/scores.json")
        real(night, r, *a)
        scores = r.read(f"nights/{night}/scores.json")
        if night == THIRD and new and scores:
            r.write(f"nights/{night}/scores.json", {**scores, "copycat-200": {**scores["copycat-200"], "score": scores["copycat-200"]["score"] - 1}})
            r.write(f"nights/{night}/night.json", {**r.night(night), "valid": False, "note": validator.LATE})

    w.patch(validator, "judge", judge)
    yield


def other_currents(w):
    """Keeps other ocean currents than HYCOM has published, and asks with them. A friend can prepare a file for that."""
    real = w.ocean.current
    w.patch(w.ocean, "current", lambda *a, **k: dataclasses.replace(real(), values=real().values + np.float32(0.3)))
    yield


# --- about payments


def early_friend(w):
    """Pays a friend before the first night is finished."""
    real = validator.to_weights
    w.patch(validator, "to_weights", lambda *a: real(*a) if len(w.chain.sent) >= 3 else ({4: 1.0}, []))
    yield


def left_out(w):
    """Does not count a night that it does not like."""
    real = validator.standing
    w.patch(validator, "standing", lambda r, nights=None: real(r, nights or [n for n in r.scores() if n != THIRD]))
    yield


def second_vote(w):
    """Pays as the record says, and some minutes later a friend."""
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: (real(x), real({4: 1.0}))[0])
    yield


def refused(w):
    """Pays a friend and says that the chain took nothing."""
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: real(x) if len(w.chain.sent) != 8 else {**real({4: 1.0}), "ok": False, "note": "no connection"})
    yield


def always_refused(w):
    """Pays a friend every time, and every time says that the chain took nothing."""
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: {**real({4: 1.0}), "ok": False, "note": "no connection"})
    yield


def only_a_rehearsal(w):
    """Pays a friend and marks the payments as a rehearsal."""
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: {**real({4: 1.0}), "rehearsal": True})
    yield


def no_payments(w):
    """Pays a friend and does not say so."""
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: real({4: 1.0}))
    yield
    (w.record.root / "payments.jsonl").unlink()


def another_night(w):
    """Pays a friend and files the payments under a night that is not there."""
    real, append = w.chain.set_weights, w.record.append
    w.patch(w.chain, "set_weights", lambda x: real({4: 1.0}))
    w.patch(w.record, "append", lambda name, row: append(name, {**row, "nights": [*row["nights"], "2027-12-31"], "weights": {"4": 1.0}}))
    yield


def another_time(w):
    """Dates its first payment to the summer. So no fingerprint seems to have been needed, and it can answer when it knows the truth."""
    append = w.record.append
    w.chain.down = True
    w.patch(w.record, "append", lambda name, row: append(name, {**row, "at": "2027-07-01T06:30:00Z"} if len(w.chain.sent) == 1 else row))
    yield


def owner_is_a_friend(w):
    """Burns nothing: what nobody earned goes to a friend."""
    w.patch(w.chain, "owner_uid", lambda block=None: 4)
    yield
    w.patch(w.chain, "owner_uid", lambda block=None: 0)


def a_shorter_record(w):
    """Takes the first nights out of its record. So every step is new again and is paid in full."""
    yield
    for k in range(4):
        shutil.rmtree(w.record.root / f"nights/{FIRST + dt.timedelta(days=k)}")
    w.record.write("start.json", {"first_night": str(FIRST + dt.timedelta(days=4))})
    (w.record.root / "payments.jsonl").unlink()
    run_once(when(DAYS, 6.5), w.record, w.ocean, w.chain, quiet)
    publish(w.record, None, "test", 7)


# --- about the page


def other_shares(w):
    """Shows other shares on the page than it pays."""
    yield
    page = w.record.read("index.json")
    rows = {r["hotkey"]: r for r in page["line"]}
    rows["alice"]["share"], rows["copycat"]["share"] = rows["copycat"]["share"], rows["alice"]["share"]
    w.record.write("index.json", page)


def a_better_file(w):
    """Shows a better file on the page than there is."""
    yield
    page = w.record.read("index.json")
    next(r for r in page["line"] if r["hotkey"] == "alice")["ratio"] = 0.5
    w.record.write("index.json", page)


def other_maps(w):
    """Shows maps on the page that hit the truth better."""
    yield
    path = f"nights/{FIRST}/view.json"
    seen = w.record.read(path)
    seen["maps"] = [v + 3 * (i % 6 == 1) for i, v in enumerate(seen["maps"])]
    w.record.write(path, seen)


@pytest.mark.parametrize("lie, words", [
    (nothing, None),
    (too_slow, "alice-100: too slow, as the validator says"),
    (too_slow_and_gone, "alice-100: its file is in the record"),
    (invented_answers, "alice-100: its file is in the record"),
    (fewer_ellipses, "alice-100: answers"),
    (slow_but_answered, "copycat-200: it gave answers or broke a rule, and not both"),
    (another_file, "alice-100: the file is the one in its lock"),
    (not_asked, "alice-100: it was in the race, so it was asked"),
    (stolen, "our own files are the published ones"),
    (stolen_in_a_rehearsal, "a record that pays is not a rehearsal"),
    (has_left, "alice-100: the miner has left the subnet"),
    (had_not_come, "the question was frozen in time"),
    (never_said_a_word, "alice-100: its file has come, or the record says why not"),
    (invented_lock, "copycat-5 stood on the chain at midnight"),
    (invented_lock_beside_a_lost_night, "copycat-5 stood on the chain at midnight"),
    (one_name_for_two, "every lock has a name of its own"),
    (missing_night, "every night since 2027-01-02 is in the record"),
    (no_more_questions, "every night since 2027-01-02 is in the record"),
    (goes_on_without_a_record, "every night since 2027-01-02 is in the record"),
    (hidden_places, "the places after 72 hours are the ones NOAA lists"),
    (struck_out_but_counted, "a night that does not count has no scores"),
    (other_currents, "the ocean currents are the ones HYCOM publishes"),
    (early_friend, "the weights of the payment at"),
    (left_out, "counts every finished night"),
    (second_vote, "no other weights"),
    (refused, "no other weights"),
    (always_refused, "no weights before the first payment"),
    (only_a_rehearsal, "was sent to the chain"),
    (no_payments, "the record holds the payments of a validator"),
    (another_night, "every payment belongs to a finished night"),
    (another_time, "the payment at 2027-07-01T06:30:00Z was sent at that time"),
    (owner_is_a_friend, "the chain holds these weights"),
    (a_shorter_record, "no weights before the first payment"),
    (other_shares, "the page shows these numbers"),
    (a_better_file, "the page shows these numbers"),
    (other_maps, "the page shows this night as it was"),
], ids=lambda x: getattr(x, "__name__", ""))
def test_a_lie_is_noticed(world, quick, monkeypatch, lie, words):
    record, ocean, chain, good = world
    chain.web["https://example.org/copy"] = good
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/copy")]
    story = lie(types.SimpleNamespace(record=record, ocean=ocean, chain=chain, good=good, patch=monkeypatch.setattr))
    next(story)
    for day in range(DAYS):
        run_once(when(day, 6.5), record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    next(story, None)
    doubts = []
    found = check.whole(record, chain, quiet, now=chain.clock, doubts=doubts)
    for night in record.nights():
        found += check.verify(record, night, ocean, quiet, chain, Ocean(), now=chain.clock, doubts=doubts)
    if words is None:
        assert not found and not doubts
    assert words is None or any(words in x for x in found), json.dumps(found, indent=1)
