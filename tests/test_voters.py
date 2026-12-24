"""Who votes, and whose answers stand behind each vote. The chain is made up here, tests/test_chain_local.py asks a real one."""

import datetime as dt

import pytest

from lastping import cli, validator, voters
from lastping.locks import mark
from lastping.record import Record

DAY = dt.date(2027, 1, 5)
ANSWERS, OTHERS = "a" * 64, "b" * 64


class Chain:
    netuid = 7

    def __init__(self, marks, stake=None, votes=None):
        self.members = {who: k for k, who in enumerate(marks)}
        self.marks, self.votes = marks, votes or {k: {9: 1.0} for k in self.members.values()}
        self.held = stake or {k: 1.0 for k in self.members.values()}
        self.asked = []

    def uids(self, block=None):
        return {**self.members, "miner": 9}

    def weights(self, block=None):
        self.asked.append(block)
        return self.votes

    def voices(self, block=None):
        self.asked.append(block)
        return {k: (self.held.get(k, 0.0), 0.5, 1200 + k) for k in (*self.members.values(), 9)}

    def block(self):
        return 1234

    def time_of(self, block):
        return dt.datetime(2027, 1, 5, 7, block - 1200, tzinfo=dt.timezone.utc)

    def fingerprint(self, hotkey, before=None, block=None):
        self.asked.append(block)
        return self.marks[hotkey]


@pytest.fixture
def record(tmp_path):
    return keep(tmp_path / "record", ANSWERS)


def keep(folder, value):
    record = Record(folder)
    record.write(f"nights/{DAY}/night.json", {"night": str(DAY), "valid": True, "fingerprint": value})
    return record


def test_each_vote_says_whose_answers_stand_behind_it(record, tmp_path):
    first = mark(DAY, "first", ANSWERS)
    chain = Chain({"first": first, "second": mark(DAY, "second", ANSWERS), "own": mark(DAY, "own", OTHERS), "lazy": first,
                   "stranger": mark(DAY, "stranger", "c" * 64), "silent": None, "chatty": "hello"})
    rows = voters.look(chain, record, {"own": keep(tmp_path / "own", OTHERS)})
    assert {r["hotkey"]: (r["work"], r["night"], r["copied_from"]) for r in rows} == {
        "first": ("this record", str(DAY), None), "second": ("this record", str(DAY), None), "own": ("own record", str(DAY), None),
        "lazy": ("copied", str(DAY), 0), "stranger": ("unknown", str(DAY), None), "silent": ("none", None, None), "chatty": ("none", None, None)}
    assert [r["uid"] for r in rows] == list(range(7)) and rows[0] == {
        "uid": 0, "hotkey": "first", "stake": pytest.approx(1 / 7), "trust": 0.5, "voted_at": "2027-01-05T07:00:00Z", "night": str(DAY),
        "work": "this record", "copied_from": None}


def test_a_copy_is_a_copy_even_when_the_copier_has_the_smaller_number(record):
    rows = voters.look(Chain({"lazy": mark(DAY, "first", ANSWERS), "first": mark(DAY, "first", ANSWERS)}), record)
    assert [(r["work"], r["copied_from"]) for r in rows] == [("copied", 1), ("this record", None)]


def test_everything_is_read_after_one_and_the_same_block(record):
    chain = Chain({"first": mark(DAY, "first", ANSWERS)})
    assert voters.board(chain, record)["block"] == 1234 and set(chain.asked) == {1234}


def test_who_never_voted_is_no_voter_and_the_largest_stake_comes_first(record):
    marks = {"small": None, "mute": None, "large": None}
    rows = voters.look(Chain(marks, {0: 1.0, 1: 5.0, 2: 3.0}, {0: {9: 1.0}, 1: {}, 2: {9: 1.0}}), record)
    assert [(r["hotkey"], r["stake"]) for r in rows] == [("large", pytest.approx(3 / 9)), ("small", pytest.approx(1 / 9))]


def test_a_record_that_cannot_be_read_accuses_nobody(record):
    class Gone:
        def night(self, night):
            raise OSError("no connection")

    rows = voters.look(Chain({"own": mark(DAY, "own", OTHERS)}), record, {"own": Gone()})
    assert rows[0]["work"] == "unread"


@pytest.mark.parametrize("text", ["lastping1:", "lastping1:x:y", "lastping1:2027-13-05:" + "0" * 64, "lastping1:2027-01-05", "lastping1:../../etc:" + "0" * 64,
                                  "lastping1:2027-01-05:" + "0" * 64 + ":more"])
def test_nonsense_on_the_chain_is_no_fingerprint_and_breaks_nothing(record, text):
    assert voters.look(Chain({"odd": text}), record)[0]["work"] == "none"


def test_the_nightly_job_writes_the_table_and_goes_on_without_it(record, monkeypatch, capsys):
    record.write(f"nights/{DAY}/night.json", {"night": str(DAY), "valid": False, "fingerprint": ANSWERS})
    record.write("labels.json", {"first": {"name": "Our own server", "ours": True}})
    chain = Chain({"first": mark(DAY, "first", ANSWERS)})
    monkeypatch.setattr(cli, "_chain", lambda a, sign=True: chain)
    monkeypatch.setattr(validator, "run_once", lambda *a, **k: {"trouble": []})
    call, table = ["run", "--record", str(record.root), "--network", "test", "--netuid", "7"], lambda: record.read("index.json")["validators"]
    assert cli.main(call) == 0
    assert table()["block"] == 1234 and table()["rows"][0]["work"] == "this record" and table()["rows"][0]["label"] == {"name": "Our own server", "ours": True}
    chain.voices = lambda block=None: 1 / 0
    before = table()
    assert cli.main(call) == 0 and table() == before
    assert "table of the validators: ZeroDivisionError" in capsys.readouterr().out
    assert cli.main([*call[:3], "--no-chain"]) == 0 and table() is None


def test_a_job_that_only_does_the_exam_draws_no_maps_for_others(record, monkeypatch):
    seen = []
    monkeypatch.setattr(validator, "run_once", lambda *a, **k: {"trouble": []})
    monkeypatch.setattr("lastping.view.publish", lambda record, sources, *a, **k: seen.append(sources))
    for more in ([], ["--exam-only"]):
        assert cli.main(["run", "--record", str(record.root), "--no-chain", *more]) == 0
    assert seen[0] is not None and seen[1] is None
