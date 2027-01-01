"""Ships that cannot steer: does a map made for small drifting buoys hold for them, and what does the wind add?

    python tools/ships.py --tracks docs/data/ships-2024.csv --file src/lastping/files/five-networks.onnx --cache ships

The table holds drifts of ships that reported "not under command" to the US coast stations. Every six hours of a drift is a question: this was
its last ping, where will it be? Our files have never seen a ship. The ship rule adds what they cannot know: a hull stands in the wind. It has four
numbers, and for every ship they come from the other ships alone.
"""

import argparse
import json
import pathlib

import numpy as np
from adrift import around, asked, last_day, where

from lastping import tables
from lastping.config import HORIZONS
from lastping.sources import Reports
from lastping.watch import LAND, area, middle, searched

MS = 3.6                                                            # 1 m/s in km per hour
RULES = ("it stayed", "same speed as before", "our map", "ship rule")


def blown(world, c, a, b):
    """The mean wind between two hours, counted from the last ping, where the last ping was: km per hour, east and north."""
    hours = np.arange(a, b + 0.1, 3.0)
    return np.mean([world.wind_at(c["time"] + h * 3600, c["lat"], c["lon"]) for h in hours], 0) * MS


def open_sea(world, c):
    """Water at all four points of the ocean model around the place: 25 to 50 km from the coast. It keeps out harbour tugs with a wrong status."""
    g = world.current
    y, x = int((c["lat"] - g["lat0"]) // g["dlat"]), int(((c["lon"] - g["lon0"]) % 360) // g["dlon"])
    v = g["values"].reshape(2, *g["shape"][-2:])
    return bool((v[:, y:y + 2, [x, (x + 1) % v.shape[-1]]] != LAND).all())


def every_drift(table, cache):
    every, _ = tables.read(table)
    for code in np.unique(every.code):
        r = Reports(*(v[every.code == code] for v in (every.code, every.time, every.lat, every.lon)))
        yield r, r.time[0], r.time[-1], around(r, cache / str(code))


def rows_of(r, start, end, file, source, log=print):
    cases, worlds, maps = asked(r, start, end, {"ours": file}, source, log)
    nights = {w.midnight: w for w in worlds.values()}
    out = []
    for c, m in zip(cases, maps["ours"]):
        world, day = nights[c["time"] // 86400 * 86400], last_day(c)
        if not open_sea(world, c):
            continue
        for j, hours in enumerate(HORIZONS):
            xy = where(r, c, hours)
            if xy is not None and day is not None:
                one = np.asarray(m[j], float)
                change = (blown(world, c, 0, hours) - blown(world, c, -24, 0)) * hours
                out.append({"ship": str(c["code"]).split("-")[0], "time": c["time"], "hours": hours, "at": xy.tolist(), "speed": (-day * hours).tolist(),
                            "ours": middle(one).tolist(), "change": change.tolist(), "map": one.tolist()})
    return out


def terms(x):
    """Both directions of one answer as a sum of four numbers times these."""
    e, n = x["change"]
    return np.array([[x["speed"][0], x["ours"][0], e, -n], [x["speed"][1], x["ours"][1], n, e]]) / x["hours"]


def learn(rows):
    """Least squares on the speed of the drift, every ship with the same weight."""
    ships = [x["ship"] for x in rows]
    w = np.repeat([ships.count(s) ** -0.5 for s in ships], 2)
    a, b = np.concatenate([terms(x) for x in rows]), np.concatenate([np.array(x["at"]) / x["hours"] for x in rows])
    return np.linalg.lstsq(a * w[:, None], b * w, rcond=None)[0]


def answer(rows):
    """Put the miss of every rule in every row. No ship helps to answer its own questions."""
    for ship in sorted({x["ship"] for x in rows}):
        rest = [x for x in rows if x["ship"] != ship]
        k = learn(rest)
        for x in (x for x in rows if x["ship"] == ship):
            at, one = np.array(x["at"]), np.array(x["map"])
            says = {"it stayed": np.zeros(2), "same speed as before": np.array(x["speed"]), "our map": np.array(x["ours"]), "ship rule": terms(x) @ k * x["hours"]}
            x["miss"] = {n: float(np.hypot(*(v - at))) for n, v in says.items()}
            x["searched"], x["inside"] = searched(one, at), bool(searched(one, at) <= area(one))
    return rows


def table(rows):
    """Mean of the ships' own medians, so that a long drift does not outweigh a short one."""
    lines = ["| after | ships | questions | " + " | ".join(RULES) + " | our map, inside its 90% area |", "|--:|--:|--:|" + "--:|" * (len(RULES) + 1)]
    for hours in HORIZONS:
        ships = {}
        for x in rows:
            if x["hours"] == hours:
                ships.setdefault(x["ship"], []).append(x)
        if ships:
            miss = [f"{np.mean([np.median([x['miss'][n] for x in r]) for r in ships.values()]):.1f} km" for n in RULES]
            lines.append(f"| {hours} h | {len(ships)} | {sum(map(len, ships.values()))} | " + " | ".join(miss) + f" | {np.mean([np.mean([x['inside'] for x in r]) for r in ships.values()]):.0%} |")
    return "\n".join(lines)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--tracks", type=pathlib.Path, required=True, metavar="TABLE.csv")
    a.add_argument("--file", required=True)
    a.add_argument("--cache", type=pathlib.Path, default="cache", help="folder for downloads")
    a.add_argument("--rows", type=pathlib.Path, help="keep the questions and answers in this JSON file, and read them from there the next time")
    a = a.parse_args()
    if a.rows and a.rows.exists():
        rows = json.loads(a.rows.read_text())
    else:
        a.cache.mkdir(parents=True, exist_ok=True)
        rows = [x for r, start, end, source in every_drift(a.tracks, a.cache) for x in rows_of(r, start, end, a.file, source)]
        if a.rows:
            a.rows.write_text(json.dumps(rows))
    print(table(answer(rows)))
    print("\nsame speed, our map, wind straight on, wind to the left:", np.round(learn(rows), 3).tolist())


if __name__ == "__main__":
    main()
