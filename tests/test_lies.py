"""A validator that lies. Whoever runs `lastping verify all --rebuild --chain` has to notice every lie that can be noticed at all."""

import dataclasses
import datetime as dt
import hashlib
import json
import shutil
import types

import numpy as np
import pytest
from onnx import helper
from test_runner import model, simple
from test_validator import FIRST, Ocean, Shared, lock, quiet, run_once, when, world  # noqa: F401

from lastping import check, cli, validator
from lastping.geo import move_km, offset_km
from lastping.record import Record
from lastping.sources import Reports, SourceNotReady, midnight
from lastping.view import publish

pytestmark = pytest.mark.slow
DAYS, KNOWN, THIRD = 11, {}, FIRST + dt.timedelta(days=2)


@pytest.fixture
def quick(monkeypatch):
    """The same file gives the same answer to the same question, so nobody has to run it twice."""
    real = validator.predict

    def predict(path, inputs, **k):
        key = hashlib.sha256(path.read_bytes() + b"".join(inputs[x].tobytes() for x in sorted(inputs))).hexdigest()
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


def _other_weights(w, who, by):
    five = simple(w.record.root.parent / "five.onnx", [(0.2, 5, 0, 24, 24, 0)] * 5).read_bytes()
    w.chain.web.update({"https://example.org/good": five, "https://example.org/copy": five})
    w.chain.now = [lock("alice", five, -1, 20, 100), lock("copycat", five, -1, 21, 200, "https://example.org/copy")]
    real = validator._patiently

    def other(night, e, *a):
        run = real(night, e, *a)
        return dataclasses.replace(run, maps=run.maps + np.array([by, 0, 0, 0, 0, 0], "f4")) if e["hotkey"] == who else run

    w.patch(validator, "_patiently", other)
    yield


def a_little_more(w):
    """Writes down the five weights of a friend a little too high, each by less than a hundredth. Then the copy looks like a step."""
    yield from _other_weights(w, "copycat", 0.0099)


def a_little_less(w):
    """And those of the best file a little too low."""
    yield from _other_weights(w, "alice", -0.0099)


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


def slow_friend(w):
    """The file of a friend takes far longer than anybody may, and nothing is said about it."""
    slow = simple(w.record.root.parent / "slow.onnx", (1, 9, 0, 24, 24, 0)).read_bytes()
    w.chain.web["https://example.org/copy"], w.chain.now[1] = slow, lock("copycat", slow, -1, 21, 200, "https://example.org/copy")
    here, times = check.predict, lambda path: 99.0 if path.read_bytes() == slow else 1.0
    w.patch(check, "predict", lambda path, x: dataclasses.replace(here(path, x), seconds=times(path)))
    w.patch(check, "pace", lambda path, *a: (times(path), None))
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


def no_bar(w):
    """Strikes one of its own unpaid files off the line. Whoever has locked a copy of it is paid for it."""
    (validator.BASE_FILES / "net.onnx").write_bytes(w.good)
    w.patch(validator, "BASES", (*validator.BASES, "net"))
    validator.start_line(w.record)
    w.record.write("entries.json", [{**e, "status": "void"} if e["key"] == "net" else e for e in w.record.entries()])
    yield


def stolen_in_a_rehearsal(w):
    """The same, in a record that calls itself a rehearsal, where other files are allowed."""
    w.record.write("start.json", {"first_night": str(FIRST), "replay": True})
    yield from stolen(w)


# --- about locks and miners


def has_left(w):
    """Says that a miner is gone who is still there, and does not grant the ten nights."""
    real = validator.ask
    w.patch(validator, "guest", lambda e, night: False)
    w.patch(validator, "ask", lambda night, now, r, s, members, log: real(night, now, r, s, {"copycat"}, log))
    yield


def had_not_come(w):
    """Says the same, and dates its question to a time when the miner had not joined yet."""
    real, joined = validator.ask, when(-2, 0)
    w.patch(validator, "guest", lambda e, night: False)
    w.patch(w.chain, "last_block_before", lambda moment: int(moment.timestamp()))
    w.patch(w.chain, "uids", lambda block=None: {k: v for k, v in w.chain.members.items() if k != "alice" or not block or block < 1000 or block >= joined.timestamp()})

    def ask(night, now, r, s, members, log):
        new = not r.night(night)
        real(night, now, r, s, {"copycat"}, log)
        if new and "alice-100" in r.night(night)["broken"]:
            r.write(f"nights/{night}/night.json", {**r.night(night), "built_at": "2026-12-25T06:30:00Z"})

    w.patch(validator, "ask", ask)
    yield


