import datetime as dt
import gzip
import json
import shutil

import numpy as np
import pytest
from test_runner import simple
from test_validator import FIRST, N, Ocean, quiet, when

from lastping import validator
from lastping.cli import main
from lastping.kit.dataset import Dataset
from lastping.record import Record
from lastping.validator import run_once
from lastping.view import publish


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    """Four nights without a chain. The first one is finished."""
    folder = tmp_path_factory.mktemp("view")
    (folder / "files").mkdir()
    for name, size in ("starter", 25), ("plain", 30), ("strong", 24):
        simple(folder / "files" / f"{name}.onnx", (1, 0, 0, size, size, 0))
    patch = pytest.MonkeyPatch()
    patch.setattr(validator, "BASE_FILES", folder / "files")
    patch.setattr(validator, "MIN_CASES", 60)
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
    before = {str(p.relative_to(other.root)) for p in other.root.rglob("*") if p.is_file()}
    now = when(17, 6.5)                                                                        # 19 January
    publish(other, Ocean(), "test", 7, now=now)
    other.tidy(now)
    publish(other, Ocean(), "test", 7, now=now)
    after = {str(p.relative_to(other.root)) for p in other.root.rglob("*") if p.is_file()}
    assert before - after == {*old, f"nights/{FIRST}/world.bin"} and not after - before
    assert [n["world"] for n in other.read("index.json")["nights"]] == [False, True, True, True]


def test_status_exam_and_verify(published, capsys):
    record, folder = published
    here = ["--record", str(record.root)]
    assert main(["status", *here]) == 0
    assert "subnet 7 on test" in capsys.readouterr().out
    good = simple(folder / "mine.onnx", (1, 12, 0, 24, 24, 0))
    assert main(["exam", str(good), *here]) == 0
    said = capsys.readouterr().out
    assert str(FIRST) in said and "against the best file (strong): -" in said
    assert main(["verify", str(FIRST), *here]) == 0
    assert main(["verify", "all", *here]) == 0
    assert main(["verify", "2027-03-01", *here]) == 1


def test_verify_says_when_a_file_is_not_published_yet(published, capsys):
    record, _ = published
    sha = record.read(f"nights/{FIRST}/night.json")["files"]["plain"]
    path = record.root / f"files/{sha}.onnx"
    body = path.read_bytes()
    path.unlink()
    capsys.readouterr()
    assert main(["verify", str(FIRST), "--record", str(record.root)]) == 0
    assert "plain: the file is not published yet" in capsys.readouterr().out
    path.write_bytes(body)


def test_finished_nights_become_a_training_set(published, capsys):
    record, folder = published
    out = folder / "more.npz"
    assert main(["dataset", str(FIRST), "2027-01-03", str(out), "--from-record", str(record.root)]) == 0
    assert "left out 2027-01-03" in capsys.readouterr().out
    d = Dataset.load(out)
    assert len(d) == N and np.allclose(d.xy, record.truth(FIRST), atol=1e-3)
    assert np.allclose(d.inputs["track"], record.package(FIRST).inputs["track"], atol=0.03)


def test_mistakes_get_one_sentence(published, tmp_path, capsys):
    assert main(["status", "--record", str(tmp_path)]) == 1
    assert "no record there" in capsys.readouterr().err
    assert main(["exam", str(tmp_path / "missing.onnx"), "--record", str(published[0].root)]) == 1
    assert "missing.onnx" in capsys.readouterr().err + capsys.readouterr().out
    (tmp_path / "my.onnx").write_bytes(b"no model")
    assert main(["lock", str(tmp_path / "my.onnx"), "--url", "http://example.org/my.onnx", "--record", str(published[0].root)]) == 1
    assert capsys.readouterr().err == "error: only plain https addresses are allowed\n"
    assert main(["verify", "2020-01-01", "--record", str(published[0].root)]) == 1
    assert "this record has no valid night 2020-01-01" in capsys.readouterr().out
