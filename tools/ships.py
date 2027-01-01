"""Ships that cannot steer: does a map made for small drifting buoys hold for them, and how much better is one that has seen ships?

    python tools/ships.py --practice --file mine.onnx                                   # ask a file about 96 ships, as often as you like
    python tools/ships.py --file examples/ship.onnx                                     # ask it about the ten ships of the exam, once, at the end
    python tools/ships.py --learn mine.onnx --file examples/more-nights.onnx            # learn from the 96 others, on top of a file for buoys

All three take seconds and download nothing: the questions with their winds, currents and answers are in docs/data/ship-questions.npz. A file is the same as
in the race for buoys, with the same inputs and the same kind of map. The ships reported "not under command" to the US coast stations. Every six hours of
such a drift is a question: this was its last ping, where will it be? A file is told nothing
that was not known then, with one exception: of NOAA's satellite maps only the last version is kept, corrected in the days after. No ship of the exam is among those to learn from.

    python tools/ships.py --collect docs/data/ships-2021-2024.csv docs/data/ships-2024.csv --cache ships      # the questions once more, from the public sources
"""

import argparse
import datetime as dt
import pathlib

import numpy as np
from adrift import Nearby, around, asked, where

from lastping import tables, watch
from lastping.config import HORIZONS, WIND_HOURS
from lastping.runner import predict
from lastping.score import area90_km2, loss, swept_km2
from lastping.sources import Grid, Reports, SourceNotReady, _dods, _get, midnight
from lastping.watch import LAND

ROOT = pathlib.Path(__file__).parents[1]
QUESTIONS, BUOYS = ROOT / "docs/data/ship-questions.npz", ROOT / "src/lastping/files/five-networks.onnx"
OLDER = "https://tds.hycom.org/thredds/dodsC/GLBy0.08/expt_93.0/uv3z.dods?"          # the ocean model before August 2024
NEWER = dt.datetime(2024, 8, 10, tzinfo=dt.timezone.utc)
INPUTS = ("track", "track_ok", "wind", "current", "current_ok", "satellite", "satellite_ok", "place")
MS = 3.6                                                            # 1 m/s in km per hour


# --- collecting the questions ---------------------------------------------------------------------------------------------

class Earlier(Nearby):
    """The same sources for the years before August 2024. The ocean model of then has twice as many rows, and the thinned grid is the same."""

    hours = None

    def _fetch_current(self, run, step):
        if midnight(run) >= NEWER:
            return super()._fetch_current(run, step)
        if step:
            raise SourceNotReady("nobody keeps old current forecasts")
        if Earlier.hours is None:
            Earlier.hours = _dods(_get(OLDER + "time", timeout=60), ">f8")
        b, parts = self.box, []
        want = (midnight(run) + dt.timedelta(hours=12) - dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)).total_seconds() / 3600
        i = int(np.argmin(np.abs(Earlier.hours - want)))
        if abs(Earlier.hours[i] - want) > 0.1:
            raise SourceNotReady(f"no archived current for {run}")
        for c in "uv":
            v = _dods(_get(f"{OLDER}water_{c}.water_{c}[{i}:1:{i}][0:1:0][{b.south * 6}:6:{b.north * 6}][{b.west * 6}:6:{b.east * 6}]", timeout=90), ">i4")
            v = v.reshape(b.north - b.south + 1, b.east - b.west + 1).astype("f4")
            whole = np.full((709, 750), np.nan, "f4")
            whole[b.south:b.north + 1, b.west:b.east + 1] = np.where(v <= -29999, np.nan, v * 0.001)
            parts.append(whole)
        return Grid(np.stack(parts), -80.0, 0.24, 0.0, 0.48, OLDER)


