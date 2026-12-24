"""Trackers that really stopped: who counts as silent, what the map is made from, how it is marked."""

import datetime as dt

import numpy as np
import pytest
from test_runner import simple
from test_validator import FIRST, Ocean, quiet, when

from lastping import validator, watch
from lastping.cli import main
from lastping.config import HORIZONS, WIND_HOURS
from lastping.geo import move_km, offset_km
from lastping.record import Record
from lastping.sources import Grid, Reports, midnight
from lastping.validator import run_once
from lastping.view import publish, world


class Quiet(Ocean):
    """An ocean in which some buoys stop reporting, some of them only for a while. Hours count from the first midnight."""

    gone = {}

    def reports(self, night):
        r = super().reports(night)
        hour = (r.time - midnight(FIRST).timestamp()) / 3600
        keep = np.ones(len(hour), bool)
        for code, (a, b) in self.gone.items():
            keep &= ~((r.code == code) & (hour > a) & (hour < b))
        return Reports(r.code[keep], r.time[keep], r.lat[keep], r.lon[keep])


@pytest.fixture
def sea(tmp_path, monkeypatch):
    for name, size in ("starter", 25), ("plain", 30), ("strong", 24):
        (tmp_path / "files").mkdir(exist_ok=True)
        simple(tmp_path / "files" / f"{name}.onnx", (1, 14, 0, size, size, 0))
    monkeypatch.setattr(validator, "BASE_FILES", tmp_path / "files")
    monkeypatch.setattr(validator, "BASES", ("starter", "plain", "strong"))
    monkeypatch.setattr("lastping.view.BASES", ("starter", "plain", "strong"))
    monkeypatch.setattr(validator, "MIN_CASES", 60)
    ocean = Quiet()
    ocean.gone = {"0003": (30, 60), "0005": (31, 1e9), "0007": (20, 40), "0009": (80, 1e9)}
    return Record(tmp_path / "record"), ocean


def one_night(record, ocean, day):
    run_once(when(day, 6.5), record, ocean, None, quiet)
    publish(record, ocean, now=when(day, 6.5), log=quiet)
    return record.read("index.json")["silent"]


def test_a_silent_buoy_gets_a_map_and_the_map_is_marked_when_it_is_heard_again(sea):
    record, ocean = sea
    for day in range(3):
        assert one_night(record, ocean, day)["asked"] == 0                       # 0007 was quiet for 20 hours only, that is not silent
    now = one_night(record, ocean, 3)                                            # the list ends at hour 73, hour 49 to 73 is empty
    assert [(b["code"], b["last"]) for b in now["now"]] == [("0005", when(0, 31).timestamp())] and now["returned"] == 0
    row, = record.read(f"nights/{FIRST + dt.timedelta(days=3)}/silent.json")
    assert row["track"][0] == [0, 0.0, 0.0] and row["track"][-1][0] == -120 and np.shape(row["maps"]) == (3, 1, 6)
    assert one_night(record, ocean, 4)["asked"] == 1
    later = one_night(record, ocean, 5)                                          # three days are over, nobody heard it again
    assert [b["code"] for b in later["now"]] == ["0009"] and later["asked"] == 2 and later["returned"] == 0


def test_a_buoy_that_comes_back_is_compared_with_the_map_of_that_hour(sea):
    record, ocean = sea
    ocean.gone = {"0003": (30, 60)}
    one_night(record, ocean, 1)
    ocean.gone = {"0003": (30, 90)}
    assert [b["code"] for b in one_night(record, ocean, 3)["now"]] == ["0003"]
    end = one_night(record, ocean, 4)
    back, = end["back"]
    assert (end["now"], end["returned"], back["after"]) == ([], 1, 60.0)
    i, k = 3, lambda h: np.flatnonzero(ocean.h == h)[0]
    true = offset_km(ocean.lat[i, k(30)], ocean.lon[i, k(30)], ocean.lat[i, k(90)], ocean.lon[i, k(90)])
    maps = np.array(record.read(f"nights/{FIRST + dt.timedelta(days=3)}/silent.json")[0]["maps"])
    assert back["miss"] == pytest.approx(np.hypot(*(np.array(true) - maps[2, 0, 1:3])), abs=0.1) and back["inside"] is True


