"""How far off is OpenDrift, the free program that rescue and oil spill services use, on the same buoys?

OpenDrift moves an object with the current and with a share of the wind. It gets two advantages here: the winds and currents of each day as
they were worked out for that day, which nobody has when a tracker goes silent, and the share of the wind that turned out best on these very
nights.

It has no place for the way that the object took before. So it runs twice. Once as it is. And once with the help of a careful user, who starts it a
day earlier, sees by how much it misses the last known place, and carries this correction on. How fast the correction fades is again what turned
out best on these very nights.

    pip install opendrift
    python tools/against_opendrift.py --cache cache
"""

import argparse
import datetime as dt
import logging

import numpy as np

from lastping.config import HORIZONS, RECORD_URL
from lastping.geo import move_km, offset_km
from lastping.record import open_record
from lastping.score import loss, swept_km2
from lastping.sources import Sources, midnight

from evidence import middle, same_nights

SHARES = (0.0, 0.005, 0.01, 0.015, 0.02, 0.03)              # of the wind speed. The program itself starts with 2%
SIZES = np.geomspace(3, 80, 40)
FADES = (0, 12, 24, 48, 96, 1e6)                             # hours until the correction from the day before has shrunk to a third. 0: none


def sea(night, sources, known_later):
    """Winds and currents of the three days, as one data set in the form that OpenDrift reads."""
    import xarray as xr

    day = lambda k: night + dt.timedelta(days=k)
    if known_later:                                                    # each day from the newest run that began with it
        currents = [(midnight(day(k)) + dt.timedelta(hours=12), first_hour(sources, day(k))) for k in range(-3, 4)]
        winds = [(midnight(day(k)) + dt.timedelta(hours=h), sources.wind(day(k), h)) for k in range(-2, 4) for h in (0, 6, 12, 18)]
    else:                                                              # what our files were told that night
        g = sources.current(night, -36)
        currents = [(midnight(day(-2)), g), (midnight(day(4)), g)]
        past = [(midnight(day(k)) + dt.timedelta(hours=h), sources.wind(day(k), h)) for k in (-2, -1) for h in (0, 6, 12, 18)]
        ahead = {h: sources.wind(night, h) for h in range(0, 78, 6)}
        winds = [*past, *[(midnight(night) + dt.timedelta(hours=h), ahead[min(h, 72)]) for h in range(0, 84, 6)]]        # its last step goes past 72 hours
    out = []
    for fields, names in (currents, ("x_sea_water_velocity", "y_sea_water_velocity")), (winds, ("x_wind", "y_wind")):
        fields = [(t, g) for t, g in fields if g is not None]
        g = fields[0][1]
        n, m = g.values.shape[1:]
        order = slice(None, None, 1 if g.dlat > 0 else -1)
        around = np.r_[np.arange(m), 0]                                # the first column once more, so that no gap is left at the edge of the map
        data = {name: (("time", "lat", "lon"), np.stack([x.values[i][order][:, around] for _, x in fields]), {"standard_name": name, "units": "m s-1"})
                for i, name in enumerate(names)}
        out.append(xr.Dataset(data, {"time": [np.datetime64(t.replace(tzinfo=None), "ns") for t, _ in fields],
                                     "lat": ("lat", (g.lat0 + g.dlat * np.arange(n))[order], {"standard_name": "latitude", "units": "degrees_north"}),
                                     "lon": ("lon", g.lon0 + g.dlon * np.arange(m + 1), {"standard_name": "longitude", "units": "degrees_east"})}))
    return out


def first_hour(sources, day):
    """The current map with which the run of this day began, or none if it is not out yet."""
    from lastping.sources import SourceNotReady

    try:
        return sources._grid(f"current/{day:%Y%m%d}12_000", 0.001, lambda: sources._fetch_current(day, 0))
    except SourceNotReady:
        return None


