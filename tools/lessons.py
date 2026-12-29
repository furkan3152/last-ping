"""Make the lessons of the one-button miner: past nights as the numbers that its networks look at, and the file they end up in.

    python tools/lessons.py OUT --record RECORD NIGHTS.npz … [--until 2026-11-21]
    python tools/lessons.py OUT --older NIGHTS.npz …         more nights for those who want them, beside lessons that are there already

The features are the kit's own with Slab of src/lastping/kit/sea.py, and eleven more: where on the globe the question is, and which season it has. A file is never
told the date, so the season is written into it when it is finished. All this is worked out here once, so a browser only has to train. OUT gets
    index.json          what is in the parts, and the marks of the file to beat
    line.gz             the best straight line from the numbers to the true places, for networks that only learn what it leaves open
    <first>_<last>.gz   nights: every column of numbers in small steps, then the true places, the ages and the nights
    yard.gz             the loss of our strong formula on the nights of the home exam, which limits what one question can do
    turn.gz             how the kit turned each question of the last exam night, to draw the answers of a network on a chart
    file.gz             the file of a miner with all weights at zero. index.json says where they go
"""

import argparse
import gzip
import hashlib
import json
import multiprocessing
import os
import pathlib
import sys

import numpy as np
import torch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lastping.cli import EXAM_NIGHTS, _home_exam  # noqa: E402
from lastping.kit.dataset import Dataset  # noqa: E402
from lastping.kit.button import FAR, MEMBERS, MORE, PAIRS, SIZES, Team, globe, season, to_file, with_ours  # noqa: E402
from lastping.kit.net import aim, full_view  # noqa: E402
from lastping.kit.train import features  # noqa: E402
from lastping.runner import predict  # noqa: E402
from lastping.score import loss  # noqa: E402
from lastping.validator import BASE_FILES, YARDSTICK, grade  # noqa: E402

STEPS = 63                     # on each side of the middle
CHOICE = 15                    # nights before the home exam, on which a miner chooses its team
PULL = 0.03                    # keeps the straight line small, or the coarse steps of the numbers would shake it
PART = 11                      # nights in one part, about 4 MB


def some_nights(job):
    torch.set_num_threads(1)
    inputs, xy, night = job
    f = features(True, inputs, with_ours(), size=256)
    more = globe(torch.from_numpy(np.asarray(inputs["place"], "f4")), f["u"], torch.from_numpy(season(night))[:, None])
    return {"x": torch.cat([full_view(f), more], 1).numpy(), "y": aim(torch.from_numpy(np.asarray(xy, "f4")), f).numpy().reshape(-1, 6), "age": inputs["place"][:, 2], "night": night}


def jobs(files):
    for f in files:
        d = Dataset.load(f)
        nights = np.unique(d.night)
        for some in np.array_split(nights, max(1, round(len(nights) / PART))):
            q = d.pick(np.isin(d.night, some))
            yield q.inputs, q.xy, q.night


