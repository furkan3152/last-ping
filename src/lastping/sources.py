"""The public data behind every question: buoys, ocean currents, winds.

Everything is downloaded once, kept in a cache folder as small grids, and
only ever describes the sea before the night in question, or was forecast
before it.
"""

import csv
import dataclasses
import datetime as dt
import gzip
import hashlib
import http.client
import io
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

from .config import CURRENT_LEADS, MIN_CASES

UTC = dt.timezone.utc
AGENT = {"User-Agent": "lastping"}
OSMC = "https://osmc.noaa.gov/erddap/tabledap/OSMC_30day.csv"                 # the last weeks: what every exam reads
OSMC_YEARS = "https://osmc.noaa.gov/erddap/tabledap/OSMC_flattened.csv"       # the same rows, years back: for lessons and late checks
SHORT_LIST = dt.timedelta(days=25)
LAST_CALL = dt.timedelta(hours=18)                                            # after midnight: the last pass of the job that can still ask the question
COVERED = 0.8                  # so many of the buoys heard just before midnight must be there just after it as well. On normal nights it is 0.94 to 1.0
AOML = "https://cwcgom.aoml.noaa.gov/erddap/griddap/miamicurrents.nc"
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
HYCOM_RUN = "https://ncss.hycom.org/thredds/ncss/FMRC_ESPC-D-V02_{c}3z/runs/FMRC_ESPC-D-V02_{c}3z_RUN_{run}T12:00:00Z"
HYCOM_PAST = "https://tds.hycom.org/thredds/dodsC/ESPC-D-V02/{c}3z/{year}"


class SourceNotReady(RuntimeError):
    """The server does not have this data (yet). Try again later."""


def whole(r, seconds, most=1 << 28):
    """The time limit of a connection starts again with every byte. This one does not, and it counts the bytes too."""
    end, parts, size = time.monotonic() + seconds, [], 0
    while part := r.read1(1 << 20):
        parts.append(part)
        size += len(part)
        if time.monotonic() > end:
            raise TimeoutError("too slow")
        if size > most:
            raise OSError("too large")
    if getattr(r, "length", None):
        raise http.client.IncompleteRead(b"", r.length)
    return b"".join(parts)


