"""What the site reads: one index, and a few small files per night. All of it is copied from the record."""

import datetime as dt
import gzip
import json
import re

import numpy as np

from . import adrift, follow, watch
from .config import CURRENT_LEADS, HORIZONS, KEEP_DAYS, WIND_HOURS
from .score import area90_km2, swept_km2
from .sources import SourceNotReady
from .validator import BASES, standing

TRACK_UNIT = 0.05              # km
WIND_UNIT = 0.3                # m/s, one byte per number
CURRENT_UNIT = 0.025
LAND = -128
GITHUB = re.compile(r"https://(?:raw\.githubusercontent|github)\.com/([A-Za-z0-9-]{1,39})/|https://([A-Za-z0-9-]{1,39})\.github\.io/")
BOX = re.compile(r"https://(?:box\.lastping\.org|lastping\.pages\.dev)/f/([a-z0-9-]{2,24})/[0-9a-f]{16}\.onnx")          # where the one-button miner puts its files, see box/README.md


def publish(record, sources=None, network=None, netuid=None, now=None, log=print, votes=None):
    """Bring everything the site needs up to date. Nights that did not change are left alone.

    `votes` is the table of the validators (voters.board). When it could not be read, the last one stays, it says itself from which block it is."""
    now = now or dt.datetime.now(dt.timezone.utc)
    page, oldest, at = board(record), (now - dt.timedelta(days=KEEP_DAYS)).date(), f"{now:%Y-%m-%dT%H:%M:%SZ}"
    best = page["best"] or BASES[-1]
    for row in page["nights"]:
        if not row["valid"]:
            row["known"] = []
            continue
        night, file = dt.date.fromisoformat(row["night"]), f"nights/{row['night']}/world.bin"
        answers = record.night(night)["answers"]
        row["shown"] = next(k for k in (best, *reversed(BASES)) if k in answers)
        row["known"] = _night(record, night, row["shown"])
        if sources is not None and night >= oldest and not record.has(file):
            try:
                record.save_bytes(file, world(night, sources))
            except SourceNotReady as e:
                log(f"{night}: no map of the whole world yet: {e}")
        row["world"] = record.has(file)
    try:                                                       # this part is a service on top of the exam and must never stop it
        silent = watch.look(record, sources, best, log) if sources is not None else watch.summary(record)
    except Exception as e:
        log(f"silent buoys: {type(e).__name__}: {e}")
        silent = watch.summary(record)
    try:
        loose = adrift.look(record, sources, best, at, log) if hasattr(sources, "loose") else adrift.summary(record)
    except Exception as e:
        log(f"buoys adrift: {type(e).__name__}: {e}")
        loose = adrift.summary(record)
    try:
        if follow.write(record, log):
            loose["watch"] = True
    except Exception as e:
        log(f"maps for other software: {type(e).__name__}: {e}")
    votes = votes or (record.read("index.json", {}).get("validators") if netuid is not None else None)
    page |= {"updated_at": at, "network": network, "netuid": netuid, "silent": silent, "adrift": loose, "validators": votes}
    record.write("index.json", page)
    try:
        if page["nights"]:
            record.save_bytes("status.svg", follow.picture(page).encode())
    except Exception as e:
        log(f"small picture: {type(e).__name__}: {e}")


def named(url):
    """What a file is called after its address: the GitHub account behind it, or the name that the owner of a one-button miner has chosen."""
    if found := GITHUB.match(url or ""):
        return {"name": f"{found[1] or found[2]} on GitHub"}
    found = BOX.fullmatch(url or "")
    return found and {"name": found[1], "about": "trained with the one-button miner, whose owner chose this name"}


def board(record):
    """What the page says about nights, files and payments. All of it follows from the record, so anybody can work it out again."""
    line, labels = standing(record), record.read("labels.json", {})
    nights, scores, rows, payments, owners = [], {}, [], record.lines("payments.jsonl"), {}
    for night in record.nights():
        note, found = record.night(night), record.read(f"nights/{night}/scores.json")
        if note:
            nights.append({"night": str(night), "valid": note["valid"], "cases": note.get("cases", 0), "note": note.get("note", ""),
                           "fingerprint": note.get("fingerprint"), "on_chain": note.get("on_chain"), "built_at": note.get("built_at"),
                           "files": len(note.get("answers", {}))})
        if found:
            scores[str(night)] = {k: [v["score"], *v["swept_km2"]] for k, v in found.items()}
    for e in sorted(record.entries(), key=lambda e: (not e.get("base"), e["block"], e["index"], e["key"])):
        v = line["verdicts"].get(e["key"], {})
        label = e["status"] == "ok" and named(e["url"]) or {}
        if label and owners.setdefault(label["name"].lower(), e["hotkey"]) != e["hotkey"]:       # only for the first who locked a file under this name
            label = {}
        rows.append({k: e.get(k) for k in ("key", "hotkey", "block", "locked_at", "sha256", "url", "note")}
                    | {"base": bool(e.get("base")), "status": v.get("status") or e["status"],
                       "days": v.get("days", []), "ratio": v.get("ratio"), "against": v.get("against"), "asks": v.get("asks"),
                       "why": v.get("note", ""), "share": line["shares"].get(e["key"], 0.0),
                       "label": label | (labels.get(e["key"]) or labels.get(e["hotkey"]) or {})})
    return {"replay": bool(record.read("start.json", {}).get("replay")), "nights": nights, "line": rows, "scores": scores,
            "best": line["best"], "window": line["window"], "burned": line["burned"], "reached": line["reached"],
            "last_payment": payments[-1] if payments else None}