def drift(lat0, lon0, start, until, data):
    """Kilometres from the start at the moments `until` [buoys, moments]: [shares of the wind, buoys, moments, 2]."""
    from opendrift.models.oceandrift import OceanDrift
    from opendrift.readers.reader_netCDF_CF_generic import Reader

    o = OceanDrift(loglevel=50)
    readers = [Reader(d) for d in data]
    for r in readers:                                                  # it loads the part of the map around the objects that start first.
        r.set_buffer_size = lambda *a, r=r, **k: setattr(r, "buffer", 2000)       # Ours start one after the other all over the world
    o.add_reader(readers)
    for key, value in {"general:use_auto_landmask": False, "general:coastline_action": "none", "drift:advection_scheme": "runge-kutta4",
                       "environment:fallback:land_binary_mask": 0, "environment:fallback:x_sea_water_velocity": 0,
                       "environment:fallback:y_sea_water_velocity": 0, "environment:fallback:x_wind": 0, "environment:fallback:y_wind": 0,
                       "drift:vertical_mixing": False, "drift:vertical_advection": False}.items():
        o.set_config(key, value)
    n, k = len(lat0), len(SHARES)
    clock = lambda t: dt.datetime.fromtimestamp(float(t), dt.timezone.utc).replace(tzinfo=None)
    buoys = np.arange(5, 360, 10)                                      # that only float along, or it gives up the map when all objects lie near its edge
    o.seed_elements(np.r_[np.tile(lon0, k), buoys], np.r_[np.tile(lat0, k), 0 * buoys], time=[clock(t) for t in start] * k + [clock(min(start))] * len(buoys),
                    z=0, radius=0, wind_drift_factor=np.r_[np.repeat(SHARES, n), 0.0 * buoys])
    r = o.run(end_time=clock(until.max()), time_step=1800, time_step_output=1800)
    if o.env.discarded_readers:
        raise RuntimeError(f"OpenDrift has given up a map: {o.env.discarded_readers}")
    times = r.time.values.astype("datetime64[s]").astype("i8")
    out = np.full((k, n, until.shape[1], 2), np.nan)
    for i in range(until.shape[1]):
        j = np.tile(np.abs(times[None] - until[:, i, None]).argmin(1), k)
        lat, lon = r.lat.values[np.arange(n * k), j], r.lon.values[np.arange(n * k), j]
        out[:, :, i] = np.stack(offset_km(np.tile(lat0, k), np.tile(lon0, k), lat, lon), -1).reshape(k, n, 2)
    return out


def forward(p, night, data):
    """As the program is: from the last report on, with nothing but the maps. [shares, buoys, 3, 2]"""
    until = np.tile([(midnight(night) + dt.timedelta(hours=h)).timestamp() for h in HORIZONS], (len(p), 1))
    return drift(p.lat, p.lon, p.start, until, data)


def slip(p, data):
    """km an hour, for each share of the wind: how the way of the last day differed from what the program would have said a day earlier."""
    ok = p.inputs["track_ok"][:, 18:31] > 0
    back = 18 + np.where(ok, np.abs(np.arange(18, 31) - 24), 99).argmin(1)                # hours, the known place nearest to a day ago
    then = p.inputs["track"][np.arange(len(p)), back]
    lat, lon = move_km(p.lat, p.lon, then[:, 0], then[:, 1])
    said = drift(lat, lon, p.start - 3600.0 * back, p.start[:, None].astype(float), data)[:, :, 0]
    known = np.where(ok.any(1)[:, None], -then - said, 0.0)
    return np.nan_to_num(known) / back[:, None]


