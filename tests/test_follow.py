"""What the software of others can follow: the map of each buoy adrift as GeoJSON, the feed, and the small picture."""

import datetime as dt
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest
from test_adrift import one_pass, sea  # noqa: F401
from test_validator import FIRST, quiet, when

from lastping import follow
from lastping.check import whole
from lastping.config import COMPONENTS
from lastping.geo import move_km, offset_km
from lastping.validator import UNASKED
from lastping.view import publish
from lastping.watch import area, searched

ROUND = [[1, 5, 3, 14, 8, 0.5]]
NARROW = [[1, 5, 3, 30, 1, 0.7]]
APART = [[0.5, 40, 0, 5, 4, 0.3], [0.5, -40, 5, 5, 6, 0]]
RING = [[1 / 8, 60 * np.cos(t), 60 * np.sin(t), 14, 14, 0] for t in np.arange(8) * np.pi / 4]
REAL = [[0.1995, -29.24, 38.01, 12.84, 13.3, -0.92], [0.2003, -31.7, 40.93, 14.02, 13.96, -0.92], [0.1998, -28.4, 38.7, 14.1, 13.5, -0.92],
        [0.2, -30.11, 36.2, 12.5, 12.3, -0.92], [0.2004, -31.08, 38.6, 13.1, 12.2, -0.92]]


def km2(shape, lat, lon):
    """The area of a MultiPolygon in the plane around a point, holes taken away by their direction."""
    total = 0
    for ring in (ring for polygon in shape for ring in polygon):
        x, y = offset_km(lat, lon, *np.array(ring).T[::-1])
        total += (x[:-1] * y[1:] - x[1:] * y[:-1]).sum() / 2
    return total


def within(shape, x, y):
    """In an odd number of rings."""
    n = 0
    for ring in (np.array(ring) for polygon in shape for ring in polygon):
        (x0, y0), (x1, y1) = ring[:-1].T, ring[1:].T
        cut = (y0 > y) != (y1 > y)
        n += int((x0[cut] + (y - y0[cut]) / (y1 - y0)[cut] * (x1 - x0)[cut] > x).sum())
    return n % 2 == 1


@pytest.mark.parametrize("one, lat, lon, parts, holes", [
    (ROUND, 17.4, -83.0, 1, 0), (REAL, 17.4, -83.0, 1, 0), (NARROW, 17.4, -83.0, 1, 0), (APART, 17.4, -83.0, 2, 0), (RING, 40.0, -60.0, 1, 1),
    (ROUND, -12.3, 179.95, 2, 0), (REAL, 52.3, -179.9, 2, 0), (APART, 0.0, 179.9, 2, 0), ([[1, 60, 3, 14, 8, 0.5]], 0.0, 179.9, 1, 0), (RING, 40.0, 180.0, 2, 0),
    (REAL, 78.3, 15.0, 1, 0), (ROUND, -88.8, -170.0, 2, 0), (ROUND, 89.9, 15.0, 1, 0)])
def test_an_area_is_drawn_as_large_as_it_is(one, lat, lon, parts, holes):
    one = np.array(one, float)
    for share in (0.9, 0.5):
        shape, mine = follow.outline(one, lat, lon, share), area(one, share)
        assert km2(shape, lat, lon) == pytest.approx(mine, rel=0.02)                         # what the project works out itself, without any line
        for ring in (ring for polygon in shape for ring in polygon):
            x, y = np.array(ring).T
            assert ring[0] == ring[-1] and len(ring) >= 4 and np.abs(x).max() <= 180 and np.abs(y).max() <= 90
            assert np.ptp(x) < 180 or lat == 89.9                                            # no line runs once around the world
        assert all(km2([[ring]], lat, lon) * (1 if k == 0 else -1) > 0 for polygon in shape for k, ring in enumerate(polygon)) or lat == 89.9
        if share == 0.9:
            assert (len(shape), sum(len(polygon) - 1 for polygon in shape)) == (parts, holes)
        spots = np.random.default_rng(1).normal(0, np.sqrt(mine), (60, 2)) + one[0, 1:3]          # inside here is inside in the marks
        places = zip(*move_km(lat, lon, *spots.T))
        assert [within(shape, x, y) for y, x in places] == [searched(one, xy) <= mine for xy in spots]


