import dataclasses
import datetime as dt
import gzip
import json
import pathlib
import re
import shutil
import sys
import tomllib
import types

import numpy as np
import pytest
from test_runner import simple
from test_validator import FIRST, N, Ocean, quiet, when

import lastping
from lastping import check, cli, config, sources, validator
from lastping.cli import main
from lastping.kit.dataset import Dataset
from lastping.record import Record
from lastping.sources import Grid, SourceNotReady, Sources
from lastping.validator import run_once
from lastping.view import board, publish


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    """Four nights without a chain. The first one is finished."""
    folder = tmp_path_factory.mktemp("view")
    (folder / "files").mkdir()
    for name, size in ("starter", 25), ("plain", 30), ("strong", 24):
        simple(folder / "files" / f"{name}.onnx", (1, 0, 0, size, size, 0))
    patch = pytest.MonkeyPatch()
    patch.setattr(validator, "BASE_FILES", folder / "files")
    for part in validator, cli:                                        # these files are so small that a hiccup counts more than their work
        patch.setattr(part, "MAX_PACE", 1000.0)
    patch.setattr(validator, "BASES", ("starter", "plain", "strong"))
    for part in validator, check:
        patch.setattr(part, "MIN_CASES", 60)
    patch.setattr(cli, "_now", lambda: when(3, 7))
    record, ocean = Record(folder / "record"), Ocean()
    for day in range(4):
        run_once(when(day, 6.5), record, ocean, None, quiet)
    publish(record, ocean, "test", 7, now=when(3, 6.5))
    yield record, folder
    patch.undo()


def test_the_index_tells_what_is_known(published):
    x = published[0].read("index.json")
    assert (x["network"], x["netuid"], x["replay"], x["updated_at"]) == ("test", 7, False, "2027-01-05T06:30:00Z")
    assert [n["night"] for n in x["nights"]] == [str(FIRST + dt.timedelta(days=k)) for k in range(4)]
    assert [[k is not None for k in n["known"]] for n in x["nights"]] == [[True] * 3, [True, True, False], [True, False, False], [False] * 3]
    assert x["nights"][0]["known"] == [N] * 3 and x["nights"][0]["shown"] == x["best"] == "strong"
    assert [e["key"] for e in x["line"]] == ["starter", "plain", "strong"] and x["burned"] == 1
    score, *swept = x["scores"][str(FIRST)]["strong"]
    assert score > 0 and swept == sorted(swept)


def test_a_file_is_called_after_the_github_account_that_it_came_from(published, tmp_path):
    """Its hotkey has signed the address, and the file was there in time. Whoever locks a copy with the same address later gets no name out of it."""
    other, raw = Record(shutil.copytree(published[0].root, tmp_path / "copy")), "https://raw.githubusercontent.com/"
    box, second, chosen = "https://box.lastping.org/f/", "https://lastping.pages.dev/f/", {"about": "one-button miner"}
    rows = [("early", raw + "ayse/m/main/a.onnx", "gone"), ("ayse", raw + "ayse/m/main/a.onnx", "ok"), ("thief", raw + "Ayse/m/main/a.onnx", "ok"),
            ("ali", "https://ali-k.github.io/a.onnx", "ok"), ("web", "https://example.org/ayse/a.onnx", "ok"), ("known", raw + "zeynep/m/main/a.onnx", "ok"),
            ("ours", raw + "furkan3152/m/main/a.onnx", "ok"), ("button", box + "deniz-7/0123456789abcdef.onnx", "ok"), ("again", box + "deniz-7/fedcba9876543210.onnx", "ok"),
            ("ayse2", second + "ayse/0123456789abcdef.onnx", "ok"), ("fake", "https://example.org/f/deniz-7/0123456789abcdef.onnx", "ok"),
            ("fake2", "https://box.lastping.org.example.org/f/deniz-7/0123456789abcdef.onnx", "ok")]
    other.write("entries.json", [*other.entries(), *({"key": f"{hotkey}-{k}", "hotkey": hotkey, "text": "", "block": k, "index": 0, "locked_at": 1.0, "sha256": "a" * 64,
                                                      "url": url, "status": status, "note": ""} for k, (hotkey, url, status) in enumerate(rows))])
    other.write("labels.json", {"known": {"about": "invited by the founder"}, "ours": {"name": "Our entry", "ours": True}})
    assert {r["hotkey"]: r["label"] for r in board(other)["line"] if not r["base"]} == {
        "early": {}, "ayse": {"name": "ayse on GitHub"}, "thief": {}, "ali": {"name": "ali-k on GitHub"}, "web": {},
        "known": {"name": "zeynep on GitHub", "about": "invited by the founder"}, "ours": {"name": "Our entry", "ours": True},
        "button": {"name": "deniz-7", **chosen}, "again": {}, "ayse2": {"name": "ayse", **chosen}, "fake": {}, "fake2": {}}