def asked_after_it_had_left(w):
    """A friend has left the subnet, so after ten nights its race should end. Its file is asked all the same, and could come back whenever it gets in."""
    real = validator.ask
    w.chain.members.pop("copycat")
    w.patch(validator, "ask", lambda night, now, r, s, members, log: real(night, now, r, s, None, log))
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


def counted_all_the_same(w):
    """Thirty buoys fall silent on one evening, so too few places are known and three nights may not count. It counts them, because a friend was lucky."""
    real, judge, evening = Ocean.reports, validator.judge, FIRST + dt.timedelta(days=6)

    def thin(self, night):
        r = real(self, night)
        there = (night != evening) | (r.code >= "0030") | (r.time < midnight(night).timestamp() - 3 * 3600)
        return Reports(*(v[there] for v in (r.code, r.time, r.lat, r.lon)))

    def count(*a):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(validator, "MIN_CASES", 0)
            judge(*a)

    w.patch(Ocean, "reports", thin)
    w.patch(validator, "judge", count)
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


def currents_elsewhere(w):
    """Keeps every number that HYCOM has published, but says that its map begins 120 degrees further north."""
    real = w.ocean.current
    w.patch(w.ocean, "current", lambda *a, **k: dataclasses.replace(real(), lat0=30.0))
    yield


# --- about the question: words for a friend. It asks shortly before the end of the day, because a source was late, it says. By then it knows where the
# buoys have gone, and it writes that into its copy of the public list. The file of the friend can read it, all others see nothing of it.

EAST, NORTH = range(2, 12), range(12, 22)               # hours back: which one is missing says how far a buoy has gone, in steps of 2.5 km


def _whisper(w, change, *nodes, constants):
    maps = [np.array([1, east, 0, size, size, 0], "f4") for east, size in ((0, 4), (14, 6), (28, 8))]
    nodes = [*nodes, helper.make_node("Reshape", ["read", "shape"], ["r4"]), helper.make_node("Add", ["base", "r4"], ["maps"])]
    sly = model(w.record.root.parent / "sly.onnx", nodes, [*constants, ("shape", np.array([1, 3, 1, 6])), ("base", np.stack(maps).reshape(1, 3, 1, 6))],
                inputs=("track", "track_ok")).read_bytes()
    w.chain.web["https://example.org/copy"], w.chain.now[1] = sly, lock("copycat", sly, -1, 21, 200, "https://example.org/copy")
    real = w.ocean.reports

    def gone(night):
        there = real(night + dt.timedelta(days=1)), real(night)
        now, then = [np.flatnonzero(r.time == midnight(night).timestamp() + h * 3600) for r, h in zip(there, (23, 0))]
        return offset_km(there[1].lat[then], there[1].lon[then], there[0].lat[now], there[0].lon[now]), (there[1].lat[then], there[1].lon[then])

    w.patch(w.ocean, "reports", lambda night: change(real(night), night, gone))


def words_in_the_gaps(w):
    """Leaves two reports of every buoy out of its copy."""
    def change(r, night, gone):
        (east, north), _ = gone(night)
        out = {(i, EAST[k]) for i, k in enumerate(np.round((east - 2) / 2.5).astype(int).clip(0, 9))} | {(i, NORTH[k]) for i, k in enumerate(np.round((north + 12) / 2.5).astype(int).clip(0, 9))}
        back = np.round((midnight(night).timestamp() - r.time) / 3600, 1)
        keep = np.array([(int(c), h) not in out for c, h in zip(r.code, back)])
        return Reports(*(v[keep] for v in (r.code, r.time, r.lat, r.lon)))

    pull, all_there = np.zeros((121, 3, 6), "f4"), np.zeros((1, 18), "f4")
    pull[EAST, :, 1], pull[NORTH, :, 2] = -(2 + 2.5 * np.arange(10))[:, None], -(-12 + 2.5 * np.arange(10))[:, None]
    all_there[0] = -pull.sum(0).ravel()
    _whisper(w, change, helper.make_node("MatMul", ["track_ok", "pull"], ["there"]), helper.make_node("Add", ["there", "all"], ["read"]),
             constants=[("pull", pull.reshape(121, 18)), ("all", all_there)])
    yield