def open_sea(world, c):
    """Water at all four points of the ocean model around the place: 25 to 50 km from the coast. It keeps out harbour tugs with a wrong status."""
    g = world.current
    y, x = int((c["lat"] - g["lat0"]) // g["dlat"]), int(((c["lon"] - g["lon0"]) % 360) // g["dlon"])
    v = g["values"].reshape(2, *g["shape"][-2:])
    return bool((v[:, y:y + 2, [x, (x + 1) % v.shape[-1]]] != LAND).all())


def questions_of(table, cache):
    """Everything a file is told about each moment of each drift, and where the ship was later."""
    every, _ = tables.read(table)
    for code in np.unique(every.code):
        r = Reports(*(v[every.code == code] for v in (every.code, every.time, every.lat, every.lon)))
        source = around(r, cache / str(code))
        source.__class__ = Earlier
        cases, worlds, _ = asked(r, r.time[0], r.time[-1], {}, source)
        nights = {w.midnight: w for w in worlds.values()}
        for c in cases:
            world, truth = nights[c["time"] // 86400 * 86400], [where(r, c, h) for h in HORIZONS]
            if open_sea(world, c) and any(xy is not None for xy in truth):
                yield {**{k: v[0] for k, v in watch.questions(c, [world]).items()}, "truth": [[np.nan] * 2 if xy is None else xy for xy in truth],
                       "ship": str(code).split("-")[-2], "time": c["time"]}


def collect(lessons, exam, cache):
    """One table of questions. A ship of the second table gives no lessons, even if its own drifts there were too near the coast to be asked about."""
    asked_later = {str(c).split("-")[-2] for c in tables.read(exam)[0].code}
    exam = [{**q, "exam": True} for q in questions_of(exam, cache / "exam")]
    rows = [{**q, "exam": False} for q in questions_of(lessons, cache / "lessons") if q["ship"] not in asked_later] + exam
    return {k: np.array([q[k] for q in rows], "f4" if k in INPUTS or k == "truth" else None) for k in rows[0]}


def read(path=QUESTIONS, exam=True):
    with np.load(path) as d:
        pick = d["exam"] == exam
        return {k: d[k][pick] for k in d.files if k != "exam"}


# --- asking a file ----------------------------------------------------------------------------------------------------------

def maps_of(file, q):
    return predict(str(file), {k: q[k] for k in INPUTS}).maps.astype(float)


def middle(maps):
    w = maps[..., :1]
    return (w * maps[..., 1:3]).sum(-2) / w.sum(-2).clip(1e-9)


def last_day(track, ok):
    """Km per hour over the last day, from the report next to 24 hours ago."""
    hours = np.arange(track.shape[1])
    near = ok * np.exp(-5.0 * np.abs(hours - 24))
    return -(near[..., None] * track).sum(1) / (near * hours).sum(1, keepdims=True)


def each_ship(q, maps):
    """For every horizon and ship: typical miss in km, typical area searched until the ship is found, how often it was inside the 90% area, and the loss of the race."""
    truth = np.asarray(q["truth"], float)
    miss, sea, whole, lost = np.linalg.norm(middle(maps) - truth, axis=-1), swept_km2(maps, truth), area90_km2(maps), loss(maps, truth)
    out = []
    for j in range(len(HORIZONS)):
        known = np.isfinite(truth[:, j, 0])
        ships = {s: known & (q["ship"] == s) for s in np.unique(q["ship"][known])}
        out.append({s: (np.median(miss[i, j]), np.median(sea[i, j]), np.mean(sea[i, j] <= whole[i, j]), np.mean(lost[i, j]), int(i.sum())) for s, i in ships.items()})
    return out


def table(answers, bar):
    """Every ship counts once, so a long drift does not outweigh a short one. `answers` is {name: each_ship}. The last column is the measure of the race, against `bar`."""
    lines = ["| after | ships | questions | file | off by | inside its 90% area | better than the file for buoys |", "|--:|--:|--:|---|--:|--:|--:|"]
    for j, hours in enumerate(HORIZONS):
        for name, a in answers.items():
            v = np.array(list(a[j].values()))
            ratio = np.exp(np.mean([a[j][s][3] - bar[j][s][3] for s in a[j]])) - 1
            lines.append(f"| {hours} h | {len(v)} | {v[:, 4].sum():.0f} | {name} | {v[:, 0].mean():.1f} km | {v[:, 2].mean():.0%} | {'' if a is bar else f'{-ratio:.1%}'} |")
    return "\n".join(lines)


def simple(q):
    """What anybody would guess: it stayed, and it kept the speed of its last day. Only the middle counts, so there is no area."""
    day = last_day(q["track"], q["track_ok"])
    truth = np.asarray(q["truth"], float)
    lines = []
    for j, h in enumerate(HORIZONS):
        known = np.isfinite(truth[:, j, 0])
        typical = lambda guess: np.mean([np.median(np.linalg.norm(guess - truth[:, j], axis=-1)[known & (q["ship"] == s)]) for s in np.unique(q["ship"][known])])
        lines.append(f"{h} h: where it was {typical(np.zeros_like(day)):.1f} km off, the speed of its last day {typical(day * h):.1f} km")
    return "\n".join(lines)


# --- learning what a ship adds ------------------------------------------------------------------------------------------------

def layer():
    """A hull stands in the wind. For each of the three days: how far the coming wind and the wind of the last day move the map, and how much wider it must be."""
    import torch

    ahead = torch.tensor(WIND_HOURS)
    mean = lambda a, b: ((ahead >= a) & (ahead <= b)).float() / ((ahead >= a) & (ahead <= b)).sum()

    class Ship(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.coming, self.past, self.wider = (torch.nn.Parameter(torch.zeros(3, *more)) for more in ((2,), (2,), ()))
            self.register_buffer("ahead", torch.stack([mean(0, h) for h in HORIZONS]))
            self.register_buffer("before", mean(-24, 0))
            self.register_buffer("hours", torch.tensor([float(h) for h in HORIZONS]))

        def forward(self, maps, wind, place):
            side = torch.sign(place[:, :1])[..., None]                          # to the right of the wind in the north, to the left in the south
            shift = 0
            for k, w in ((self.coming, self.ahead @ wind), (self.past, (self.before @ wind)[:, None])):
                east, north = w[..., :1], w[..., 1:]
                along, aside = k[None, :, :1], k[None, :, 1:] * side
                shift = shift + torch.cat([east * along - north * aside, north * along + east * aside], -1)
            shift = shift * self.hours[:, None] * 0.03 * MS                     # the unit is 3% of the wind
            return torch.cat([maps[..., :1], maps[..., 1:3] + shift[:, :, None], maps[..., 3:5].clamp(min=1) * torch.exp(self.wider)[:, None, None], maps[..., 5:]], -1)

    return Ship()


def learn(q, maps, ridge=0.3):
    """Every ship has the same weight. The ridge pulls all shifts towards zero, which is the map for buoys as it stands."""
    import torch

    ship, t = layer().double(), lambda v: torch.tensor(np.asarray(v, float))
    m, wind, place, truth = t(maps), t(q["wind"]), t(q["place"]), t(q["truth"])
    known = torch.isfinite(truth[..., 0])
    weight = torch.zeros_like(truth[..., 0])
    for s in np.unique(q["ship"]):
        i = known & torch.tensor(q["ship"] == s)[:, None]
        weight += i / i.sum(0).clamp(min=1)
    truth = truth.nan_to_num()
    steps = torch.optim.LBFGS(ship.parameters(), max_iter=300, line_search_fn="strong_wolfe")

    def one():
        steps.zero_grad()
        w, e, n, a, b, turn = ship(m, wind, place).unbind(-1)
        x, y, c, s = truth[..., None, 0] - e, truth[..., None, 1] - n, torch.cos(turn), torch.sin(turn)
        far = ((x * c + y * s) / a) ** 2 + ((y * c - x * s) / b) ** 2
        lost = -torch.log((w / (2 * torch.pi * a * b) * (1 + far / 4) ** -3).sum(-1) + 1e-9)
        total = (lost * weight).sum() + ridge * ((ship.coming ** 2).sum() + (ship.past ** 2).sum())
        total.backward()
        return total

    steps.step(one)
    return ship.float().eval()


def put_on(ship, maps, q):
    import torch

    with torch.no_grad():
        return ship(*(torch.tensor(np.asarray(v, "f4")) for v in (maps, q["wind"], q["place"]))).numpy().astype(float)


def to_file(ship, base, out):
    """The file for buoys and the layer for ships in one ONNX file."""
    import logging

    import onnx
    import torch

    logging.getLogger("torch.onnx").setLevel(logging.ERROR)
    below = onnx.load(str(base))
    size = predict(str(base), {k: v[:1] for k, v in read().items() if k in INPUTS}).maps.shape[2]
    sample = (torch.rand(1, 3, size, 6), torch.rand(1, len(WIND_HOURS), 2), torch.rand(1, 3))
    top = torch.onnx.export(ship.eval(), sample, input_names=["buoy_maps", "its_wind", "its_place"], output_names=["maps"], opset_version=18, dynamo=True, verbose=False).model_proto
    graph, prefix = below.graph, "ship/"
    used = [*(i.name for i in graph.initializer), *(o for node in graph.node for o in node.output)]
    while any(n.startswith(prefix) for n in used):                              # a layer on top of a layer
        prefix = "again/" + prefix
    top = onnx.compose.add_prefix(top, prefix)
    given = {i.name for i in graph.input}                                       # a file need not use every input
    graph.input.extend(onnx.helper.make_tensor_value_info(n, onnx.TensorProto.FLOAT, shape) for n, shape in (("wind", [1, len(WIND_HOURS), 2]), ("place", [1, 3])) if n not in given)
    for node in graph.node:
        node.output[:] = [prefix + "buoy_maps" if o == "maps" else o for o in node.output]
    graph.node.extend([onnx.helper.make_node("Identity", [n], [f"{prefix}its_{n}"]) for n in ("wind", "place")])
    graph.node.extend(top.graph.node)
    graph.initializer.extend(top.graph.initializer)
    for node in graph.node:
        del node.metadata_props[:]
        node.doc_string = ""
        node.output[:] = ["maps" if o == prefix + "maps" else o for o in node.output]
    del below.metadata_props[:], graph.value_info[:]
    onnx.helper.set_model_props(below, {"note": "for ships that cannot steer, not for the race of buoys"})
    onnx.checker.check_model(below)
    pathlib.Path(out).write_bytes(below.SerializeToString())


def folds(ships, parts=10):
    """Whole ships, never half a ship in the lessons and half in the test."""
    names = np.unique(ships)
    np.random.default_rng(0).shuffle(names)
    return [np.isin(ships, names[i::parts]) for i in range(parts)]


def cut(q, pick):
    return {k: v[pick] for k, v in q.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", type=pathlib.Path, help="the file to ask, or the one for buoys to learn on top of")
    p.add_argument("--learn", type=pathlib.Path, metavar="OUT.onnx", help="learn what a ship adds, and write the new file here")
    p.add_argument("--collect", type=pathlib.Path, nargs=2, metavar=("LESSONS.csv", "EXAM.csv"), help="build the questions again from two tables of tracks")
    p.add_argument("--cache", type=pathlib.Path, default="cache", help="folder for the downloads of --collect")
    p.add_argument("--questions", type=pathlib.Path, default=QUESTIONS)
    p.add_argument("--practice", action="store_true", help="ask about the 96 ships to learn from, and leave the exam alone. It flatters a file that has learned from them")
    a = p.parse_args()
    if not a.file and (a.learn or not a.collect):
        p.error("give --file: the file to ask, or the one for buoys to learn on top of")
    if a.collect:
        np.savez_compressed(a.questions, **collect(*a.collect, a.cache))
    if not a.file:
        return
    file = a.file
    if a.learn:
        q = read(a.questions, exam=False)
        buoys, m = each_ship(q, maps_of(BUOYS, q)), maps_of(a.file, q)
        ready = np.zeros_like(m)
        for test in folds(q["ship"]):
            ready[test] = put_on(learn(cut(q, ~test), m[~test]), m[test], cut(q, test))
        print(f"The {len(np.unique(q['ship']))} ships to learn from, each answered by a layer that has not seen it:\n\n"
              + table({BUOYS.name: buoys, a.file.name: each_ship(q, m), a.learn.name: each_ship(q, ready)}, buoys) + f"\n\n{simple(q)}\n")
        ship = learn(q, m)
        to_file(ship, a.file, a.learn)
        for j, h in enumerate(HORIZONS):
            (c, c2), (b, b2) = (3 * k[j].detach().numpy() for k in (ship.coming, ship.past))
            print(f"{h} h: {c:.1f}% of the coming wind along it and {c2:.1f}% to its left, {b:.1f}% and {b2:.1f}% of the last day's wind, area wider by {ship.wider[j].exp():.2f} in each direction")
        print()
        file = a.learn
    if a.practice and a.learn:
        return
    exam = read(a.questions, exam=not a.practice)
    buoys = each_ship(exam, maps_of(BUOYS, exam))
    print(f"The {len(np.unique(exam['ship']))} ships {'to learn from' if a.practice else 'of the exam'}:\n\n" + table({BUOYS.name: buoys} | {file.name: each_ship(exam, maps_of(file, exam))}, buoys) + f"\n\n{simple(exam)}")


if __name__ == "__main__":
    main()