def test_the_files_of_a_night_can_be_read_back(published):
    record, ocean = published[0], Ocean()
    night = record.root / f"nights/{FIRST}"
    v, p = json.loads((night / "view.json").read_text()), record.package(FIRST)
    assert np.allclose(np.reshape(v["maps"], (N, 3, v["ellipses"], 6)), record.maps(FIRST, "strong"), atol=0.01)
    assert np.allclose(np.array(v["truth"]).transpose(1, 0, 2), record.truth(FIRST), atol=0.01)
    assert len(v["wind"]) == N * 6 and all(s >= 0 for s in v["swept"][0])
    t = np.frombuffer(gzip.decompress((night / "tracks.bin").read_bytes()), "<i2").reshape(N, 121, 2)
    assert np.array_equal(t[..., 0] == -32768, p.inputs["track_ok"] == 0)
    assert np.abs(t[:, 24] * 0.05 - p.inputs["track"][:, 24]).max() < 0.03
    b = gzip.decompress((night / "world.bin").read_bytes())
    size = int.from_bytes(b[:4], "little")
    head = json.loads(b[4:4 + size])
    assert [l["name"] for l in head["layers"]] == ["wind", "current", "satellite"]
    assert len(b) == 4 + size + sum(int(np.prod(l["shape"])) for l in head["layers"])
    wind = head["layers"][0]
    first = np.frombuffer(b, "i1", int(np.prod(wind["shape"])), 4 + size).reshape(wind["shape"]) * wind["unit"]
    assert np.allclose(first[0, :, 90, 0], ocean.grid().at(0.0, 0.0), atol=wind["unit"] / 2 + 1e-6)


def test_a_night_that_did_not_change_is_left_alone(published):
    record, _ = published
    path = record.root / f"nights/{FIRST}/view.json"
    before = path.stat().st_mtime_ns
    publish(record, Ocean(), "test", 7)
    assert path.stat().st_mtime_ns == before


def test_large_old_files_leave_the_folder(published, tmp_path):
    """The page can hold 1 GB. The history of the repository keeps what leaves."""
    other = Record(shutil.copytree(published[0].root, tmp_path / "copy"))
    old, kept = ("raw/wind/2027010218_006.npz", "raw/reports/2027-01-02.csv.gz"), ("raw/wind/2027010318_006.npz", "raw/reports/2027-01-03.csv.gz")
    for name in (*old, *kept):
        other.write(name, {})
    before = {p.relative_to(other.root).as_posix() for p in other.root.rglob("*") if p.is_file()}
    now = when(17, 6.5)                                                                        # 19 January
    publish(other, Ocean(), "test", 7, now=now)
    other.tidy(now)
    publish(other, Ocean(), "test", 7, now=now)
    after = {p.relative_to(other.root).as_posix() for p in other.root.rglob("*") if p.is_file()}
    assert before - after == {*old, f"nights/{FIRST}/world.bin"} and not after - before
    assert [n["world"] for n in other.read("index.json")["nights"]] == [False, True, True, True]


def test_status_exam_and_verify(published, capsys):
    record, folder = published
    here = ["--record", str(record.root)]
    assert main(["status", *here]) == 0
    said, index = capsys.readouterr().out, record.read("index.json")
    assert "subnet 7 on test" in said and "paid so far" not in said and index["reached"] is None
    record.write("index.json", {**index, "reached": {"less": 0.263, "night": "2027-01-09"}})
    assert main(["status", *here]) == 0
    assert "paid so far: up to 26.3% less sea than our own best file, reached on 2027-01-09" in capsys.readouterr().out
    record.write("index.json", index)
    good = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))
    assert main(["exam", str(good), *here]) == 0
    said = capsys.readouterr().out
    assert str(FIRST) in said and "against the file to beat (strong): -" in said and "do not lock" not in said
    assert main(["exam", str(simple(folder / "worse.onnx", (1, 0, 0, 25, 25, 0))), *here]) == 0
    assert "do not lock this file" in capsys.readouterr().out
    assert main(["verify", str(FIRST), *here]) == 0
    capsys.readouterr()
    nights = lambda: [x for x in capsys.readouterr().out.splitlines() if x.startswith("20")]
    assert main(["verify", "all", *here]) == 0 and nights() == [str(FIRST + dt.timedelta(days=k)) for k in range(4)]
    assert main(["verify", "2", *here]) == 0 and nights() == [str(FIRST + dt.timedelta(days=k)) for k in (2, 3)]
    record.write("index.json", {**index, "burned": 0.5})                       # no single night shows this
    assert main(["verify", "1", *here]) == 1 and "WRONG the page shows these numbers" in capsys.readouterr().out
    record.write("index.json", index)


def test_the_last_line_of_the_check_says_when_something_cannot_be_proven(published, monkeypatch, capsys):
    from lastping import check

    here, whole = ["verify", "1", "--record", str(published[0].root)], check.whole
    assert main(here) == 0 and capsys.readouterr().out.splitlines()[-1] == "everything matches"
    monkeypatch.setattr(check, "whole", lambda *a, doubts=None, **k: doubts.append("x was not at its address in time") or whole(*a, doubts=doubts, **k))
    assert main(here) == 0
    assert capsys.readouterr().out.splitlines()[-2:] == ["everything that can be proven matches", "      only the word of the validator: x was not at its address in time"]


def test_a_check_with_new_downloads_leaves_the_record_as_it_was(published, tmp_path, monkeypatch):
    """What an old night needs has left the record. It is fetched again, but not into the folder that is being checked."""
    record, calm = Record(shutil.copytree(published[0].root, tmp_path / "record")), Grid(np.ones((2, 10, 10), "f4"), -90, 20, 0, 36, "https://example.org/map", "00")
    for kind in "wind", "current", "satellite":
        monkeypatch.setattr(Sources, f"_fetch_{kind}", staticmethod(lambda *a: calm))
    monkeypatch.setattr(sources, "_get", lambda *a, **k: (_ for _ in ()).throw(SourceNotReady("no web in a test")))
    for day in range(-6, 4):                                                 # the reports are still there
        night = FIRST + dt.timedelta(days=day)
        record.save_bytes(f"raw/reports/{night}.csv.gz", gzip.compress(sources.dump_reports(Ocean().reports(night))))
    before = {str(p) for p in record.root.rglob("*")}
    main(["verify", str(FIRST), "--rebuild", "--record", str(record.root)])
    assert {str(p) for p in record.root.rglob("*")} == before