def test_a_shape_ends_at_the_date_line_and_goes_on_behind_it():
    west, east = sorted(follow.outline(REAL, 52.3, -179.9, 0.9), key=lambda polygon: polygon[0][0][0])
    assert max(x for x, _ in west[0]) < -178 and min(x for x, _ in west[0]) == -180 and max(x for x, _ in east[0]) == 180 and min(x for x, _ in east[0]) > 178
    at = lambda polygon, edge: sorted(y for x, y in polygon[0] if x == edge)
    assert [at(west, -180)[k] for k in (0, -1)] == pytest.approx([at(east, 180)[k] for k in (0, -1)], abs=1e-5)


def test_a_line_never_touches_itself():
    """Where two parts hang together at a single node of the grid, both sides of the bridge would be rounded to the same point."""
    (ring,), = follow._polygons(follow._lines(np.arange(3.0), np.arange(3.0), np.array([[-1, -1, -1], [1, 1e-9, 1], [-1, -1, -1]])))
    assert len(set(ring)) == len(ring) - 1 == 8 and all(abs(y - 1) <= 0.5 for _, y in ring)


def features(record, code="42057"):
    found = json.loads((record.root / f"watch/{code}.geojson").read_text(), parse_constant=lambda x: pytest.fail(x))
    assert found["type"] == "FeatureCollection"
    return found["features"]


def test_every_buoy_has_one_address_for_its_newest_map(sea):
    record, ocean = sea
    assert one_pass(record, ocean, 0)["watch"] is True
    row, = record.read(f"nights/{FIRST}/adrift.json")
    there = features(record)
    assert [(f["properties"]["what"], f["properties"]["hours_after_last_ping"]) for f in there] == [
        (what, h) for h in (72, 48, 24) for what in ("area that holds 90% of the chance", "area that holds 50% of the chance")] + [("middle of the map", h) for h in (72, 48, 24)] + [("last report", 0)]
    big, last = there[4], there[-1]
    assert big["geometry"]["type"] == "MultiPolygon" and big["properties"]["probability"] == 0.9
    assert big["properties"]["km2_land_included"] == round(area(np.array(row["maps"][0]))) and big["properties"]["time_utc"] == f"{FIRST + dt.timedelta(days=1)}T05:00:00Z"
    assert last["geometry"] == {"type": "Point", "coordinates": [row["lon"], row["lat"]]}
    assert {k: last["properties"][k] for k in ("buoy", "was_anchored", "adrift_since", "last_ping_utc", "time_utc", "drawn_by_file", "drawn_at_utc", "gets_new_maps")} == {
        "buoy": "42057", "was_anchored": "195 sea miles WSW of Negril, Jamaica", "adrift_since": "2026-12-12", "last_ping_utc": f"{FIRST}T05:00:00Z", "time_utc": f"{FIRST}T05:00:00Z",
        "drawn_by_file": row["file"], "drawn_at_utc": f"{FIRST}T06:30:00Z", "gets_new_maps": True}
    assert "not a rescue order" in last["properties"]["note"] and last["properties"]["page"].startswith("https://")
    assert not record.has("watch/44027.geojson")                                             # it hardly moves, so it never had a map
    one_pass(record, ocean, 1)
    assert features(record)[-1]["properties"]["last_ping_utc"] == f"{FIRST + dt.timedelta(days=1)}T05:00:00Z"