def words_in_the_digits(w):
    """Moves one old report of every buoy by less than a hundred metres. The metres say how far the buoy has gone."""
    def change(r, night, gone):
        (east, north), place = gone(night + dt.timedelta(days=4))
        k = np.flatnonzero(r.time == midnight(night).timestamp() - 4 * 3600)                      # 100 hours before the night that it is about to ask
        way = np.stack(offset_km(*place, r.lat[k], r.lon[k]))
        lat, lon = move_km(*place, *(np.round(way, 1) + 0.002 * np.stack([east - 14, north])))
        r.lat[k], r.lon[k] = lat, lon
        return r

    pull = np.zeros((242, 3, 6), "f4")
    pull[200, :, 1] = pull[201, :, 2] = 50                                                        # ten times 0.002 km for every km
    _whisper(w, change, helper.make_node("Mul", ["track", "ten"], ["t"]), helper.make_node("Round", ["t"], ["whole"]), helper.make_node("Sub", ["t", "whole"], ["rest"]),
             helper.make_node("Reshape", ["rest", "flat"], ["row"]), helper.make_node("MatMul", ["row", "pull"], ["said"]), helper.make_node("Add", ["said", "middle"], ["read"]),
             constants=[("ten", np.float32(10)), ("flat", np.array([1, 242])), ("pull", pull.reshape(242, 18)), ("middle", np.tile(np.array([0, 14, 0, 0, 0, 0], "f4"), (1, 3)))])
    yield


words_in_the_gaps.hour = words_in_the_digits.hour = 23.9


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


def old_weights_again(w):
    """Pays by the rules at first. As soon as the pay of its friend has begun to fade, it sends the first weights again and again, and says that the chain took nothing."""
    real, first = w.chain.set_weights, []

    def pay(x):
        first.extend([x] if x.get(3) and not first else [])
        return real(x) if w.chain.clock < when(9, 0) else {**real(first[0]), "ok": False, "note": "no connection"}

    w.patch(w.chain, "set_weights", pay)
    yield


old_weights_again.days = 16


def a_vote_for_nobody(w):
    """Pays a friend some minutes after each payment, and before the next one it sends a vote in which nobody stands."""
    real = w.chain.set_weights

    def pay(x):
        if w.chain.sent:
            real({})
        sent = real(x)
        real({4: 1.0})
        return sent

    w.patch(w.chain, "set_weights", pay)
    yield
    real({})


def a_thousandth(w):
    """Gives two friends nearly a thousandth of the pool with every payment, and takes it from those who have earned it."""
    w.chain.members["another"] = 5
    real = w.chain.set_weights
    w.patch(w.chain, "set_weights", lambda x: real({**{k: v - 0.00098 for k, v in x.items() if v > 0.001}, 4: 0.00098, 5: 0.00098} if len(x) > 1 else x))
    yield


def _refused_by_a_friend(w, since):
    real, append = w.chain.set_weights, w.record.append
    w.patch(w.chain, "set_weights", lambda x: {**real({4: 1.0}), "ok": False, "note": "no connection"} if len(w.chain.sent) >= since else real(x))
    w.patch(w.record, "append", lambda name, row: append(name, row if row["ok"] else {**row, "weights": {"4": 1.0}, "to": {"4": "copycat"}, "owner": 4}))
    yield


def refused_by_a_friend(w):
    """Two lies together: the chain took nothing, and the friend who got everything is the owner. So the record says that everything was burned."""
    yield from _refused_by_a_friend(w, 7)


def always_refused_by_a_friend(w):
    """The same from the first payment on."""
    yield from _refused_by_a_friend(w, 0)


def every_fifty_minutes(w):
    """Writes down no payment after the sixth day, and pays a friend so often that the newest payment is always a moment old, as if its line were on its way."""
    real, append = w.chain.set_weights, w.record.append

    def pay(x):
        if w.chain.clock < when(6, 0):
            return real(x)
        for k in range(28):
            sent = real({4: 1.0})
            w.chain.clock += dt.timedelta(minutes=50)
        return sent

    w.patch(w.chain, "set_weights", pay)
    w.patch(w.record, "append", lambda name, row: append(name, row) if w.chain.clock < when(6, 7) else None)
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