def test_exam_and_lock_say_how_long_a_file_takes_beside_ours(published, monkeypatch, capsys):
    """A miner sees at home what a validator will see: both files run on the same machine."""
    from lastping import runner

    record, folder = published
    good, real, slow = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0)), runner.predict, [1.3]
    own = good.read_bytes()
    monkeypatch.setattr(cli, "MAX_PACE", 4.0)
    monkeypatch.setattr(runner, "predict", lambda path, x, **k: dataclasses.replace(real(path, x), seconds=slow[0] if path.read_bytes() == own else 1.0))
    here = [str(good), "--record", str(record.root)]
    assert main(["exam", *here]) == 0
    said = capsys.readouterr().out
    assert "takes 1.3 times as long as our strong formula" in said and "4 times are allowed" in said and "close" not in said
    slow[0] = 2.5
    assert main(["exam", *here]) == 0
    assert "That is too close" in capsys.readouterr().out
    slow[0] = 4.5
    assert main(["exam", *here]) == 1 and "it takes 4.5 times as long as our strong formula" in capsys.readouterr().out
    assert main(["lock", *here, "--url", "https://example.org/mine.onnx"]) == 1
    assert "takes 4.5 times as long as our strong formula" in capsys.readouterr().err


@pytest.fixture
def miner(published, monkeypatch, capsys):
    """Lock files as one miner: a call that takes the earlier locks of this hotkey, and the newest one on the chain."""
    record, folder = published
    entries, line = record.entries(), record.read("line.json")
    good = [str(simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))), "--url", "https://example.org/mine.onnx", "--record", str(record.root)]

    def locked(days, states=(), chain=None, *more):
        """`days` are those of the earlier locks, `states` what became of them. Returns the exit code, the words, and how many locks were sent."""
        rows = [{"key": f"me-{k}", "hotkey": "me", "text": "", "block": 10 + k, "index": 0, "locked_at": when(d, 20).timestamp(), "sha256": "a" * 64,
                 "url": "", "status": "ok", "note": ""} for k, d in enumerate(days)]
        record.write("entries.json", [*entries, *rows])
        record.write("line.json", {**line, "verdicts": {**line["verdicts"], **{f"me-{k}": {"status": s} for k, s in enumerate(states)}}})
        sent, me = [], types.SimpleNamespace(hotkey=types.SimpleNamespace(ss58_address="me"))
        monkeypatch.setattr(cli, "_chain", lambda a: types.SimpleNamespace(
            wallet=me, uids=lambda: {"me": 5}, newest_lock=lambda hotkey: chain, lock=lambda *x: sent.append(x) or {"ok": True}))
        capsys.readouterr()
        code, said = main(["lock", *good, *more]), capsys.readouterr()
        return code, said.out + said.err, len(sent)

    yield locked
    record.write("entries.json", entries)
    record.write("line.json", line)


def test_a_miner_does_not_throw_out_his_own_file_by_accident(miner):
    """Only the three newest locks of a hotkey are in the race. With a fourth one the oldest loses its place, and a copy of it could get its step."""
    code, said, sent = miner([-1, 0], ["waiting", "waiting"])
    assert (code, sent) == (0, 1) and "stays in the race until it does, or until you have locked three newer files" in said
    assert "can get in from 2027-01-13 06:00 UTC on" in said
    code, said, sent = miner([-1, 0, 1], ["waiting"] * 3)
    assert (code, sent) == (1, 0) and "throws out the one of 2027-01-01" in said and "a copy" in said and "--force" in said
    assert miner([-1, 0, 1], ["waiting"] * 3, None, "--force")[::2] == (0, 1)
    assert miner([-2, -1, 0, 1], ["waiting", "champion", "waiting", "waiting"])[::2] == (0, 1)              # the one of the third newest lock is decided
    assert miner([-1, 0], ["waiting"] * 2, (99, when(2, 20)))[::2] == (1, 0)                                # the record does not hold the newest lock yet
    assert miner([-1, 0, 2], ["waiting"] * 3, (12, when(2, 20)))[::2] == (1, 0)


def test_of_two_locks_on_one_day_only_the_last_one_counts(miner):
    """The chain keeps one lock for each hotkey, and the validators read it at midnight."""
    code, said, sent = miner([], [], (99, when(3, 2)))
    assert (code, sent) == (1, 0) and "at 02:00 UTC today" in said and "--force" in said
    assert miner([], [], (99, when(3, 2)), "--force")[::2] == (0, 1)
    assert miner([2], ["waiting"], (10, when(2, 20)))[::2] == (0, 1)


def test_a_subnet_that_is_not_open_yet(tmp_path, capsys):
    Record(tmp_path).write("index.json", {"netuid": None})
    call = types.SimpleNamespace(netuid=None, record=str(tmp_path), network="test")
    with pytest.raises(ValueError, match="not open yet"):
        cli._chain(call)


def test_an_idea_that_is_not_there_is_noticed_before_the_download(tmp_path, monkeypatch, capsys):
    pytest.importorskip("torch")
    monkeypatch.setattr(cli, "_local", lambda where: pytest.fail("downloaded for nothing"))
    assert main(["train", str(tmp_path / "x.onnx"), "--idea", str(tmp_path / "where.py")]) == 1 and "where.py" in capsys.readouterr().err