def test_the_last_map_stays_and_says_that_it_is_the_last(sea, monkeypatch):
    record, ocean = sea
    said = lambda: {(f["properties"]["gets_new_maps"], f["properties"]["state"]) for f in features(record)}
    one_pass(record, ocean, 0)
    assert said() == {(True, "It was adrift when it last reported. This is its newest map.")}
    ocean.there = ()                                                                         # somebody has picked it up
    assert one_pass(record, ocean, 1)["watch"] is True
    assert said() == {(False, "It is no longer on the list of buoys adrift of the US National Data Buoy Center, or its reports cannot be read. This is its last map.")}
    assert features(record)[-1]["properties"]["last_ping_utc"] == f"{FIRST}T05:00:00Z"
    ocean.there = ("42057",)                                                                 # it was a mistake
    one_pass(record, ocean, 1, 12.5)
    assert said() == {(True, "It was adrift when it last reported. This is its newest map.")}
    lat, lon = move_km(17.0, -83.0, 100.0, 0.0)
    ashore = lambda: [({"code": "42057", "name": "x", "since": None, "anchor": [17.0, -82.5]}, [[when(0, h).timestamp(), float(lat) + h % 2 * 1e-3, float(lon)] for h in range(37, 24 * 4)])]
    monkeypatch.setattr(ocean, "loose", ashore)
    one_pass(record, ocean, 4)
    assert said() == {(False, "It is still on the list of buoys adrift of the US National Data Buoy Center, but it gets no new map, because it hardly moves. This is its last map.")}


def test_a_buoy_that_says_nothing_any_more_gets_no_new_map(sea, monkeypatch):
    """Its last report can stay on the list for weeks, and each night a map would be drawn that ended days ago."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    old = list(ocean.loose())
    monkeypatch.setattr(ocean, "loose", lambda: old)
    assert [b["i"] for b in one_pass(record, ocean, 2)["now"]] == [0, None]                  # for three days a map of its last report still helps
    end = one_pass(record, ocean, 3)["now"]
    assert (end[0]["i"], end[0]["why"]) == (None, "silent") and record.read(f"nights/{FIRST + dt.timedelta(days=3)}/adrift.json") == []
    assert "it gets no new map, because it has sent nothing for three days." in features(record)[0]["properties"]["state"]


ATOM = "{http://www.w3.org/2005/Atom}"


def entries(record):
    feed = ET.fromstring((record.root / "watch/feed.xml").read_bytes())
    for one in (feed, *feed.iter(ATOM + "entry")):                                           # what RFC 4287 asks for
        assert all(len(one.findall(ATOM + name)) == 1 and one.find(ATOM + name).text for name in ("id", "title", "updated"))
        assert one.find(f"{ATOM}link[@rel='alternate']").get("href").startswith("https://")
        assert dt.datetime.fromisoformat(one.find(ATOM + "updated").text).tzinfo
    found = [(e.find(ATOM + "id").text, e.find(ATOM + "updated").text, e.find(ATOM + "title").text, e.find(ATOM + "summary").text) for e in feed.iter(ATOM + "entry")]
    assert feed.find(ATOM + "updated").text == found[0][1] and feed.find(f"{ATOM}author/{ATOM}name").text and feed.find(f"{ATOM}link[@rel='self']").get("href").endswith("/watch/feed.xml")
    assert len({e[0] for e in found}) == len(found) and [e[1] for e in found] == sorted((e[1] for e in found), reverse=True)
    return found


def test_the_feed_tells_each_map_and_each_mark_once(sea):
    record, ocean = sea
    one_pass(record, ocean, 0)
    (name, at, title, text), = first = entries(record)
    assert name.endswith(f"/nights/{FIRST}/adrift.json#42057") and at == f"{FIRST}T06:30:00Z" and title == "Buoy 42057, 51 km from its anchor: new map"
    tomorrow = FIRST + dt.timedelta(days=1)
    assert text.startswith(f"Buoy 42057 was anchored 195 sea miles WSW of Negril, Jamaica. It sent its last report at {FIRST} 05:00 UTC from 17°00.0′N 82°58.6′W") and f"24 hours later, at {tomorrow} 05:00 UTC, look first near 17°" in text
    assert "/watch/42057.geojson" in text and "not a rescue order" in text
    before = [record.body(name) for name in ("watch/feed.xml", "watch/42057.geojson", "status.svg")]
    one_pass(record, ocean, 0, 12.5)
    assert [record.body(name) for name in ("watch/feed.xml", "watch/42057.geojson", "status.svg")] == before                    # nothing has happened
    one_pass(record, ocean, 1)
    new, mark, old = entries(record)
    miss = record.read(f"nights/{FIRST}/adrift.json")[0]["later"]["24"]["miss"]
    assert [old] == first and new[0].endswith(f"/nights/{tomorrow}/adrift.json#42057") and mark[0] == name + "-24" and mark[1] == new[1] == f"{tomorrow}T06:30:00Z"
    assert mark[2] == f"Buoy 42057: after a day it was {miss} km from the middle of the map, inside the 90% area" and "It had drifted 12.0 km" in mark[3]
    ocean.there = ()                                                                         # and it stays so when the buoy is gone
    one_pass(record, ocean, 2)
    assert entries(record) == [new, mark, old]


def test_the_place_in_the_list_is_where_the_buoy_was_anchored(sea):
    """Never where it is now. Some names in the list are no place at all."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    for name, was in (("20 sea miles SE of Jonesport, ME",) * 2, ("Adrift hull from 41010", "at station 41010"),
                      ("Adrift from 41001, 150nm E of Cape Hatteras", "at station 41001, 150nm E of Cape Hatteras"), ("TAO Buoy Adrift", None), ("", None)):
        record.write(f"nights/{FIRST}/adrift.json", [{**row, "name": name}])
        assert follow.write(record) and {f["properties"]["was_anchored"] for f in features(record)} == {was}
        assert entries(record)[0][3].startswith(f"Buoy 42057 was anchored {was}. It sent its last report at " if was else "Buoy 42057 sent its last report at ")


