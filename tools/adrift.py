"""Weather buoys that broke loose: does a map made for small drifters hold for an object of several tonnes?

    python tools/adrift.py --files five-networks=src/lastping/files/five-networks.onnx --cache adrift

Now and then a weather buoy tears itself off its anchor and drifts away while its transmitter goes on. NOAA's archive holds the tracks of
some of them. Every six hours of such a drift is a question here: this was its last ping, where will it be? The files were
trained on small drifting buoys only. They have never seen an object like this one, and are told nothing that was not known then. One exception:
of NOAA's satellite maps only the last version is kept, corrected in the days after.

`--only redwing-20251011T1511` asks the same about an underwater glider that could not dive any more and drifted for four months in 2026.
`--tracks old.csv` asks about old tracks of your own, since August 2024: a table with the columns id, time (UTC), latitude and longitude.
"""

import argparse
import collections
import csv
import dataclasses
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import threading
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from lastping import tables, watch
from lastping.config import HORIZONS, MAX_KM_PER_DAY
from lastping.geo import offset_km
from lastping.sources import HYCOM_PAST, Grid, Reports, Sources, SourceNotReady, _dods, _get, midnight
from lastping.view import world

UTC, STEP_H = dt.timezone.utc, 6
ARCHIVE = "https://osmc.noaa.gov/erddap/tabledap/OSMC_flattened.csv"
CASES = (   # number in the archive, what it is, first and last day of the drift
    ("6200442", "Weather buoy of the UK Met Office, 4.5 tonnes, North Atlantic", "2024-11-24", "2024-12-06"),
    ("2300015", "Tropical weather buoy (RAMA), Indian Ocean, equator", "2024-11-05", "2024-12-20"),
    ("2300012", "Tropical weather buoy (RAMA), Arabian Sea", "2025-09-14", "2025-10-14"),
    ("1500009", "Tropical weather buoy (PIRATA), Atlantic, equator", "2025-12-25", "2026-02-07"),
    ("1500002", "Tropical weather buoy (PIRATA), Atlantic, equator, 10 degrees west", "2026-07-27", "2026-08-10"),
)
GLIDERS = "https://marine.rutgers.edu/cool/data/gliders/datasets/{year}/{name}/kmz/{name}.kmz"
GLIDER = ("redwing-20251011T1511", "Underwater glider Redwing, North Atlantic", "2026-01-16T10:36", "2026-05-19T10:57")      # its last dive ends, a ship takes it


@dataclasses.dataclass
class Box:
    """A part of the world, in grid steps of the ocean model. Old currents are slow to download as a whole."""
    south: int
    north: int
    west: int
    east: int


class Nearby(Sources):
    """The public sources of a past night, with currents only around one object."""

    box, locks = None, collections.defaultdict(threading.Lock)

    def _grid(self, name, unit, fetch):
        with self.locks[self.cache, name]:                          # several nights are fetched at once and share some files
            return super()._grid(name, unit, fetch)

    def _fetch_current(self, run, step):
        if step:
            raise SourceNotReady("nobody keeps old current forecasts")
        valid, b, parts = midnight(run) + dt.timedelta(hours=12), self.box, []
        for c in "uv":
            base = HYCOM_PAST.format(c=c, year=valid.year) + ".dods?"
            hours = _dods(_get(base + "time", timeout=60), ">f8")
            want = (valid - dt.datetime(2000, 1, 1, tzinfo=UTC)).total_seconds() / 3600
            i = int(np.argmin(np.abs(hours - want)))
            if abs(hours[i] - want) > 0.1:
                raise SourceNotReady(f"no archived current for {valid}")
            cut = f"[{b.south * 6}:6:{b.north * 6}][{b.west * 6}:6:{b.east * 6}]"
            v = _dods(_get(f"{base}water_{c}.water_{c}[{i}:1:{i}][0:1:0]{cut}", timeout=60), ">i4")
            v = v.reshape(b.north - b.south + 1, b.east - b.west + 1).astype("f4")
            whole = np.full((709, 750), np.nan, "f4")
            whole[b.south:b.north + 1, b.west:b.east + 1] = np.where(v <= -29999, np.nan, v * 0.001)
            parts.append(whole)
        return Grid(np.stack(parts), -80.0, 0.24, 0.0, 0.48, base)


def track(code, first, last, cache):
    """All positions of one buoy, from five days before the drift to three days after it."""
    path = cache / f"{code}_{first}.csv"
    if not path.exists():
        a, b = dt.date.fromisoformat(first) - dt.timedelta(days=6), dt.date.fromisoformat(last) + dt.timedelta(days=4)
        ask = f'platform_code,time,latitude,longitude&platform_code="{code}"&time>={a}T00:00:00Z&time<={b}T00:00:00Z&distinct()&orderBy("time")'
        path.write_bytes(_get(f"{ARCHIVE}?{urllib.parse.quote(ask, safe='=&,()')}", timeout=120))
    rows = [r for r in csv.reader(io.StringIO(path.read_text()))][2:]
    rows = [(dt.datetime.fromisoformat(r[1].replace("Z", "+00:00")).timestamp(), float(r[2]), float(r[3])) for r in rows if "NaN" not in r[2:4]]
    rows = [r for r in rows if r[0] % 86400]                    # for tropical buoys, midnight often carries the place of the evening after
    t, lat, lon = np.array(sorted(rows)).T
    return Reports(np.full(len(t), code), t, lat, lon)