def test_verify_says_when_a_file_is_not_there(published, capsys):
    record, _ = published
    sha = record.read(f"nights/{FIRST}/night.json")["files"]["plain"]
    path = record.root / f"files/{sha}.onnx"
    body = path.read_bytes()
    path.unlink()
    capsys.readouterr()
    assert main(["verify", str(FIRST), "--record", str(record.root)]) == 1
    assert "WRONG plain: its file is in the record" in capsys.readouterr().out                # nobody could run it again
    path.write_bytes(body)


def test_one_command_trains_a_file(tmp_path, capsys):
    pytest.importorskip("torch")
    from test_kit import scene, straight

    x = {k: np.repeat(v.numpy(), 300, 0) for k, v in scene(straight, n=2).items()}
    x["track"] += np.random.default_rng(0).normal(0, 0.3, x["track"].shape).astype("f4") * (np.arange(121) > 0)[:, None]
    night = np.repeat(np.array(["2026-12-01", "2026-12-02"], "M8[D]"), 300)
    Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (600, 1, 1)), np.arange(600).astype(str), night, np.zeros(600, "i1")).save(tmp_path / "set.npz")
    out = tmp_path / "mine.onnx"
    assert main(["train", str(out), "--data", str(tmp_path / "set.npz"), "--kind", "wind", "--networks", "2", "--until", "2026-12-01"]) == 0
    assert "300 questions from 1 nights, the last one 2026-12-01" in capsys.readouterr().out
    maps = validator.predict(out, {k: v[:3] for k, v in x.items()}).maps
    assert np.allclose(maps[..., 0], [0.5, 0.5, 0, 0, 0]) and np.abs(maps[:, 2, 0, 1:3] - [36, 15]).max() < 25
    from lastping.cli import _learned_until

    assert _learned_until(out) == "2026-12-01"


def test_the_size_of_the_network_ends_up_in_the_file(tmp_path):
    pytest.importorskip("torch")
    from test_kit import scene, straight

    x = {k: v.numpy() for k, v in scene(straight, n=60).items()}
    Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (60, 1, 1)), np.arange(60).astype(str),
            np.repeat(np.datetime64("2026-12-01"), 60), np.zeros(60, "i1")).save(tmp_path / "set.npz")
    for size in "16", "256":
        assert main(["train", str(tmp_path / size), "--data", str(tmp_path / "set.npz"), "--kind", "starter", "--size", size]) == 0
    weights = 4 * (256 * 256 - 16 * 16)                                         # bytes of the middle layer alone
    assert (tmp_path / "256").stat().st_size - (tmp_path / "16").stat().st_size > weights


def test_the_autumn_of_last_year_and_nights_of_your_own_are_one_option_away(tmp_path, monkeypatch, capsys):
    pytest.importorskip("torch")
    from test_kit import scene, straight

    for name, night, n in ("now", "2026-11-01", 40), ("autumn", "2025-11-01", 60):
        x = {k: v.numpy() for k, v in scene(straight, n=n).items()}
        Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (n, 1, 1)), np.arange(n).astype(str),
                np.repeat(np.datetime64(night), n), np.zeros(n, "i1")).save(tmp_path / f"{name}.npz")
    monkeypatch.setattr("lastping.cli.AUTUMN", str(tmp_path / "autumn.npz"))
    assert main(["train", str(tmp_path / "x.onnx"), "--data", str(tmp_path / "now.npz"), "--kind", "plain", "--autumn"]) == 0
    assert "100 questions from 2 nights, the last one 2026-11-01" in capsys.readouterr().out
    monkeypatch.setattr("lastping.cli.TRAINING", (str(tmp_path / "now.npz"),))
    assert main(["train", str(tmp_path / "x.onnx"), "--kind", "plain", "--more", str(tmp_path / "autumn.npz")]) == 0      # nights that a miner made at home
    assert "100 questions from 2 nights, the last one 2026-11-01" in capsys.readouterr().out


def test_an_own_idea_ends_up_in_the_file(tmp_path):
    pytest.importorskip("torch")
    from test_kit import scene, straight

    x = {k: np.repeat(v.numpy(), 150, 0) for k, v in scene(straight, n=2).items()}
    x["place"][:, 1] = np.random.default_rng(0).uniform(-180, 180, 300)
    Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (300, 1, 1)), np.arange(300).astype(str),
            np.repeat(np.datetime64("2026-12-01"), 300), np.zeros(300, "i1")).save(tmp_path / "set.npz")
    moved = {}
    for name, more in (("without", []), ("with", ["--idea", str(pathlib.Path(__file__).parents[1] / "examples" / "where.py")])):
        assert main(["train", str(tmp_path / name), "--data", str(tmp_path / "set.npz"), "--kind", "starter", *more]) == 0
        here = {k: v[:3] for k, v in x.items()}
        there = {**here, "place": here["place"] + np.array([0, 90, 0], "f4")}
        moved[name] = np.abs(validator.predict(tmp_path / name, here).maps - validator.predict(tmp_path / name, there).maps).max()
    assert moved["without"] == 0 and moved["with"] > 1e-3               # only the idea looks at the longitude


