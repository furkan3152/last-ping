"""What the software of others can follow: the maps of the buoys adrift, what is new about them, and how the nights stand.

    watch/<code>.geojson      the newest map of one buoy, always at the same address
    watch/feed.xml            an Atom feed with every new map, and with the mark of each a day later
    status.svg                a small picture for the top of a README

All of it follows from the record, so anybody can work it out again. Nobody is paid for this part.
The addresses in these files are those of our record. A second validator goes on from a copy of it and leaves them so, or every check would call them wrong.
"""

import datetime as dt
import json
import re
from xml.sax.saxutils import escape

import numpy as np

from .adrift import from_anchor
from .config import COMPONENTS, HORIZONS, MIN_SIZE_KM, NU, PAGE_URL, RECORD_URL
from .geo import EARTH_KM, move_km, offset_km
from .score import density, rim
from .validator import UNASKED
from .watch import HOUR, area, middle

PAGE = PAGE_URL + "#silent"      # where the page shows the buoys adrift
SHARES = (0.9, 0.5)
ENTRIES = 50
NODES = 90, 400                 # of the grid from south to north. The first is enough for a round map, a map with a narrow part needs more
NOTE = "A research map, made for small drifting buoys. It is not a rescue order. Land is not cut out of the areas."
THE_LIST = "the list of buoys adrift of the US National Data Buoy Center"
WHY = {"stranded": "it hardly moves", "aboard": "it moves like a ship", "frozen": "its position never changes", "short": "too little of its track is known",
       "silent": "it has sent nothing for three days"}


def write(record, log=print):
    """Bring the maps and the feed up to date. True if there is a map to follow."""
    maps, now = newest(record), record.read("adrift/now.json", [])
    for code, (_, row) in maps.items():
        try:
            record.save_bytes(f"watch/{code}.geojson", geojson(row, now).encode())
        except Exception as e:                                                   # one odd buoy must not hide the others
            log(f"weather buoy {code}: {type(e).__name__}: {e}")
    if maps:
        record.save_bytes("watch/feed.xml", feed(record).encode())
    return bool(maps)


# --- one buoy ------------------------------------------------------------------------------------------------

def newest(record):
    """{code: (night, row)} with the newest map of every buoy that was ever adrift."""
    return {row["code"]: (night, row) for night, rows in _nights(record) for row in rows}


def _nights(record):
    """The nights with maps of buoys adrift, oldest first. One whose note is gone is about to be asked once more."""
    for night in record.nights():
        rows = record.night(night) and record.read(f"nights/{night}/adrift.json")
        if rows:
            if any(np.shape(row["maps"])[1] > COMPONENTS for row in rows):
                raise ValueError("a map has more ellipses than a file can draw")           # it would fill the memory of whoever checks a stranger's record
            yield night, rows


def geojson(row, now):
    """The map of one buoy as RFC 7946 wants it, areas first, so that the points lie on top of them."""
    every = {"buoy": row["code"], "was_anchored": anchored(row["name"]), "adrift_since": row["since"], "last_ping_utc": _utc(row["last"]), "drawn_by_file": row["file"],
             "drawn_at_utc": row.get("drawn"), **state(row["code"], now), "note": NOTE, "page": PAGE}

    def feature(what, h, kind, coordinates, **more):
        return {"type": "Feature", "properties": {"what": what, "hours_after_last_ping": h, "time_utc": _utc(row["last"] + h * HOUR), **more, **every},
                "geometry": {"type": kind, "coordinates": coordinates}}

    areas, points = [], [feature("last report", 0, "Point", _place(row, (0, 0)))]
    for h, one in zip(HORIZONS, np.array(row["maps"], float)):
        if not one[:, 0].any():                                                  # the file gave no answer for this hour
            continue
        areas = [feature(f"area that holds {share:.0%} of the chance", h, "MultiPolygon", outline(one, row["lat"], row["lon"], share), probability=share,
                         km2_land_included=round(area(one, share))) for share in SHARES] + areas
        points = [feature("middle of the map", h, "Point", _place(row, middle(one)))] + points
    return '{"type": "FeatureCollection", "features": [\n' + ",\n".join(json.dumps(f, separators=(",", ":"), allow_nan=False) for f in areas + points) + "\n]}\n"