def test_the_feed_ends_somewhere(sea, monkeypatch):
    record, ocean = sea
    monkeypatch.setattr(follow, "ENTRIES", 3)
    for day in range(3):
        one_pass(record, ocean, day)
    assert [e[0].split("nights/")[1] for e in entries(record)] == [f"{FIRST + dt.timedelta(days=d)}/adrift.json#42057{end}" for d, end in ((2, ""), (1, "-24"), (1, ""))]


def test_maps_from_before_these_files_are_told_too(sea):
    """They do not say when they were drawn. It was not before the last report in the same list. The time of the night is no help, it can be asked once more."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    old = {k: v for k, v in row.items() if k not in ("drawn", "far")}
    late = {**old, "code": "43412", "last": row["last"] + 7200, "later": {"24": {"after": 23.5, "xy": [1, 1], "inside": False, "miss": 9.0, "stayed": 12.0, "kept": 1.0}, "48": None}}
    record.write(f"nights/{FIRST}/adrift.json", [old, late])
    record.write("adrift/43412.json", record.read("adrift/42057.json"))
    record.write(f"nights/{FIRST}/night.json", {**record.night(FIRST), "built_at": f"{FIRST}T18:56:50Z"})
    publish(record, None, now=when(1, 6.5), log=quiet)
    mark, a, b = entries(record)
    assert mark[1] == f"{FIRST + dt.timedelta(days=1)}T06:30:00Z" and "outside the 90% area" in mark[2]
    assert a[1] == b[1] == f"{FIRST}T07:00:00Z" and "51 km from its anchor" in a[2] and features(record)[0]["properties"]["drawn_at_utc"] is None


def index(nights, scores=0, netuid=None, network=None, replay=False):
    return {"replay": replay, "network": network, "netuid": netuid, "scores": {n["night"]: {} for n in nights[:scores]}, "nights": nights}


def night(day, valid=True, files=5, note=""):
    return {"night": str(dt.date(2026, 12, 23) + dt.timedelta(days=day)), "valid": valid, "files": files, "note": note}


@pytest.mark.parametrize("page, seen, told", [
    (index([night(0), night(1)]), "exam live since 23 Dec 2026|by 24 Dec: 2 nights asked, 0 finished, none missing", "no subnet number yet"),
    (index([night(0)]), "exam live since 23 Dec 2026|by 23 Dec: 1 night asked, 0 finished, none missing", "23 December 2026"),
    (index([night(k) for k in range(200)], 197, 512, "test"), "testnet subnet 512, exam since 23 Dec 2026|by 10 Jul: 200 nights asked, 197 finished, none missing", "subnet 512 on the Bittensor testnet"),
    (index([night(0), night(2)], 1), "exam live since 23 Dec 2026|by 25 Dec: 2 nights asked, 1 finished, 1 missing", "1 missing"),
    (index([night(0), night(1, False, 0, UNASKED), night(2)], 1), "exam live since 23 Dec 2026|by 25 Dec: 2 nights asked, 1 finished, 1 missing", "1 missing"),
    (index([night(0), night(1, False, 0, "only 12 buoys could be asked about"), night(2)]), "exam live since 23 Dec 2026|by 25 Dec: 2 nights asked, 0 finished, none missing, 1 not counted", "none missing"),
    (index([night(k) for k in range(29)], 26, replay=True), "rehearsal from 23 Dec 2026|by 20 Jan: 29 nights asked, 26 finished, none missing", "rehearsal on past nights")])
def test_the_small_picture_is_true_in_every_state(page, seen, told):
    picture = ET.fromstring(follow.picture(page))
    svg = "{http://www.w3.org/2000/svg}"
    assert "|".join(t.text for t in picture.iter(svg + "text")) == seen and told in picture.find(svg + "title").text
    assert picture.get("height") == "20" and picture[0].tag == svg + "title" and ("live" in picture[0].text) != page["replay"]
    left, right = picture.findall(svg + "rect")
    assert int(left.get("width")) + int(right.get("width")) == int(picture.get("width")) < 640 and (right.get("fill") == "#b3186d") == (" 1 missing" in seen)


def test_trouble_with_these_files_never_stops_the_exam(sea, monkeypatch):
    record, ocean = sea
    for name in "feed", "picture":
        monkeypatch.setattr(follow, name, lambda *a: (_ for _ in ()).throw(RuntimeError("no such luck")))
    said, day = [], when(0, 6.5)
    assert "watch" not in one_pass(record, ocean, 0) and record.night(FIRST)["valid"] and not record.has("status.svg")
    publish(record, ocean, now=day, log=said.append)
    assert [x for x in said if "no such luck" in x] == ["maps for other software: RuntimeError: no such luck", "small picture: RuntimeError: no such luck"]


def test_one_odd_map_does_not_stop_the_others(sea, monkeypatch):
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    record.write(f"nights/{FIRST}/adrift.json", [{**row, "code": "odd"}, {**row, "code": "43412"}])
    monkeypatch.setattr(follow, "geojson", lambda row, now, real=follow.geojson: real(row, now) if row["code"] != "odd" else 1 / 0)
    said = []
    assert follow.write(record, said.append) and said == ["weather buoy odd: ZeroDivisionError: division by zero"] and len(features(record, "43412")) == 10


def test_an_hour_without_an_answer_is_left_out(sea):
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    hours = lambda without: [f["properties"]["hours_after_last_ping"] for f in json.loads(follow.geojson(
        {**row, "maps": [np.multiply(m, h != without).tolist() for h, m in zip((24, 48, 72), row["maps"])]}, []))["features"]]
    assert hours(48) == [72, 72, 24, 24, 72, 24, 0] and hours(24) == [72, 72, 48, 48, 72, 48, 0]
    record.write(f"nights/{FIRST}/adrift.json", [{**row, "maps": [np.multiply(row["maps"][0], 0).tolist(), *row["maps"][1:]]}])
    assert follow.write(record) and "The file gave no map for 24 hours later." in entries(record)[0][3]


def test_verify_draws_no_map_of_a_thousand_ellipses(sea, monkeypatch):
    """A file may draw five. A stranger's record that claims more would fill the memory of whoever checks it. The feed tells of older maps too."""
    record, ocean = sea
    for day in (0, 1):
        one_pass(record, ocean, day)
    for name in ("outline", "area"):
        monkeypatch.setattr(follow, name, lambda one, *a, real=getattr(follow, name): real(one, *a) if len(one) <= COMPONENTS else pytest.fail(f"{len(one)} ellipses were drawn"))
    for name in (f"nights/{FIRST + dt.timedelta(days=day)}/adrift.json" for day in (0, 1)):
        row, = rows = record.read(name)
        record.write(name, [{**row, "maps": [m * 1000 for m in row["maps"]]}])
        assert any("what others can follow" in x for x in whole(record, log=quiet))
        record.write(name, rows)


