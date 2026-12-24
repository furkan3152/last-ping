import datetime as dt
import http.client
import io
import urllib.error

import numpy as np
import pytest

from lastping import sources
from lastping.sources import Grid, SourceNotReady, Sources, parse_reports, wind_run

NIGHT = dt.date(2026, 12, 20)


def world(step=2.0):
    lat = np.arange(-90, 90 + step, step)
    lon = np.arange(0, 360, step)
    yy, xx = np.meshgrid(lat, lon, indexing="ij")
    return lat, lon, yy, xx


def test_grid_is_bilinear():
    lat, lon, yy, xx = world()
    g = Grid(np.stack([yy, 2 * yy + 1]).astype("f4"), -90, 2, 0, 2)
    got = g.at([10.5, -33.3], [20.7, 200.1])
    assert np.allclose(got, [[10.5, 22.0], [-33.3, -65.6]], atol=1e-4)


def test_grid_wraps_around_the_world():
    lat, lon, yy, xx = world()
    g = Grid(np.stack([np.cos(np.radians(xx)), 0 * xx]).astype("f4"), -90, 2, 0, 2)
    assert g.at([0], [-0.5])[0, 0] == pytest.approx(1.0, abs=1e-3)
    assert g.at([0], [359.5])[0, 0] == pytest.approx(g.at([0], [-0.5])[0, 0])


def test_grid_is_empty_on_land_and_outside():
    v = np.full((2, 91, 180), np.nan, "f4")
    v[:, 45, 10] = 3.0
    g = Grid(v, -90, 2, 0, 2)
    assert g.at([0.0], [20.0])[0, 0] == 3.0
    assert np.isnan(g.at([40.0], [100.0])).all()
    small = Grid(np.ones((2, 5, 180), "f4"), -4, 2, 0, 2)
    assert np.isnan(small.at([50.0], [0.0])).all()


@pytest.mark.parametrize("hour,run,step", [
    (0, dt.date(2026, 12, 19), 6), (72, dt.date(2026, 12, 19), 78),
    (-6, dt.date(2026, 12, 18), 24), (-24, dt.date(2026, 12, 18), 6),
    (-120, dt.date(2026, 12, 14), 6)])
def test_wind_always_comes_from_a_forecast_published_before(hour, run, step):
    assert wind_run(NIGHT, hour) == (run, step)
    valid = dt.datetime.combine(NIGHT, dt.time()) + dt.timedelta(hours=hour)
    published = dt.datetime.combine(run, dt.time(18)) + dt.timedelta(hours=5)
    assert published < min(valid, dt.datetime.combine(NIGHT, dt.time()))


CSV = """platform_code,time,latitude,longitude
,UTC,degrees_north,degrees_east
B,2026-12-19T23:00:00Z,1.5,2.5
A,2026-12-19T22:30:00Z,-10.0,179.9
A,2026-12-19T21:30:00Z,-10.1,179.8
A,2026-12-19T01:00:00Z,-10.1,179.8
A,2026-12-20T01:00:00Z,-9.9,-179.9
C,2026-12-19T23:00:00Z,,5.0
"""


def test_reports_are_sorted_and_cut_to_one_night():
    r = parse_reports(CSV.encode(), NIGHT)
    assert list(r.code) == ["A", "A", "A", "B"]
    assert (np.diff(r.time[:3]) > 0).all()
    assert r.lon[2] == -179.9          # 01:00 after midnight belongs to this file
    assert r.lat[0] == -10.1 and len(r.time) == 4


def test_second_call_reads_the_cache(tmp_path, monkeypatch):
    calls = []

    def fake(url, **kw):
        calls.append(url)
        return CSV.encode()

    monkeypatch.setattr(sources, "_get", fake)
    monkeypatch.setattr(sources, "MIN_CASES", 1)
    s = Sources(tmp_path)
    first = s.reports(NIGHT)
    again = Sources(tmp_path).reports(NIGHT)
    assert len(calls) == 1
    assert (first.time == again.time).all() and (first.code == again.code).all()


def hours_later(h):
    return lambda: sources.midnight(NIGHT) + dt.timedelta(hours=h)