def state(code, now):
    """Will there be newer maps of this buoy? Said so that it stays true if the job stops. `now` is the list of today."""
    row = next((b for b in now if b["code"] == code), None)
    if row is None:
        return {"gets_new_maps": False, "state": f"It is no longer on {THE_LIST}, or its reports cannot be read. This is its last map."}
    if row["why"]:
        why = WHY.get(row["why"], "it does not fit the rules of the exam")
        return {"gets_new_maps": False, "state": f"It is still on {THE_LIST}, but it gets no new map, because {why}. This is its last map."}
    return {"gets_new_maps": True, "state": "It was adrift when it last reported. This is its newest map."}


def anchored(name):
    """Where the buoy was before it tore loose, in the words of the list. A loose hull can have a code of its own, then the list names only its station."""
    name = re.sub("^adrift .*?from ", "at station ", name, flags=re.I)
    return None if not name or re.search("adrift", name, re.I) else name


def _place(row, xy):
    lat, lon = move_km(row["lat"], row["lon"], *xy)
    return [round(float(lon), 5), round(float(lat), 5)]


def _utc(seconds):
    return f"{dt.datetime.fromtimestamp(seconds, dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}"


# --- what is new ---------------------------------------------------------------------------------------------

def feed(record):
    """An Atom feed, newest first. An entry never changes: its time is that of the pass that wrote its map or its mark into the record."""
    out = []
    for night, rows in _nights(record):
        since = max(_utc(r["last"]) for r in rows)                               # maps from before the time was written down
        for row in rows:
            name, mark = f"{RECORD_URL}/nights/{night}/adrift.json#{row['code']}", row.get("later", {}).get("24")
            out.append((row.get("drawn") or since, name, row, None))
            if mark:
                out.append((mark.get("at") or _utc(row["last"] + mark["after"] * HOUR), name + "-24", row, mark))
    out = sorted(out, key=lambda e: e[:2], reverse=True)[:ENTRIES]
    entries = "".join(f"""
 <entry>
  <title>{_xml(title)}</title>
  <id>{_xml(name)}</id>
  <updated>{at}</updated>
  <link rel="alternate" type="text/html" href="{_xml(PAGE)}"/>{link}
  <summary>{_xml(text)}</summary>
 </entry>""" for at, name, row, mark in out for title, text, link in [_marked(row, mark) if mark else _new_map(record, row)])
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
 <title>Last Ping: weather and tsunami buoys adrift</title>
 <subtitle>Every new map of where such a buoy will be, and how far off it was a day later. Research maps, not rescue orders.</subtitle>
 <id>{RECORD_URL}/watch/feed.xml</id>
 <link rel="self" type="application/atom+xml" href="{RECORD_URL}/watch/feed.xml"/>
 <link rel="alternate" type="text/html" href="{_xml(PAGE)}"/>
 <updated>{out[0][0]}</updated>
 <author><name>Last Ping</name></author>{entries}