def test_an_impossible_time_does_not_stop_the_check(sea):
    """A stranger can write any number into its record."""
    record, ocean = sea
    one_pass(record, ocean, 0)
    row, = record.read(f"nights/{FIRST}/adrift.json")
    for last in (1e308, -1e20):
        record.write(f"nights/{FIRST}/adrift.json", [{**row, "last": last}])
        assert [x.split(" can be read")[0] for x in whole(record, log=quiet)] == ["what others can follow"]


def test_verify_sees_when_these_files_say_something_else(sea):
    record, ocean = sea
    for day in (0, 1):
        one_pass(record, ocean, day)
    wrong = lambda: whole(record, log=quiet)
    assert wrong() == []
    for name, old, new in (("watch/42057.geojson", '"gets_new_maps":true', '"gets_new_maps":false'), ("watch/42057.geojson", '"coordinates":[-82.', '"coordinates":[-81.'),
                           ("watch/feed.xml", "inside the 90% area", "outside the 90% area"), ("status.svg", "none missing", "1 missing")):
        body = record.body(name)
        assert old in body.decode()
        record.save_bytes(name, body.decode().replace(old, new, 1).encode())
        assert len(wrong()) == 1, name
        record.save_bytes(name, body)
    (record.root / "watch/42057.geojson").unlink()
    assert len(wrong()) == 1
    for path in [*record.root.glob("watch/*"), record.root / "status.svg"]:
        path.unlink()
    page = record.read("index.json")
    record.write("index.json", {**page, "adrift": {k: v for k, v in page["adrift"].items() if k != "watch"}})
    assert wrong() == []                                                                     # a record from before these files


