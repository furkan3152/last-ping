"""Anchored weather buoys that broke loose: who is on the list, what is drawn, how it is marked."""

import datetime as dt

import numpy as np
import pytest
from test_runner import simple
from test_validator import FIRST, Ocean, quiet, when

from lastping import adrift, sources, validator
from lastping.geo import move_km
from lastping.record import Record
from lastping.validator import run_once
from lastping.view import publish

LIST = """# STATION_ID | OWNER | TTYPE | HULL | NAME | PAYLOAD | LOCATION | TIMEZONE | FORECAST | NOTE
#
41044|N|3-meter discus buoy|3D70|NE ST MARTIN - 330 NM NE St Martin Is|SCOOP payload|21.582 N 58.630 W (21&#176;34'57" N 58&#176;37'48" W)|N|F |As of 12/18/26, the buoy from station 41044 has gone adrift. For updated positions, click here <a href="https://www.ndbc.noaa.gov/nws_special/41044.txt" target="_blank">here.</a></p>
41x40|N|3-meter discus buoy|3D37|Adrift buoy from 41040|SCOOP payload|14.536 N 53.136 W|N| |As of 1400z, 11/16/25, the buoy from station 41040 has gone adrift. <a href="http://www.ndbc.noaa.gov/nws_special/41X40.txt">here.</a> Drifting hull recovered 12/28/25.
42065|N|2.3-meter NOOSS buoy|2.3D09|Near 42058|AMPS payload|14.926 N 75.046 W|E| |The buoy at station 42065 went adrift on 12/7/2011 and has since been recovered.
43413|N|2.6-meter discus buoy|2.6D12|SOUTH ACAPULCO - 360NM South of Acapulco, MX|DART II payload|10.927 N 100.012 W|?| |As of 0115z, 11/3/26 buoy 2.6D12 has gone adrift and will be restored. The latest position can be found <a href="https://www.ndbc.noaa.gov/nws_special/43413.txt">here.</a>
sdrt2|NOS|Water Level||8773037 - Seadrift, TX||28.407 N 96.712 W|C| |
44099|N|3-meter|x|A PLACE - somewhere|x|37 N 75 W|?| |New data at <a href="https://www.ndbc.noaa.gov/nws_special/44099.txt">here.</a>
"""
PLACES = """YYYY MM DD hh      LAT       LON  WD WSPD  GST
                                 deg  kts  kts
2027 01 02 05  17.4037  -83.0494 128 16.3 19.6
2027 01 02 04  17.3966  -83.0416 137 15.3 18.3
2027 01 02 03  99.0000  999.0000 137 15.3 18.3
"""


def test_the_list_names_the_buoys_that_are_still_adrift():
    a, b = adrift.listed(LIST)
    assert (a["code"], a["page"], a["since"], a["name"]) == ("41044", "41044", "2026-12-18", "330 sea miles NE St Martin Is")
    assert a["anchor"] == [21.582, -58.63] and (b["code"], b["since"]) == ("43413", "2026-11-03")


def test_places_are_read_oldest_first():
    t = dt.datetime(2027, 1, 2, 4, tzinfo=dt.timezone.utc).timestamp()
    assert adrift.places(PLACES) == [[t, 17.3966, -83.0416], [t + 3600, 17.4037, -83.0494]]


def test_a_buoy_stays_on_the_list_when_its_page_fails(monkeypatch):
    """Its places are missing for an hour. That does not mean that somebody has picked it up."""
    pages = {adrift.LIST: LIST, adrift.PLACES.format("41044"): PLACES}
    monkeypatch.setattr(sources, "_get", lambda url, **kw: pages[url].encode() if url in pages else (_ for _ in ()).throw(sources.SourceNotReady(url)))
    assert [(buoy["code"], len(seen)) for buoy, seen in sources.Sources("unused").loose()] == [("41044", 2), ("43413", 0)]
    pages[adrift.LIST] = "<html><p>This service is down for maintenance.</p></html>"
    with pytest.raises(sources.SourceNotReady):                                   # and not that nobody is adrift
        list(sources.Sources("unused").loose())


class Loose(Ocean):
    """One buoy that drifts 12 km a day to the east and one that stays where it is. The page keeps the last 48 hours only."""

    def __init__(self):
        super().__init__()
        self.hour, self.there = 6, ("42057", "44027")

    def loose(self):
        t0 = when(0, 0).timestamp()
        for code in self.there:
            if code == "gone":
                raise RuntimeError("the list cannot be read")
            hours = np.arange(self.hour - 48, self.hour)
            lat, lon = move_km(17.0, -83.0, hours * (0.5 if code == "42057" else 0.001), 0.0 * hours)
            yield ({"code": code, "name": "195 sea miles WSW of Negril, Jamaica", "since": "2026-12-12", "anchor": [17.0, -82.5]},
                   [[t0 + h * 3600, float(a), float(b)] for h, a, b in zip(hours, lat, lon)])