</feed>
"""


def _new_map(record, row):
    """Title, text and link of a new map."""
    code, one, url, where = row["code"], np.array(row["maps"][0], float), f"{RECORD_URL}/watch/{row['code']}.geojson", "The file gave no map for 24 hours later."
    was = anchored(row["name"])
    far = row["far"] if "far" in row else from_anchor(record.read(f"adrift/{code}.json"), row["lat"], row["lon"])
    if one[:, 0].any():
        where = (f"24 hours later, at {_words(row['last'] + 24 * HOUR)}, look first near {place(*_place(row, middle(one)))}. "
                 f"90% of the chance lies in an area of {round(area(one)):,} km².")
    return (f"Buoy {code}, {far:,} km from its anchor: new map",
            f"Buoy {code}{f' was anchored {was}. It' if was else ''} sent its last report at {_words(row['last'])} from {place(row['lon'], row['lat'])}. {where} "
            f"The newest map of this buoy for your own software is always at {url}. {NOTE}",
            f'\n  <link rel="related" type="application/geo+json" title="the newest map of this buoy" href="{_xml(url)}"/>')


def _marked(row, mark):
    side = "inside" if mark["inside"] else "outside"
    return (f"Buoy {row['code']}: after a day it was {mark['miss']:.1f} km from the middle of the map, {side} the 90% area",
            f"The map was drawn from its report at {_words(row['last'])}. {mark['after']:.1f} hours later the buoy itself reported {mark['miss']:.1f} km from "
            f"the middle of the map of that hour, {side} the area that held 90% of the chance. It had drifted {mark['stayed']:.1f} km in that time.", "")


def place(lon, lat):
    """Degrees and minutes, as on the page, and plain degrees."""
    def one(v, names):
        tenths = round(abs(v) * 600)
        return f"{tenths // 600}°{tenths % 600 / 10:04.1f}′{names[v < 0]}"
    return f"{one(lat, 'NS')} {one(lon, 'EW')} ({lat:.4f}, {lon:.4f})"


def _words(seconds):
    return f"{dt.datetime.fromtimestamp(seconds, dt.timezone.utc):%Y-%m-%d %H:%M} UTC"


def _xml(text):
    return escape(re.sub(r"[^\t\n\x20-\uFFFD]", " ", text), {'"': "&quot;"})


# --- how the nights stand ------------------------------------------------------------------------------------

def picture(page):
    """A badge, 20 pixels high, made from the index of the page. It names its last night, so it stays true if nobody goes on.
    The check compares it word for word: with other words here it would call every older record wrong."""
    nights = {n["night"]: n for n in page["nights"]}
    first, last = (dt.date.fromisoformat(f(nights)) for f in (min, max))
    days = [str(first + dt.timedelta(days=k)) for k in range((last - first).days + 1)]
    asked, finished = sum(n["files"] > 0 for n in nights.values()), len(page["scores"])
    missing = sum(d not in nights or nights[d]["note"] == UNASKED for d in days)
    out = sum(not n["valid"] and n["note"] != UNASKED for n in nights.values())
    day = lambda d, month="%b %Y": f"{d.day} {d:{month}}"
    subnet, net = page["netuid"] is not None and f"subnet {page['netuid']}", "testnet" if page["network"] == "test" else page["network"]
    left = f"rehearsal from {day(first)}" if page["replay"] else f"{net} {subnet}, exam since {day(first)}" if subnet else f"exam live since {day(first)}"
    counts = f"{asked} night{'s' * (asked != 1)} asked, {finished} finished, {missing or 'none'} missing" + f", {out} not counted" * (out > 0)
    right = f"by {day(last, '%b')}: {counts}"
    said = (f"Last Ping: the {'rehearsal on past nights starts with' if page['replay'] else 'nightly exam has been live since'} {day(first, '%B %Y')}. "
            f"By the night of {day(last, '%B %Y')}: {counts}. A night is finished when the buoys have marked it, after three days."
            + ("" if page["replay"] else f" It is {subnet} on the Bittensor {net}." if subnet else " It has no subnet number yet."))
    a, b = (round(sum(4 if c in " ,.:ijlft" else 10 if c in "mwMW" else 6.8 for c in text)) for text in (left, right))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{a + b + 28}" height="20" role="img">
 <title>{_xml(said)}</title>
 <rect width="{a + 14}" height="20" fill="#14242e"/>
 <rect x="{a + 14}" width="{b + 14}" height="20" fill="{'#b3186d' if missing else '#2b6a99'}"/>
 <g fill="#fff" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
  <text x="7" y="14" textLength="{a}">{_xml(left)}</text>
  <text x="{a + 21}" y="14" textLength="{b}">{_xml(right)}</text>
 </g>
</svg>
"""


# --- areas ---------------------------------------------------------------------------------------------------

# The corners of a cell count 1 south-west, 2 south-east, 4 north-east, 8 north-west. The line enters at one side and leaves at another, the inside on its left
WAYS = {1: "SW", 2: "ES", 3: "EW", 4: "NE", 6: "NS", 7: "NW", 8: "WN", 9: "SN", 11: "EN", 12: "WE", 13: "SE", 14: "WS"}
SIDES = {"S": (0, 0, 0), "N": (0, 1, 0), "W": (1, 0, 0), "E": (1, 0, 1)}


def outline(one, lat0, lon0, share):
    """The smallest area that holds this share of a single map, as the coordinates of a MultiPolygon. Drawn in degrees, so that the date line is the
    straight border of a grid and cuts the shape where RFC 7946 wants it."""
    one = np.asarray(one, float)
    level, out = rim(one, share), []
    for lon, lat in _grids(one, lat0, lon0, level):
        xy = np.stack(offset_km(lat0, lon0, *np.meshgrid(lat, lon, indexing="ij")), -1)
        out += _polygons(_lines(lon, lat, 1 - (density(one, xy) / level) ** (-2 / (NU + 2))))         # nearly straight between two nodes
    return out