def empty_file(mean, scale):
    """The file with zeros for weights, and where each of them starts. They stand there in 16 bits, a node makes 32 of them."""
    import onnx

    m = onnx.load_from_string(to_file(Team(mean, scale, lines=True)))
    names = [f"{kind}.{i}" for i in range(len(SIZES) + 1) for kind in ("weights", "shifts")] + ["lines", "season"]
    for name in names:
        t = next(t for t in m.graph.initializer if t.name == name + ".16")
        t.raw_data = bytes(len(t.raw_data))
    body, places = m.SerializeToString(), []
    for name in names:                           # find each piece by filling it with numbers that stand nowhere else
        t = next(t for t in m.graph.initializer if t.name == name + ".16")
        sign = hashlib.sha256(name.encode()).digest()
        t.raw_data, zero = (sign * (len(t.raw_data) // 32 + 1))[:len(t.raw_data)], t.raw_data
        at = m.SerializeToString().index(t.raw_data)
        assert body[at:at + len(zero)] == zero
        places.append({"name": name, "at": at, "shape": list(t.dims)})
        t.raw_data = zero
    return body, places


def write(out, name, body):
    packed = gzip.compress(body, 9, mtime=0)
    name = f"{name}-{hashlib.sha256(packed).hexdigest()[:8]}.gz"          # a new content has a new name, so no old copy is ever taken for it
    (out / name).write_bytes(packed)
    return {"name": name, "bytes": len(packed)}


def pack(got, mean, scale, unit, out):
    codes = np.rint(np.clip((got["x"] - mean) / scale, -FAR, FAR) / unit).astype("i1")
    first, last = got["night"].min(), got["night"].max()
    return {**write(out, f"{first}_{last}", codes.T.tobytes() + got["y"].astype("<f4").tobytes() + got["age"].astype("<f4").tobytes()
                    + (got["night"] - first).astype("<u2").tobytes()),                             # days since the first night of the part
            "rows": len(codes), "nights": [str(first), str(last)]}


def straight(out, index):
    """The line from the numbers, as a network sees them, to the true places in its units: [numbers + 1, 6]. The last row is what is always added."""
    n = index["columns"]
    a, b = np.zeros((n + 1, n + 1)), np.zeros((n + 1, 6))
    for part in [*index.get("older", []), *index["parts"]]:
        body, rows = gzip.decompress((out / part["name"]).read_bytes()), part["rows"]
        x, y = np.frombuffer(body, "i1", rows * n).reshape(n, rows).T * index["unit"], np.frombuffer(body, "<f4", rows * 6, rows * n).reshape(rows, 6)
        night = np.datetime64(part["nights"][0]) + np.frombuffer(body, "<u2", rows, rows * (n + 28)).astype(int)
        i = (night <= np.datetime64(index["practice_until"])) & (np.abs(np.nan_to_num(y, nan=9)) < 8).all(1)
        x = np.column_stack([x[i], np.ones(i.sum())])
        a, b = a + x.T @ x, b + x.T @ y[i]
    return np.linalg.solve(a + np.eye(len(a)) * a[-1, -1] * PULL, b).astype("<f4")


def close(out, index):
    """The straight line comes last, and then the name of the whole: whoever has networks from other lessons begins again."""
    index["line"] = write(out, "line", straight(out, index).tobytes())
    names = [p["name"] for p in [*index["parts"], *index.get("older", []), *(index[k] for k in ("yard", "turn", "file", "line"))]]
    index["id"] = hashlib.sha256(" ".join(names).encode()).hexdigest()[:12]
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")


def add_older(out, files, jobs_at_once):
    """The older nights in the steps of the lessons that are there, because the file that everybody fills in has only one mean and one scale."""
    import onnx
    from onnx import numpy_helper

    index = json.loads((out / "index.json").read_text())
    model = onnx.load_from_string(gzip.decompress((out / index["file"]["name"]).read_bytes()))
    there = {t.name: numpy_helper.to_array(t) for t in model.graph.initializer}
    with multiprocessing.get_context("spawn").Pool(jobs_at_once) as pool:
        parts = []
        for g in pool.imap(some_nights, jobs(files)):
            assert not {str(n) for n in g["night"]} & set(index["nights"])
            parts.append(pack(g, np.append(there["mean"], np.zeros(MORE, "f4")), np.append(there["scale"], np.ones(MORE, "f4")), index["unit"], out))
            print(parts[-1]["name"], parts[-1]["rows"], "rows", flush=True)
    index["older"] = sorted(parts, key=lambda p: p["nights"])
    close(out, index)
    print(sum(x["rows"] for x in parts), "older rows,", round(sum(x["bytes"] for x in parts) / 1e6, 1), "MB")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("out", type=pathlib.Path)
    p.add_argument("data", nargs="+")
    p.add_argument("--record")
    p.add_argument("--older", action="store_true")
    p.add_argument("--until", default="2026-11-21", help="the last night of the lessons that count as practice")
    p.add_argument("--steps", type=int, default=STEPS)
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    a = p.parse_args()
    if a.older:
        return add_older(a.out, a.data, a.jobs)
    a.record or p.error("--record is needed")
    a.out.mkdir(parents=True, exist_ok=True)
    with multiprocessing.get_context("spawn").Pool(a.jobs) as pool:
        got = []
        for g in pool.imap(some_nights, jobs(a.data)):
            got.append(g)
            print(g["night"][0], "to", g["night"][-1], len(g["x"]), "rows", flush=True)
    got.sort(key=lambda g: g["night"][0])
    seen = np.concatenate([g["x"][g["night"] <= np.datetime64(a.until)] for g in got])
    mean, scale = seen.mean(0, dtype="f8").astype("f4"), seen.std(0, dtype="f8").astype("f4") + 1e-6
    mean[-MORE:], scale[-MORE:] = 0, 1
    del seen
    unit = FAR / a.steps
    nights = np.unique(np.concatenate([g["night"] for g in got]))
    parts = [pack(g, mean, scale, unit, a.out) for g in got]
    record, exam, best, bars = _home_exam(a.record, EXAM_NIGHTS)
    exam = np.array(exam, "M8[D]")
    choice = nights[nights < exam[0]][-CHOICE:]
    d = Dataset.load(*a.data)
    yard, bar = [], []
    for n in (*choice, *exam):
        q = d.pick(d.night == n)
        ours = loss(predict(BASE_FILES / f"{YARDSTICK}.onnx", q.inputs).maps, q.xy)
        yard.append(ours)
        bar.append(grade(predict(record.root / "files" / f"{to_beat(record, best)}.onnx", q.inputs).maps, q.xy, ours)["score"] if n in choice else bars[n.astype(object)]["score"])
    f = features(True, q.inputs, size=256)       # of the last night
    turn = np.concatenate([f["u"].numpy(), f["flip"].numpy()[:, 1:]], 1)
    body, places = empty_file(torch.from_numpy(mean), torch.from_numpy(scale))
    index = {"id": None, "unit": unit, "columns": len(mean), "nights": nights.astype(str).tolist(), "parts": parts, "practice_until": a.until,
             "choice": choice.astype(str).tolist(), "exam": exam.astype(str).tolist(),
             "record": "".join(f"{p}/" for p in record.root.relative_to(a.record).parts), "best": best, "bar": bar,
             "yard": write(a.out, "yard", np.concatenate(yard).astype("<f4").tobytes()),
             "turn": write(a.out, "turn", turn.astype("<f4").tobytes()),
             "file": {**write(a.out, "file", body), "size": len(body), "members": MEMBERS, "layers": list(SIZES), "pairs": PAIRS, "places": places}}
    close(a.out, index)
    print(len(nights), "nights,", sum(x["rows"] for x in parts), "rows,", round(sum(x["bytes"] for x in parts) / 1e6, 1), "MB, file", len(body), "bytes")


def to_beat(record, best):
    return next(e["sha256"] for e in record.read("index.json")["line"] if e["key"] == best)


if __name__ == "__main__":
    main()
