"""Positions of one or many trackers, from the tables that data centres and makers of trackers hand out, or from GPX.

The page reads the same tables with site/js/tables.js, and site/tests/tables.json holds both to it. What can be read in two ways is
refused: a map from a wrong track is worse than none.
"""

import datetime as dt
import math
import re
import xml.etree.ElementTree as ET

import numpy as np

from .geo import offset_km
from .sources import Reports

CUTS = (";", "\t", ",", re.compile(r"\s+"), re.compile(r"\s{2,}"))
LAT, LON = re.compile("lat(itud[a-z]*)?"), re.compile("lon(g|gitud[a-z]*)?|lng")
EMPTY = re.compile(r"|nan|null|none|n/?a|mm|-+|-?9{3,}(\.[0-9]*)?", re.I)
TIME = set("time timestamp date datetime day utc gmt epoch recorded reported observed fecha datum".split())
OF_DAY = set("time hour utc gmt hora heure zeit".split())
NAME = set("id device buoy platform tracker name code drifter instrument wmo ref tag track trajectory mmsi imei esn spotter station unit asset serial "
           "vessel ship boat beacon glider float identifier".split())
NO_NAME = set("event type model program status class hex parent country project user format file satellite sensor taxon study section record row point "
              "pt fix position location".split())
# Columns of the same kind that mean something else: the place of the launch, the error, the time at which a server heard of it.
ODD = set("prev previous next start end first last deploy deploying deployment lost err error std approx approximate proj delta 2 msg message server "
          "received sent created update updated upload zone".split())
ELSEWHERE = re.compile(r"\b(local|[ecmp][sd]t|ces?t|ees?t|wes?t|bst|ist|jst)\b", re.I | re.A)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
NUMBERS = "Write latitude and longitude as decimal numbers, like 44.115 and -67.472."
TIMES = "Write times like 2026-12-24 18:30, in UTC."
HOW = ("Each line needs the time, the latitude and the longitude as decimal numbers, like this: 2026-12-24 18:30, 44.115, -67.472. If your table has more "
       "columns, name them in the first line: time, latitude, longitude.")


def read(path):
    """The positions of a file, and whether it says in which time zone it was written. If not, its times are read as UTC."""
    try:
        rows, zone = tracks(decode(path.read_bytes()))
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from None
    return Reports.join([Reports(*(np.array(v) for v in zip(*rows)))]), zone


