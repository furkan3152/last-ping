"""The service itself: when a tracker goes silent, draw where it is now.

In the exam the buoys go on reporting. Here they have really stopped. Every night the public list is searched for buoys that have sent
nothing for a whole day, and the best file draws a map from the last ping on. If such a buoy is heard again within three days, its map
is marked. Nobody is paid for this part. The same code reads the trackers of a fleet from a file: `lastping find`.
"""

import csv
import datetime as dt
import gzip
import json

import numpy as np

from .config import CURRENT_LEADS, HORIZONS, MAX_KM_PER_DAY, PATCH_KM, TRACK_HOURS, WIND_HOURS
from .geo import move_km, offset_km
from .package import pick
from .runner import predict
from .score import area90_km2, swept_km2
from .sources import Reports, SourceNotReady, midnight

HOUR = 3600
LAND = -128
RARE_H = 3.0                    # trackers that report less often than this are not watched, a day without a word is normal for them


class World:
    """The winds and currents around one night, as the page reads them: nights/<date>/world.bin."""

    def __init__(self, body):
        body = gzip.decompress(body)
        n = int.from_bytes(body[:4], "little")
        head, at = json.loads(body[4:4 + n]), 4 + n
        self.midnight = midnight(dt.date.fromisoformat(head["night"])).timestamp()
        for layer in head["layers"]:
            size = int(np.prod(layer["shape"]))
            layer["values"] = np.frombuffer(body, "i1", size, at).reshape(layer["shape"])
            at += size
            setattr(self, layer["name"], layer)

    def covers(self, time):
        h = self.wind["hours"]
        return (time >= self.midnight + h[0] * HOUR) & (time <= self.midnight + h[-1] * HOUR)

    @staticmethod
    def _at(layer, values, lat, lon):
        """Between the four grid points around each place, land left out. NaN if there is too little water."""
        ny, nx = values.shape[-2:]
        y, x = (lat - layer["lat0"]) / layer["dlat"], ((lon - layer["lon0"]) % 360) / layer["dlon"]
        y0, x0, ring = np.floor(y).astype(int), np.floor(x).astype(int), abs(nx * layer["dlon"] - 360) < 1e-3
        total, weight = np.zeros((2,) + np.shape(y)), np.zeros(np.shape(y))
        for j in (0, 1):
            for i in (0, 1):
                yy, xx = y0 + j, (x0 + i) % nx if ring else x0 + i
                there = (yy >= 0) & (yy < ny) & (xx < nx)
                v = values[..., np.clip(yy, 0, ny - 1), np.clip(xx, 0, nx - 1)]
                w = np.where(there & (v != LAND).all(0), (1 - np.abs(y - yy)) * (1 - np.abs(x - (x0 + i))), 0)
                total, weight = total + v * w, weight + w
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(weight > 0.3, total / weight * layer["unit"], np.nan)

    def currents(self, name, lat, lon):
        layer = getattr(self, name)
        return self._at(layer, layer["values"].reshape(2, *layer["shape"][-2:]), lat, lon)

    def wind_at(self, time, lat, lon):
        h = np.array(self.wind["hours"], float)
        t = np.clip((time - self.midnight) / HOUR, h[0], h[-1])
        k = min(int(np.searchsorted(h, t, side="left")) - 1, len(h) - 2) if t > h[0] else 0
        a, b = (self._at(self.wind, self.wind["values"][i], np.array(lat), np.array(lon)) for i in (k, k + 1))
        return a + (b - a) * (t - h[k]) / (h[k + 1] - h[k])


def one_case(code, reports, time=None):
    """The last days of one object up to its last ping, if it passes the rules of the exam. Otherwise None."""
    c = pick(reports, reports.time[reports.code == code].max() if time is None else time)
    i = np.flatnonzero(c.code == code)
    if not len(i):
        return None
    i = i[0]
    return {"code": str(code), "time": float(c.start[i]), "lat": float(c.lat[i]), "lon": float(c.lon[i]), "track": c.track[i], "ok": c.ok[i]}