def test_layers_inside_an_idea_are_said_to_stay_as_they_start(tmp_path, capsys):
    pytest.importorskip("torch")
    from test_kit import scene, straight

    x = {k: np.repeat(v.numpy(), 20, 0) for k, v in scene(straight, n=2).items()}
    Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (40, 1, 1)), np.arange(40).astype(str),
            np.repeat(np.datetime64("2026-12-01"), 40), np.zeros(40, "i1")).save(tmp_path / "set.npz")
    for body, said in ("    pass", False), ("""
    def __init__(self):
        super().__init__()
        self.layer = torch.nn.Linear(3, 1)""", True):
        (tmp_path / "idea.py").write_text(f"""import torch
class Idea(torch.nn.Module):
{body}
    def forward(self, f, place, **x):
        return torch.zeros(len(place), 0, 2), self.layer(place) if {said} else place[:, :1]
""")
        assert main(["train", str(tmp_path / "x.onnx"), "--data", str(tmp_path / "set.npz"), "--kind", "starter", "--idea", str(tmp_path / "idea.py")]) == 0
        assert ("nothing inside Idea is trained" in capsys.readouterr().out) is said


def test_finished_nights_become_a_training_set(published, capsys):
    record, folder = published
    out = folder / "more.npz"
    assert main(["dataset", str(FIRST), "2027-01-03", str(out), "--from-record", str(record.root)]) == 0
    assert "left out 2027-01-03" in capsys.readouterr().out
    d = Dataset.load(out)
    assert len(d) == N and np.allclose(d.xy, record.truth(FIRST), atol=1e-3)
    assert np.allclose(d.inputs["track"], record.package(FIRST).inputs["track"], atol=0.03)


def test_mistakes_get_one_sentence(published, tmp_path, capsys, monkeypatch):
    assert main(["status", "--record", str(tmp_path)]) == 1
    assert "no record there" in capsys.readouterr().err
    assert main(["exam", str(tmp_path / "missing.onnx"), "--record", str(published[0].root)]) == 1
    assert "missing.onnx" in capsys.readouterr().err + capsys.readouterr().out
    (tmp_path / "my.onnx").write_bytes(b"no model")
    assert main(["lock", str(tmp_path / "my.onnx"), "--url", "http://example.org/my.onnx", "--record", str(published[0].root)]) == 1
    assert capsys.readouterr().err == "error: only plain https addresses are allowed\n"
    assert main(["verify", "2020-01-01", "--record", str(published[0].root)]) == 1
    assert capsys.readouterr().err == "error: this record has no night 2020-01-01, only 2027-01-02 to 2027-01-05\n"
    assert main(["verify", "all", "--record", str(tmp_path)]) == 1
    assert capsys.readouterr().err == f"error: there is no record at {tmp_path}\n"
    assert main(["train", str(tmp_path / "x.onnx"), "--data", str(tmp_path / "missing.npz"), "--device", "cuda:99"]) == 1
    assert capsys.readouterr().err.startswith("error: PyTorch cannot use cuda:99 here. Take its version for your graphics card from https://pytorch.org")
    monkeypatch.setitem(sys.modules, "eccodes", None)
    assert main(["dataset", "2026-12-01", "2026-12-01", str(tmp_path / "x.npz"), "--cache", str(tmp_path)]) == 1
    assert capsys.readouterr().err == "error: eccodes is missing. Install it with: pip install \"lastping[data]\"\n"


@pytest.mark.parametrize("line", ["[1]", "7", "{"])
def test_a_payment_that_cannot_be_read_is_told_in_one_sentence_and_never_called_right(published, tmp_path, capsys, line):
    copy = shutil.copytree(published[0].root, tmp_path / "copy")
    (copy / "payments.jsonl").write_text('{"at": "2027-01-06T07:00:00Z", "hotkey": "me", "nights": []}\n' + line + "\n")
    assert main(["verify", "1", "--record", str(copy)]) == 1
    said = capsys.readouterr()
    assert "matches" not in said.out and said.err == "error: line 2 of payments.jsonl cannot be read\n"


@pytest.mark.parametrize("call, missing, what", [
    (["find", "track.csv"], "track.csv", "a table with the columns time (UTC), latitude, longitude, and id for more than one tracker"),
    (["find", "fleet.csv", "--file", "mine.onnx"], "mine.onnx", "an ONNX file"),
    (["trial", "fleet.csv", "--file", "mine.onnx"], "mine.onnx", "an ONNX file"),
    (["exam", "mine.onnx"], "mine.onnx", "an ONNX file"),
    (["exam", "folder"], "folder", "an ONNX file"),
    (["lock", "mine.onnx", "--url", "https://example.org/mine.onnx"], "mine.onnx", "an ONNX file")])
