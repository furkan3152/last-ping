"""One night's question: every buoy that was drifting at midnight, seen as if it had just gone silent.

`build` uses nothing that was reported after midnight. `truth` reads, later,
where each buoy really was.
"""

import collections
import dataclasses
import datetime as dt
import json

import numpy as np

from .config import (CURRENT_LEADS, DAY_AGO_H, FROZEN_H, LAST_REPORT_H, MAX_KM_PER_DAY, MAX_STEP_KM_H, MIN_MOVE_KM_48H,
                     MIN_TRACK_H, NEAR_H, PATCH_KM, TRACK_HOURS, TRUTH_WINDOW_H, TWIN_KM, WIND_HOURS)
from .geo import content_hash, move_km, offset_km
from .sources import midnight

HOUR = 3600.0
OK, NO_REPORT, TOO_FAST, STUCK = 0, 1, 2, 3
REASONS = ("ok", "no report within an hour", "faster than anything drifts", "same position as the last report")


@dataclasses.dataclass
class Cases:
    code: np.ndarray       # public buoy number, never shown to a model
    start: np.ndarray      # time of the last report, seconds since 1970
    lat: np.ndarray
    lon: np.ndarray
    track: np.ndarray      # [n, 121, 2] km east and north of the last report, one row per hour back
    ok: np.ndarray         # [n, 121] position known
    dropped: dict          # reason -> number of buoys


def pick(reports, t0):
    """Apply the case rules to all reports up to `t0`."""
    dropped = collections.Counter()
    found = []
    cut = np.flatnonzero(np.r_[True, reports.code[1:] != reports.code[:-1], True])
    for a, b in zip(cut[:-1], cut[1:]):
        t = reports.time[a:b]
        keep = (t <= t0) & (t >= t0 - (TRACK_HOURS + LAST_REPORT_H + 1) * HOUR) & np.r_[True, np.diff(t) > 0]
        t, lat, lon = t[keep], reports.lat[a:b][keep], reports.lon[a:b][keep]
        if not len(t) or t0 - t[-1] > LAST_REPORT_H * HOUR:
            dropped["late"] += 1
            continue
        why, case = _case(t, lat, lon)
        if why:
            dropped[why] += 1
        else:
            found.append((reports.code[a], t[-1], lat[-1], lon[-1], *case, len(t)))
    if not found:
        return Cases(np.array([], "U16"), *np.zeros((3, 0)), np.zeros((0, TRACK_HOURS + 1, 2)),
                     np.zeros((0, TRACK_HOURS + 1), bool), dict(dropped))
    code, start, lat, lon, track, ok, count = [np.array(c) for c in zip(*found)]
    keep = _one_code_per_object(lat, lon, track, ok, count)
    dropped["twin"] += int((~keep).sum())
    return Cases(code[keep], start[keep], lat[keep], lon[keep], track[keep], ok[keep], dict(dropped))


def _case(t, lat, lon):
    east, north = offset_km(lat[-1], lon[-1], lat, lon)
    good = _without_glitches(t, east, north)
    t, east, north = t[good], east[good], north[good]
    grid = t[-1] - np.arange(TRACK_HOURS + 1) * HOUR
    right = np.clip(np.searchsorted(t, grid), 0, len(t) - 1)
    away = np.minimum(np.abs(t[right] - grid), np.abs(t[np.clip(right - 1, 0, None)] - grid))
    ok = (grid >= t[0] - 1) & (away <= NEAR_H * HOUR)
    xy = np.stack([np.interp(grid, t, east), np.interp(grid, t, north)], 1) * ok[:, None]
    known = np.flatnonzero(ok)
    k = known[np.argmin(np.abs(known - 24))]                # the report next to a day ago
    if known[-1] < MIN_TRACK_H or not DAY_AGO_H[0] <= k <= DAY_AGO_H[1]:
        return "short", None
    far = np.hypot(*xy.T)
    if far[k] > MAX_KM_PER_DAY * k / 24:
        return "aboard", None                          # carried by a ship, not drifting
    k = known[known <= 48][-1]
    if far[k] * 48 / k < MIN_MOVE_KM_48H:
        return "stranded", None
    day = t >= t[-1] - 24 * HOUR
    same = np.r_[True, (np.diff(east[day]) != 0) | (np.diff(north[day]) != 0)]
    runs = np.split(t[day], np.flatnonzero(same)[1:])
    if max(r[-1] - r[0] for r in runs) >= FROZEN_H * HOUR:
        return "frozen", None
    return None, (np.round(xy, 3), ok)


def _without_glitches(t, east, north):
    """Walk back from the last report and skip every point nothing could have reached."""
    good = np.ones(len(t), bool)
    step = np.hypot(np.diff(east), np.diff(north))
    if (step <= MAX_STEP_KM_H * np.maximum(np.diff(t) / HOUR, 1)).all():
        return good
    k = len(t) - 1
    for i in range(len(t) - 2, -1, -1):
        reach = MAX_STEP_KM_H * max((t[k] - t[i]) / HOUR, 1)
        if np.hypot(east[k] - east[i], north[k] - north[i]) <= reach:
            k = i
        else:
            good[i] = False
    return good


