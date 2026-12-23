import datetime as dt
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


def test_too_few_buoys_near_midnight_means_not_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "_get", lambda url, **kw: CSV.encode())
    with pytest.raises(SourceNotReady):
        Sources(tmp_path).reports(NIGHT)
    assert not list(tmp_path.rglob("*.gz"))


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