def test_too_few_buoys_near_midnight_means_not_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "_get", lambda url, **kw: CSV.encode())
    with pytest.raises(SourceNotReady, match="only 1 buoys"):
        Sources(tmp_path, clock=hours_later(6)).reports(NIGHT)
    assert not list(tmp_path.rglob("*.gz"))


def listed(last, some=1.0, buoys=600):
    """NOAA's list when it goes up to `last` hours after midnight. In its newest hour only some of the buoys are there."""
    rows = [f"{c},{sources.midnight(NIGHT) + dt.timedelta(hours=h):%Y-%m-%dT%H:%M:%SZ},1.0,2.0"
            for h in range(-3, last + 1) for c in range(int(buoys * some) if h == last else buoys)]
    return "\n".join(["platform_code,time,latitude,longitude", ",UTC,degrees_north,degrees_east", *rows]).encode()


@pytest.mark.parametrize("last,some", [(-1, 1.0), (0, 1.0), (1, 0.1)])
def test_a_list_that_does_not_cover_the_night_yet_is_not_ready(tmp_path, monkeypatch, last, some):
    """NOAA fills its list in large steps. On 24 December 2026 it still ended an hour before midnight at 06:01 UTC, and at 06:42 it was complete.
    Read too early, the places of 496 of 1,131 buoys were an hour old and wrong by more than a kilometre."""
    page = [listed(last, some)]
    monkeypatch.setattr(sources, "_get", lambda url, **kw: page[0])
    s = Sources(tmp_path, clock=hours_later(6))
    with pytest.raises(SourceNotReady, match="does not cover"):
        s.reports(NIGHT)
    assert not list(tmp_path.rglob("*.gz"))
    page[0] = listed(1)
    assert len(s.reports(NIGHT).code) == 5 * 600


def test_a_hole_in_the_list_does_not_cost_the_night(tmp_path, monkeypatch):
    """On 15 January 2026 NOAA's list holds only 66 buoys for the hour before midnight and 1,138 for the hour after it. The last pass
    that can still ask the question takes such a list. A list with nearly nothing on both sides of midnight is not there yet."""
    rows = listed(1).decode().splitlines()
    page = ["\n".join(x for x in rows if "T23:00" not in x and "-20T00:00" not in x or x.startswith("7,")).encode()]
    monkeypatch.setattr(sources, "_get", lambda url, **kw: page[0])
    read = lambda hours: Sources(tmp_path, clock=hours_later(hours)).reports(NIGHT)
    with pytest.raises(SourceNotReady, match="only 1 buoys"):
        read(12.85)
    page[0], hole = listed(-1, 0.1), page[0]
    with pytest.raises(SourceNotReady, match="only 60 buoys"):
        read(18.85)
    page[0] = hole
    assert len(set(read(18.85).code)) == 600


def test_a_poor_day_does_not_block_the_nights_that_look_back_at_it(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "_get", lambda url, **kw: CSV.encode())
    assert len(Sources(tmp_path, clock=hours_later(30)).reports(NIGHT).code) == 4
    monkeypatch.setattr(sources, "_get", lambda url, **kw: b"platform_code,time,latitude,longitude")
    with pytest.raises(SourceNotReady):
        Sources(tmp_path / "other", clock=hours_later(30)).reports(NIGHT)


def test_the_first_reading_is_the_stored_one(tmp_path, monkeypatch):
    """NOAA sends six decimals and the record keeps five. A question made of six could never be made again."""
    monkeypatch.setattr(sources, "_get", lambda url, **kw: CSV.replace("1.5,2.5", "1.526176,2.512345678").encode())
    first, again = [Sources(tmp_path, clock=hours_later(30)).reports(NIGHT) for _ in range(2)]
    assert (first.lat == again.lat).all() and (first.lon == again.lon).all() and first.lat[-1] == 1.52618


def test_old_nights_come_from_the_archive_of_years(tmp_path, monkeypatch):
    """NOAA keeps a list of the last weeks, and an archive with the same rows that goes back for years. An exam only ever reads the first."""
    asked = []
    monkeypatch.setattr(sources, "_get", lambda url, **kw: asked.append(url) or CSV.encode())
    for name, hours in ("exam", 30), ("lesson", 24 * 400):
        assert len(Sources(tmp_path / name, clock=hours_later(hours)).reports(NIGHT).code) == 4
    (exam, same), (lesson, question) = [url.split("?") for url in asked]
    assert (exam, lesson) == (sources.OSMC, sources.OSMC_YEARS) and same == question