def _one_code_per_object(lat, lon, track, ok, count):
    """Codes that stay within 2 km of each other for 48 hours: keep the one with more reports."""
    keep = np.ones(len(lat), bool)
    order = np.argsort(-count, kind="stable")
    for a, i in enumerate(order):
        if not keep[i]:
            continue
        rest = order[a + 1:]
        east, north = offset_km(lat[i], lon[i], lat[rest], lon[rest])
        for j in rest[np.hypot(east, north) < 3 * TWIN_KM]:
            both = ok[i, :49] & ok[j, :49]
            de, dn = offset_km(lat[i], lon[i], lat[j], lon[j])
            apart = np.hypot(track[j, :49, 0] + de - track[i, :49, 0], track[j, :49, 1] + dn - track[i, :49, 1])
            if both.sum() >= 4 and apart[both].max() < TWIN_KM:
                keep[j] = False
    return keep


# --- the package -----------------------------------------------------------------------


@dataclasses.dataclass
class Package:
    night: dt.date
    code: np.ndarray
    start: np.ndarray
    lat: np.ndarray
    lon: np.ndarray
    inputs: dict           # exactly what a model is given, float32, no gaps
    dropped: dict
    sources: list          # [name, url, sha256 of the download]

    def __len__(self):
        return len(self.code)

    def _arrays(self):
        return {"code": self.code, "start": self.start, "lat": self.lat, "lon": self.lon,
                **{"in_" + k: v for k, v in self.inputs.items()}}

    def sha256(self):
        return content_hash(self._arrays())

    def save(self, path):
        note = json.dumps({"night": str(self.night), "dropped": self.dropped, "sources": self.sources})
        with open(path, "wb") as f:
            np.savez_compressed(f, note=note, **self._arrays())

    @staticmethod
    def load(path):
        with np.load(path) as z:
            note = json.loads(str(z["note"]))
            inputs = {k[3:]: z[k] for k in z.files if k.startswith("in_")}
            return Package(dt.date.fromisoformat(note["night"]), z["code"], z["start"], z["lat"], z["lon"],
                           inputs, note["dropped"], note["sources"])


def build(night, sources, max_age=2, hour=0, archive=False):
    """The question of one night. Raises SourceNotReady if any map is missing.

    Two options exist for training sets only: another start hour (6, 12, 18), and
    `archive`, which marks current forecasts as missing because nobody keeps them.
    """
    t0 = midnight(night).timestamp() + hour * HOUR
    c = pick(sources.track_reports(night), t0)
    age = (t0 - c.start) / HOUR
    used = []

    def read(name, grid, lat, lon):
        used.append([name, grid.url, grid.sha256])
        return grid.at(lat, lon)

    # where each buoy was at every wind hour, or its last known place for the hours ahead
    back = -np.array(WIND_HOURS, float) - age[:, None]
    hours = [np.flatnonzero(k) for k in c.ok]
    east, north = [np.array([np.interp(b, h, p[h, i]) for b, h, p in zip(back, hours, c.track)]).reshape(back.shape)
                   for i in (0, 1)]
    wlat, wlon = move_km(c.lat[:, None], c.lon[:, None], east, north)
    wind = np.stack([read(f"wind/{night}/{h:+d}", sources.wind(night, h + hour), wlat[:, i], wlon[:, i])
                     for i, h in enumerate(WIND_HOURS)], 1)

    pn, pe = np.meshgrid(PATCH_KM, PATCH_KM, indexing="ij")        # rows go north, columns go east
    plat, plon = move_km(c.lat[:, None, None], c.lon[:, None, None], pe, pn)
    current = np.full((len(age), len(CURRENT_LEADS)) + plat.shape[1:] + (2,), np.nan)
    for i, h in enumerate(CURRENT_LEADS[:1] if archive else CURRENT_LEADS):
        current[:, i] = read(f"current/{night}/{h:+d}", sources.current(night, h, max_age), plat, plon)
    satellite = read(f"satellite/{night}", sources.satellite(night, max_age), plat, plon)

    inputs = {"track": c.track, "track_ok": c.ok, "wind": np.round(wind, 3), **_marked("current", current),
              **_marked("satellite", satellite), "place": np.round(np.stack([c.lat, c.lon, age], 1), 4)}
    inputs = {k: np.ascontiguousarray(v, "f4") for k, v in inputs.items()}
    assert np.isfinite(inputs["wind"]).all()
    return Package(night, c.code, c.start, np.round(c.lat, 5), np.round(c.lon, 5), inputs, c.dropped, used)


def _marked(name, v):
    ok = np.isfinite(v).all(-1)
    return {name: np.round(np.where(ok[..., None], v, 0.0), 3), name + "_ok": ok}


def truth(package, horizon, reports, hour=0):
    """Where each buoy was `horizon` hours after midnight: km from its last report, and why if unknown."""
    want = midnight(package.night).timestamp() + (hour + horizon) * HOUR
    near = np.abs(reports.time - want) <= TRUTH_WINDOW_H * HOUR
    best = {}
    for i in np.flatnonzero(near):
        c, d = reports.code[i], abs(reports.time[i] - want)
        if c not in best or d < best[c][0]:
            best[c] = (d, i)
    xy = np.full((len(package), 2), np.nan, "f4")
    why = np.full(len(package), NO_REPORT, "i1")
    for n, c in enumerate(package.code):
        if c not in best:
            continue
        i = best[c][1]
        e = offset_km(package.lat[n], package.lon[n], reports.lat[i], reports.lon[i])
        days = (reports.time[i] - package.start[n]) / 86400
        if np.hypot(*e) > MAX_KM_PER_DAY * days:
            why[n] = TOO_FAST
        elif np.hypot(*e) < 0.002:
            why[n] = STUCK
        else:
            why[n], xy[n] = OK, np.round(e, 3)
    return xy, why