def _get(url, headers=None, timeout=60, tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={**AGENT, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return whole(r, 5 * timeout)
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404):
                raise SourceNotReady(f"{e.code} {url}") from e
            last = e
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
            last = e
        if attempt + 1 < tries:
            time.sleep(2 * (attempt + 1))
    raise SourceNotReady(f"{'too slow' if str(last) == 'too slow' else type(last).__name__} {url}") from last


# --- grids ------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Grid:
    """Two components (east, north) in m/s on a regular grid. NaN on land."""

    values: np.ndarray
    lat0: float
    dlat: float
    lon0: float
    dlon: float
    url: str = ""
    sha256: str = ""

    def at(self, lat, lon):
        """Bilinear values at the points. NaN where most of the corners are land."""
        lat, lon = np.broadcast_arrays(np.asarray(lat, float), np.asarray(lon, float))
        ny, nx = self.values.shape[1:]
        y = (lat - self.lat0) / self.dlat
        x = ((lon - self.lon0) % 360.0) / self.dlon
        ring = abs(nx * self.dlon - 360.0) < 1e-3
        y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
        total = np.zeros((2,) + lat.shape)
        weight = np.zeros(lat.shape)
        for j in (0, 1):
            for i in (0, 1):
                yy, xx = y0 + j, x0 + i
                inside = (yy >= 0) & (yy < ny)
                if ring:
                    xx = xx % nx
                else:
                    inside &= xx < nx
                v = self.values[:, np.clip(yy, 0, ny - 1), np.clip(xx, 0, nx - 1)]
                w = (1 - np.abs(y - (y0 + j))) * (1 - np.abs(x - (x0 + i)))
                ok = inside & np.isfinite(v).all(0)
                total += np.where(ok, v, 0.0) * w
                weight += ok * w
        out = np.where(weight > 0.3, total / np.maximum(weight, 1e-6), np.nan)
        return np.moveaxis(out, 0, -1).astype("f4")


def _save_grid(path, grid, unit):
    """Whole numbers of `unit` m/s: small files, the same bytes everywhere."""
    v = np.where(np.isfinite(grid.values), np.round(grid.values / unit), -32768)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part.npz")
    np.savez_compressed(tmp, v=v.astype("i2"), unit=unit, axes=[grid.lat0, grid.dlat, grid.lon0, grid.dlon],
                        url=grid.url, sha256=grid.sha256)
    os.replace(tmp, path)


def _load_grid(path):
    with np.load(path) as z:
        v = z["v"].astype("f4")
        v = np.where(v == -32768, np.nan, v * float(z["unit"])).astype("f4")
        return Grid(v, *[float(a) for a in z["axes"]], str(z["url"]), str(z["sha256"]))


# --- buoy reports -------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Reports:
    """Position reports sorted by buoy, then time (seconds since 1970, UTC)."""

    code: np.ndarray
    time: np.ndarray
    lat: np.ndarray
    lon: np.ndarray

    @staticmethod
    def join(parts):
        cat = [np.concatenate([getattr(p, f.name) for p in parts]) for f in dataclasses.fields(Reports)]
        order = np.lexsort((cat[1], cat[0]))
        return Reports(*[c[order] for c in cat])


def midnight(night):
    return dt.datetime.combine(night, dt.time(), UTC)


def _window(night):
    """One night's file holds the 24 hours that end one hour after its midnight."""
    end = midnight(night) + dt.timedelta(hours=1)
    return end - dt.timedelta(days=1), end


def parse_reports(body, night):
    start, end = [t.timestamp() for t in _window(night)]
    rows = []
    for x in csv.reader(io.StringIO(body.decode())):
        try:
            t = dt.datetime.strptime(x[1], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).timestamp()
            lat, lon = float(x[2]), float(x[3])
        except (ValueError, IndexError):
            continue
        if x[0] and start < t <= end and abs(lat) <= 90 and abs(lon) <= 360 and lat == lat and lon == lon:
            rows.append((x[0], t, lat, (lon + 180) % 360 - 180 if abs(lon) > 180 else lon))
    rows = sorted(set(rows))
    cols = list(zip(*rows)) if rows else [(), (), (), ()]
    return Reports(np.array(cols[0], "U16"), *[np.array(c, float) for c in cols[1:]])


def dump_reports(r):
    out = io.StringIO()
    out.write("platform_code,time,latitude,longitude\n")
    for c, t, a, o in zip(r.code, r.time, r.lat, r.lon):
        out.write(f"{c},{dt.datetime.fromtimestamp(t, UTC):%Y-%m-%dT%H:%M:%SZ},{a:.5f},{o:.5f}\n")
    return out.getvalue().encode()


# --- which forecast ------------------------------------------------------------------


def wind_run(night, hour):
    """The 18:00 run published before the day of `midnight + hour`, and its forecast step."""
    valid = midnight(night) + dt.timedelta(hours=hour)
    day = min(valid.date(), night)
    step = 6 + int((valid - midnight(day)).total_seconds() // 3600)
    return day - dt.timedelta(days=1), step


def heard(r, night):
    """How many buoys have reported in the last hour before a midnight, and how many in the first one after it."""
    t0 = midnight(night).timestamp()
    return [len(set(r.code[k])) for k in ((r.time >= t0 - 3600) & (r.time <= t0), (r.time > t0) & (r.time <= t0 + 3600))]


def copies(night):
    """What a record keeps of the sources of one night, because their owners delete or correct it. NOAA never changes its winds."""
    day = night - dt.timedelta(days=2)
    return ([f"reports/{night - dt.timedelta(days=k)}.csv.gz" for k in range(6)] + [f"satellite/{day:%Y%m%d}.npz"]
            + [f"current/{day:%Y%m%d}12_{36 + h:03d}.npz" for h in CURRENT_LEADS])


def _read(fetch):
    """A maintenance page, half a file, an unknown format: whatever cannot be read is not there yet."""
    try:
        return fetch()
    except (SourceNotReady, ImportError):
        raise
    except Exception as e:
        raise SourceNotReady(f"cannot read what the server sent ({type(e).__name__}: {e})"[:300]) from e


class Sources:
    """Downloads with a cache. `offline=True` reads the cache only. `have` may bring a file into the cache first."""

    def __init__(self, cache, offline=False, have=None, clock=lambda: dt.datetime.now(UTC)):
        self.cache = pathlib.Path(cache)
        self.offline = offline
        self.have = have or (lambda name: (self.cache / name).exists())
        self.clock = clock

    def _grid(self, name, unit, fetch):
        path = self.cache / (name + ".npz")
        if not self.have(name + ".npz"):
            if self.offline:
                raise SourceNotReady(f"not in the cache: {name}")
            _save_grid(path, _read(fetch), unit)
        return _load_grid(path)

    # winds: NOAA GFS, 10 m above the sea, kept every half degree
    def wind(self, night, hour):
        run, step = wind_run(night, hour)
        return self._grid(f"wind/{run:%Y%m%d}18_{step:03d}", 0.01, lambda: self._fetch_wind(run, step))

    @staticmethod
    def _fetch_wind(run, step):
        import eccodes

        url = f"{GFS}/gfs.{run:%Y%m%d}/18/atmos/gfs.t18z.pgrb2.0p25.f{step:03d}"
        index = _get(url + ".idx").decode().splitlines()
        start = [int(line.split(":")[1]) for line in index] + [""]
        parts, digest = [], hashlib.sha256()
        for name in ("UGRD", "VGRD"):
            i = next(k for k, line in enumerate(index) if f":{name}:10 m above ground:" in line)
            last = start[i + 1] - 1 if start[i + 1] != "" else ""
            body = _get(url, {"Range": f"bytes={start[i]}-{last}"})
            digest.update(body)
            g = eccodes.codes_new_from_message(body)
            parts.append(eccodes.codes_get_values(g).reshape(721, 1440)[::2, ::2])
            eccodes.codes_release(g)
        return Grid(np.stack(parts).astype("f4"), 90.0, -0.5, 0.0, 0.5, url, digest.hexdigest())

    # satellite currents: NOAA AOML, day -2, one day older ones only if allowed
    def satellite(self, night, max_age=2):
        for age in range(2, max_age + 1):
            day = night - dt.timedelta(days=age)
            try:
                return self._grid(f"satellite/{day:%Y%m%d}", 0.001, lambda: self._fetch_satellite(day))
            except SourceNotReady as e:
                last = e
        raise last

    @staticmethod
    def _fetch_satellite(day):
        import netCDF4

        t = f"[({day:%Y-%m-%d}T00:00:00Z)][][]"
        url = f"{AOML}?u_current{t},v_current{t}"
        body = _get(urllib.parse.quote(url, safe=":/?=,()"), timeout=90)
        with netCDF4.Dataset("satellite", memory=body) as n:
            v = np.stack([np.ma.filled(n[k][0], np.nan) for k in ("u_current", "v_current")])
            la, lo = n["latitude"][:], n["longitude"][:]
        if max(abs(la[1] - la[0] - 0.2), abs(lo[1] - lo[0] - 0.2)) > 1e-3:
            raise SourceNotReady(f"a satellite map of another shape: {v.shape[1:]}")
        return Grid(v.astype("f4"), float(la[0]), 0.2, float(lo[0]), 0.2, url, hashlib.sha256(body).hexdigest())

    # ocean model currents: HYCOM ESPC-D-V02, surface, every sixth grid point
    def current(self, night, lead, max_age=2):
        """Surface current at `midnight + lead` hours from the run of day -2 (or older, if allowed)."""
        assert lead in CURRENT_LEADS
        valid = midnight(night) + dt.timedelta(hours=lead)
        last = None
        for age in range(2, max_age + 1):
            run = night - dt.timedelta(days=age)
            step = int((valid - midnight(run)).total_seconds() // 3600) - 12
            if step < 0:
                continue
            try:
                return self._grid(f"current/{run:%Y%m%d}12_{step:03d}", 0.001, lambda: self._fetch_current(run, step))
            except SourceNotReady as e:
                last = e
        raise last

    @staticmethod
    def _fetch_current(run, step):
        import netCDF4

        valid = midnight(run) + dt.timedelta(hours=12 + step)
        parts, digest, urls = [], hashlib.sha256(), []
        for c in "uv":
            url = (HYCOM_RUN.format(c=c, run=run) + f"?var=water_{c}&disableLLSubset=on&disableProjSubset=on"
                   f"&horizStride=6&time={valid:%Y-%m-%dT%H:%M:%SZ}&vertCoord=0&accept=netcdf4")
            try:
                body = _get(url, timeout=45, tries=2)
                with netCDF4.Dataset("current", memory=body) as n:
                    v = np.ma.filled(n[f"water_{c}"][0, 0].astype("f4"), np.nan)
                if v.shape != (709, 750):
                    raise SourceNotReady(f"a current map of another shape: {v.shape}")
            except SourceNotReady:
                if step:
                    raise
                body, v, url = _past_current(c, valid)     # old runs are deleted, their first hour is archived
            digest.update(body)
            urls.append(url)
            parts.append(np.where(np.abs(v) > 20, np.nan, v))
        return Grid(np.stack(parts), -80.0, 0.24, 0.0, 0.48, " ".join(urls), digest.hexdigest())

    # buoys: NOAA OSMC, everything that calls itself a drifting buoy
    def reports(self, night):
        name = f"reports/{night:%Y-%m-%d}.csv.gz"
        path = self.cache / name
        if self.have(name):
            return parse_reports(gzip.decompress(path.read_bytes()), night)
        if self.offline:
            raise SourceNotReady(f"not in the cache: {path.name}")
        start, end = _window(night)
        stamp = "%Y-%m-%dT%H:%M:%SZ"
        url = (f"{OSMC if self.clock() - midnight(night) < SHORT_LIST else OSMC_YEARS}?platform_code,time,latitude,longitude"
               f"&platform_type=~%22DRIFTING.*%22&time%3E{start:{stamp}}&time%3C={end:{stamp}}")
        r = _read(lambda: parse_reports(_get(url, timeout=120), night))
        (before, after), age = heard(r, night), self.clock() - midnight(night)
        last_call = age > LAST_CALL                                     # many buoys on one side of midnight: by now that is a hole in the list, not a late list
        enough = before >= 1 if age > dt.timedelta(days=1) else max(before, after * last_call) >= MIN_CASES         # what is missing after a day never comes
        if not enough:
            raise SourceNotReady(f"only {before} buoys have reported the last hour before {night}")
        if after < COVERED * before and not last_call:                  # the list grows in large steps, read too early it holds places that are hours old
            raise SourceNotReady(f"NOAA's list does not cover the night yet: {before} buoys before midnight, {after} after it")
        body = dump_reports(r)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(gzip.compress(body, 9, mtime=0))
        os.replace(tmp, path)
        return parse_reports(body, night)                               # exactly what everybody else will read

    def track_reports(self, night, days=6):
        """The nights needed to rebuild the last five days before `night`."""
        return Reports.join([self.reports(night - dt.timedelta(days=k)) for k in range(days)])


    # anchored buoys that broke loose: the list of the US buoy centre and the places it publishes. Always read anew
    def loose(self):
        from . import adrift

        text = _get(adrift.LIST, timeout=60).decode("utf-8", "replace")
        if "STATION_ID" not in text[:200]:                                 # another page in its place would mean that every buoy was recovered
            raise SourceNotReady("the list of the US buoy centre cannot be read now")
        for buoy in adrift.listed(text):
            try:
                seen = adrift.places(_get(adrift.PLACES.format(buoy["page"]), timeout=30, tries=2).decode("utf-8", "replace"))
            except (SourceNotReady, urllib.error.URLError, ValueError):
                seen = []                                                  # its page is gone or broken, but it is still on the list
            yield buoy, seen


def _past_current(c, valid):
    """The archive of first hours, read in the plain binary form of the server."""
    base = HYCOM_PAST.format(c=c, year=valid.year) + ".dods?"
    t = _dods(_get(base + "time", timeout=45), ">f8")
    want = (valid - dt.datetime(2000, 1, 1, tzinfo=UTC)).total_seconds() / 3600
    i = int(np.argmin(np.abs(t - want)))
    if abs(t[i] - want) > 0.1:
        raise SourceNotReady(f"no archived current for {valid}")
    url = base + f"water_{c}.water_{c}[{i}:1:{i}][0:1:0][0:6:4250][0:6:4499]"
    body = _get(url, timeout=60)
    v = _dods(body, ">i4").reshape(709, 750).astype("f4")
    return body, np.where(v <= -29999, np.nan, v * 0.001), url


def _dods(body, kind):
    i = body.index(b"\nData:\n") + 7
    n = int.from_bytes(body[i:i + 4], "big")
    return np.frombuffer(body, kind, n, i + 8)