def test_a_wrong_file_name_is_told_before_anything_else(tmp_path, monkeypatch, capsys, call, missing, what):
    """Before a record is opened, for that can be a download, and before the head of a table."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("lastping.record.open_record", lambda *a, **k: pytest.fail("opened a record for nothing"))
    (tmp_path / "folder").mkdir()
    (tmp_path / "fleet.csv").write_text("time,latitude,longitude\n2027-01-02 00:00,1,1\n")
    assert main(call) == 1
    said = capsys.readouterr()
    assert said.out == "" and said.err.startswith(f"error: {missing}: there is no such file. It has to be {what}")


def test_the_version_names_the_package_and_the_rules(capsys):
    with pytest.raises(SystemExit) as end:
        main(["--version"])
    assert end.value.code == 0 and capsys.readouterr().out == f"lastping {lastping.__version__}, version {config.RULES} of the rules\n"
    project = tomllib.loads((pathlib.Path(__file__).parents[1] / "pyproject.toml").read_text())["project"]
    assert project["version"] == lastping.__version__


class OneMiner:
    """A chain that knows alice and remembers what was written in which order."""

    def __init__(self, member=True):
        self.wallet = types.SimpleNamespace(hotkey=types.SimpleNamespace(ss58_address="alice"))
        self.member, self.done = member, []

    def uids(self):
        return {"alice": 3} if self.member else {}

    def newest_lock(self, hotkey):
        return None

    def lock(self, wallet, sha, url):
        self.done.append(url)
        return {"ok": True}


def test_a_file_is_locked_before_anybody_can_see_it(published, capsys, monkeypatch):
    """Whoever finds an unlocked file could lock it first and would get all the pay for it."""
    record, folder = published
    good, chain, url = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0)), OneMiner(), "https://example.org/mine.onnx"
    call = ["lock", str(good), "--url", url, "--record", str(record.root)]
    monkeypatch.setattr(cli, "_chain", lambda a, sign=True: chain)
    asked = []
    monkeypatch.setattr("lastping.locks.fetch", lambda u: asked.append(u) or b"something else")
    assert main(call) == 0 and chain.done == [url] and not asked
    said = capsys.readouterr().out
    assert f"Now put the file at {url}" in said and "06:00 UTC" in said
    assert main([*call, "--check"]) == 1 and len(chain.done) == 1
    assert "does not serve this very file" in capsys.readouterr().err
    monkeypatch.setattr("lastping.locks.fetch", lambda u: good.read_bytes())
    assert main([*call, "--check"]) == 0 and len(chain.done) == 1
    monkeypatch.setattr(cli, "_chain", lambda a, sign=True: OneMiner(member=False))
    assert main(call) == 1 and "lastping join" in capsys.readouterr().err


def test_a_wallet_without_coins_is_told_its_address_and_where_to_get_some(monkeypatch, capsys):
    """This is the first thing that stops a newcomer, and the chain's own words do not name the address."""
    chain, free = OneMiner(member=False), [0.0]
    chain.wallet.coldkeypub = types.SimpleNamespace(ss58_address="5Cold")
    chain.purse, chain.join = lambda wallet: (free[0], 0.0058), lambda wallet: chain.done.append("joined") or {"ok": True}
    monkeypatch.setattr(cli, "_chain", lambda a: chain)
    assert main(["join"]) == 1 and not chain.done
    said = capsys.readouterr().err
    assert said.startswith("error: a place in the subnet costs 0.0058 TAO now, and this wallet has 0.0000. Its address is 5Cold") and "https://taoswap.org/testnet-faucet" in said
    assert main(["join", "--network", "finney"]) == 1 and "faucet" not in capsys.readouterr().err
    free[0] = 1.0
    assert main(["join"]) == 0 and chain.done == ["joined"] and capsys.readouterr().out == "registered\n"


def test_a_pass_that_needs_a_person_ends_with_an_error(tmp_path, monkeypatch, capsys):
    fine = {"trouble": []}
    monkeypatch.setattr("lastping.view.publish", lambda *a, **k: None)
    call = ["run", "--record", str(tmp_path), "--no-chain"]
    for trouble, code in ([], 0), (["the chain did not take the weights"], 1):
        monkeypatch.setattr(validator, "run_once", lambda *a, **k: {"trouble": trouble})
        assert main(call) == code
    passes = []

    def pass_(*a, **k):
        passes.append(1)
        if len(passes) == 1:
            raise TypeError("the node sent nonsense")
        if len(passes) == 3:
            raise KeyboardInterrupt
        return fine

    monkeypatch.setattr(validator, "run_once", pass_)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    with pytest.raises(KeyboardInterrupt):
        main([*call, "--every", "6"])
    assert len(passes) == 3 and "the node sent nonsense" in capsys.readouterr().out


def test_an_exam_on_rehearsal_nights_uses_the_file_that_has_to_be_beaten_today(published, tmp_path, monkeypatch, capsys):
    """The rehearsal may hold a file that is not on the live line yet."""
    record, folder = published
    live = Record(tmp_path / "live")
    live.url = "https://example.org"
    live.write("index.json", {"best": "plain", "line": [], "nights": []})
    monkeypatch.setattr("lastping.record.open_record", lambda where, cache=None: record if str(where).endswith("/rehearsal") else live)
    good = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))
    assert main(["exam", str(good), "--record", "https://example.org"]) == 0
    said = capsys.readouterr().out
    assert "using the nights of the rehearsal, because" in said and "against the file to beat (plain): -" in said


def test_an_exam_names_the_files_that_wait_in_front(published, tmp_path, capsys):
    """The best file on the line is not the only one that a new file has to beat."""
    record, folder = published
    call = ["exam", str(simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))), "--record"]
    assert main([*call, str(record.root)]) == 0 and "still waiting" not in capsys.readouterr().out
    live = Record(shutil.copytree(record.root, tmp_path / "live"))
    x = live.read("index.json")
    row, scores = {**x["line"][0], "base": False}, x["scores"][str(FIRST)]
    scores["alice-10"] = scores["strong"]
    live.write("index.json", {**x, "line": [*x["line"], {**row, "key": "alice-10", "status": "waiting", "label": {"name": "Alice"}},
                                            {**row, "key": "bob-11", "status": "ok"}, {**row, "key": "carol-12", "status": "failed"}]})
    assert main([*call, str(live.root)]) == 0
    said = capsys.readouterr().out
    ahead = re.search(r"against the file to beat \(strong\): (\S+) search area", said)[1]
    assert "locked before yours and still waiting: 2. Each of them has to be beaten too, by 0.2% while it waits, by up to 2% once it is in" in said
    assert re.search(rf"Alice +{re.escape(ahead)} search area on 1 night\n", said) and re.search(r"bob-11 +no night in common yet\n", said) and "carol" not in said


