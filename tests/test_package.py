import datetime as dt

import numpy as np
import pytest

from lastping.geo import move_km
from lastping.kit.dataset import make
from lastping.package import NO_REPORT, OK, STUCK, TOO_FAST, Package, build, pick, truth
from lastping.sources import Grid, Reports, midnight

NIGHT = dt.date(2026, 12, 20)
T0 = midnight(NIGHT).timestamp()


def buoy(code="A", lat=30.0, lon=-40.0, east=0.6, north=0.2, hours=range(-130, 73), age=0.0, still=()):
    """A buoy that drifts `east`, `north` km every hour and passes (lat, lon) at midnight."""
    h = np.array(list(hours), float) - age
    move = np.where(np.isin(np.round(h + age), list(still)), np.nan, h)
    if len(still):
        i = np.maximum.accumulate(np.where(np.isfinite(move), np.arange(len(h)), 0))
        move = h[i]
    la, lo = move_km(lat, lon, east * move, north * move)
    return [(code, T0 + 3600 * a, b, c) for a, b, c in zip(h, la, lo)]


def reports(*buoys):
    rows = sorted(r for b in buoys for r in b)
    c = list(zip(*rows))
    return Reports(np.array(c[0], "U16"), *[np.array(x, float) for x in c[1:]])


def test_a_steady_buoy_gives_a_straight_track():
    c = pick(reports(buoy(age=0.5)), T0)
    assert list(c.code) == ["A"]
    assert c.start[0] == T0 - 1800
    k = np.arange(121)
    assert c.ok.all()
    assert np.allclose(c.track[0, :, 0], -0.6 * k, atol=0.05)
    assert np.allclose(c.track[0, :, 1], -0.2 * k, atol=0.25)     # the earth is round
    assert (c.track[0, 0] == 0).all()


def test_the_date_line_is_not_a_jump():
    c = pick(reports(buoy(lat=0.0, lon=-179.95, east=1.5)), T0)
    assert np.allclose(c.track[0, :, 0], -1.5 * np.arange(121), atol=0.05)
    assert (np.abs(c.lon) <= 180).all()


@pytest.mark.parametrize("why,b", [
    ("late", buoy(hours=range(-130, -2))),
    ("short", buoy(hours=range(-23, 73))),
    ("stranded", buoy(east=0.03, north=0.0)),
    ("frozen", buoy(still=range(-14, -7))),
    ("aboard", buoy(east=15.0))])
def test_who_is_not_asked_about(why, b):
    c = pick(reports(b, buoy("Z")), T0)
    assert list(c.code) == ["Z"]
    assert c.dropped[why] == 1


def test_five_still_hours_are_fine():
    assert len(pick(reports(buoy(still=range(-14, -9))), T0).code) == 1


def test_two_codes_on_one_object_count_once():
    twin = buoy("B", lat=30.005)
    near = buoy("C", lat=30.1)
    c = pick(reports(buoy("A"), twin, near), T0)
    assert list(c.code) == ["A", "C"]
    assert c.dropped["twin"] == 1


def test_a_glitch_and_a_long_hole_are_masked():
    b = [r for r in buoy() if not -60 < (r[1] - T0) / 3600 < -52]
    b = [(c, t, la + (3.0 if t == T0 - 30 * 3600 else 0), lo) for c, t, la, lo in b]
    c = pick(reports(b), T0)
    assert not c.ok[0, 30] and c.ok[0, 29] and c.ok[0, 31]        # one position far off: no report in that hour
    assert not c.ok[0, 53:60].any() and c.ok[0, 52] and c.ok[0, 60]
    assert (c.track[0, 53:60] == 0).all()


def test_an_hour_without_a_report_is_marked_missing():
    """Nothing is made up between two reports. A model must see how much is really known."""
    b = [r for r in buoy() if round((T0 - r[1]) / 3600) not in (8, 9, 10)]
    c = pick(reports(b), T0)
    assert list(np.flatnonzero(~c.ok[0])) == [8, 9, 10] and (c.track[0, 8:11] == 0).all()


@pytest.mark.parametrize("hours,known", [
    ([-120, -96.2, -71.9, -47.8, -24.3, 0], [0, 24, 48, 72, 96, 120]),            # once a day, never on the minute
    (range(-128, 1, 16), [0, 16, 32, 48, 64, 80, 96, 112]),
    ([-41.7, -37.2, -29.6, -21.4, -13.6, -5.7, 0], [0, 6, 14, 21, 30, 37, 42])])
def test_trackers_that_report_rarely_are_asked_about(hours, known):
    c = pick(reports(buoy(hours=hours)), T0)
    assert [k for k in np.flatnonzero(c.ok[0])] == [k for k in known if k <= -min(hours)]
    k = np.flatnonzero(c.ok[0])
    assert np.allclose(c.track[0, k, 0], -0.6 * k, atol=0.05)


@pytest.mark.parametrize("hours", [range(-13, 1), [-120, -80, -40, 0], [-23, -12, 0]])
def test_a_day_of_track_is_needed(hours):
    assert pick(reports(buoy(hours=hours), buoy("Z")), T0).dropped["short"] == 1


def test_two_codes_on_one_object_count_once_even_if_one_of_them_reports_rarely():
    c = pick(reports(buoy("A"), buoy("B", lat=30.005, hours=range(-126, 73, 6))), T0)
    assert list(c.code) == ["A"] and c.dropped["twin"] == 1