def _grids(one, lat0, lon0, level):
    """Longitudes and latitudes around everything that can be so dense. Two grids if the date line runs through it."""
    w, e, n, s1, s2, a = one[one[:, 0] > 0].T
    s1, s2 = np.maximum(s1, MIN_SIZE_KM), np.maximum(s2, MIN_SIZE_KM)
    r = np.sqrt(NU * np.maximum((len(w) * w / (2 * np.pi * s1 * s2 * level)) ** (2 / (NU + 2)) - 1, 0))         # further out it does not give its part of the level
    x, y, on = r * np.hypot(s1 * np.cos(a), s2 * np.sin(a)), r * np.hypot(s1 * np.sin(a), s2 * np.cos(a)), r > 0
    west, east, south, north = (e - x)[on].min(), (e + x)[on].max(), (n - y)[on].min(), (n + y)[on].max()
    lat, lon = move_km(lat0, lon0, (west + east) / 2, (south + north) / 2)
    far = np.hypot(east - west, north - south) / 2 / EARTH_KM
    low, high = lat - np.degrees(far), lat + np.degrees(far)
    count = int(np.clip(2 * far * EARTH_KM / (0.3 * min(s1[on].min(), s2[on].min())), *NODES))
    if low <= -90 or high >= 90:                                                  # a pole is inside, so all longitudes are
        parts = [(-180.0, 180.0)]
    else:
        half = np.degrees(np.arcsin(np.sin(far) / np.cos(np.radians(lat))))
        west, east = lon - half, lon + half
        parts = [(west + 360, 180.0), (-180.0, east)] if west < -180 else [(west, 180.0), (-180.0, east - 360)] if east > 180 else [(west, east)]
    low, high = max(low, -90.0), min(high, 90.0)
    widest = np.cos(np.radians(0.0 if low < 0 < high else min(abs(low), abs(high))))
    for west, east in parts:
        yield np.linspace(west, east, int(np.clip((east - west) * widest / (high - low) * count, 2, 4 * count))), np.linspace(low, high, count)


def _lines(x, y, v):
    """Marching squares: the closed lines around everything above zero, counterclockwise, and clockwise around a hole. Beyond the grid there is nothing."""
    x, y, v = np.pad(x, 1, "edge"), np.pad(y, 1, "edge"), np.pad(v, 1, constant_values=-1.0)
    on = (v > 0).astype(int)
    corners = on[:-1, :-1] + 2 * on[:-1, 1:] + 4 * on[1:, 1:] + 8 * on[1:, :-1]
    joined = v[:-1, :-1] + v[:-1, 1:] + v[1:, 1:] + v[1:, :-1] > 0                # two opposite corners: the middle of the cell decides
    ahead, out = {}, []
    for j, i in np.argwhere(corners % 15).tolist():
        k = int(corners[j, i])
        for way in {5: (13, 7) if joined[j, i] else (1, 4), 10: (14, 11) if joined[j, i] else (2, 8)}.get(k, (k,)):
            start, end = ((up, j + dj, i + di) for up, dj, di in (SIDES[s] for s in WAYS[way]))
            ahead[start] = end
    while ahead:
        side, line = next(iter(ahead)), []
        while side in ahead:
            up, j, i = side
            a, b = (j, i), (j + up, i + 1 - up)
            t = np.clip(v[a] / (v[a] - v[b]), 0.05, 0.95)                         # two lines around one node must not cross when they are rounded
            line.append((float(x[i] + t * (x[b[1]] - x[i])), float(y[j] + t * (y[b[0]] - y[j]))))
            side = ahead.pop(side)
        out.append(line)
    return out


def _polygons(lines):
    """Each outer line with its holes, the largest first, rounded to a metre and closed."""
    rings = []
    for line in lines:
        line = [(round(x, 5), round(y, 5)) for x, y in line]
        line = [p for p, before in zip(line, line[-1:] + line) if p != before]
        if len(line) > 2:
            rings.append([*line, line[0]])
    size = lambda ring: sum((a[0] - b[0]) * (a[1] + b[1]) for a, b in zip(ring, ring[1:]))
    out = [[ring] for ring in sorted((r for r in rings if size(r) > 0), key=size, reverse=True)]
    for hole in (r for r in rings if size(r) < 0):
        next(p for p in reversed(out) if _within(hole[0], p[0])).append(hole)
    return out


def _within(point, ring):
    x, y = np.array(ring).T
    cut = (y[:-1] > point[1]) != (y[1:] > point[1])
    at = x[:-1][cut] + (point[1] - y[:-1][cut]) / np.diff(y)[cut] * np.diff(x)[cut]
    return (at > point[0]).sum() % 2 == 1