def test_more_networks_than_a_map_has_room_for_are_refused_before_the_training(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["train", str(tmp_path / "x.onnx"), "--networks", "8", "--data", "nothing.npz"])
    assert "--networks" in capsys.readouterr().err


def test_a_downloaded_record_has_its_rehearsal_beside_it_too(published, tmp_path, capsys):
    record, folder = published
    live = Record(tmp_path / "copy")
    live.write("index.json", {"best": "plain", "line": [], "nights": []})
    (live.root / "rehearsal").symlink_to(record.root)
    assert main(["exam", str(simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))), "--record", str(live.root)]) == 0
    assert "using the nights of the rehearsal, because" in capsys.readouterr().out


def test_practice_takes_the_rehearsal_even_when_there_are_live_nights(published, tmp_path, monkeypatch, capsys):
    record, folder = published
    monkeypatch.setattr(cli, "EXAM_DAYS", 1)
    live = Record(shutil.copytree(record.root, tmp_path / "live"))
    (live.root / "rehearsal").symlink_to(record.root)
    call = ["exam", str(simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))), "--record", str(live.root)]
    assert main(call) == 0 and "rehearsal" not in capsys.readouterr().out
    assert main([*call, "--practice"]) == 0 and "using the nights of the rehearsal\n" in capsys.readouterr().out


def test_networks_that_are_too_narrow_for_the_button_are_refused_before_the_download(tmp_path, capsys):
    pytest.importorskip("torch")
    assert main(["train", str(tmp_path / "x.onnx"), "--kind", "button", "--size", "128"]) == 1
    assert "--size has to be 256 or more" in capsys.readouterr().err


def test_a_home_exam_says_when_it_is_too_easy(published, tmp_path, monkeypatch, capsys):
    """A file that has learned from later nights than the file to beat, or from the exam itself, looks better than it is."""
    import onnx

    record, folder = published
    good = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))

    def said(until, where=record):
        m = onnx.load(good)
        del m.metadata_props[:]
        if until:
            onnx.helper.set_model_props(m, {"learned_until": until})
        onnx.save(m, tmp_path / "file.onnx")
        assert main(["exam", str(tmp_path / "file.onnx"), "--record", str(where.root)]) == 0
        return capsys.readouterr().out

    edge = str(FIRST - dt.timedelta(days=4))                                   # what is asked on the first night comes true three days later
    assert f"no night after {edge}" in said(None)
    assert "Compare with --until exam" in said(str(FIRST - dt.timedelta(days=3)))
    assert "Compare with" not in said(edge) and "no night after" not in said(edge)
    old = Record(shutil.copytree(record.root, tmp_path / "old"))               # in the rehearsal all files had learned from the same nights
    old.write("start.json", {"first_night": str(FIRST), "replay": True, "trained_until": "2026-11-21"})
    assert "Compare with --until exam (2026-11-21)" in said("2026-11-22", old)
    assert "Compare with" not in said("2026-11-21", old)


def test_everybody_may_know_the_published_training_set():
    """The unpaid files of the live line have learned from it too, so knowing it is no advantage."""
    live = types.SimpleNamespace(read=lambda name: {"first_night": "2026-12-23"})
    assert cli.TRAINING[-1].endswith("_2026-12-22.npz")
    assert cli._may_know(live, [dt.date(2026, 12, 23)]) == cli._may_know(live, [dt.date(2026, 12, 26)]) == "2026-12-22"
    assert cli._may_know(live, [dt.date(2027, 1, 2)]) == "2026-12-29"


def test_the_kit_finds_the_fair_date_for_the_home_exam_itself(published, tmp_path, monkeypatch, capsys):
    """A date in a guide goes out of date. The nights of the exam move on every day."""
    pytest.importorskip("torch")
    from test_kit import scene, straight

    monkeypatch.setattr(cli, "RECORD_URL", str(published[0].root))
    edge, n = FIRST - dt.timedelta(days=4), 30
    x = {k: v.numpy() for k, v in scene(straight, n=3 * n).items()}
    night = np.repeat([np.datetime64(edge + dt.timedelta(days=k)) for k in (-1, 0, 1)], n)
    Dataset(x, np.tile(np.array([[12, 5], [24, 10], [36, 15]], "f4"), (3 * n, 1, 1)), np.arange(3 * n).astype(str), night, np.zeros(3 * n, "i1")).save(tmp_path / "set.npz")
    call = ["train", str(tmp_path / "x.onnx"), "--data", str(tmp_path / "set.npz"), "--kind", "plain"]
    assert main([*call, "--until", "exam"]) == 0
    assert f"60 questions from 2 nights, the last one {edge}" in capsys.readouterr().out
    assert main(["exam", str(tmp_path / "x.onnx")]) == 0 and "too easy" not in capsys.readouterr().out
    assert main(call) == 0 and main(["exam", str(tmp_path / "x.onnx")]) == 0
    assert f"too easy: your file has learned from nights up to {edge + dt.timedelta(days=1)}. Compare with --until exam" in capsys.readouterr().out


def test_an_exam_leaves_out_nights_that_the_file_to_beat_has_not_seen(published, monkeypatch, capsys):
    record, folder = published
    good, real = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0)), record.read

    def without_strong(name, default=None):
        s = real(name, default)
        return {k: v for k, v in s.items() if k != "strong"} if name == f"nights/{FIRST}/scores.json" else s

    monkeypatch.setattr(type(record), "read", lambda self, name, default=None: without_strong(name, default))
    assert main(["exam", str(good), "--record", str(record.root)]) == 1
    assert capsys.readouterr().err == "error: no finished night yet with an answer of the file to beat (strong)\n"