def test_nothing_after_midnight_is_ever_used():
    a, b = buoy(), buoy("B", lat=-20.0, lon=100.0)
    moved = [(c, t, la + (5 if t > T0 else 0), lo) for c, t, la, lo in a]
    one, two = pick(reports(a, b), T0), pick(reports(moved, b[:131]), T0)
    assert (one.track == two.track).all() and (one.ok == two.ok).all() and (one.start == two.start).all()


class Sea:
    """Fields whose value tells where and when they were read."""

    def __init__(self, *b, dry=False):
        self.r, self.dry, self.asked = reports(*b), dry, []

    def grid(self, tag, k):
        lat, lon = np.arange(-90, 91, 1.0), np.arange(0, 360, 1.0)
        yy, xx = np.meshgrid(lat, lon, indexing="ij")
        v = np.stack([yy / 10, np.full_like(yy, k)]).astype("f4")
        if self.dry and tag != "wind":
            v[:] = np.nan
        self.asked.append((tag, k))
        return Grid(v, -90, 1, 0, 1, f"https://example.org/{tag}/{k}", "ab")

    def track_reports(self, night):
        return self.r

    def wind(self, night, h):
        return self.grid("wind", h / 100)

    def current(self, night, lead, max_age=2):
        return self.grid("current", lead / 100)

    def satellite(self, night, max_age=2):
        return self.grid("satellite", -0.48)


def test_a_package_reads_the_right_place_at_the_right_time(tmp_path):
    sea = Sea(buoy(north=1.0, age=0.75), buoy("B", lat=-50, lon=170))
    p = build(NIGHT, sea)
    x = p.inputs
    assert {k: v.shape for k, v in x.items()} == {
        "track": (2, 121, 2), "track_ok": (2, 121), "wind": (2, 33, 2), "current": (2, 4, 5, 5, 2),
        "current_ok": (2, 4, 5, 5), "satellite": (2, 5, 5, 2), "satellite_ok": (2, 5, 5), "place": (2, 3)}
    assert all(v.dtype == np.float32 and np.isfinite(v).all() for v in x.values())
    assert np.allclose(x["wind"][0, :, 1], np.arange(-120, 73, 6) / 100, atol=2e-3)
    assert x["wind"][0, 0, 0] * 10 == pytest.approx(30 - 120 / 111.2, abs=0.03)     # where it was
    assert np.allclose(x["wind"][0, 21:, 0] * 10, p.lat[0], atol=0.02)              # last known place
    assert np.allclose(x["current"][0, :, 2, 2, 1], [-0.36, 0.12, 0.36, 0.60], atol=2e-3)
    assert x["current"][0, 0, 4, 2, 0] - x["current"][0, 0, 0, 2, 0] == pytest.approx(16 / 111.2, abs=3e-3)
    assert np.allclose(x["place"][0], [p.lat[0], p.lon[0], 0.75], atol=1e-3)
    assert x["satellite_ok"].all() and x["current_ok"].all()
    p.save(tmp_path / "p.npz")
    q = Package.load(tmp_path / "p.npz")
    assert q.sha256() == p.sha256() == build(NIGHT, sea).sha256()
    assert q.night == NIGHT and list(q.code) == ["A", "B"] and q.sources == p.sources
    assert ["wind/2026-12-20/+72", "https://example.org/wind/0.72", "ab"] in q.sources


def test_making_a_training_set_says_which_night_it_is_at():
    """Every night takes minutes of downloading. Without a word in between nobody knows whether anything happens."""
    sea, said = Sea(buoy(), buoy("B", lat=-20.0, lon=100.0)), []
    sea.reports = lambda day: sea.r
    gone = NIGHT + dt.timedelta(days=30)
    d, missing = make([NIGHT, gone], sea, log=said.append)
    assert len(d) == 2 and np.allclose(d.xy[0], [[0.6 * h, 0.2 * h] for h in (24, 48, 72)], atol=0.2)
    assert said == ["2026-12-20 00:00: 2 questions", f"{gone} 00:00: 0 questions"] and missing == []


def test_missing_water_is_marked_not_invented():
    x = build(NIGHT, Sea(buoy(), dry=True)).inputs
    assert not x["current_ok"].any() and not x["satellite_ok"].any()
    assert not x["current"].any() and not x["satellite"].any()


def test_truth_is_the_report_nearest_to_the_hour():
    before = lambda b: [x for x in b if x[1] <= T0]
    c = before(buoy("C", lat=5))
    r = reports(buoy("A", age=0.4),
                before(buoy("B", lat=-5)) + [("B", T0 + 86400, 0.0, -40.0)],
                c + [("C", T0 + 86400 - 60, *c[-1][2:])],
                buoy("D", lat=10, hours=range(-130, 23)))
    p = build(NIGHT, Sea(list(zip(r.code, r.time, r.lat, r.lon))))
    xy, why = truth(p, 24, r)
    assert list(p.code) == ["A", "B", "C", "D"]
    assert list(why) == [OK, TOO_FAST, STUCK, NO_REPORT]
    assert np.allclose(xy[0], [0.6 * 24, 0.2 * 24], atol=0.1)     # 23:36 after 23:36
    assert np.isnan(xy[1:]).all()
