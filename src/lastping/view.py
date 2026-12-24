"""What the site reads: one index, and a few small files per night. All of it is copied from the record."""

import datetime as dt
import gzip
import json

import numpy as np

from . import adrift, watch
from .config import CURRENT_LEADS, HORIZONS, KEEP_DAYS, WIND_HOURS
from .line import in_order
from .package import OK
from .score import area90_km2, swept_km2
from .validator import BASES, standing

TRACK_UNIT = 0.05              # km
WIND_UNIT = 0.3                # m/s, one byte per number
CURRENT_UNIT = 0.025
LAND = -128


def publish(record, sources=None, network=None, netuid=None, now=None, log=print):
    """Bring everything the site needs up to date. Nights that did not change are left alone."""
    now = now or dt.datetime.now(dt.timezone.utc)
    line, oldest = standing(record), (now - dt.timedelta(days=KEEP_DAYS)).date()
    nights = []
    for night in record.nights():
        note = record.night(night)
        if not note:
            continue
        row = {"night": str(night), "valid": note["valid"], "cases": note.get("cases", 0), "note": note.get("note", ""),
               "fingerprint": note.get("fingerprint"), "on_chain": note.get("on_chain"), "built_at": note.get("built_at"),
               "known": [], "files": len(note.get("answers", {}))}
        if note["valid"]:
            show = next(k for k in (line["best"], *reversed(BASES)) if k in note["answers"])
            row["shown"] = show
            row["known"] = _night(record, night, note, show)
            if sources is not None and night >= oldest and not (record.root / f"nights/{night}/world.bin").exists():
                record.save_bytes(f"nights/{night}/world.bin", world(night, sources))
            row["world"] = (record.root / f"nights/{night}/world.bin").exists()
        nights.append(row)
    labels = record.read("labels.json", {})
    scores = {str(n): {k: [v["score"], *v["swept_km2"]] for k, v in record.read(f"nights/{n}/scores.json").items()}
              for n in record.nights() if record.has(f"nights/{n}/scores.json")}
    rows, entries = [], record.entries()
    on_line = {e.key for e in in_order(record.on_the_line())}
    for e in sorted(entries, key=lambda e: (not e.get("base"), e["block"], e["index"], e["key"])):
        v = line["verdicts"].get(e["key"], {})
        rows.append({k: e.get(k) for k in ("key", "hotkey", "block", "locked_at", "sha256", "url", "note")}
                    | {"base": bool(e.get("base")), "status": v.get("status") if e["key"] in on_line else e["status"],
                       "days": v.get("days", []), "ratio": v.get("ratio"), "against": v.get("against"),
                       "why": v.get("note", ""), "share": line["shares"].get(e["key"], 0.0),
                       "label": labels.get(e["key"]) or labels.get(e["hotkey"]) or {}})
    try:                                                       # this part is a service on top of the exam and must never stop it
        silent = watch.look(record, sources, line["best"] or BASES[-1], log) if sources is not None else watch.summary(record)
    except Exception as e:
        log(f"silent buoys: {type(e).__name__}: {e}")
        silent = watch.summary(record)
    try:
        loose = adrift.look(record, sources, line["best"] or BASES[-1], log) if hasattr(sources, "loose") else adrift.summary(record)
    except Exception as e:
        log(f"buoys adrift: {type(e).__name__}: {e}")
        loose = adrift.summary(record)
    start = record.read("start.json", {})
    payments = record.lines("payments.jsonl")
    record.write("index.json", {
        "updated_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "replay": bool(start.get("replay")),
        "network": network, "netuid": netuid, "nights": nights, "line": rows, "best": line["best"], "window": line["window"],
        "burned": line["burned"], "reached": line["reached"], "scores": scores, "last_payment": payments[-1] if payments else None, "silent": silent, "adrift": loose})


def _night(record, night, note, show):
    """view.json: places, the shown file's maps, the truth. tracks.bin: hourly tracks, once."""
    folder = record.root / f"nights/{night}"
    old = json.loads((folder / "view.json").read_bytes()) if (folder / "view.json").exists() else {}
    if not (folder / "tracks.bin").exists():
        q = record.package(night)
        t = np.round(q.inputs["track"] / TRACK_UNIT).clip(-32767, 32767).astype("<i2")
        t[q.inputs["track_ok"] == 0] = -32768
        record.save_bytes(f"nights/{night}/tracks.bin", gzip.compress(t.tobytes(), 9, mtime=0))
    if old.get("shown") == show and [t is not None for t in old["truth"]] == [record.has(f"nights/{night}/truth-{h}.npz") for h in HORIZONS]:
        return [sum(v is not None for v in t) if t else None for t in old["truth"]]
    p, xy, known = record.package(night), [], []
    for h in HORIZONS:
        name = f"nights/{night}/truth-{h}.npz"
        t = record.arrays(name) if record.has(name) else None
        known.append(int((t["reason"] == OK).sum()) if t else None)
        xy.append([[round(float(a), 2), round(float(b), 2)] if np.isfinite(a) else None for a, b in t["xy"]] if t else None)
    maps = record.maps(night, show)
    places = np.stack([np.array([v or [np.nan] * 2 for v in t]) if t else np.full((len(p), 2), np.nan) for t in xy], 1)
    area, found = area90_km2(maps), swept_km2(maps, places)
    maps = np.concatenate([np.round(maps[..., :1], 4), np.round(maps[..., 1:5], 2), np.round(maps[..., 5:], 4)], -1)
    n, k = len(p), maps.shape[2]
    ahead = [[i for i, t in enumerate(WIND_HOURS) if h - 24 <= t <= h] for h in HORIZONS]
    wind = np.stack([p.inputs["wind"][:, i].mean(1) for i in ahead], 1)
    view = {"night": str(night), "shown": show, "ellipses": k, "code": p.code.tolist(), "start": p.start.astype(int).tolist(),
            "lat": np.round(p.lat, 4).tolist(), "lon": np.round(p.lon, 4).tolist(),
            "wind": [round(float(v), 1) for v in wind.ravel()], "maps": [round(float(v), 4) for v in maps.reshape(n, -1).ravel()], "truth": xy,
            "area90": [[round(float(v)) for v in a] for a in area.T],
            "swept": [[round(float(v), 1) if np.isfinite(v) else None for v in a] if t else None for a, t in zip(found.T, xy)]}
    record.save_bytes(f"nights/{night}/view.json", json.dumps(view, separators=(",", ":")).encode())
    return known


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