def test_what_cannot_be_judged_is_not_counted():
    row = {"code": "a", "last": 0, "lat": 0.0, "lon": 0.0, "maps": [[[1, 0, 0, 20, 20, 0]]] * 3}
    far = lambda km, hour: Reports(np.array(["a"]), np.array([hour * 3600.0]), *(np.array([v]) for v in move_km(0.0, 0.0, km, 0.0)))
    assert watch.heard_again(row, far(600, 48))["inside"] is None                # on board a ship
    assert watch.heard_again(row, far(0, 48))["inside"] is None                  # its GPS is stuck
    assert watch.heard_again(row, far(10, 80)) is None                           # after the last map
    assert watch.heard_again(row, far(10, 48))["inside"] is True and watch.heard_again(row, far(200, 48))["inside"] is False


def test_trackers_that_seldom_report_are_not_called_silent():
    t0 = midnight(FIRST).timestamp()
    make = lambda code, hours: Reports(np.full(len(hours), code), t0 + np.array(hours, float) * 3600, np.zeros(len(hours)), np.zeros(len(hours)))
    r = Reports.join([make("each hour", range(-120, -30)), make("each 12 h", range(-120, -30, 12)), make("still here", range(-120, 0)),
                      make("long gone", range(-120, -50))])
    assert [c for c, _ in watch.newly_silent(r, FIRST)] == ["each hour"]


def test_the_map_between_two_hours():
    maps = np.array([[[1, 10, 0, 4, 2, 0.5]], [[1, 30, 10, 8, 4, 0.5]], [[1, 40, 0, 9, 9, 0.5]]], float)
    assert np.allclose(watch.between(maps, 24), maps[0]) and np.allclose(watch.between(maps, 72), maps[2])
    assert np.allclose(watch.between(maps, 36), [[1, 20, 5, 6, 3, 0.5]])
    assert np.allclose(watch.between(maps, 12), [[1, 5, 0, 2.15, 1.15, 0.5]])


def test_winds_and_currents_are_read_between_grid_points_and_hours():
    class Slope(Ocean):
        """Wind that grows with the hour and with the latitude, and land everywhere east of 180."""

        def wind(self, night, hour):
            lat = np.arange(-90.0, 91, 1)[:, None]
            v = np.stack([np.broadcast_to(lat / 10, (181, 360)), np.full((181, 360), hour / 10.0)]).astype("f4")
            return Grid(v, -90.0, 1.0, 0.0, 1.0, "", "")

        def current(self, night, lead, max_age=2):
            v = np.full((2, 181, 360), 0.5, "f4")
            v[:, :, 180:] = np.nan
            return Grid(v, -90.0, 1.0, 0.0, 1.0, "", "")

    w = watch.World(world(FIRST, Slope()))
    assert np.allclose(w.wind_at(w.midnight + 27 * 3600, np.array([30.5, 6.0]), np.array([10.2, 359.9])), [[3.05, 0.6], [2.7, 2.7]], atol=0.16)
    assert w.covers(w.midnight - 120 * 3600) and w.covers(w.midnight + 90 * 3600) and not w.covers(w.midnight + 91 * 3600)
    sea = w.currents("current", np.array([0.0, 0.0]), np.array([90.0, 270.0]))
    assert np.allclose(sea[:, 0], 0.5) and np.isnan(sea[:, 1]).all()


def test_questions_are_the_ones_of_the_exam(sea):
    """From the lighter maps of the page, but else the same numbers as in the package of the night."""
    record, ocean = sea
    one_night(record, ocean, 0)
    p, reports = record.package(FIRST), ocean.track_reports(FIRST)
    c = watch.one_case("0011", reports, midnight(FIRST).timestamp())
    q, i = watch.questions(c, watch.worlds_for(record, c["time"])), p.code.tolist().index("0011")
    assert set(q) == set(p.inputs) and q["wind"].shape == (1, len(WIND_HOURS), 2) and len(HORIZONS) == 3
    for name in ("track", "track_ok", "wind", "satellite", "satellite_ok"):
        assert np.allclose(q[name][0], p.inputs[name][i], atol=0.11), name
    assert np.allclose(q["place"][0], p.inputs["place"][i], atol=1e-3)


# --- a fleet from a file --------------------------------------------------------------------------------------


