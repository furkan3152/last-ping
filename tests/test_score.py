import numpy as np
import pytest

from lastping.config import HORIZONS
from lastping.score import area90_km2, day_score, limited, loss, reach_km, swept_km2

rng = np.random.default_rng(3)


def one(n, s1=8.0, s2=4.0, angle=0.5, east=0.0, north=0.0):
    """The same single ellipse for n cases and all horizons."""
    m = np.zeros((n, 3, 5, 6))
    m[..., 3:5] = 1.0
    m[:, :, 0] = [1, east, north, s1, s2, angle]
    return m


def draw(maps, k=0):
    """Truths that really follow the first ellipse of each map (Student t, 4 degrees of freedom)."""
    w, e, n, s1, s2, a = np.moveaxis(maps[:, :, k], -1, 0)
    z = rng.standard_normal(w.shape + (2,)) / np.sqrt(rng.chisquare(4, w.shape) / 4)[..., None]
    x, y = z[..., 0] * s1, z[..., 1] * s2
    return np.stack([e + x * np.cos(a) - y * np.sin(a), n + x * np.sin(a) + y * np.cos(a)], -1)


def test_the_density_sums_to_one():
    m = one(1, 20, 6, 1.0, 15, -30)
    m[0, :, 1] = [0.4, -40, 10, 12, 12, 0]
    m[0, :, 0, 0] = 0.6
    side = np.arange(-450, 450, 2.0) + 1
    x, y = np.meshgrid(side, side)
    xy = np.stack([x.ravel(), y.ravel()], 1)
    many = np.repeat(m, len(xy), 0)
    p = np.exp(-loss(many, np.repeat(xy[:, None], 3, 1)))
    inside = np.hypot(*xy.T) < reach_km()[0]
    assert p[inside, 0].sum() * 4 == pytest.approx(1.0, abs=0.005)


def test_the_angle_turns_the_long_axis_from_east_to_north():
    north = one(1, 20, 2, np.pi / 2)
    on = loss(north, np.full((1, 3, 2), [0.0, 15.0]))
    off = loss(north, np.full((1, 3, 2), [15.0, 0.0]))
    assert (on < off - 2).all()


def test_honesty_pays():
    m = one(20000)
    xy = draw(m)
    honest = day_score(loss(m, xy))
    for f in (0.5, 0.8, 1.25, 2.0):
        other = m.copy()
        other[..., 3:5] *= f
        assert day_score(loss(other, xy)) > honest + 0.01
    aside = m.copy()
    aside[..., 1] += 4
    assert day_score(loss(aside, xy)) > honest


def test_half_the_area_is_a_step_of_ln_two():
    m = one(20000, 30, 20)
    z = draw(m)
    small = m.copy()
    small[..., 3:5] /= np.sqrt(2)
    step = day_score(loss(m, z)) - day_score(loss(small, z / np.sqrt(2)))
    assert step == pytest.approx(np.log(2), abs=0.02)
    a, b = swept_km2(m[:1500], z[:1500]), swept_km2(small[:1500], z[:1500] / np.sqrt(2))
    ratio = np.median(a) / np.median(b)
    assert ratio == pytest.approx(2, rel=0.01)


def test_swept_area_of_one_ellipse():
    m = one(200, 9, 3, 0.7, 5, -2)
    xy = draw(m)
    e, n = xy[..., 0] - 5, xy[..., 1] + 2
    a, b = e * np.cos(0.7) + n * np.sin(0.7), -e * np.sin(0.7) + n * np.cos(0.7)
    exact = np.pi * 27 * ((a / 9) ** 2 + (b / 3) ** 2)
    got = swept_km2(m, xy)
    assert np.allclose(got, exact, rtol=0.03, atol=1.0)


def test_two_far_circles_have_twice_the_area():
    m = one(1, 5, 5, 0)
    m[0, :, 0] = [0.5, -300, 0, 5, 5, 0]
    m[0, :, 1] = [0.5, 300, 0, 5, 5, 0]
    edge = np.full((1, 3, 2), [305.0, 0.0])
    assert np.allclose(swept_km2(m, edge), 2 * np.pi * 25, rtol=0.03)


def test_the_ninety_percent_area_holds_ninety_percent():
    m = one(3000, 12, 5)
    m[:, :, 0, 0] = 0.7
    m[:, :, 1] = [0.3, 25, 10, 6, 6, 0]
    xy = np.where(rng.random((3000, 3, 1)) < 0.7, draw(m, 0), draw(m, 1))
    inside = swept_km2(m, xy) <= area90_km2(m)
    assert inside.mean() == pytest.approx(0.90, abs=0.015)


def test_tiny_ellipses_are_raised_to_one_km():
    xy = np.zeros((5, 3, 2))
    assert np.allclose(loss(one(5, 0.01, 0.01), xy), loss(one(5, 1, 1), xy))


def test_betting_on_a_point_gains_nothing():
    m = one(20000, 8, 8, 0, 12, 0)
    xy = draw(m)
    bet = m.copy()
    bet[:, :, 0, 0] = 0.98
    bet[:, :, 1] = [0.02, 0, 0, 0.001, 0.001, 0]
    assert day_score(loss(bet, xy)) > day_score(loss(m, xy))


def test_the_worst_answer_is_bounded_and_missing_truth_is_skipped():
    m = one(2, 1, 1)
    xy = np.array([[[r, 0.0] for r in reach_km() * 0.99], [[np.nan, np.nan]] * 3])
    v = loss(m, xy)
    assert np.isnan(v[1]).all() and np.isnan(swept_km2(m, xy)[1]).all()
    assert (v[0] <= -np.log(0.01 / (np.pi * reach_km() ** 2)) + 1e-9).all()
    assert day_score(v) == pytest.approx(v[0].mean())
    assert len(reach_km()) == len(HORIZONS)


def test_one_question_counts_only_so_much():
    ours, theirs = np.array([[5.0, 5.0, 5.0], [5.0, 5.0, np.nan]]), np.array([[-4.0, 19.0, 4.2], [2.0, 8.0, np.nan]])
    assert np.allclose(limited(theirs, ours), [[2.0, 8.0, 4.2], [2.0, 8.0, np.nan]], equal_nan=True)


def test_the_limit_does_not_reward_a_map_that_is_too_sure():
    """The yardstick is a map twice as wide. Even then the honest size of the ellipse stays the best one."""
    m = one(20000)
    xy, wide = draw(m), one(20000, 16, 8)
    size = lambda f: np.where(np.arange(6) // 3 * (np.arange(6) < 5), f, 1) * m
    marks = {f: day_score(limited(loss(size(f), xy), loss(wide, xy))) for f in (0.7, 0.85, 1.0, 1.2, 1.4)}
    assert min(marks, key=marks.get) == 1.0
