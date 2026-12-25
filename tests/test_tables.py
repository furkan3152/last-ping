"""The command line and the page have to read a table in the same way. site/tests/tables.test.mjs looks at the same tables."""

import datetime as dt
import json
import pathlib

import pytest

from lastping import tables

TABLES = json.loads((pathlib.Path(__file__).parents[1] / "site/tests/tables.json").read_text(encoding="utf-8"))


def read(text):
    rows, zone = tables.tracks(text)
    out = {}
    for name, t, lat, lon in rows:
        out.setdefault(name, []).append([f"{dt.datetime.fromtimestamp(t, dt.timezone.utc):%Y-%m-%dT%H:%M:%S}", lat, lon])
    return out, zone


@pytest.mark.parametrize("table", TABLES, ids=[t["what"] for t in TABLES])
def test_a_table_is_read_as_on_the_page(table):
    text = "\n".join(table["lines"])
    if "problem" in table:
        with pytest.raises(ValueError) as said:
            tables.tracks(text)
        assert str(said.value) == table["problem"]
        return
    assert read(text) == (table["tracks"], table["zone"])
    assert read("\ufeff" + "\r\n".join(table["lines"]) + "\r\n")[0] == table["tracks"], "as Windows writes it"


def test_a_file_in_any_of_the_usual_encodings():
    text = "Zeit (UTC);Lat;Lon;Gerät;Temp [°C]\n2026-12-24 18:30;44,115;-67,472;Boje Süd;4"
    for body in (text.encode(), text.encode("utf-8-sig"), text.encode("cp1252"), text.encode("utf-16"), b"\xfe\xff" + text.encode("utf-16-be")):
        assert tables.decode(body).removeprefix("\ufeff") == text


GPX = '<?xml version="1.0"?>\n<gpx version="1.1"{space}>{body}</gpx>'
POINT = '<{tag} lat="{lat}" lon="-67.472"><ele>0</ele>{time}</{tag}>'


@pytest.mark.parametrize("space", ["", ' xmlns="http://www.topografix.com/GPX/1/1"'])
def test_a_gpx_file_gives_its_track_and_not_the_marks_beside_it(tmp_path, space):
    point = lambda tag, lat, time="": POINT.format(tag=tag, lat=lat, time=time and f"<time>2026-12-24T{time}Z</time>")
    track = f"<trk><trkseg>{point('trkpt', 44.1, '18:30:00')}{point('trkpt', 44.2, '19:30:00.000')}{point('trkpt', 44.3)}</trkseg></trk>"
    (tmp_path / "t.gpx").write_text(GPX.format(space=space, body=point("wpt", 10, "17:00:00") + track))
    r, zone = tables.read(tmp_path / "t.gpx")
    assert zone and r.lat.tolist() == [44.1, 44.2] and set(r.code) == {"tracker"} and r.time[1] - r.time[0] == 3600
    (tmp_path / "t.gpx").write_text(GPX.format(space=space, body=point("wpt", 10, "17:00:00")))          # a logger that writes marks only
    assert tables.read(tmp_path / "t.gpx")[0].lat.tolist() == [10]
    for body, said in ((GPX.format(space=space, body=point("wpt", 10)), "no points with a time"), ("<kml></kml>", "no GPX file"), ("<gpx", "no GPX file")):
        (tmp_path / "t.gpx").write_text(body)
        with pytest.raises(ValueError, match=f"t.gpx: .*{said}"):
            tables.read(tmp_path / "t.gpx")