def questions(c, worlds):
    """What a model is told about one object, from the newest world that covers each moment."""
    worlds = sorted(worlds, key=lambda w: -w.midnight)
    known, t = np.flatnonzero(c["ok"]), c["time"]
    wind = []
    for h in WIND_HOURS:
        back = np.clip(-h, 0, known[-1])
        lat, lon = move_km(c["lat"], c["lon"], *[np.interp(back, known, c["track"][known, i]) for i in (0, 1)])
        when = t + h * HOUR
        w = next((w for w in worlds if w.covers(when)), worlds[-1] if when < worlds[-1].midnight else worlds[0])
        wind.append(w.wind_at(when, lat, lon))
    before = next((w for w in worlds if w.midnight <= t), worlds[-1])          # currents as they were known before the last ping
    north, east = np.meshgrid(PATCH_KM, PATCH_KM, indexing="ij")
    lat, lon = move_km(c["lat"], c["lon"], east, north)
    current = np.full((len(CURRENT_LEADS), 5, 5, 2), np.nan)
    current[0] = np.moveaxis(before.currents("current", lat, lon), 0, -1)
    satellite = np.moveaxis(before.currents("satellite", lat, lon), 0, -1)
    known_c, known_s = np.isfinite(current).all(-1), np.isfinite(satellite).all(-1)
    inputs = {"track": c["track"], "track_ok": c["ok"], "wind": np.array(wind), "current": np.where(known_c[..., None], current, 0),
              "current_ok": known_c, "satellite": np.where(known_s[..., None], satellite, 0), "satellite_ok": known_s,
              "place": [c["lat"], c["lon"], 0.0]}
    return {k: np.ascontiguousarray(np.asarray(v, "f4")[None]) for k, v in inputs.items()}


def nights_with_maps(record):
    if hasattr(record, "url"):                                                    # over the web, do not ask for every night
        return [dt.date.fromisoformat(n["night"]) for n in (record.read("index.json") or {"nights": []})["nights"] if n.get("world")]
    return [n for n in record.nights() if record.has(f"nights/{n}/world.bin")]


def worlds_for(record, time):
    """The world of the newest night that this moment can use, and the one before the last ping."""
    nights = nights_with_maps(record)
    if not nights:
        raise ValueError("this record holds no wind and current maps")
    day = lambda n: midnight(n).timestamp()
    if time > day(nights[-1]) + 36 * HOUR:
        raise ValueError(f"the newest maps are from {nights[-1]}, and this track ends later. The next maps come after 06:00 UTC")
    if time < day(nights[0]) - 24 * HOUR:
        raise ValueError(f"the oldest maps that are kept are from {nights[0]}, and this track ends earlier")
    ahead = [n for n in nights if day(n) <= time + HORIZONS[-1] * HOUR] or nights[:1]
    own = [n for n in nights if day(n) <= time] or nights[:1]
    return [World(record.body(f"nights/{n}/world.bin")) for n in sorted({ahead[-1], own[-1]})]


def between(maps, hour):
    """The map at any hour after the last ping. site/js/area.js does the same."""
    k = next((k for k, h in enumerate(HORIZONS) if hour <= h), len(HORIZONS) - 1)
    to = np.asarray(maps[k], float)
    start, was = (HORIZONS[k - 1], np.asarray(maps[k - 1], float)) if k else (0, to * [1, 0, 0, 0, 0, 1] + [0, 0, 0, 0.3, 0.3, 0])
    out = was + (to - was) * min(1.0, (hour - start) / (HORIZONS[k] - start))
    out[:, [0, 5]] = to[:, [0, 5]]
    return out


def middle(one):
    return (one[:, :1] * one[:, 1:3]).sum(0) / one[:, 0].sum()


def area(one, share=0.9):
    """Smallest area, in km2, that holds this share of a single map."""
    return float(area90_km2(np.broadcast_to(one, (1, 3) + one.shape), share)[0, 0])


def searched(one, xy):
    """Area searched, most likely water first, until the object is found at `xy`."""
    return float(swept_km2(np.broadcast_to(one, (1, 3) + one.shape), np.broadcast_to(np.asarray(xy, float), (1, 3, 2)))[0, 0])


# --- public buoys, every night -----------------------------------------------------------------------------


def newly_silent(reports, night):
    """Buoys that were heard two days before the end of the list, and not once in its last day."""
    end = midnight(night).timestamp() + HOUR
    last = {}
    for code, t in zip(reports.code, reports.time):
        if t <= end:
            last[code] = max(last.get(code, 0), t)
    for code in sorted(c for c, t in last.items() if end - 48 * HOUR < t <= end - 24 * HOUR):
        t = np.unique(reports.time[(reports.code == code) & (reports.time <= last[code])])
        if len(t) > 1 and np.median(np.diff(t)) <= RARE_H * HOUR:
            yield code, last[code]