def surfacings(code, first, last, cache):
    """All positions of one glider, from five days before the drift to its end. After that it was on board a ship."""
    path = cache / f"{code}.kmz"
    if not path.exists():
        path.write_bytes(_get(GLIDERS.format(year=code.split("-")[1][:4], name=code), timeout=120))
    with zipfile.ZipFile(path) as z, z.open("doc.kml") as f:
        marks = f.read(1 << 26).decode().split("<Placemark>")[1:]
    rows = set()
    for mark in marks:                                          # named after the time of the call, but a call often brings the place of half a day before
        when, where = re.search(r"GPS Acquired:.*?(\d{4}-\d\d-\d\d \d\d:\d\d) GMT", mark, re.S), re.search(r"<coordinates>([-\d.]+),([-\d.]+),", mark)
        if when and where:
            rows.add((dt.datetime.fromisoformat(when[1]).replace(tzinfo=UTC).timestamp(), float(where[2]), float(where[1])))
    start, end = (dt.datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp() for d in (first, last))
    rows = [r for r in sorted(rows) if start - 6 * 86400 <= r[0] <= end]
    rows = [r for k, r in enumerate(rows) if not k or r[1:] != rows[k - 1][1:]]       # without a new place it sends the old one again, at times with a new time
    t, lat, lon = np.array(rows).T
    return Reports(np.full(len(t), code), t, lat, lon)


def around(r, cache, box=8.0):
    """The sources for these places. The currents cover a box around them, in steps of the ocean model's thinned grid, so the folder is for them alone."""
    source, lon = Nearby(cache), np.mod(r.lon, 360)
    source.box = Box(max(0, int((r.lat.min() - box + 80) / 0.24)), min(708, int((r.lat.max() + box + 80) / 0.24)),
                     max(0, int((lon.min() - box) / 0.48)), min(749, int((lon.max() + box) / 0.48))) if np.ptp(lon) < 180 else Box(0, 708, 0, 749)
    return source


def drifts(only, cache):
    """The drifts that we know of: name, headline, places, first and last question, and the sources."""
    for code, what, first, last in (*CASES, GLIDER) if only else CASES:
        if only in (None, code):
            r = (surfacings if code == GLIDER[0] else track)(code, first, last, cache)
            start, end = (dt.datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp() for d in (first, last))
            yield code, f"{what} ({code}), adrift from {first}", r, start, end, around(r, cache / code)


def yours(table, cache):
    """The same for a table of somebody else, with everything that is in it."""
    every, _ = tables.read(table)
    source = around(every, cache / hashlib.sha256(table.read_bytes()).hexdigest()[:16])
    for code in np.unique(every.code):
        r = Reports(*(v[every.code == code] for v in (every.code, every.time, every.lat, every.lon)))
        yield str(code), str(code), r, r.time[0], r.time[-1], source


def asked(r, start, end, files, source, log=print):
    """Every question about one drift, the winds and currents of its night, and the map of each file."""
    code, cases, seen = r.code[0], [], set()
    for x in np.arange(start, end + 1, STEP_H * 3600):
        i = int(np.argmin(np.abs(r.time - x)))
        if abs(r.time[i] - x) > 3 * 3600 or r.time[i] in seen:
            continue
        seen.add(r.time[i])
        c = watch.one_case(code, Reports(r.code[:i + 1], r.time[:i + 1], r.lat[:i + 1], r.lon[:i + 1]))       # the last ping is the last it knows
        if c is not None:
            cases.append(c)
    nights = sorted({dt.datetime.fromtimestamp(c["time"], UTC).date() for c in cases})
    log(f"{code}: {len(r.time)} positions, {len(cases)} questions, maps of {len(nights)} nights")

    def of(night):
        path = source.cache / f"{night}.bin"
        if not path.exists():
            try:
                body = world(night, source, max_age=4)
            except SourceNotReady as e:
                log(f"  {night}: {e}")
                return None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
        return night, watch.World(path.read_bytes())

    with ThreadPoolExecutor(6) as pool:
        worlds = dict(w for w in pool.map(of, nights) if w)
    cases = [c for c in cases if dt.datetime.fromtimestamp(c["time"], UTC).date() in worlds]
    maps = {n: watch.draw(f, cases, lambda t: [worlds[dt.datetime.fromtimestamp(t, UTC).date()]]) for n, f in files.items()}
    return cases, worlds, maps