class Broken(io.BytesIO):
    """The connection ends before all is there."""

    def __init__(self):
        super().__init__(b"half")
        self.length = 100


def test_a_transfer_that_breaks_is_tried_again(monkeypatch):
    answers = [Broken(), io.BytesIO(b"whole"), *[Broken() for _ in range(4)]]
    monkeypatch.setattr(sources.urllib.request, "urlopen", lambda *a, **kw: answers.pop(0))
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    assert sources._get("https://example.org/x") == b"whole"
    with pytest.raises(SourceNotReady, match="IncompleteRead"):
        sources._get("https://example.org/x")


@pytest.mark.parametrize("page", [b"", b"<html>We are back soon</html>", b"\xff\xfe\x00rubbish"])
def test_a_page_that_is_no_data_means_not_ready(page, tmp_path, monkeypatch):
    pytest.importorskip("eccodes"), pytest.importorskip("netCDF4")
    monkeypatch.setattr(sources, "_get", lambda url, *a, **kw: page)
    s = Sources(tmp_path)
    for call in (lambda: s.reports(NIGHT), lambda: s.wind(NIGHT, 0), lambda: s.satellite(NIGHT), lambda: s.current(NIGHT, 12),
                 lambda: s.current(NIGHT, -36)):
        with pytest.raises(SourceNotReady):
            call()
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_a_missing_page_means_not_ready(monkeypatch):
    def boom(*a, **kw):
        raise urllib.error.HTTPError("u", 404, "no", {}, None)

    monkeypatch.setattr(sources.urllib.request, "urlopen", boom)
    with pytest.raises(SourceNotReady):
        sources._get("https://example.org/x")


def test_offline_never_downloads(tmp_path):
    s = Sources(tmp_path, offline=True)
    for call in (lambda: s.reports(NIGHT), lambda: s.wind(NIGHT, 0),
                 lambda: s.satellite(NIGHT), lambda: s.current(NIGHT, 12)):
        with pytest.raises(SourceNotReady):
            call()


@pytest.mark.live
def test_live_sources(tmp_path):
    night = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    s = Sources(tmp_path)
    for g in (s.wind(night, 0), s.wind(night, -24), s.satellite(night), s.current(night, -36), s.current(night, 60)):
        v = g.at([0.0, -40.0, 30.0], [-150.0, 80.0, -40.0])
        assert np.isfinite(v).all() and np.abs(v).max() < 40
    assert len(set(s.reports(night).code)) > 900


def test_a_server_that_only_trickles_does_not_hold_the_night(monkeypatch):
    """The time limit of a connection starts again with every byte."""
    clock = [0.0]

    class Slow(io.BytesIO):
        def read1(self, n=-1):
            clock[0] += 20
            return b"x"

    monkeypatch.setattr(sources.urllib.request, "urlopen", lambda *a, **kw: Slow())
    monkeypatch.setattr(sources.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    with pytest.raises(SourceNotReady, match="too slow"):
        sources._get("https://example.org/x", timeout=30, tries=1)
    assert clock[0] < 1000


def test_a_current_map_of_another_shape_is_not_used(monkeypatch):
    netcdf = pytest.importorskip("netCDF4")

    def body(ny, nx):
        n = netcdf.Dataset("m", "w", memory=1 << 24)
        for name, size in ("t", 1), ("z", 1), ("y", ny), ("x", nx):
            n.createDimension(name, size)
        for c in "uv":
            n.createVariable(f"water_{c}", "f4", ("t", "z", "y", "x"))[:] = 0.1
        return bytes(n.close())

    monkeypatch.setattr(sources, "_get", lambda url, *a, **kw: body(709, 750))
    assert Sources("/nowhere")._fetch_current(NIGHT, 12).values.shape == (2, 709, 750)
    monkeypatch.setattr(sources, "_get", lambda url, *a, **kw: body(35, 40))
    with pytest.raises(SourceNotReady, match="shape"):
        Sources("/nowhere")._fetch_current(NIGHT, 12)