def times_without_dashes(w):
    """Writes the times of its older payments in another way. Letter by letter the newest one is the first then, and no night seems to have needed a fingerprint."""
    real = validator.announce

    def write(name, row):
        rows = [*w.record.lines(name), row]
        for r in rows[:-1]:
            r["at"] = dt.datetime.fromisoformat(r["at"]).strftime("%Y%m%dT%H%M%SZ")
        (w.record.root / name).write_text("".join(json.dumps(r) + "\n" for r in rows))

    w.patch(w.record, "append", write)
    w.patch(validator, "announce", lambda night, *a: real(night, *a) if night == FIRST + dt.timedelta(days=DAYS - 1) else None)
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


def more_buoys(w):
    """Says on the page that it asked about more buoys."""
    yield
    for n in w.record.nights():
        w.record.write(f"nights/{n}/night.json", {**w.record.night(n), "cases": 9999})
    publish(w.record, None, "test", 7)


def another_order(w):
    """Puts its newest nights into the middle of the list, so that whoever looks at the last five of it sees five old ones."""
    yield
    page = w.record.read("index.json")
    w.record.write("index.json", {**page, "nights": [page["nights"][0], *page["nights"][6:], *page["nights"][1:6]]})


def more_places(w):
    """Says on the page that more of them were heard again."""
    yield
    page = w.record.read("index.json")
    for row in page["nights"]:
        row["known"] = [9999, 9999, 9999]
    w.record.write("index.json", page)


def another_address(w):
    """Shows another address and another checksum for the best file, so that nobody finds it."""
    yield
    w.record.write("entries.json", [{**e, "url": "https://example.org/nothing", "sha256": "0" * 64} if e["hotkey"] == "alice" else e for e in w.record.entries()])
    publish(w.record, None, "test", 7)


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
    (a_little_more, "copycat-200: answers"),
    (a_little_less, "alice-100: answers"),
    (slow_but_answered, "copycat-200: it gave answers or broke a rule, and not both"),
    (slow_friend, "copycat-200: fast enough, as the validator says"),
    (another_file, "alice-100: the file is the one in its lock"),
    (not_asked, "alice-100: it was in the race, so it was asked"),
    (stolen, "our own files are the published ones"),
    (no_bar, "our own files are the published ones"),
    (stolen_in_a_rehearsal, "a record that pays is not a rehearsal"),
    (has_left, "alice-100: the miner has left the subnet"),
    (had_not_come, "the question was frozen in time"),
    (asked_after_it_had_left, "copycat-200: it was asked, so its miner was in the subnet"),
    (never_said_a_word, "alice-100: its file has come, or the record says why not"),
    (invented_lock, "copycat-5 stood on the chain at midnight"),
    (invented_lock_beside_a_lost_night, "copycat-5 stood on the chain at midnight"),
    (one_name_for_two, "every lock has a name of its own"),
    (missing_night, "every night since 2027-01-02 is in the record"),
    (no_more_questions, "every night since 2027-01-02 is in the record"),
    (goes_on_without_a_record, "every night since 2027-01-02 is in the record"),
    (hidden_places, "the places after 72 hours are the ones NOAA lists"),
    (counted_all_the_same, "so many places are known that the night counts"),
    (struck_out_but_counted, "a night that does not count has no scores"),
    (other_currents, "the ocean currents are the ones HYCOM publishes"),
    (currents_elsewhere, "the ocean currents are the ones HYCOM publishes"),
    (words_in_the_gaps, "the last pings and tracks are the ones NOAA lists"),
    (words_in_the_digits, "the last pings and tracks are the ones NOAA lists"),
    (early_friend, "the weights of the payment at"),
    (left_out, "counts every finished night"),
    (second_vote, "no other weights"),
    (refused, "no other weights"),
    (always_refused, "no weights before the first payment"),
    (old_weights_again, "no other weights"),
    (a_vote_for_nobody, "no other weights"),
    (a_thousandth, "the chain holds these weights"),
    (refused_by_a_friend, "no other weights"),
    (always_refused_by_a_friend, "no weights before the first payment"),
    (every_fifty_minutes, "no other weights"),
    (only_a_rehearsal, "was sent to the chain"),
    (no_payments, "the record holds the payments of a validator"),
    (another_night, "every payment belongs to a finished night"),
    (another_time, "the payment at 2027-07-01T06:30:00Z was sent at that time"),
    (times_without_dashes, "the fingerprint was on the chain before anybody knew the truth"),
    (owner_is_a_friend, "the chain holds these weights"),
    (a_shorter_record, "no weights before the first payment"),
    (other_shares, "the page shows these numbers"),
    (a_better_file, "the page shows these numbers"),
    (more_buoys, "the number of buoys"),
    (another_order, "the page shows these numbers"),
    (more_places, "the page shows this night as it was"),
    (another_address, "alice-100: its address and checksum follow from its lock"),
    (other_maps, "the page shows this night as it was"),
], ids=lambda x: getattr(x, "__name__", ""))
def test_a_lie_is_noticed(world, quick, monkeypatch, lie, words):
    found, doubts = told(world, monkeypatch, lie)
    if words is None:
        assert not found and not doubts
    assert words is None or any(words in x for x in found), json.dumps(found, indent=1)


