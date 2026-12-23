import numpy as np
import pytest

from lastping.geo import content_hash, move_km, offset_km


def test_crossing_the_date_line_is_a_short_step_east():
    east, north = offset_km(0.0, 179.9, 0.0, -179.9)
    assert east == pytest.approx(22.239, abs=0.01)
    assert north == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("lat", [-78.0, -33.0, 0.0, 47.0, 70.0, 89.0])
def test_there_and_back(lat):
    rng = np.random.default_rng(0)
    east, north = rng.uniform(-300, 300, (2, 50))
    lat2, lon2 = move_km(lat, 179.5, east, north)
    e2, n2 = offset_km(lat, 179.5, lat2, lon2)
    assert np.abs(e2 - east).max() < 0.05
    assert np.abs(n2 - north).max() < 0.05
    assert (np.abs(lon2) <= 180).all()


def test_one_degree_north_is_111_km():
    east, north = offset_km(10.0, 20.0, 11.0, 20.0)
    assert north == pytest.approx(111.195, abs=0.01)
    assert east == pytest.approx(0.0, abs=1e-6)


def test_same_place_is_zero():
    assert np.allclose(offset_km(12.3, 45.6, 12.3, 45.6), 0.0)


def test_hash_ignores_order_and_sees_one_changed_value():
    a = np.arange(6, dtype=np.float32).reshape(2, 3)
    b = np.array(["x", "yy"])
    first = content_hash({"a": a, "b": b})
    assert first == content_hash({"b": b, "a": a.copy(order="F")})
    c = a.copy()
    c[1, 2] += 1e-3
    assert first != content_hash({"a": c, "b": b})
    assert first != content_hash({"a": a.reshape(3, 2), "b": b})
    assert first != content_hash({"a": a.astype(np.float64), "b": b})