def decode(body):
    """UTF-8, UTF-16 where the file says so, or else what Windows writes."""
    if body[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return body.decode("utf-16", "replace")
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return body.decode("cp1252", "replace")


def tracks(text):
    """Rows of (tracker, time, latitude, longitude), the oldest first, each moment of a tracker once."""
    text = text.removeprefix("\ufeff")
    start = text.lstrip()
    if not start:
        raise ValueError("The file is empty.")
    if start[0] in "{[":
        raise ValueError("This is no table. Please save the positions as CSV or GPX.")
    rows, zone = (_from_gpx(start), True) if start[0] == "<" else _from_table(text)
    rows.sort(key=lambda r: r[1])
    if len({r[0] for r in rows}) == 1 and _jumps(rows):
        raise ValueError("These positions jump between places that are far apart. If the file holds more than one tracker, it needs a column that says which, "
                         "named id.")
    return list({(name, t): (name, t, lat, lon) for name, t, lat, lon in reversed(rows)}.values())[::-1], zone


def _jumps(rows):
    """One tracker cannot be at two places at once, nor fly from one to the other. A few bad positions are normal."""
    t, lat, lon = (np.array(v, float) for v in list(zip(*rows))[1:])
    return np.sum(np.hypot(*offset_km(lat[:-1], lon[:-1], lat[1:], lon[1:])) > 1 + 100 * np.diff(t) / 3600) > len(rows) / 5


def _from_gpx(text):
    try:
        tree = ET.fromstring(text.encode())
    except ET.ParseError:
        tree = None
    if tree is None or not tree.tag.endswith("gpx"):
        raise ValueError("This is no GPX file. Please save the track as GPX or CSV.")
    points = next(filter(None, ([p for p in tree.iter() if p.tag.endswith("}" + tag) or p.tag == tag] for tag in ("trkpt", "rtept", "wpt"))), [])
    out = []                                                                     # marks that somebody has set are no part of a track
    for p in points:
        when = _moment(next((c.text or "" for c in p if c.tag.endswith("time")), "").strip(), True)
        lat, lon = _degrees(p.get("lat"), "NS"), _degrees(p.get("lon"), "EW")
        if when and _valid(lat, lon):
            out.append(("tracker", when[0], lat, lon))
    if not out:
        raise ValueError("This GPX file has no points with a time.")
    return out


def _valid(lat, lon):
    return abs(lat) <= 90 and abs(lon) <= 360


def _from_table(text):
    lines = [(n, line) for n, line in enumerate(re.split(r"\r\n|\n|\r", text), 1) if line.strip()]
    names, lat, lon, rows = _heading(lines) or _nameless(lines)
    there = [(n, c) for n, c in rows if not any(EMPTY.fullmatch(_cell(c, k)) for k in (lat, lon))
             and not any(LAT.fullmatch(w) for w in _words(c[lat]))]              # some files repeat their first line in the middle
    halves = there and re.fullmatch("[NS]", _cell(there[0][1], lat + 1), re.I) and re.fullmatch("[EW]", _cell(there[0][1], lon + 1), re.I)
    places = []
    for n, c in there:                                                           # halves: north or south in a column of its own
        if names and sum(map(bool, c)) > len(names) and all(re.fullmatch(r"[-+]?[0-9]+", c[k]) for k in (lat, lon)):
            raise ValueError(f"Line {n} has more columns than the first line. If your numbers have a decimal comma, put semicolons between the columns.")
        y, x = _degrees(c[lat], "NS", halves and _cell(c, lat + 1)), _degrees(c[lon], "EW", halves and _cell(c, lon + 1))
        if not _valid(y, x):
            raise ValueError(f"Line {n} has no position that I can read. {NUMBERS}")
        if y or x:                                                               # zero and zero is what a tracker says that does not know where it is
            places.append((n, c, y, x))
    if not places:
        raise ValueError("There is no position in this table.")
    if names and not halves and not re.search("^[EW]|[EW]$", places[0][1][lon], re.I) and re.search(r"\b(w|west\w*|ouest|oeste)\b", _apart(names[lon]), re.I | re.A):
        raise ValueError(f'The column "{names[lon]}" may count its degrees to the west. Here west is negative: write -67.472 for 67.472° west, and name the '
                         "column longitude.")
    when, zone = _clock(names or ["time"], places)
    who = _speaker(names, places) if names else None
    rows = [((_cell(c, who) if who is not None else "") or "tracker", when(n, c), y, x) for n, c, y, x in places]
    return [r for r in rows if r[1] is not None], zone


# --- the columns -----------------------------------------------------------------------------


def _heading(lines):
    """The line with the names of the columns, which is not always the first one, and the rows below it."""
    failed = None
    for i, (_, line) in enumerate(lines[:200]):
        for cut in CUTS:
            names = _split(re.sub(r"^\s*[#%]\s*", "", line), cut)
            lats, lons = _columns(names, LAT), _columns(names, LON)
            if not lats or not lons or lats[0] == lons[0] or any(re.fullmatch(r"[-+]?[0-9]+(\.[0-9]+)?[NSEW]?", n, re.I) for n in names):
                continue                                                         # a line with numbers names nothing
            lat, lon = lats[0], lons[0]
            for by in (cut, *CUTS):                                              # some files cut their first line in one way and the others in another
                rows = [(n, _split(x, by)) for n, x in lines[i + 1:] if not re.match(r"\s*[#%]", x)]
                units = rows.pop(0)[1] if rows and re.match("deg|°", _cell(rows[0][1], lat), re.I) else []       # NOAA writes the units into the second line
                one = next(((n, c) for n, c in rows if (len(c) == len(names) or by == cut and isinstance(by, str) and len(c) > max(lat, lon))
                            and not any(EMPTY.fullmatch(c[k]) for k in (lat, lon)) and not any(LAT.fullmatch(w) for w in _words(c[lat]))), None)
                if not one or not math.isfinite(_degrees(one[1][lat], "NS") + _degrees(one[1][lon], "EW")):
                    failed = failed or one
                    continue
                if any(any(LAT.fullmatch(w) for w in ws) and any(re.fullmatch("min|minutes?|mm", w) for w in ws) for ws in map(_words, names)):
                    raise ValueError(f"Degrees and minutes stand in columns of their own. {NUMBERS}")
                for a, *b in (lats, lons):
                    if b and len(_words(names[a])) > 1:
                        raise ValueError(f'"{names[a]}" and "{names[b[0]]}" could both be meant. Name the right columns latitude and longitude.')
                if "west" in _cell(units, lon).lower():
                    names[lon] += " (west)"
                return names, lat, lon, rows
    if failed:
        raise ValueError(f"Line {failed[0]} has no position that I can read. {NUMBERS}")
    return None


def _nameless(lines):
    """No names at all: time, latitude, longitude. The time may be cut in two."""
    for cut in CUTS:
        rows = []
        for n, line in lines:
            if not re.match(r"\s*[#%]", line):
                a, b, *more = (*_split(line, cut), "")[:2] + tuple(_split(line, cut)[2:])
                rows.append((n, [a, b, *more] if _of_day(b) is None else [f"{a} {b}", *more]))
        if rows and _valid(_degrees(_cell(rows[0][1], 1), "NS"), _degrees(_cell(rows[0][1], 2), "EW")):
            return None, 1, 2, rows
    raise ValueError(f"I cannot read these lines. {HOW}")


def _split(line, cut):
    """A comma inside quotes belongs to the number: "34,62"."""
    if not isinstance(cut, str):
        return cut.split(line.strip())
    cells = [""]
    for i, text in enumerate(line.split('"')):
        first, *more = [text] if i % 2 else text.split(cut)
        cells[-1] += first
        cells += more
    return [c.strip() for c in cells]


def _cell(cells, k):
    return cells[k] if k < len(cells) else ""


def _apart(name):
    return re.sub(r"([a-z])([A-Z0-9])", r"\1 \2", name.replace("_", " "))


def _words(name):
    """ "BaseDateTime (UTC)" is base, date, time."""
    return re.findall("[a-z\u0080-\uffff]+|[0-9]+", _apart(re.sub(r"\([^)]*\)?|\[[^\]]*\]?", " ", name)).lower())


def _columns(names, form):
    """Which columns can be meant. One with no other word comes first."""
    words = [_words(n) for n in names]
    fit = [i for i, w in enumerate(words) if len(w) < 7 and any(form.fullmatch(x) for x in w) and not ODD & set(w)]
    return sorted(fit, key=lambda i: len(words[i]) > 1)


def _degrees(cell, halves, letter=""):
    m = re.fullmatch(r"([NSEW]?)\s*([-+]?)([0-9]+(?:\.[0-9]*)?(?:e[-+]?[0-9]+)?)\s*°?\s*([NSEW]?)", (cell or "").replace(",", ".", 1), re.I)
    half = ((m and (m[1] or m[4])) or letter or "").upper()
    if not m or half and (m[2] == "-" or half not in halves):
        return math.nan
    return float(m[3]) * (-1 if m[2] == "-" or half == halves[1] else 1)


# --- the time --------------------------------------------------------------------------------


def _clock(names, places):
    """Says when a line was written: from one column that holds everything, from a date beside a time of day, or from year, month and day apart. The time
    can be missing: None."""
    words, cells = [set(_words(n)) for n in names], [c for _, c, _, _ in places]
    column = lambda i: [_cell(c, i) for c in cells]
    first = lambda i: next((v for v in column(i) if not EMPTY.fullmatch(v)), "")
    fair = [i for i, w in enumerate(words) if not ODD & w and not ELSEWHERE.search(_apart(names[i]))]
    part = lambda text: next((i for i in fair if words[i] & set(text.split())), None)

    def ready(parts, f):
        def when(n, c):
            said = " ".join(filter(None, (_cell(c, k) for k in parts)))
            t = f(lambda k: _cell(c, k)) if said else None
            if said and t is None:
                raise ValueError(f'Line {n}: the time "{said}" is not clear. {TIMES}')
            return t
        return when, any(re.search("utc|gmt|epoch|unix", names[k], re.I) or re.search(r"[0-9]\s*(z|utc|gmt)$", first(k), re.I)
                         or (dateish(first(k)) or [False])[-1] for k in parts)

    def shifted(i):
        m = re.search(r"(?:utc|gmt)\s*([-+])\s*([0-9]{1,2})(?::?([0-9]{2}))?", names[i], re.I)
        return int(m[1] + "60") * (int(m[2]) * 60 + int(m[3] or 0)) if m else 0

    dateish = lambda v: _moment(v, True) or _moment(v, False)
    dated = [i for i in fair if words[i] & TIME and dateish(first(i))]
    hour = next((i for i in fair if words[i] & OF_DAY and _of_day(first(i)) is not None), None)

    def rank(i):
        """The best column says when the tracker was there, not when somebody heard of it."""
        return (0 if words[i] & {"fix", "position", "location", "pos", "gps"} else 1 if re.search("utc|gmt", names[i], re.I)
                else 2 if len(words[i]) == 1 or _words(names[i]) == ["date", "time"] else 3)

    # Midnight in every line, beside a time of day, is a date.
    midnight = lambda i: all((dateish(v) or [0])[0] % 86400 == 0 for v in column(i))
    full = min((i for i in dated if any((dateish(v) or [0, False])[1] for v in column(i)) and not (hour is not None and midnight(i))), key=rank, default=None)
    if full is not None:
        day = _day_first(column(full))

        def whole(c):
            m = _moment(c(full), day)
            return m[0] - shifted(full) if m and m[1] else None
        return ready([full], whole)
    if dated and hour is not None:
        date, day = dated[0], _day_first(column(dated[0]))

        def both(c):
            m, s = _moment(c(date), day), _of_day(c(hour))
            return m[0] + s - shifted(hour) if m and s is not None else None
        return ready([date, hour], both)
    if dated:
        raise ValueError(f"The times in this file have no hour. {TIMES}")

    y, mo, d, h, s = map(part, ("year yyyy yr yy", "month mon mth mo mm", "day dd dy", "hour hours hh hr hhmm hrmn", "second seconds sec ss"))
    mi = next((i for i in fair if i > (-1 if h is None else h) and i != mo and words[i] & {"minute", "minutes", "min", "mn", "mm"}), None)
    doy = min((i for i in fair if "doy" in words[i]), key=lambda i: "pos" not in words[i], default=None)

    def value(c, k):
        if k is None:
            return 0
        if not re.fullmatch(r"[0-9]+(\.[0-9]+)?", c(k)):
            raise ArithmeticError
        return float(c(k))

    def apart(c):
        try:
            if not re.fullmatch("(19|20)[0-9]{2}", c(y)):
                return None
            if doy is not None:                                                  # 1 January is day 1
                if "." not in c(doy) and h is None or value(c, doy) >= 367:
                    return None
                t = _stamp(int(c(y)), 1, 1) + (value(c, doy) - 1) * 86400 + (0 if "." in c(doy) else value(c, h) * 3600 + value(c, mi) * 60)
                return math.floor(t + 0.5)
            if h is None:
                t, more = _stamp(int(c(y)), value(c, mo), value(c, d)), _of_day(c(hour))
                return None if t is None or more is None else t + more
            v, run = value(c, h), mi is None and re.fullmatch("[0-9]{3,4}", c(h))        # 0930 is one number
            return _stamp(int(c(y)), value(c, mo), value(c, d), *((v // 100, v % 100) if run else (v, value(c, mi))), value(c, s))
        except ArithmeticError:
            return None

    if y is not None and (doy is not None or None not in (mo, d) and (h is not None or hour is not None)):
        return ready([y, doy] if doy is not None else [y, mo, d, hour if h is None else h], apart)
    if y is None and None not in (mo, d):
        raise ValueError(f"This table has no column for the year. {TIMES}")
    elsewhere = next((n for n, w in zip(names, words) if w & TIME and ELSEWHERE.search(_apart(n))), None)
    if elsewhere:
        raise ValueError(f'The column "{elsewhere}" is not in UTC. {TIMES}')
    odd = next((i for i in fair if words[i] & TIME and first(i)), None)
    if odd is not None:
        n = next(n for n, c, _, _ in places if _cell(c, odd) == first(odd))
        raise ValueError(f'Line {n}: the time "{first(odd)}" is not clear. {TIMES}')
    raise ValueError(f"I find no column with the time in this table. {HOW}")


def _stamp(y, mo, d, h=0, mi=0, s=0):
    try:
        day = dt.datetime(int(y), int(mo), int(d), tzinfo=dt.timezone.utc)       # there is no 31 February
    except ValueError:
        return None
    return day.timestamp() + h * 3600 + mi * 60 + s if h <= 24 and mi < 60 and s <= 60 else None


def _moment(text, day):
    """A date: seconds since 1970, does it have a time of day, and a time zone? `day` says of 12/11/2026 whether the day stands first."""
    sound = lambda t, hour, zone: None if t is None else (math.floor(t + 0.5), hour, zone)
    m = re.fullmatch(r"((?:19[7-9]|20[0-9])[0-9])([0-9]{2})([0-9]{2})(?:[T ]?([0-9]{2})(?:([0-9]{2})([0-9]{2})?)?(?:\.[0-9]+)?Z?)?", text)
    run = m and sound(_stamp(*(int(v or 0) for v in m.groups())), m[4] is not None, text[-1] == "Z")         # 20261224, 202612241830
    if run:
        return run
    if re.fullmatch(r"[0-9]{9,10}(\.[0-9]+)?", text):                                         # seconds since 1970
        return sound(float(text), True, True)
    if re.fullmatch(r"[0-9]{12,13}", text):
        return sound(float(text) / 1000, True, True)
    month = lambda name: MONTHS.index(name[:3].lower()) + 1 if name[:3].lower() in MONTHS else 0
    if m := re.match(r"((?:19|20)[0-9]{2})[-/.]([0-9]{1,2})[-/.]([0-9]{1,2})(?![0-9])", text):
        date = m[1], m[2], m[3]
    elif m := re.match(r"([0-9]{1,2})[-/. ]([a-z]{3,9})\.?[-/. ,]+((?:19|20)[0-9]{2})(?![0-9])", text, re.I):
        date = m[3], month(m[2]), m[1]
    elif m := re.match(r"([a-z]{3,9})\.? ([0-9]{1,2}),? +((?:19|20)[0-9]{2})(?![0-9])", text, re.I):
        date = m[3], month(m[1]), m[2]
    elif m := re.match(r"([0-9]{1,2})([-/.])([0-9]{1,2})\2((?:19|20)[0-9]{2})(?![0-9])", text):
        date = (m[4], m[3], m[1]) if m[2] == "." or day else (m[4], m[1], m[3])              # 24.12.2026 has the day first everywhere
    else:
        return None
    rest = re.fullmatch(r"(?:[T ,]+([0-9]{1,2}:[0-9]{2}[^Z+-]*?))?\s*(Z|UTC|GMT|[-+][0-9]{2}(?::?[0-9]{2})?)?", text[m.end():], re.I)
    time, start = _of_day(rest[1]) if rest and rest[1] else 0, _stamp(*map(int, date))
    if not rest or time is None or start is None:
        return None
    zone = rest[2] or ""
    shift = int(zone[0] + "60") * (int(zone[1:3]) * 60 + int(zone[3:].replace(":", "") or 0)) if zone[:1] in ("+", "-") else 0
    return sound(start + time - shift, bool(rest[1]), bool(zone))


def _of_day(text):
    """Seconds since midnight of 18:30, 18:30:05.2, 6:30 PM or 1830."""
    m = re.fullmatch(r"([0-9]{1,2}):([0-9]{2})(?::([0-9]{2})(?:[.,][0-9]+)?)?\s*(?:([ap])\.?m\.?)?\s*(?:z|utc|gmt)?", text, re.I)
    m = m or re.fullmatch("([01][0-9]|2[0-3])([0-5][0-9])([0-5][0-9])?()", text)
    if not m:
        return None
    h, mi, s, half = int(m[1]), int(m[2]), int(m[3] or 0), (m[4] or "").lower()
    if h > (12 if half else 24) or mi > 59 or s > 60:
        return None
    return (h % 12 + 12 * (half == "p") if half else h) * 3600 + mi * 60 + s


def _day_first(cells):
    """Is 12/11/2026 the 12th of November? A number above 12 tells. In a short track the number that changes from day to day is the day."""
    dates = [m for m in (re.match(r"([0-9]{1,2})([-/])([0-9]{1,2})\2[0-9]{4}", c) for c in cells) if m]
    if not dates:
        return True
    a, b = ({int(m[k]) for m in dates} for k in (1, 3))
    if (max(a) > 12) != (max(b) > 12):
        return max(a) > 12
    if max(a) <= 12 and (len(a) > 2 and len(b) == 1 or len(b) > 2 and len(a) == 1):
        return len(a) > 2
    raise ValueError(f'The date "{dates[0].string}" can be read in two ways. Write dates like 2026-12-24.')


# --- whose line is it ------------------------------------------------------------------------


def _speaker(names, places):
    """The column with the name of the tracker, if there is one."""
    kinds, found = lambda i: len({_cell(c, i) for _, c, _, _ in places}), []
    for i, w in enumerate(map(_words, names)):
        if NAME & set(w) and not (NO_NAME | ODD) & set(w):
            plain = set(w) <= {"id", "name", "code", "ref"}
            if not (plain and len(places) > 2 and kinds(i) > len(places) * 0.9):             # a number that counts the lines is no name
                found.append(i)
    return max(found, key=kinds, default=None)