def draw_silent(night, reports, worlds, file, name, since=0, log=print):
    """A map for every buoy that has gone silent, from its last ping on."""
    cases, asked = [], []
    for code, t in newly_silent(reports, night):
        try:
            c = one_case(code, reports, t) if t >= since else None
            if c:
                asked.append(questions(c, worlds(c["time"])))
                cases.append(c)
        except Exception as e:                                        # one odd buoy must not hide the others
            log(f"silent buoy {code}: {type(e).__name__}: {e}")
    if not cases:
        return []
    return [{"code": c["code"], "last": round(c["time"]), "lat": round(c["lat"], 4), "lon": round(c["lon"], 4), "file": name,
             "track": [[-int(h), *np.round(c["track"][h], 2).tolist()] for h in np.flatnonzero(c["ok"])], "maps": np.round(m, 4).tolist()}
            for c, m in zip(cases, _maps(file, asked))]


def draw(file, cases, worlds):
    """Maps [cases, 3, K, 6] from the last ping of each object on. `worlds` finds the winds and currents of a moment."""
    return _maps(file, [questions(c, worlds(c["time"])) for c in cases])


def _maps(file, asked):
    maps = predict(file, {k: np.concatenate([q[k] for q in asked]) for k in asked[0]}).maps
    return maps[:, :, :np.flatnonzero((maps[..., 0] > 0).any((0, 1)))[-1] + 1]


def heard_again(row, reports):
    """Where a silent buoy was when it was heard again within three days, and what its map said. None if it was not."""
    mine = np.flatnonzero((reports.code == row["code"]) & (reports.time > row["last"] + 1))
    if not len(mine):
        return None
    i = mine[np.argmin(reports.time[mine])]
    after = (reports.time[i] - row["last"]) / HOUR
    if after > HORIZONS[-1]:
        return None
    xy = offset_km(row["lat"], row["lon"], reports.lat[i], reports.lon[i])
    far = float(np.hypot(*xy))
    if far > MAX_KM_PER_DAY * after / 24 or far < 0.002:                                  # on board a ship, or its GPS is stuck
        return {"after": round(after, 1), "xy": np.round(xy, 2).tolist(), "inside": None}
    one = between(row["maps"], after)
    swept, whole = searched(one, xy), area(one)
    return {"after": round(after, 1), "xy": np.round(xy, 2).tolist(), "inside": swept <= whole, "miss": round(float(np.hypot(*(middle(one) - xy))), 1),
            "swept": round(swept, 1), "area90": round(whole)}


def look(record, sources, best, log=print):
    """One look at the public list: draw the new silent buoys, mark those that are back. Returns the summary for the page."""
    nights = [n for n in record.nights() if (record.night(n) or {}).get("valid") and record.has(f"nights/{n}/world.bin")]
    if nights and not record.has(f"nights/{nights[-1]}/silent.json"):
        night = nights[-1]
        sha = next(e["sha256"] for e in record.entries() if e["key"] == best)
        rows = draw_silent(night, sources.track_reports(night, days=7), lambda t: worlds_for(record, t), record.file(sha), best,
                           since=midnight(nights_with_maps(record)[0]).timestamp() - 24 * HOUR, log=log)      # older winds are not in the record
        record.write(f"nights/{night}/silent.json", rows)
        log(f"{night}: {len(rows)} buoys have really gone silent")
    for night in record.nights():
        name = f"nights/{night}/silent.json"
        if not record.has(name):
            continue
        rows, days = record.read(name), [night + dt.timedelta(days=k) for k in (1, 2)]
        if any("heard" not in r for r in rows) and nights[-1] > night:
            try:
                r = Reports.join([sources.reports(d) for d in days if d <= nights[-1]])
            except SourceNotReady:
                continue
            for row in rows:
                if row.get("heard") is None:
                    row.pop("heard", None)
                    back = heard_again(row, r)
                    if back or nights[-1] >= days[-1]:                       # after three days the case is closed
                        row["heard"] = back
            record.write(name, rows)
    return summary(record)