@pytest.fixture
def sea(tmp_path, monkeypatch):
    for name, size in ("starter", 25), ("strong", 24):
        (tmp_path / "files").mkdir(exist_ok=True)
        simple(tmp_path / "files" / f"{name}.onnx", (1, 14, 0, size, size, 0))
    monkeypatch.setattr(validator, "BASE_FILES", tmp_path / "files")
    for place in (validator, adrift):
        monkeypatch.setattr(place, "BASES", ("starter", "strong"))
    monkeypatch.setattr("lastping.view.BASES", ("starter", "strong"))
    monkeypatch.setattr(validator, "MIN_CASES", 60)
    return Record(tmp_path / "record"), Loose()


def one_pass(record, ocean, day, hour=6.5):
    ocean.hour = int(24 * day + hour)
    run_once(when(day, hour), record, ocean, None, quiet)
    publish(record, ocean, now=when(day, hour), log=quiet)
    return record.read("index.json")["adrift"]


def test_every_night_gets_one_map_and_the_buoy_marks_it(sea):
    record, ocean = sea
    now = one_pass(record, ocean, 0)["now"]
    assert [(b["code"], b["i"], b["why"]) for b in now] == [("42057", 0, None), ("44027", None, "stranded")]
    assert now[0]["last"] == when(0, 5).timestamp() and now[0]["far"] == pytest.approx(51, abs=1)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    assert np.shape(row["maps"]) == (3, 1, 6) and len(row["track"]) == 48 and "later" not in row
    again = one_pass(record, ocean, 0, 12.5)["now"]                               # the same night again: no second map
    assert [(b["i"], b["why"], b["last"] - now[0]["last"]) for b in again] == [(0, None, 6 * 3600), (None, "stranded", 6 * 3600)]
    assert len(record.read(f"nights/{FIRST}/adrift.json")) == 1
    marks = one_pass(record, ocean, 1)["marks"]
    row, = record.read(f"nights/{FIRST}/adrift.json")
    miss = round(abs(row["maps"][0][0][1] - 12), 1)
    assert row["later"]["24"] == {"at": f"{FIRST + dt.timedelta(days=1)}T06:30:00Z", "after": 24.0, "xy": [12.0, 0.0], "inside": True, "miss": miss, "stayed": 12.0, "kept": 0.0}
    assert marks["24"] == {"n": 1, "buoys": 1, "inside": 1, "miss": miss, "stayed": 12.0, "kept": 0.0} and marks["48"]["n"] == 0
    for day in (2, 3):
        end = one_pass(record, ocean, day)
    assert [end["marks"][h]["n"] for h in ("24", "48", "72")] == [3, 2, 1] and end["asked"] == 4
    track = record.read("adrift/42057.json")["places"]                            # longer than the page keeps
    assert len(track) == 48 + 72 and track == sorted(track)


def test_two_maps_from_one_report_are_counted_once(sea):
    """A buoy that reports once a day: the next night finds the same last report again."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    one_pass(record, ocean, 1)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    next_night = FIRST + dt.timedelta(days=1)
    record.write(f"nights/{next_night}/adrift.json", [{**row, "later": {"24": {**row["later"]["24"], "miss": 99.0}}}])
    end = adrift.summary(record)
    assert end["asked"] == 2 and {k: end["marks"]["24"][k] for k in ("n", "buoys", "miss")} == {"n": 1, "buoys": 1, "miss": row["later"]["24"]["miss"]}
    record.write(f"nights/{next_night}/adrift.json", [{**row, "last": row["last"] + 3600}])
    assert {k: adrift.summary(record)["marks"]["24"][k] for k in ("n", "buoys")} == {"n": 2, "buoys": 1}


def test_an_hour_without_an_answer_gets_no_mark(sea):
    """A file may leave a question open. That must not stop the marks of the others, nor the list of today."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    record.write(f"nights/{FIRST}/adrift.json", [{**row, "maps": [[[0.0] * 6], *row["maps"][1:]]}])
    end = one_pass(record, ocean, 2)
    assert [end["marks"][h]["n"] for h in ("24", "48")] == [0, 1] and end["now"][0]["last"] == when(2, 5).timestamp()


def test_a_buoy_that_was_picked_up_gets_no_new_map(sea):
    record, ocean = sea
    one_pass(record, ocean, 0)
    ocean.there = ()
    end = one_pass(record, ocean, 1)
    assert end["now"] == [] and end["asked"] == 1 and record.read(f"nights/{FIRST + dt.timedelta(days=1)}/adrift.json") == []