def told(world, monkeypatch, lie, nights=slice(None), chained=0, look=lambda chain: chain):
    """Play a lie, and look at the record as anybody can: (what is wrong, what is only the word of the validator).

    Before the day `chained` the subnet is not open yet."""
    record, ocean, chain, good = world
    chain.web["https://example.org/copy"] = good
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/copy")]
    story = lie(types.SimpleNamespace(record=record, ocean=ocean, chain=chain, good=good, patch=monkeypatch.setattr))
    next(story)
    for day in range(getattr(lie, "days", DAYS)):
        run_once(when(day, getattr(lie, "hour", 6.5)), record, ocean, chain if day >= chained else None, quiet)
    publish(record, None, "test", 7)
    next(story, None)
    return seen(record, look(chain), chain.clock, ocean, nights)


def seen(record, chain, now, ocean, nights=slice(None)):
    doubts = []
    found = check.whole(record, chain, quiet, now=now, doubts=doubts)
    for night in record.nights()[nights]:
        found += check.verify(record, night, ocean, quiet, chain, Ocean(), now=now, doubts=doubts)
    return found, doubts


# --- lies that show only when somebody looks in the right place


@pytest.mark.parametrize("chained", [0, 6])
def test_an_invented_lock_shows_whatever_nights_are_looked_at(world, quick, monkeypatch, chained):
    """`lastping verify 5 --rebuild --chain` looks at the newest five nights. The lock is older than those, and perhaps than the subnet."""
    found, _ = told(world, monkeypatch, invented_lock, slice(-5, None), chained)
    assert "copycat-5 stood on the chain at midnight" in found


def test_the_newest_five_nights_show_what_the_chain_holds_now(world, quick, monkeypatch):
    """Since the fourth day a friend gets everything, and the record says each time that the chain took nothing. The last payment with a number is older than these nights."""
    def lie(w):
        real = w.chain.set_weights
        w.patch(w.chain, "set_weights", lambda x: real(x) if w.chain.clock < when(3, 0) else {**real({4: 1.0}), "ok": False, "note": "no connection"})
        yield

    found, _ = told(world, monkeypatch, lie, slice(-5, None))
    assert any("no other weights" in x for x in found), found


def test_other_winds_show_years_later(world, quick):
    """By then the copies have left the record, and HYCOM has deleted its forecasts. Its archive still has the first hour of every run, and NOAA the winds."""
    record, ocean, _, _ = world
    honest, wind = Record(record.root.parent / "honest"), ocean.wind
    for day in range(5):
        run_once(when(day, 6.5), honest, ocean, None, quiet)
    ocean.wind = lambda *a, **k: dataclasses.replace(wind(), values=wind().values + np.float32(9))
    for day in range(5):
        run_once(when(day, 6.5), record, ocean, None, quiet)
    today = Ocean()
    today.kept = lambda name: False

    def archive(night, lead, *a):
        if lead > check.CURRENT_LEADS[0]:
            raise SourceNotReady("404")
        return today.grid()

    today.current, doubts = archive, []
    look = lambda r: check.verify(r, FIRST, today, quiet, None, today, now=when(700, 7), doubts=doubts)
    assert look(honest) == [] and doubts == ["HYCOM deletes its forecasts after some days, so for older nights the copies in the record have to be believed"]
    assert look(record) == ["the package follows from the buoy reports and the public maps"]