def test_false_files_are_seen_without_a_word_in_the_index(sea):
    """Whoever leaves out that these files are there must not get away with it."""
    record, ocean = sea
    for day in (0, 1):
        one_pass(record, ocean, day)
    page, wrong = record.read("index.json"), lambda: whole(record, log=quiet)
    record.write("index.json", {**page, "adrift": {k: v for k, v in page["adrift"].items() if k != "watch"}})
    assert wrong() == []
    feed, one = record.root / "watch/feed.xml", record.root / "watch/42057.geojson"
    right = feed.read_bytes()
    feed.write_bytes(right.replace(b"inside the 90% area", b"outside the 90% area", 1))
    assert len(wrong()) == 1
    feed.write_bytes(right)
    one.write_bytes(one.read_bytes().replace(b'"gets_new_maps":true', b'"gets_new_maps":false', 1))
    assert len(wrong()) == 1
    feed.unlink()
    assert len(wrong()) == 1                                                                 # nothing but a false map is left
    one.unlink()
    assert wrong() == []


def test_a_night_that_is_asked_once_more_is_left_out_until_then(sea):
    """The job takes its note away first, and then a source may be late. A check over the web does not see such a night at all."""
    record, ocean = sea
    for day in (0, 1):
        one_pass(record, ocean, day)
    before, note = [record.body(name) for name in ("watch/feed.xml", "watch/42057.geojson")], record.root / f"nights/{FIRST + dt.timedelta(days=1)}/night.json"
    body = note.read_bytes()
    note.unlink()
    publish(record, None, now=when(1, 7), log=quiet)
    assert record.read("index.json")["adrift"].get("watch") and [e[0].split("nights/")[1] for e in entries(record)] == [f"{FIRST}/adrift.json#42057-24", f"{FIRST}/adrift.json#42057"]
    assert features(record)[-1]["properties"]["last_ping_utc"] == f"{FIRST}T05:00:00Z" and whole(record, log=quiet) == []
    note.write_bytes(body)
    publish(record, None, now=when(1, 8), log=quiet)
    assert before == [record.body(name) for name in ("watch/feed.xml", "watch/42057.geojson")] and whole(record, log=quiet) == []
