"""Weather buoys that tore themselves off their anchor and still report.

The US buoy centre publishes a list of its own anchored buoys that are adrift, with their places hour by hour, for whoever goes to get them.
A ship needs a day or two to be there, so the question is not where the buoy is, but where it will be. Every night the best file answers it
for each buoy on the list, and later the buoy itself says how good the answer was. Nobody is paid for this part. These things weigh up to
several tonnes, and no file of ours has learned from anything like them.
"""

import datetime as dt
import re

import numpy as np

from .config import HORIZONS
from .geo import offset_km
from .package import pick
from .sources import Reports
from .validator import BASES
from .watch import HOUR, RARE_H, area, between, draw, middle, nights_with_maps, one_case, searched, worlds_for

LIST = "https://www.ndbc.noaa.gov/data/stations/station_table.txt"
PLACES = "https://www.ndbc.noaa.gov/nws_special/{}.txt"
NEAR_H = 6                      # some of these buoys report once or twice a day


def listed(text):
    """Every station that is called adrift, has a page with its places, and has not been recovered."""
    out = []
    for line in text.splitlines():
        p = line.split("|")
        if line.startswith("#") or len(p) < 10:
            continue
        note = "|".join(p[9:])
        page, at = re.search(r"nws_special/(\w+)\.txt", note), re.match(r"([\d.]+) ([NS]) ([\d.]+) ([EW])", p[6])
        if not page or not at or not re.search("adrift", p[4] + note, re.I) or re.search("recovered|retrieved", note, re.I):
            continue
        day = re.search(r"\b(\d{1,2})/(\d{1,2})/(?:20)?(\d{2})\b", note)
        lat, ns, lon, ew = at.groups()
        out.append({"code": p[0], "page": page[1], "name": re.sub(r"(\d)\s*NM\b", r"\1 sea miles", p[4].split(" - ")[-1].strip()),
                    "since": f"20{day[3]}-{int(day[1]):02d}-{int(day[2]):02d}" if day else None,
                    "anchor": [float(lat) * (1 if ns == "N" else -1), float(lon) * (1 if ew == "E" else -1)]})
    return out


def places(text):
    """[time, latitude, longitude] of each line of such a page, oldest first."""
    found = {}
    for row in (line.split() for line in text.splitlines()):
        if len(row) >= 6 and row[0].isdigit():
            lat, lon = float(row[4]), float(row[5])
            if abs(lat) <= 90 and abs(lon) <= 360:
                found[dt.datetime(*map(int, row[:4]), tzinfo=dt.timezone.utc).timestamp()] = [lat, lon]
    return [[t, *found[t]] for t in sorted(found)]


def look(record, sources, best, at, log=print):
    """One look at the list: keep the places, draw one map a night for each buoy, mark the older maps. `at` is the time of this pass."""
    now = []
    nights = [n for n in nights_with_maps(record) if (record.night(n) or {}).get("valid")]
    night = nights[-1] if nights else None
    fresh = night and not record.has(f"nights/{night}/adrift.json")
    rows = [] if fresh else record.read(f"nights/{night}/adrift.json", []) if night else []
    for buoy, seen in sources.loose():
        try:
            row, seen_last = _one(record, buoy, seen, best if fresh else None, at)
        except Exception as e:                                                   # one odd buoy must not hide the others
            log(f"weather buoy {buoy['code']}: {type(e).__name__}: {e}")
            continue
        if row:
            rows.append(row)
        if seen_last:
            mine = next((k for k, r in enumerate(rows) if r["code"] == buoy["code"]), None)
            now.append({**{k: buoy[k] for k in ("code", "name", "since")}, "night": str(night), "i": mine, **seen_last})
    if fresh:
        record.write(f"nights/{night}/adrift.json", rows)
        log(f"{night}: {len(rows)} weather buoys are adrift")
    for n in nights:
        _mark(record, n, at)
    record.write("adrift/now.json", now)
    return summary(record)