def corrected(off, wrong, p, night, fade):
    """The correction is carried on, and fades with the hours."""
    if not fade:
        return off
    hours = np.array([[(midnight(night) + dt.timedelta(hours=h)).timestamp() for h in HORIZONS]]) / 3600 - p.start[:, None] / 3600
    return off + wrong[:, :, None] * (fade * -np.expm1(-hours / fade))[None, ..., None]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--cache", default="cache", help="folder for the winds and currents")
    a.add_argument("--nights", type=int, default=99, help="only so many of the last nights")
    a = a.parse_args()
    logging.disable(logging.WARNING)
    record, sources = open_record(a.record), Sources(a.cache)
    names, nights = same_nights(record.read("index.json"))                     # the nights of the tables in docs/evidence.md
    nights = [dt.date.fromisoformat(n) for n in nights][-a.nights:]
    guess, ours, truth, night_of = {(later, fade): [] for later in (False, True) for fade in FADES}, {k: [] for k in names}, [], []
    for n in nights:
        p, xy = record.package(n), record.truth(n)
        for later in False, True:
            data = sea(n, sources, later)
            off, wrong = forward(p, n, data), slip(p, data)
            for fade in FADES:
                guess[later, fade].append(corrected(off, wrong, p, n, fade))
        for k in names:
            ours[k].append(record.maps(n, k))
        truth.append(xy)
        night_of += [n] * len(p)
        print(n, *[f"{fade:g} h: " + " ".join(f"{np.nanmedian(km(guess[True, fade][-1][s] - xy)[:, 0]):.1f}" for s in range(len(SHARES))) + "," for fade in FADES],
              "km after 24 h with", ", ".join(f"{s:.1%}" for s in SHARES), "of the wind", flush=True)
    xy, night_of = np.concatenate(truth), np.array(night_of)
    print("\n| | typical miss after 24 h | 48 h | 72 h | sea to search, 24 h | 48 h | 72 h |\n|---|--:|--:|--:|--:|--:|--:|")

    def row(name, off, maps):
        swept = swept_km2(maps, xy)
        swept = np.mean([np.nanmedian(swept[night_of == n], 0) for n in nights], 0)
        print(f"| {name} | " + " | ".join(f"{x:.1f} km" for x in np.nanmedian(off, 0)) + " | " + " | ".join(f"{x:,.0f} km2" for x in swept) + " |")

    off = {}                                                           # the misses of the two corrected runs
    for later, fades, text in ((False, (0,), "with the maps our files were given"), (True, (0,), "with the maps worked out for each day afterwards"),
                               (False, FADES[1:], "corrected with the last day of the track, with the maps our files were given"),
                               (True, FADES[1:], "corrected with the last day of the track, with the maps worked out for each day afterwards")):
        g, fade, best = min(((np.concatenate(guess[later, f], 1), f, s) for f in fades for s in range(len(SHARES))),
                            key=lambda x: np.nanmean(np.log(km(x[0][x[2]] - xy) + 1)))
        off[later] = km(g[best] - xy)
        maps = np.zeros((len(xy), 3, 1, 6), "f4")
        maps[..., 0], maps[:, :, 0, 1:3] = 1, g[best]
        for i in range(3):                                             # it draws no area of its own here: one round area, of the size that fits best
            def value(size):
                maps[:, i, 0, 3:5] = size
                return np.nanmean(loss(maps, xy)[:, i])
            maps[:, i, 0, 3:5] = min(SIZES, key=value)
        row(f"OpenDrift {text}, {SHARES[best]:.1%} of the wind" + (f", the correction fades within {fade:g} hours" if fade else ""), off[later], maps)
    for k, name in names.items():
        maps = np.concatenate(ours[k])
        mine = km(middle(maps) - xy)
        row(name, mine, maps)
        for later, text in (False, "our files were given"), (True, "were worked out afterwards"):
            both = np.isfinite(mine) & np.isfinite(off[later])
            print(f"<!-- {name} was closer than the corrected OpenDrift with the maps that {text} on", " / ".join(f"{(mine < off[later])[both[:, i], i].mean():.0%}" for i in range(3)), "of the questions -->")


def km(v):
    return np.hypot(v[..., 0], v[..., 1])


if __name__ == "__main__":
    main()