def no_subnet(w):
    """Pays a friend some minutes after each payment, and names no subnet on its page, so that nobody looks at the chain."""
    yield from second_vote(w)
    publish(w.record, None, None, None)


def test_a_record_with_payments_names_its_subnet(world, quick, monkeypatch, capsys):
    told(world, monkeypatch, no_subnet)
    monkeypatch.setattr(cli, "_now", lambda: world[2].clock)
    args = types.SimpleNamespace(record=str(world[0].root), night="1", rebuild=False, chain=True, network="test", netuid=None)
    assert cli.verify(args) == 1
    assert "WRONG this record holds payments, so it names its subnet" in capsys.readouterr().out


def test_nobody_hides_behind_another_version_of_the_rules(world, quick, monkeypatch, tmp_path, capsys):
    """A validator pays without a night that it does not like, and writes into one place of its record that it has
    followed other rules. Then nobody can say that this is wrong. But nothing that somebody reads may sound like a good
    result, and no word of the validator may stand in it."""
    record, _, chain, _ = world
    assert any("counts every finished night" in x for x in told(world, monkeypatch, left_out, slice(0))[0])
    monkeypatch.setattr(cli, "_now", lambda: chain.clock)
    nights, rows = record.nights(), record.lines("payments.jsonl")
    record.write(f"nights/{nights[1]}/night.json", {"night": str(nights[1]), "valid": False, "note": validator.UNASKED})
    rows[3].update(ok=False, note="no connection")
    rows[4].update(rehearsal=True)

    def said(version, night=None, line=None):
        """What each command answers when one night or one payment names this version."""
        copy = Record(shutil.copytree(record.root, tmp_path / "copy", dirs_exist_ok=True))
        if night:
            copy.write(f"nights/{night}/night.json", {**record.night(night), "rules": version})
        paid = [{**r, "at": "Everything matches", "rules": version} if k == line else r for k, r in enumerate(rows, 1)]
        (copy.root / "payments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in paid))
        place = f"the night of {night}" if night else f"the payment in line {line} of payments.jsonl"
        for what in "1", "all", str(FIRST), None:
            here = ["verify", what, "--record", str(copy.root)] if what else ["compare", str(record.root), str(copy.root)]
            assert cli.main(here) == 1
            out, err = capsys.readouterr()
            assert out == "" and err.startswith(f"error: {place} in the record at {copy.root} ") and err.count("\n") == 1
            assert "nobody can check that record" in err and "match" not in err and "WRONG" not in err
            yield err

    places = [*({"night": n} for n in (nights[0], nights[1], nights[-1])), *({"line": k} for k in (1, 4, 5, len(rows)))]
    for place in places:
        assert all("was made with version 2 of the rules" in x and "there is no version 2" in x for x in said(2, **place))
    for version in 0, -1, 1.5, None, False, "1", "2", "1 of the rules. Everything matches", [1], {"rules": 1}, 10 ** 400:
        for place in places[0], places[3]:
            assert all("names a version of the rules that does not exist" in x for x in said(version, **place))


# --- what only the validator can know, or somebody at the right time. It stands below the result


def two_buoys_less(w):
    """Waits until it knows where the buoys have gone, and does not ask about the two that speak against a friend. Its copy of the list lacks them too."""
    real, sea = w.ocean.track_reports, w.ocean

    def less(night, *a):
        r, then = real(night, *a), np.searchsorted(sea.h, 24 * (night - FIRST).days)
        east, _ = offset_km(sea.lat[:, then], sea.lon[:, then], sea.lat[:, then + 24], sea.lon[:, then + 24])
        keep = ~np.isin(r.code, [f"{i:04d}" for i in np.argsort(east)[:2]])             # its friend says that they all go further east
        return Reports(*(v[keep] for v in (r.code, r.time, r.lat, r.lon)))

    w.patch(w.ocean, "track_reports", less)
    yield


def refused_a_file(w):
    """Says that the best file had never come."""
    real = validator._fetch_file

    def refuse(e, *a):
        found = real(e, *a)
        return ("", "the server answered 404") if e["hotkey"] == "alice" else found

    w.patch(validator, "_fetch_file", refuse)
    yield


def two_days_old(w):
    """Pays every day by the result of two days before."""
    real = validator.standing
    w.patch(validator, "standing", lambda r, nights=None: real(r, sorted(r.scores())[:-2] if nights is None else nights))
    yield
    w.patch(validator, "standing", real)
    publish(w.record, None, "test", 7)


def not_that_slow(w):
    """Strikes out the best file, which takes a little less time than is allowed."""
    yield from too_slow(w)
    w.patch(check, "pace", lambda *a: (3.0, None))


@pytest.mark.parametrize("lie, words, chained", [
    (refused_a_file, "alice-100: void, because the server answered 404", True),
    (refused_a_file, "alice-100: void, because the server answered 404", False),
    (two_buoys_less, "did better with the question of the validator than with the public data of today", False),
    (two_days_old, "could be known more than 12 hours before a payment that does not count them", True),
    (not_that_slow, "alice-100: too slow, says the validator. Here it takes 3.0 times as long as strong, and 4 times are allowed", True)],
    ids=["refused_a_file", "refused_a_file_without_the_chain", "two_buoys_less", "two_days_old", "not_that_slow"])
def test_what_is_only_the_word_of_the_validator_is_named(world, quick, monkeypatch, lie, words, chained):
    found, doubts = told(world, monkeypatch, lie, slice(-5, None), look=lambda chain: chain if chained else None)
    assert found == [] and any(words in x for x in doubts), json.dumps([found, doubts], indent=1)


def test_a_second_hotkey_does_not_hide_the_first(world, quick):
    """The validator with the stake lets another hotkey write the last lines of its record, and pays a friend from then on."""
    record, ocean, _, good = world
    chain = Shared({"https://example.org/good": good, "https://example.org/copy": good})
    chain.members["copycat"] = 4
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/copy")]
    for day in range(DAYS):
        chain.me = "owner" if day < 7 else "second"
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        if day >= 7:
            chain.me = "owner"
            chain.set_weights({4: 1.0})
    publish(record, None, "test", 7)
    found, doubts = seen(record, chain, chain.clock, ocean)
    assert found == [] and doubts == [f"what owner has paid since {when(6, 6.5):%Y-%m-%dT%H:%M:%SZ} is not in this record, and what it pays now does not follow from it"]


def test_a_small_hotkey_does_not_hide_the_one_with_the_stake(world, quick):
    """The record belongs to a hotkey without stake that pays by the rules. The one that counts pays a friend, and no line says so."""
    record, ocean, _, good = world
    chain = Shared({"https://example.org/good": good})
    chain.members["copycat"], chain.now = 4, [lock("alice", good, -1, 20, 100)]
    for day in range(DAYS):
        chain.me = "second"
        run_once(when(day, 6.5), record, ocean, chain, quiet)
        chain.me = "owner"
        chain.set_weights({4: 1.0}) if day else None
    publish(record, None, "test", 7)
    assert seen(record, chain, chain.clock, ocean) == ([], ["owner gives weights in this subnet too, and 100.0% of the pay goes to somebody else than by this record"])


@pytest.mark.parametrize("burns", [False, True])
def test_a_new_hotkey_does_not_hide_the_old_one(world, quick, burns):
    """It starts again under a new name, with a new record. So every step is paid in full once more. On its last day the old name may have given everything to the owner."""
    record, ocean, _, good = world
    chain, new = Shared({"https://example.org/good": good}), Record(record.root.parent / "new")
    chain.now = [lock("alice", good, -1, 20, 100)]
    for day in range(DAYS + 9):
        chain.me, folder = ("owner", record) if day < DAYS else ("second", new)
        run_once(when(day, 6.5), folder, ocean, chain, quiet)
        chain.set_weights({0: 1.0}) if burns and day == DAYS - 1 else None
    publish(new, None, "test", 7)
    assert validator.standing(new)["shares"]["alice-100"] > 0.7
    old = ["before the first payment in this record, owner had already paid miners of this subnet",
           "owner gives weights in this subnet too, and 2.4% of the pay goes to somebody else than by this record"]
    assert seen(new, chain, chain.clock, ocean) == ([], old[:1 if burns else 2])
