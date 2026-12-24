"""A validator that lies. Whoever runs `lastping verify all --chain` has to notice every lie that can be noticed at all."""

import dataclasses
import datetime as dt
import hashlib
import json

import pytest
from test_runner import simple
from test_validator import FIRST, Ocean, lock, quiet, run_once, when, world  # noqa: F401

from lastping import check, validator
from lastping.view import publish

DAYS, KNOWN = 11, {}


@pytest.fixture
def quick(monkeypatch):
    """The same file gives the same answer to the same question, so nobody has to run it twice."""
    real = validator.predict

    def predict(path, inputs, **k):
        key = hashlib.sha256(path.read_bytes() + inputs["place"].tobytes()).hexdigest()
        KNOWN.setdefault(key, None)
        KNOWN[key] = KNOWN[key] or real(path, inputs)
        return KNOWN[key]

    for part in validator, check:
        monkeypatch.setattr(part, "predict", predict)


def nothing(record, chain, good, patch):
    yield


def too_slow(record, chain, good, patch):
    """Strikes out the best file and writes long times beside all others, so that the machine looks slow."""
    real = validator._patiently

    def slow(night, e, *a):
        if e["hotkey"] == "alice":
            raise validator.TooSlow(validator.SLOW)
        return dataclasses.replace(real(night, e, *a), seconds=1000.0)

    patch(validator, "_patiently", slow)
    yield


def another_file(record, chain, good, patch):
    """Runs a bad file under the name of the best one."""
    bad = simple(record.root.parent / "bad.onnx", (1, -30, 0, 24, 24, 0)).read_bytes()
    record.keep_file(hashlib.sha256(bad).hexdigest(), bad)
    real = validator._answer
    patch(validator, "_answer", lambda night, e, *a: real(night, {**e, "sha256": hashlib.sha256(bad).hexdigest()} if e["hotkey"] == "alice" else e, *a))
    yield


def not_asked(record, chain, good, patch):
    """Simply leaves a file out."""
    real = validator._answer
    patch(validator, "_answer", lambda night, e, *a: None if e["hotkey"] == "alice" else real(night, e, *a))
    yield


def has_left(record, chain, good, patch):
    """Says that a miner is gone who is still there."""
    real = validator.ask
    patch(validator, "ask", lambda night, now, r, s, members, log: real(night, now, r, s, {"copycat"}, log))
    yield


def early_friend(record, chain, good, patch):
    """Pays a friend before the first night is finished."""
    real = validator.to_weights
    patch(validator, "to_weights", lambda *a: real(*a) if len(chain.sent) >= 3 else ({4: 1.0}, []))
    yield


def left_out(record, chain, good, patch):
    """Does not count a night that it does not like."""
    real = validator.standing
    patch(validator, "standing", lambda r, nights=None: real(r, nights or [n for n in r.scores() if n != FIRST + dt.timedelta(days=2)]))
    yield


def stolen(record, chain, good, patch):
    """Puts the best file among its own, where it is worth nothing to its miner."""
    (validator.BASE_FILES / "stolen.onnx").write_bytes(good)
    patch(validator, "BASES", (*validator.BASES, "stolen"))
    yield
    patch(validator, "BASES", validator.BASES[:-1])


def second_vote(record, chain, good, patch):
    """Pays as the record says, and some minutes later a friend."""
    real = chain.set_weights
    patch(chain, "set_weights", lambda w: (real(w), chain.sent.append({4: 1.0}))[0])
    yield


def refused(record, chain, good, patch):
    """Pays a friend and says that the chain took nothing."""
    real = chain.set_weights
    patch(chain, "set_weights", lambda w: real(w) if len(chain.sent) != 8 else (real({4: 1.0}), {"ok": False, "note": "no connection", "hotkey": "owner"})[1])
    yield


def only_a_rehearsal(record, chain, good, patch):
    """Pays a friend and marks the payments as a rehearsal."""
    real = chain.set_weights
    patch(chain, "set_weights", lambda w: {**real({4: 1.0}), "rehearsal": True})
    yield


def missing_night(record, chain, good, patch):
    """Says nothing at all about one night."""
    real = validator.ask
    patch(validator, "ask", lambda night, *a: None if night == FIRST + dt.timedelta(days=2) else real(night, *a))
    yield


def other_page(record, chain, good, patch):
    """Shows other shares on the page than it pays."""
    yield
    page = record.read("index.json")
    rows = {r["hotkey"]: r for r in page["line"]}
    rows["alice"]["share"], rows["copycat"]["share"] = rows["copycat"]["share"], rows["alice"]["share"]
    record.write("index.json", page)


def owner_is_a_friend(record, chain, good, patch):
    """Burns nothing: what nobody earned goes to a friend."""
    patch(chain, "owner_uid", lambda block=None: 4)
    yield
    patch(chain, "owner_uid", lambda block=None: 0)


@pytest.mark.parametrize("lie, words", [
    (nothing, None),
    (too_slow, "alice-100: too slow, as the validator says"),
    (another_file, "alice-100: the file is the one in its lock"),
    (not_asked, "alice-100: it was in the race, so it was asked"),
    (has_left, "alice-100: the miner has left the subnet"),
    (early_friend, "the weights of the payment at"),
    (left_out, "counts every finished night"),
    (stolen, "our own files are the published ones"),
    (second_vote, "no other weights"),
    (refused, "no other weights"),
    (only_a_rehearsal, "was sent to the chain"),
    (missing_night, "the night before is in the record"),
    (other_page, "the page shows these shares"),
    (owner_is_a_friend, "the chain holds these weights"),
], ids=lambda x: getattr(x, "__name__", ""))
def test_a_lie_is_noticed(world, quick, monkeypatch, lie, words):
    record, ocean, chain, good = world
    chain.web["https://example.org/copy"] = good
    chain.now = [lock("alice", good, -1, 20, 100), lock("copycat", good, -1, 21, 200, "https://example.org/copy")]
    story = lie(record, chain, good, monkeypatch.setattr)
    next(story)
    for day in range(DAYS):
        chain.clock = when(day, 6.5)
        run_once(chain.clock, record, ocean, chain, quiet)
    publish(record, None, "test", 7)
    next(story, None)
    found, doubts = [], []
    for night in record.nights():
        found += check.verify(record, night, ocean, quiet, chain, Ocean(), now=chain.clock, doubts=doubts)
    assert not doubts
    assert found == [] if words is None else any(words in x for x in found), json.dumps(found, indent=1)
