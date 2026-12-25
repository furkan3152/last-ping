"""The exam on the trackers of somebody else: `lastping trial` for the last nights, `tools/adrift.py --tracks` for old tracks."""

import json
import pathlib
import runpy
import sys

import numpy as np
import pytest
from test_validator import FIRST, when
from test_watch import one_night, sea, table  # noqa: F401

from lastping.cli import main
from lastping.geo import offset_km
from lastping.sources import SourceNotReady


def ask(record, fleet, tmp_path, *more):
    code = main(["trial", str(fleet), "--record", str(record.root), "--out", str(tmp_path / "out.json"), *more])
    return code, json.loads((tmp_path / "out.json").read_text())


def far(ocean, i, a, b):
    """How far this buoy went from hour a to hour b, and how far off two simple answers are: it went on as in the day before, or 14 km east like the maps of the test files."""
    k = lambda h: np.flatnonzero(ocean.h == h)[0]
    way = lambda x, y: np.array(offset_km(ocean.lat[i, k(x)], ocean.lon[i, k(x)], ocean.lat[i, k(y)], ocean.lon[i, k(y)]))
    true, before = way(a, b), way(a, a - 24)
    return pytest.approx([np.hypot(*true), np.hypot(*(true + before * (b - a) / 24)), np.hypot(*(true - [14, 0]))], abs=0.15)


def test_every_tracker_is_cut_off_at_each_midnight_and_its_own_later_lines_give_the_marks(sea, tmp_path, capsys):  # noqa: F811
    record, ocean = sea
    for day in range(2):
        one_night(record, ocean, day)
    code, rows = ask(record, table(ocean, tmp_path / "fleet.csv", (1, 2), (60, 10)), tmp_path)
    said = capsys.readouterr().out
    assert code == 0 and [(r["id"], r["night"], r["hours"]) for r in rows] == [("boat 1", str(FIRST), 24), ("boat 1", str(FIRST), 48), ("boat 1", "2027-01-03", 24)]
    for r, (a, b) in zip(rows, ((0, 24), (0, 48), (24, 48))):
        assert [r["stayed"], r["kept"], r["miss"]] == far(ocean, 1, a, b) and r["inside"] is True
    assert said.startswith("1 of 2 trackers, cut off at midnight on 2 of the last nights") and " 24 h        2" in said and " 48 h        1" in said and " 72 h" not in said and "So few cases prove nothing" in said


def test_a_table_without_any_answer_says_why(sea, tmp_path, capsys):  # noqa: F811
    record, ocean = sea
    one_night(record, ocean, 0)
    code, rows = ask(record, table(ocean, tmp_path / "fleet.csv", (1,), (10,)), tmp_path)
    assert code == 1 and rows == [] and "No line of the table is a day later than a night whose winds and currents the record keeps" in capsys.readouterr().out
    lines = table(ocean, tmp_path / "fleet.csv", (1,), (40,)).read_text().splitlines()
    (tmp_path / "still.csv").write_text("\n".join([lines[0], *(f"{line.rsplit(',', 2)[0]},10.0,-30.0" for line in lines[1:])]))
    code, rows = ask(record, tmp_path / "still.csv", tmp_path)
    said = capsys.readouterr().out
    assert code == 1 and said.startswith("Nothing could be asked.\nLeft out 1 time, because it hardly moved, as if it were moored or ashore.")


def test_a_wrong_file_name_is_told_before_anything_is_read(tmp_path, capsys):
    assert main(["trial", str(tmp_path / "no.csv")]) == 1 and "there is no such file" in capsys.readouterr().err


def test_old_tracks_are_asked_about_with_the_winds_and_currents_of_their_time(sea, tmp_path, capsys, monkeypatch):  # noqa: F811
    record, ocean = sea
    one_night(record, ocean, 0)
    tool, asked = runpy.run_path(str(pathlib.Path(__file__).parents[1] / "tools" / "adrift.py")), []

    def world(night, source, max_age):
        asked.append(source)
        if night != FIRST:
            raise SourceNotReady(f"nothing is kept of {night}")
        return record.body(f"nights/{night}/world.bin")

    tool["main"].__globals__["world"] = world
    old = table(ocean, tmp_path / "old.csv", (1, 2), (90, 90))
    old.write_text(old.read_text().replace("boat 1", "../../boat 1"))                         # a name in the table is no place on the disk
    monkeypatch.setattr(sys, "argv", ["adrift.py", "--tracks", str(old), "--files", f"ours={tmp_path / 'files' / 'strong.onnx'}", "--cache", str(tmp_path / "cache"),
                                      "--out", str(tmp_path / "out.json")])
    tool["main"]()
    said, rows = capsys.readouterr().out, json.loads((tmp_path / "out.json").read_text())
    assert list(rows) == ["../../boat 1", "boat 2"] and "every one with the same weight" in said and "nothing is kept of 2027-01-01" in said
    first = next(r for r in rows["../../boat 1"] if r["time"] == when(0, 2).timestamp() and r["hours"] == 24)
    assert [first["stayed"], first["same speed"], first["ours"]] == far(ocean, 1, 2, 26)
    folder, = {s.cache for s in asked}                                                        # one for this table: the currents in it cover no more than its surroundings
    assert folder.parent == tmp_path / "cache" and [p.name for p in folder.parent.iterdir()] == [folder.name]
    box, lat = asked[0].box, ocean.lat[1:3]
    assert box.south * 0.24 - 80 < lat.min() - 7 and box.north * 0.24 - 80 > lat.max() + 7
