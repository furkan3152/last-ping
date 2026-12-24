"""How far off is OpenDrift, the free program that rescue and oil spill services use, on the same buoys?

OpenDrift moves an object with the current and with a share of the wind. It gets every advantage here: the winds and currents of each day as
they were worked out for that day, which nobody has when a tracker goes silent, and the share of the wind that turned out best on these very
nights. It is not told how the object drifted before, because it has no place for that.

    pip install opendrift
    python tools/against_opendrift.py --cache cache
"""

import argparse
import datetime as dt
import logging

import numpy as np

from lastping.config import HORIZONS, RECORD_URL
from lastping.geo import offset_km
from lastping.record import open_record
from lastping.score import loss, swept_km2
from lastping.sources import Sources, midnight

from evidence import middle, same_nights

SHARES = (0.0, 0.005, 0.01, 0.015, 0.02, 0.03)              # of the wind speed. The program itself starts with 2%
SIZES = np.geomspace(3, 80, 40)


def sea(night, sources, known_later):
    """Winds and currents of the three days, as one data set in the form that OpenDrift reads."""
    import xarray as xr

    day = lambda k: night + dt.timedelta(days=k)
    if known_later:                                                    # each day from the newest run that began with it
        currents = [(midnight(day(k)) + dt.timedelta(hours=12), first_hour(sources, day(k))) for k in range(-1, 4)]
        winds = [(midnight(day(k)) + dt.timedelta(hours=h), sources.wind(day(k), h)) for k in range(0, 4) for h in (0, 6, 12, 18)]
    else:                                                              # what our files were told that night
        g = sources.current(night, -36)
        currents = [(midnight(day(-1)), g), (midnight(day(4)), g)]
        winds = [(midnight(night) + dt.timedelta(hours=h), sources.wind(night, h)) for h in range(-6, 78, 6)]
    out = []
    for fields, names in (currents, ("x_sea_water_velocity", "y_sea_water_velocity")), (winds, ("x_wind", "y_wind")):
        fields = [(t, g) for t, g in fields if g is not None]
        g = fields[0][1]
        n, m = g.values.shape[1:]
        order = slice(None, None, 1 if g.dlat > 0 else -1)
        data = {name: (("time", "lat", "lon"), np.stack([x.values[i][order] for _, x in fields]), {"standard_name": name, "units": "m s-1"})
                for i, name in enumerate(names)}
        out.append(xr.Dataset(data, {"time": [np.datetime64(t.replace(tzinfo=None), "ns") for t, _ in fields],
                                     "lat": ("lat", (g.lat0 + g.dlat * np.arange(n))[order], {"standard_name": "latitude", "units": "degrees_north"}),
                                     "lon": ("lon", g.lon0 + g.dlon * np.arange(m), {"standard_name": "longitude", "units": "degrees_east"})}))
    return out


def first_hour(sources, day):
    """The current map with which the run of this day began, or none if it is not out yet."""
    from lastping.sources import SourceNotReady

    try:
        return sources._grid(f"current/{day:%Y%m%d}12_000", 0.001, lambda: sources._fetch_current(day, 0))
    except SourceNotReady:
        return None


def drift(p, night, data):
    """Kilometres from the last report after 24, 48 and 72 hours: [buoys, 3, 2] for each share of the wind."""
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
    n, k = len(p), len(SHARES)
    start = [dt.datetime.fromtimestamp(t, dt.timezone.utc).replace(tzinfo=None) for t in p.start]
    o.seed_elements(np.tile(p.lon, k), np.tile(p.lat, k), time=start * k, z=0, radius=0, wind_drift_factor=np.repeat(SHARES, n))
    end = midnight(night).replace(tzinfo=None) + dt.timedelta(hours=HORIZONS[-1])
    r = o.run(end_time=end, time_step=1800, time_step_output=3600)
    lon, lat = r.lon.values, r.lat.values
    out = np.full((k, n, len(HORIZONS), 2), np.nan)
    for i, h in enumerate(HORIZONS):
        j = int(np.argmin(np.abs(r.time.values - np.datetime64(midnight(night).replace(tzinfo=None) + dt.timedelta(hours=h)))))
        out[:, :, i] = np.stack(offset_km(np.tile(p.lat, k), np.tile(p.lon, k), lat[:, j], lon[:, j]), -1).reshape(k, n, 2)
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--cache", required=True, help="folder for the winds and currents")
    a.add_argument("--nights", type=int, default=99, help="only so many of the last nights")
    a = a.parse_args()
    logging.disable(logging.WARNING)
    record, sources = open_record(a.record), Sources(a.cache)
    names, nights = same_nights(record.read("index.json"))                     # the nights of the tables in docs/evidence.md
    nights = [dt.date.fromisoformat(n) for n in nights][-a.nights:]
    guess, ours, truth, night_of = {True: [], False: []}, {k: [] for k in names}, [], []
    for n in nights:
        p, xy = record.package(n), record.truth(n)
        for later in guess:
            guess[later].append(drift(p, n, sea(n, sources, later)))
        for k in names:
            ours[k].append(record.maps(n, k))
        truth.append(xy)
        night_of += [n] * len(p)
        print(n, " ".join(f"{np.nanmedian(km(guess[True][-1][s] - xy)[:, 0]):.1f}" for s in range(len(SHARES))), "km after 24 h with",
              ", ".join(f"{s:.1%}" for s in SHARES), "of the wind", flush=True)
    xy, night_of = np.concatenate(truth), np.array(night_of)
    print("\n| | typical miss after 24 h | 48 h | 72 h | sea to search, 24 h | 48 h | 72 h |\n|---|--:|--:|--:|--:|--:|--:|")

    def row(name, off, maps):
        swept = swept_km2(maps, xy)
        swept = np.mean([np.nanmedian(swept[night_of == n], 0) for n in nights], 0)
        print(f"| {name} | " + " | ".join(f"{x:.1f} km" for x in np.nanmedian(off, 0)) + " | " + " | ".join(f"{x:,.0f} km2" for x in swept) + " |")

    off = {}
    for later, text in (False, "with the maps our files were given"), (True, "with the maps worked out for each day afterwards"):
        g = np.concatenate(guess[later], 1)
        best = min(range(len(SHARES)), key=lambda s: np.nanmean(np.log(km(g[s] - xy) + 1)))
        off[later] = km(g[best] - xy)
        maps = np.zeros((len(xy), 3, 1, 6), "f4")
        maps[..., 0], maps[:, :, 0, 1:3] = 1, g[best]
        for i in range(3):                                             # it draws no area of its own here: one round area, of the size that fits best
            def value(size):
                maps[:, i, 0, 3:5] = size
                return np.nanmean(loss(maps, xy)[:, i])
            maps[:, i, 0, 3:5] = min(SIZES, key=value)
        row(f"OpenDrift {text}, {SHARES[best]:.1%} of the wind", off[later], maps)
    for k, name in names.items():
        maps = np.concatenate(ours[k])
        mine = km(middle(maps) - xy)
        row(name, mine, maps)
        both = np.isfinite(mine) & np.isfinite(off[True])
        print(f"<!-- {name} was closer than OpenDrift with the maps of afterwards on", " / ".join(f"{(mine < off[True])[both[:, i], i].mean():.0%}" for i in range(3)), "of the questions -->")


def km(v):
    return np.hypot(v[..., 0], v[..., 1])


if __name__ == "__main__":
    main()