def test_a_buoy_without_a_page_leaves_no_empty_file(sea, monkeypatch):
    record, ocean = sea
    monkeypatch.setattr(ocean, "loose", lambda here=ocean.loose: ((b, seen if b["code"] == "42057" else []) for b, seen in here()))
    assert [b["code"] for b in one_pass(record, ocean, 0)["now"]] == ["42057"] and not record.has("adrift/44027.json")
    monkeypatch.setattr(ocean, "loose", lambda here=ocean.loose: ((b, []) for b, _ in here()))
    assert [(b["code"], b["i"]) for b in one_pass(record, ocean, 0, 12.5)["now"]] == [("42057", 0)]                    # its places are those of this morning


def test_trouble_with_the_list_never_stops_the_exam(sea):
    record, ocean = sea
    ocean.there = ("gone",)
    assert one_pass(record, ocean, 0)["now"] == [] and record.night(FIRST)["valid"]


def test_one_odd_buoy_does_not_stop_the_others(sea, monkeypatch):
    """A place in the middle of a continent, a file that cannot answer: the other buoys still get their maps."""
    record, ocean = sea
    ocean.there, said = ("44027", "42057"), []
    monkeypatch.setattr(ocean, "loose", lambda here=ocean.loose: ((({**b, "code": "odd"}, seen) if b["code"] == "44027" else (b, seen)) for b, seen in here()))
    monkeypatch.setattr(adrift, "pick", lambda r, t, real=adrift.pick: (_ for _ in ()).throw(ValueError("no water here")) if r.code[0] == "odd" else real(r, t))
    ocean.hour = 6
    run_once(when(0, 6.5), record, ocean, None, quiet)
    publish(record, ocean, now=when(0, 6.5), log=said.append)
    assert [b["code"] for b in record.read("index.json")["adrift"]["now"]] == ["42057"] and any("odd: ValueError: no water here" in x for x in said), said


def test_the_archive_tells_nothing_from_later_in_the_day(tmp_path):
    """NOAA's archive has rows of exactly midnight that carry a place of the evening after. A question must not know it."""
    import pathlib
    import runpy

    tool = runpy.run_path(str(pathlib.Path(__file__).parents[1] / "tools" / "adrift.py"))
    rows = ["platform_code,time,latitude,longitude", ",UTC,degrees_north,degrees_east", "1500002,2026-07-28T22:00:00Z,0.517,-10.286",
            "1500002,2026-07-29T00:00:00Z,0.66,-10.574", "1500002,2026-07-29T01:00:00Z,0.538,-10.318", "1500002,2026-07-29T21:00:00Z,0.66,-10.574"]
    (tmp_path / "1500002_2026-07-28.csv").write_text("\n".join(rows))
    r = tool["track"]("1500002", "2026-07-28", "2026-07-30", tmp_path)
    assert [round(t / 3600) % 24 for t in r.time] == [22, 1, 21]


def test_a_glider_calls_with_an_old_place(tmp_path):
    """A call often brings the place of half a day before, and without a new one it sends the old place with a new time. On board a ship it does not drift."""
    import pathlib
    import runpy
    import zipfile

    tool = runpy.run_path(str(pathlib.Path(__file__).parents[1] / "tools" / "adrift.py"))
    mark = """<Placemark><name>2026-{}</name><description><![CDATA[<th>Connected:</th><td>2026-{} GMT</td><th>GPS Acquired:</th><td><font>2026-{} GMT</font></td>]]></description>
        <Point><coordinates>{},4.9</coordinates></Point></Placemark>"""
    calls = [("02-01 00:00", "02-01 00:00", "-33.0,32.0"), ("02-09 20:49", "02-09 20:32", "-33.1,32.1"), ("02-10 08:54", "02-09 20:32", "-33.1,32.1"),
             ("02-10 08:57", "02-10 08:57", "-33.2,32.2"), ("02-10 21:00", "02-10 14:10", "-33.2,32.2"), ("02-11 09:05", "02-11 09:04", "-33.4,32.1"),
             ("02-11 12:00", "02-11 11:59", "-33.0,32.5")]
    marks = [mark.format(call, call, gps, place) for call, gps, place in calls]
    track = "<Placemark><name>Track</name><LineString><coordinates>-33.0,32.0,4.9 -33.1,32.1,4.9</coordinates></LineString></Placemark>"
    with zipfile.ZipFile(tmp_path / "redwing-20251011T1511.kmz", "w") as z:
        z.writestr("doc.kml", "<kml>" + "".join([marks[-1], track, *marks]) + "</kml>")
    r = tool["surfacings"]("redwing-20251011T1511", "2026-02-10T08:57", "2026-02-11T09:04", tmp_path)
    assert [(f"{dt.datetime.fromtimestamp(t, dt.timezone.utc):%d %H:%M}", a, o) for t, a, o in zip(r.time, r.lat, r.lon)] == [
        ("09 20:32", 32.1, -33.1), ("10 08:57", 32.2, -33.2), ("11 09:04", 32.1, -33.4)]