def table(ocean, path, codes, until, name="id"):
    at = lambda h: dt.datetime.fromtimestamp(midnight(FIRST).timestamp() + int(h) * 3600, dt.timezone.utc)
    lines = [f"{name},time,latitude,longitude"]
    for i, end in zip(codes, until):
        lines += [f"boat {i},{at(h):%Y-%m-%d %H:%M},{ocean.lat[i, k]:.5f},{ocean.lon[i, k]:.5f}" for k, h in enumerate(ocean.h) if h <= end]
    path.write_text("\n".join(lines))
    return path


def test_one_command_maps_the_silent_trackers_of_a_fleet(sea, tmp_path, capsys):
    record, ocean = sea
    for day in range(2):
        one_night(record, ocean, day)
    fleet = table(ocean, tmp_path / "fleet.csv", (1, 2), (24, 0))
    assert main(["find", str(fleet), "--record", str(record.root), "--silent", "12", "--now", "2027-01-03T01:00", "--out", str(tmp_path / "out.json")]) == 0
    said = capsys.readouterr().out
    assert "boat 2" in said and "25 h" in said and "look here first" in said and "boat 1" not in said.replace("boat 1 is not silent", "")
    out, = __import__("json").loads((tmp_path / "out.json").read_text())
    lat, lon = move_km(ocean.lat[2, 160], ocean.lon[2, 160], *np.array(out["map"])[0, 1:3])
    assert out["id"] == "boat 2" and out["hours"] == 25 and np.allclose([out["lat"], out["lon"]], [lat, lon], atol=1e-3)


def test_a_table_straight_from_noaa_is_read(tmp_path):
    """Its second line holds the units."""
    (tmp_path / "t.csv").write_text("platform_code,time,latitude,longitude\n,UTC,degrees_north,degrees_east\n"
                                    "4401,2027-01-01T00:00:00Z,1.5,-2.5\n4402,2027-01-01T01:00:00Z,3,4\n")
    r = watch.read_trackers(tmp_path / "t.csv")
    assert list(r.code) == ["4401", "4402"] and r.lat.tolist() == [1.5, 3] and r.lon.tolist() == [-2.5, 4]


@pytest.mark.parametrize("text, said", [
    ("a,b\n1,2", "first line has to name the columns"),
    ("time,latitude,longitude\n2027-01-02 00:00,91,0", "line 2 is not clear"),
    ("time,latitude,longitude\nyesterday,1,1", "line 2 is not clear"),
    ("date,latitude,longitude\n2027-01-01,1,1\n2027-01-02,1.05,1", "line 2 has a date but no hour"),
    ("time,latitude,longitude\n2027-01-01 23:00,1,1\n2027-01-02 00:00,1.05,1", "at least one day of track")])
def test_a_table_that_cannot_be_read_gets_one_sentence(sea, tmp_path, capsys, text, said):
    record, ocean = sea
    one_night(record, ocean, 0)
    (tmp_path / "t.csv").write_text(text)
    code = main(["find", str(tmp_path / "t.csv"), "--record", str(record.root), "--now", "2027-01-02T12:00"])
    out = capsys.readouterr()
    assert said in out.out + out.err and (code == 1 or "tracker" in out.out)


def test_one_odd_buoy_does_not_stop_the_other_silent_ones(sea, monkeypatch):
    record, ocean = sea
    ocean.gone = {"0005": (31, 1e9), "0006": (31, 1e9)}
    real = watch.questions
    monkeypatch.setattr(watch, "questions", lambda c, worlds: (_ for _ in ()).throw(ValueError("no water here")) if c["code"] == "0005" else real(c, worlds))
    for day in range(4):
        now = one_night(record, ocean, day)
    assert [b["code"] for b in now["now"]] == ["0006"]


def test_date_and_time_may_stand_in_two_columns(tmp_path):
    """Read as a date alone, every position of a day would lie at midnight."""
    (tmp_path / "t.csv").write_text("id,date,time,lat,lon\nb,2026-12-23,18:30,1.5,-2.5\nb,2026-12-24,06:00:00,3,4\n")
    r = watch.read_trackers(tmp_path / "t.csv")
    assert [dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%d %H:%M") for t in r.time] == ["23 18:30", "24 06:00"]
    (tmp_path / "t.csv").write_text("day,utc time,lat,lon\n2026-12-23,2026-12-23 18:30,1.5,-2.5\n")          # the time says it all
    assert dt.datetime.fromtimestamp(watch.read_trackers(tmp_path / "t.csv").time[0], dt.timezone.utc).hour == 18