def summary(record):
    """What the page needs: who is silent now, and how the maps of those that came back have done."""
    now, back, asked, nights = [], [], 0, [n for n in record.nights() if record.has(f"nights/{n}/silent.json")]
    for night in nights:
        for i, row in enumerate(record.read(f"nights/{night}/silent.json")):
            asked += 1
            one = {"night": str(night), "i": i, **{k: row[k] for k in ("code", "last", "lat", "lon")}}
            if "heard" not in row:
                now.append(one)
            elif row["heard"] and row["heard"]["inside"] is not None:
                back.append(one | {k: row["heard"][k] for k in ("after", "inside", "miss")})
    return {"since": str(nights[0]) if nights else None, "asked": asked, "now": now, "back": back[-30:], "returned": len(back),
            "inside": sum(b["inside"] for b in back)}


# --- the trackers of a fleet, from a file ----------------------------------------------------------------------

REFUSED = {"short": "it needs at least one day of track before the last ping, with a report about a day before it",
           "aboard": "it moved faster than anything drifts, as if it were on board a ship",
           "stranded": "it hardly moved, as if it were moored or ashore",
           "frozen": "it sent the very same place for hours, its GPS is stuck"}


def file_for(record, times):
    """The best file, or the best unpaid one for a tracker that seldom reports: the exam is about hourly reports."""
    index = record.read("index.json")
    base = [e for e in index["line"] if e["base"]][-1]
    best = next((e for e in index["line"] if e["key"] == index["best"]), base)
    return base if np.median(np.diff(np.sort(times))) > RARE_H * HOUR else best


def find(record, code, reports, hour, file=None):
    """The map of one tracker `hour` hours after its last ping, as a dictionary for people and programs."""
    c = pick(reports, reports.time.max())
    if not len(c.code):
        raise ValueError(REFUSED[next(iter(c.dropped))])
    c = one_case(code, reports)
    entry = None if file else file_for(record, reports.time)
    maps = draw(file or record.file(entry["sha256"]), [c], lambda t: worlds_for(record, t))[0]
    one = between(maps, hour)
    lat, lon = move_km(c["lat"], c["lon"], *middle(one))
    return {"id": code, "last_ping": f"{dt.datetime.fromtimestamp(c['time'], dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}", "last_lat": round(c["lat"], 5),
            "last_lon": round(c["lon"], 5), "hours": round(hour, 2), "lat": round(float(lat), 4), "lon": round(float(lon), 4),
            "km2_half": round(area(one, 0.5)), "km2_90": round(area(one)), "map": np.round(one, 4).tolist(),
            "file": entry["key"] if entry else str(file)}


def _is_time(text):
    try:
        return bool(dt.datetime.fromisoformat(text))
    except ValueError:
        return False


def _says_all(text):
    return len(text) > 10 and _is_time(text)


def read_trackers(path):
    """A table with the columns time (UTC), latitude, longitude and, for more than one tracker, id."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if not isinstance(v, list)} for row in csv.DictReader(f)]
    names = {"id": ("id", "code", "name", "tracker", "platform", "buoy"), "time": ("time", "utc", "hour"), "day": ("date", "day"),
             "lat": ("lat",), "lon": ("lon", "lng")}
    there = list(rows[0]) if rows else []
    column = {k: next((c for c in there if any(c.startswith(s) for s in starts)), None) for k, starts in names.items()}
    when = [column[k] for k in ("day", "time") if column[k]]
    if not when or not column["lat"] or not column["lon"]:
        raise ValueError(f"{path}: the first line has to name the columns: time, latitude, longitude, and id if there is more than one tracker")
    units = rows[0][column["lat"]].lower().startswith("degree")                  # NOAA writes the units into the second line
    alone = next((c for c in reversed(when) for row in rows[units:units + 1] if _says_all(row[c])), None)
    out = []
    for n, row in list(enumerate(rows, 2))[units:]:
        text = row[alone] if alone else " ".join(row[c] for c in when)            # date and time in two columns, as on the page
        if len(text) == 10 and _is_time(text):
            raise ValueError(f"{path}: line {n} has a date but no hour. Write times like 2026-12-24 18:30, in UTC")
        try:
            t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
            t = t.replace(tzinfo=t.tzinfo or dt.timezone.utc).timestamp()
            lat, lon = float(row[column["lat"]]), float(row[column["lon"]])
            if not (abs(lat) <= 90 and abs(lon) <= 360):
                raise ValueError
        except ValueError:
            raise ValueError(f"{path}: line {n} is not clear. Write times like 2026-12-24 18:30 in UTC, and places in degrees") from None
        out.append((row[column["id"]] if column["id"] else "tracker", t, lat, lon))
    return Reports.join([Reports(*(np.array(v) for v in zip(*out)))])