def _one(record, buoy, seen, best, at):
    """Keep its places, and draw its map if this night has none yet. `best` is None if it has."""
    name = f"adrift/{buoy['code']}.json"
    old = record.read(name, {"places": []})
    track = {t: [t, *p] for t, *p in [*old["places"], *seen]}
    if not track:                                                                # it is on the list, but its page was never there
        return None, None
    record.write(name, {**buoy, "places": [track[t] for t in sorted(track)]})
    r = _reports(buoy["code"], [track[t] for t in sorted(track)])
    c, row = pick(r, r.time[-1]), None
    why = None if len(c.code) else next(iter(c.dropped))                         # it does not move, or it was taken aboard
    if dt.datetime.fromisoformat(at).timestamp() - r.time[-1] > HORIZONS[-1] * HOUR:
        why = "silent"                                                           # a map of its last report would end before today
    far = from_anchor(buoy, r.lat[-1], r.lon[-1])
    if best and not why:
        c = one_case(buoy["code"], r)
        key = best if np.median(np.diff(r.time)) <= RARE_H * HOUR else BASES[-1]         # the exam is about hourly reports
        sha = next(e["sha256"] for e in record.entries() if e["key"] == key)
        m = draw(record.file(sha), [c], lambda t: worlds_for(record, t))[0]
        row = {"code": c["code"], "name": buoy["name"], "since": buoy["since"], "last": round(c["time"]), "lat": round(c["lat"], 4),
               "lon": round(c["lon"], 4), "far": far, "file": key, "drawn": at, "maps": np.round(m, 4).tolist(),
               "track": [[-int(h), *np.round(c["track"][h], 2).tolist()] for h in np.flatnonzero(c["ok"])]}
    return row, {"why": why, "last": round(r.time[-1]), "far": far}


def from_anchor(buoy, lat, lon):
    """How far it has gone, in whole km."""
    return round(float(np.hypot(*offset_km(*buoy["anchor"], lat, lon))))


def _reports(code, track):
    t, lat, lon = np.array(track, float).reshape(-1, 3).T
    return Reports(np.full(len(t), code), t, lat, lon)


def _mark(record, night, at):
    """Where was it one, two and three days later, and what did the map of that hour say?"""
    name, changed = f"nights/{night}/adrift.json", False
    rows = record.read(name, [])
    for row in rows:
        r = _reports(row["code"], record.read(f"adrift/{row['code']}.json", {"places": []})["places"])
        for h in HORIZONS:
            if not len(r.time) or str(h) in row.get("later", {}) or r.time[-1] < row["last"] + h * HOUR:
                continue
            m = known(row, r, h)
            row.setdefault("later", {})[str(h)] = {"at": at, **m} if m else None
            changed = True
    if changed:
        record.write(name, rows)


def known(row, r, h, near=NEAR_H):
    """What the report that comes next to `h` hours after the last ping says about the map. None if there is none around that time."""
    hours = (r.time - row["last"]) / HOUR
    i = int(np.argmin(np.where(hours <= HORIZONS[-1], np.abs(hours - h), 1e9)))
    if abs(hours[i] - h) > near:
        return None
    after, xy = hours[i], np.array(offset_km(row["lat"], row["lon"], r.lat[i], r.lon[i]), float)
    one = between(row["maps"], after)
    if not one[:, 0].any():                                                      # the file gave no answer for this hour
        return None
    ago = min((p for p in row["track"] if p[0]), key=lambda p: abs(p[0] + 24))                 # its speed over the last day
    kept = np.array(ago[1:]) * after / ago[0]
    km = lambda v: round(float(np.hypot(*v)), 1)
    return {"after": round(float(after), 1), "xy": (np.round(xy, 1) + 0.0).tolist(), "inside": searched(one, xy) <= area(one),
            "miss": km(middle(one) - xy), "stayed": km(xy), "kept": km(kept - xy)}


def summary(record):
    """What the page needs: who is adrift now, and how the maps have done so far."""
    nights = [n for n in record.nights() if record.has(f"nights/{n}/adrift.json")]
    rows = [row for n in nights for row in record.read(f"nights/{n}/adrift.json")]
    marks = {}
    for h in HORIZONS:
        first = {}                                                               # a buoy that reports once a day gets two maps from the same report: the first one counts
        for row in rows:
            if row.get("later", {}).get(str(h)):
                first.setdefault((row["code"], row["last"]), row["later"][str(h)])
        m = list(first.values())
        marks[str(h)] = {"n": len(m), "buoys": len({code for code, _ in first}), "inside": sum(x["inside"] for x in m),
                         **{k: round(float(np.median([x[k] for x in m])), 1) if m else None for k in ("miss", "stayed", "kept")}}
    return {"since": str(nights[0]) if nights else None, "asked": len(rows), "now": record.read("adrift/now.json", []), "marks": marks}