def last_day(c):
    """How far back it was a day before, per hour. The last day's drift with its sign turned round."""
    return next((c["track"][h] / h for h in (24, 23, 25, 22, 26, 21, 27) if c["ok"][h]), None)


def where(r, c, hours):
    """Where it really was, in km east and north of its last ping."""
    i = int(np.argmin(np.abs(r.time - c["time"] - hours * 3600)))
    if abs(r.time[i] - c["time"] - hours * 3600) > 3600:
        return None
    xy = np.array(offset_km(c["lat"], c["lon"], r.lat[i], r.lon[i]), float)
    return xy if np.hypot(*xy) <= MAX_KM_PER_DAY * hours / 24 else None          # nothing drifts so fast: a wrong place


def ask(r, start, end, files, source, log=print):
    cases, _, maps = asked(r, start, end, files, source, log)
    out = []
    for k, c in enumerate(cases):
        day = last_day(c)
        for j, hours in enumerate(HORIZONS):
            xy = where(r, c, hours)
            if xy is None or day is None:
                continue
            row = {"time": c["time"], "hours": hours, "stayed": float(np.hypot(*xy)), "same speed": float(np.hypot(*(xy + day * hours)))}
            for n, m in maps.items():
                one = np.asarray(m[k][j], float)
                row[n] = float(np.hypot(*(watch.middle(one) - xy)))
                row[n, "searched"] = watch.searched(one, xy)
                row[n, "inside"] = bool(row[n, "searched"] <= watch.area(one))
            out.append(row)
    return out


def table(rows, files):
    lines = ["| after | places | " + " | ".join(["it stayed", "same speed as before", *files, *(f"{n}, {what}" for what in ("inside its 90% area", "searched until found") for n in files)]) + " |",
             "|--:|--:|" + "--:|" * (2 + 3 * len(files))]
    for hours in HORIZONS:
        r = [x for x in rows if x["hours"] == hours]
        if r:
            miss = [f"{np.median([x[n] for x in r]):.0f} km" for n in ("stayed", "same speed", *files)]
            inside = [f"{np.mean([x[n, 'inside'] for x in r]):.0%}" for n in files]
            sea = [f"{np.median([x[n, 'searched'] for x in r]):,.0f} km²" for n in files]
            lines.append(f"| {hours} h | {len(r)} | " + " | ".join(miss + inside + sea) + " |")
    return "\n".join(lines)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--files", nargs="+", required=True, metavar="NAME=FILE")
    a.add_argument("--cache", type=pathlib.Path, default="cache", help="folder for downloads")
    a.add_argument("--only", help=f"number of one buoy, or {GLIDER[0]} for the glider")
    a.add_argument("--tracks", type=pathlib.Path, metavar="TABLE.csv", help="old tracks of your own instead: id, time (UTC), latitude, longitude")
    a.add_argument("--out", type=pathlib.Path, help="write every single result to this JSON file")
    a = a.parse_args()
    files = dict(f.split("=", 1) for f in a.files)
    a.cache.mkdir(parents=True, exist_ok=True)
    every = {}
    for code, headline, r, start, end, source in yours(a.tracks, a.cache) if a.tracks else drifts(a.only, a.cache):
        every[code] = ask(r, start, end, files, source)
        print(f"\n{headline}\n\n{table(every[code], files)}\n", flush=True)
        if code == GLIDER[0]:                                           # it drifted for four months. Does one of them decide everything?
            months = collections.defaultdict(list)
            for x in every[code]:
                months[f"{dt.datetime.fromtimestamp(x['time'], UTC):%B %Y}"].append(x)
            print("\n".join(f"{m}\n\n{table(rows, files)}\n" for m, rows in months.items()))
    if len(every) > 1:
        print(f"All of them, every one with the same weight\n\n{together(every, files)}")
    if a.out:
        a.out.write_text(json.dumps({c: [{" ".join(k) if isinstance(k, tuple) else k: v for k, v in x.items()} for x in r] for c, r in every.items()}))


def together(every, files):
    """Mean of the buoys' own medians, so that a long drift does not outweigh a short one."""
    lines = ["| after | buoys | " + " | ".join(["it stayed", "same speed as before", *files]) + " | " + " | ".join(f"{n}, inside its 90% area" for n in files) + " |",
             "|--:|--:|" + "--:|" * (2 + 2 * len(files))]
    for hours in HORIZONS:
        parts = [r for r in ([x for x in rows if x["hours"] == hours] for rows in every.values()) if r]
        miss = [f"{np.mean([np.median([x[n] for x in r]) for r in parts]):.0f} km" for n in ("stayed", "same speed", *files)]
        inside = [f"{np.mean([np.mean([x[n, 'inside'] for x in r]) for r in parts]):.0%}" for n in files]
        lines.append(f"| {hours} h | {len(parts)} | " + " | ".join(miss + inside) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
