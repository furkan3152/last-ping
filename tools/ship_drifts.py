"""Find ships that drifted without power in the public position reports of the US coast stations.

    python tools/ship_drifts.py --first 2024-08-10 --last 2024-12-31 --days days --out docs/data/ships-2024.csv

One day is a file of 350 MB at https://coast.noaa.gov/htdata/CMSP/AISDataHandler/. Only its ships "not under command" are kept, one place an hour,
so the folder stays small. These rules were written down before we saw how well any map does:

- The ship itself says "not under command" in most of its reports of that hour.
- A drift ends with a gap of more than three hours, another status, or more than 4 knots between two places.
- It lasts two days or more, and the ship is at least 15 m long.
- In its first 24 hours it moves at least 5 km. So nothing at anchor or at a pier, and nothing that is chosen by what came later.
"""

import argparse
import collections
import csv
import datetime as dt
import io
import pathlib
import re
import shutil
import tempfile
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

from lastping.geo import offset_km

URL = "https://coast.noaa.gov/htdata/CMSP/AISDataHandler/{0:%Y}/AIS_{0:%Y_%m_%d}.zip"
WHOLE = {"MMSI": r"\d+", "BaseDateTime": r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d", "LAT": r"-?\d+(\.\d+)?", "LON": r"-?\d+(\.\d+)?", "Length": r"(\d+(\.\d+)?)?"}
NOT_UNDER_COMMAND, KNOT = "2", 1.852
GAP_S, LONG_S, KNOTS, LENGTH_M, MOVED_KM = 3 * 3600 + 600, 48 * 3600, 4.0, 15.0, 5.0


def readable(lines):
    """Everything up to the place where a file is damaged. Six days of 2024 could not be unpacked whole on 1 January 2027."""
    try:
        yield from lines
    except (zlib.error, zipfile.BadZipFile) as e:
        print(f"a damaged file, read up to there: {e}")


def hours(lines):
    """One row for each ship and hour: its first report with the status, and how many reports had it and had not."""
    first, yes, no = {}, collections.Counter(), collections.Counter()
    for x in csv.DictReader(readable(lines)):
        if not all(re.fullmatch(form, x[name] or "") for name, form in WHOLE.items()):
            continue                                                # a few lines a month are scrambled in the files themselves
        k = x["MMSI"], x["BaseDateTime"][:13]
        if x["Status"] == NOT_UNDER_COMMAND:
            yes[k] += 1
            first.setdefault(k, x)
        else:
            no[k] += 1
    return [(k[0], x["BaseDateTime"], x["LAT"], x["LON"], x["Length"] or "0", yes[k], no[k]) for k, x in sorted(first.items())]


def day(date, folder):
    path = folder / f"{date}.csv"
    if not path.exists():
        with tempfile.TemporaryFile(dir=folder) as f:
            with urllib.request.urlopen(urllib.request.Request(URL.format(date), headers={"User-Agent": "lastping"}), timeout=120) as r:
                shutil.copyfileobj(r, f)
                if f.tell() != int(r.headers["Content-Length"]):
                    raise OSError(f"{date}: the download was cut off, start again")
            try:
                with zipfile.ZipFile(f) as z, z.open(z.namelist()[0]) as body:
                    rows = hours(io.TextIOWrapper(body, "utf-8", errors="replace", newline=""))
            except zipfile.BadZipFile as e:
                print(f"{date} cannot be read: {e}")
                rows = []
        with path.with_suffix(".part").open("w", newline="") as out:
            csv.writer(out).writerows(rows)
        path.with_suffix(".part").rename(path)
    with path.open(newline="") as f:
        return list(csv.reader(f))


def km(a, b):
    return float(sum(v ** 2 for v in offset_km(a[1], a[2], b[1], b[2])) ** 0.5)


def drifts(rows):
    """Name of the drift and its places, by the rules above."""
    ships = collections.defaultdict(list)
    for ship, time, lat, lon, length, yes, no in rows:
        ships[ship].append((dt.datetime.fromisoformat(time + "+00:00").timestamp(), float(lat), float(lon), int(yes) > int(no), float(length)))
    for ship, places in sorted(ships.items()):
        part, parts = [], []
        for p in sorted(places):
            if part and (not p[3] or p[0] - part[-1][0] > GAP_S or km(part[-1], p) > KNOTS * KNOT * (p[0] - part[-1][0]) / 3600):
                parts.append(part)
                part = []
            if p[3]:
                part.append(p)
        for part in (*parts, part):
            if part and part[-1][0] - part[0][0] >= LONG_S and part[0][4] >= LENGTH_M:
                after_a_day = [p for p in part if p[0] - part[0][0] <= 24.5 * 3600][-1]
                if km(part[0], after_a_day) >= MOVED_KM:
                    yield f"{ship}-{dt.datetime.fromtimestamp(part[0][0], dt.timezone.utc):%m%d%H}", part


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--first", type=dt.date.fromisoformat, required=True)
    a.add_argument("--last", type=dt.date.fromisoformat, required=True)
    a.add_argument("--days", type=pathlib.Path, required=True, help="folder for the small table of each day")
    a.add_argument("--out", type=pathlib.Path, required=True)
    a = a.parse_args()
    a.days.mkdir(parents=True, exist_ok=True)
    dates = [a.first + dt.timedelta(n) for n in range((a.last - a.first).days + 1)]
    with ThreadPoolExecutor(2) as pool:
        rows = [r for part in pool.map(lambda d: day(d, a.days), dates) for r in part]
    with a.out.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["id", "time", "latitude", "longitude"])
        for name, part in drifts(rows):
            print(f"{name}: {(part[-1][0] - part[0][0]) / 3600:.0f} hours, {km(part[0], part[-1]):.0f} km, {part[0][4]:.0f} m long")
            out.writerows([name, f"{dt.datetime.fromtimestamp(p[0], dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}", p[1], p[2]] for p in part)


if __name__ == "__main__":
    main()