def test_a_young_record_is_measured_with_the_best_file_we_give_away(monkeypatch):
    from lastping.cli import _to_beat

    monkeypatch.setattr(validator, "BASES", ("starter", "five-networks"))
    line = [{"key": k, "hotkey": k.split("-")[0]} for k in ("starter", "five-networks", "currents-around-8")]
    old = types.SimpleNamespace(read=lambda name: {"best": "currents-around-8", "line": [{**e, "hotkey": e["key"].removesuffix("-8")} for e in line]})
    young = types.SimpleNamespace(read=lambda name: {"best": None})
    assert _to_beat(young, old) == "five-networks"
    assert _to_beat(old, old) == "currents-around-8"


def test_files_that_left_the_race_leave_the_folder(published, tmp_path):
    other = Record(shutil.copytree(published[0].root, tmp_path / "copy"))
    entries = other.entries()
    for k, (name, sha) in enumerate({"gone": "a" * 64, "fresh": "b" * 64, "again": "c" * 64, "racing": "c" * 64}.items()):
        entries.append({"key": name, "hotkey": name, "text": "", "block": k, "index": 0, "locked_at": 1.0, "sha256": sha, "url": "", "status": "ok", "note": ""})
        other.keep_file(sha, b"x")
    other.write("entries.json", entries)
    state = lambda status, day: {"status": status, "days": [str(FIRST + dt.timedelta(days=day))]}
    entries.append({**entries[-1], "key": "never asked", "sha256": "d" * 64, "locked_at": when(0, 1).timestamp()})
    other.keep_file("d" * 64, b"x")
    other.write("entries.json", entries)
    other.write("line.json", {"verdicts": {"gone": state("failed", 0), "fresh": state("failed", 9), "again": state("failed", 0),
                                           "racing": state("waiting", 20), "never asked": {"status": "failed", "days": []}}})
    other.tidy(when(20, 6.5))
    left = {p.stem for p in (other.root / "files").iterdir()}
    assert left == {"b" * 64, "c" * 64} | {e["sha256"] for e in published[0].entries()}


@pytest.mark.parametrize("name", ["view.json", "tracks.bin", "world.bin"])
def test_a_kill_while_writing_never_leaves_half_a_file(published, tmp_path, monkeypatch, name):
    other = Record(shutil.copytree(published[0].root, tmp_path / "copy"))
    path = other.root / f"nights/{FIRST}/{name}"
    path.unlink()
    if name == "tracks.bin":
        (path.parent / "view.json").unlink()
    from lastping import record as module

    real = module.os.replace

    def dies(a, b):
        if str(b).endswith(name):
            raise KeyboardInterrupt
        return real(a, b)

    monkeypatch.setattr(module.os, "replace", dies)
    with pytest.raises(KeyboardInterrupt):
        publish(other, Ocean(), "test", 7, now=when(3, 6.5))
    assert not path.exists()
    monkeypatch.setattr(module.os, "replace", real)
    publish(other, Ocean(), "test", 7, now=when(3, 6.5))
    assert path.exists()


def test_verify_names_the_nights_that_do_not_count(published, tmp_path, capsys):
    """And a record without a subnet, like the one of the rehearsal, is not compared with the chain of ours."""
    other = Record(shutil.copytree(published[0].root, tmp_path / "copy"))
    other.write(f"nights/{FIRST}/night.json", {"night": str(FIRST), "valid": False, "note": "it could not be asked in time"})
    (other.root / f"nights/{FIRST}/scores.json").unlink()
    publish(other, Ocean(), None, None, now=when(3, 6.5))
    assert main(["verify", "all", "--chain", "--record", str(other.root)]) == 0
    said = capsys.readouterr().out
    assert "this night does not count: it could not be asked in time" in said and "not on a chain yet" in said


def test_compare_two_records(published, tmp_path, capsys):
    other = shutil.copytree(published[0].root, tmp_path / "copy")
    assert main(["compare", str(published[0].root), str(other)]) == 0
    assert "1 night" in capsys.readouterr().out


def test_other_rules_end_a_check_with_the_way_to_the_new_ones(published, tmp_path, capsys, monkeypatch):
    """Before a line of the check itself. The command installs what everybody has installed, and nothing beside it.
    Without its first option pip would keep an old copy that has the same number."""
    monkeypatch.setattr(config, "NETUID", None)
    here, other = str(published[0].root), Record(shutil.copytree(published[0].root, tmp_path / "copy"))
    other.write(f"nights/{FIRST}/night.json", {**other.night(FIRST), "rules": 2})
    there = str(other.root)
    for call in ["verify", "1", "--record", there], ["verify", "all", "--chain", "--record", there], ["compare", here, there]:
        assert main(call) == 1
        said = capsys.readouterr()
        assert said.out == "" and said.err == (
            f"error: the night of {FIRST} in the record at {there} was made with version 2 of the rules, and this copy of "
            "the program knows version 1, so nothing was checked. If this is the newest copy, there is no version 2, and "
            "nobody can check that record. If not, please update it: pip install --force-reinstall --no-deps "
            f"{config.PROGRAM_URL}\n")
    assert f"pip install {config.PROGRAM_URL}\n" in (pathlib.Path(__file__).parents[1] / "README.md").read_text()