def _night(record, night, show):
    """view.json: places, the shown file's maps, the truth. tracks.bin: hourly tracks, once. Returns how many places are known."""
    folder = record.root / f"nights/{night}"
    old = json.loads((folder / "view.json").read_bytes()) if (folder / "view.json").exists() else {}
    if not (folder / "tracks.bin").exists():
        record.save_bytes(f"nights/{night}/tracks.bin", gzip.compress(tracks(record.package(night)), 9, mtime=0))
    there = [h for h in HORIZONS if record.has(f"nights/{night}/truth-{h}.npz")]
    if old.get("shown") != show or [h for h, t in zip(HORIZONS, old["truth"]) if t is not None] != there:
        old = picture(record, night, show, there)
        record.save_bytes(f"nights/{night}/view.json", json.dumps(old, separators=(",", ":")).encode())
    return [sum(v is not None for v in t) if t else None for t in old["truth"]]


def tracks(package):
    """The way of every buoy, hour by hour, in steps of 50 m."""
    t = np.round(package.inputs["track"] / TRACK_UNIT).clip(-32767, 32767).astype("<i2")
    t[package.inputs["track_ok"] == 0] = -32768
    return t.tobytes()


def picture(record, night, show, horizons=HORIZONS):
    """What the page draws of one night: the last pings, the maps of one file, and the places where the buoys were heard again."""
    p, xy, maps = record.package(night), [], record.maps(night, show)
    for h in HORIZONS:
        t = record.arrays(f"nights/{night}/truth-{h}.npz")["xy"] if h in horizons else None
        xy.append(None if t is None else [[round(float(a), 2), round(float(b), 2)] if np.isfinite(a) else None for a, b in t])
    places = np.stack([np.array([v or [np.nan] * 2 for v in t]) if t else np.full((len(p), 2), np.nan) for t in xy], 1)
    area, found = area90_km2(maps), swept_km2(maps, places)
    maps = np.concatenate([np.round(maps[..., :1], 4), np.round(maps[..., 1:5], 2), np.round(maps[..., 5:], 4)], -1)
    n, k = len(p), maps.shape[2]
    ahead = [[i for i, t in enumerate(WIND_HOURS) if h - 24 <= t <= h] for h in HORIZONS]
    wind = np.stack([p.inputs["wind"][:, i].mean(1) for i in ahead], 1)
    return {"night": str(night), "shown": show, "ellipses": k, "code": p.code.tolist(), "start": p.start.astype(int).tolist(),
            "lat": np.round(p.lat, 4).tolist(), "lon": np.round(p.lon, 4).tolist(),
            "wind": [round(float(v), 1) for v in wind.ravel()], "maps": [round(float(v), 4) for v in maps.reshape(n, -1).ravel()], "truth": xy,
            "area90": [[round(float(v)) for v in a] for a in area.T],
            "swept": [[round(float(v), 1) if np.isfinite(v) else None for v in a] if t else None for a, t in zip(found.T, xy)]}


def world(night, sources, hours=(*WIND_HOURS, 78, 84, 90), max_age=2):    # a bit longer, for trackers that went silent during the day
    """The night's winds (every degree) and currents (as published) of the whole world in one small file.

    With it a browser can put the same questions to the same model, for any track, without sending the track anywhere.
    """
    parts, head = [], {"night": str(night), "layers": []}

    def add(name, values, unit, lat0, dlat, lon0, dlon, **more):
        v = np.where(np.isfinite(values), np.round(values / unit).clip(-127, 127), LAND).astype("i1")
        head["layers"].append({"name": name, "shape": list(v.shape), "unit": unit, "lat0": lat0, "dlat": dlat, "lon0": lon0,
                               "dlon": dlon, **more})
        parts.append(v.tobytes())

    places = np.meshgrid(np.arange(-90.0, 90.1, 1.0), np.arange(0.0, 360.0, 1.0), indexing="ij")
    wind = np.stack([np.moveaxis(sources.wind(night, h).at(*places), -1, 0) for h in hours])
    add("wind", wind, WIND_UNIT, -90.0, 1.0, 0.0, 1.0, hours=list(hours))
    for name, g in ("current", sources.current(night, CURRENT_LEADS[0], max_age)), ("satellite", sources.satellite(night, max_age)):
        add(name, g.values, CURRENT_UNIT, g.lat0, g.dlat, g.lon0, g.dlon)
    body = json.dumps(head, separators=(",", ":")).encode()
    body = len(body).to_bytes(4, "little") + body + b"".join(parts)
    return gzip.compress(body, 9, mtime=0)
