"""From maps to numbers.

A map is up to five ellipses. Each row is
    weight, east km, north km, size 1 km, size 2 km, angle of axis 1 (radians, from east towards north)
and the shape of every ellipse is a Student t with 4 degrees of freedom.

The loss is -ln(probability density at the true place). If one model's loss is lower
by ln(2), it needs half the search area. On a single question no file counts as more than
3 better or worse than our strong formula.
"""

from collections.abc import Callable

import numpy as np

from .config import HORIZONS, LAST_REPORT_H, MAX_KM_PER_DAY, MIN_SIZE_KM, NU, ONE_QUESTION, TRUTH_WINDOW_H, UNIFORM

SAMPLES = 256


def reach_km() -> np.ndarray:
    """How far a drifting object can be at each horizon."""
    return MAX_KM_PER_DAY / 24 * (np.array(HORIZONS) + LAST_REPORT_H + TRUTH_WINDOW_H)


def density(maps: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Probability per km2 of the ellipses alone. maps [..., K, 6], xy [..., 2]."""
    w, e, n, s1, s2, a = np.moveaxis(np.asarray(maps, float), -1, 0)
    s1, s2 = np.maximum(s1, MIN_SIZE_KM), np.maximum(s2, MIN_SIZE_KM)
    x, y = xy[..., None, 0] - e, xy[..., None, 1] - n
    c, s = np.cos(a), np.sin(a)
    r2 = ((x * c + y * s) / s1) ** 2 + ((y * c - x * s) / s2) ** 2
    return (w / (2 * np.pi * s1 * s2) * (1 + r2 / NU) ** -(NU / 2 + 1)).sum(-1)


def loss(maps: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """[N, 3] losses, NaN where the truth is unknown."""
    floor = UNIFORM / (np.pi * reach_km() ** 2)
    return -np.log((1 - UNIFORM) * density(maps, np.asarray(xy, float)) + floor)


def limited(losses: np.ndarray, yardstick: np.ndarray) -> np.ndarray:
    """One strange buoy, or one that its owner tows, must not decide a night."""
    return yardstick + np.clip(losses - yardstick, -ONE_QUESTION, ONE_QUESTION)


def _whole_reach(maps: np.ndarray, area: np.ndarray, share: float) -> np.ndarray:
    """Without an answer every reachable place has to be searched."""
    return np.where(np.asarray(maps)[..., 0].sum(-1) > 0, area, share * np.pi * reach_km() ** 2)


def day_score(losses: np.ndarray) -> float:
    """Mean over all cases and horizons with a known truth. Lower is better."""
    return float(np.nanmean(losses))


def _samples(maps: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Evenly spread points of each map (more of them far out), with the probability each one stands for."""
    maps = np.asarray(maps, float)
    used = np.flatnonzero((maps[..., 0] > 0).reshape(-1, maps.shape[-2]).any(0))
    maps = maps[..., : used[-1] + 1, :]
    v = 1 - (np.arange(SAMPLES) + 0.5) / SAMPLES
    r = np.sqrt(NU * (v ** (-4 / NU) - 1))
    t = 2 * np.pi * ((np.arange(SAMPLES) * 0.6180339887498949) % 1)
    w, e, n, s1, s2, a = np.moveaxis(maps[..., None, :], -1, 0)
    s1, s2 = np.maximum(s1, MIN_SIZE_KM), np.maximum(s2, MIN_SIZE_KM)
    x, y = r * np.cos(t) * s1, r * np.sin(t) * s2
    pts = np.stack([e + x * np.cos(a) - y * np.sin(a), n + x * np.sin(a) + y * np.cos(a)], -1)
    pts = pts.reshape(pts.shape[:-3] + (-1, 2))
    mass = (w * 2 * v / SAMPLES).reshape(pts.shape[:-1])
    return density(maps[..., None, :, :], pts), mass


def _in_parts(f: Callable[..., np.ndarray], maps: np.ndarray, *rest: np.ndarray, size: int = 256) -> np.ndarray:
    return np.concatenate([f(maps[i:i + size], *[r[i:i + size] for r in rest]) for i in range(0, len(maps), size)])


def swept_km2(maps: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Area searched, most likely water first, until the object is found."""
    def part(m: np.ndarray, z: np.ndarray) -> np.ndarray:
        p, mass = _samples(m)
        found = density(m, z)[..., None]
        with np.errstate(invalid="ignore"):
            area = _whole_reach(m, (mass * (p >= found) / p).sum(-1), 1)
        return np.where(np.isnan(found[..., 0]), np.nan, area)
    return _in_parts(part, np.asarray(maps), np.asarray(xy, float))


def area90_km2(maps: np.ndarray, share: float = 0.9) -> np.ndarray:
    """Smallest area that holds 90% (or another share) of the probability."""
    def part(m: np.ndarray) -> np.ndarray:
        p, mass = _samples(m)
        order = np.argsort(-p, axis=-1)
        p, mass = np.take_along_axis(p, order, -1), np.take_along_axis(mass, order, -1)
        inside = np.cumsum(mass, -1) <= share
        with np.errstate(invalid="ignore"):
            return _whole_reach(m, (mass * inside / p).sum(-1), share)
    return _in_parts(part, np.asarray(maps))


def rim(one: np.ndarray, share: float = 0.9) -> float:
    """The density at the edge of that area, for a single map. Where it is higher, a buoy counts as inside."""
    p, mass = _samples(one)
    order = np.argsort(-p)
    return float(p[order][(np.cumsum(mass[order]) <= share).sum()])
