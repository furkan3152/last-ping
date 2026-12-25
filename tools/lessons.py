"""Make the lessons of the one-button miner: past nights as the numbers that its networks look at, and the file they end up in.

    python tools/lessons.py OUT --record RECORD NIGHTS.npz … [--until 2026-11-21]

The features are the kit's own with examples/button.py. They are worked out here once, so a browser only has to train. OUT gets
    index.json          what is in the parts, and the marks of the file to beat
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
import runpy
import sys

import numpy as np
import torch
from torch import nn

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lastping.cli import EXAM_NIGHTS, _home_exam  # noqa: E402
from lastping.kit.dataset import Dataset, thin  # noqa: E402
from lastping.kit.features import Features  # noqa: E402
from lastping.kit.net import INPUTS, aim, full_view, to_map  # noqa: E402
from lastping.kit.train import RARE, features, rows  # noqa: E402
from lastping.runner import predict  # noqa: E402
from lastping.score import loss  # noqa: E402
from lastping.validator import BASE_FILES, YARDSTICK, grade  # noqa: E402

STEPS = 63                     # on each side of the middle
FAR = 6.0                      # standard deviations: farther out every number counts the same, as in the kit
CHOICE = 15                    # nights before the home exam, on which a miner chooses its team
MEMBERS, SIZES = 5, (384, 384)
PART = 11                      # nights in one part, about 4 MB
SHAPES = (121, 2), (121,), (33, 2), (4, 5, 5, 2), (4, 5, 5), (5, 5, 2), (5, 5), (3,)


def idea():
    return runpy.run_path(str(ROOT / "examples" / "button.py"))["Idea"]()


def look(inputs, xy):
    f = features(True, inputs, idea(), size=256)
    return full_view(f).numpy(), aim(torch.from_numpy(np.asarray(xy, "f4")), f).numpy().reshape(-1, 6)


def some_nights(job):
    """Every question once, and then half of them once more as a tracker that reports rarely would ask them."""
    torch.set_num_threads(1)
    inputs, xy, night = job
    r = np.random.default_rng(int(night[0].astype("i8")))
    i = np.sort(r.choice(len(xy), len(xy) // 2, replace=False))
    a, b = look(inputs, xy), look(thin(rows(inputs, i), np.exp(r.uniform(*np.log(RARE), len(i)))), xy[i])
    both = lambda v: np.concatenate([v, v[i]])
    return {"x": np.concatenate([a[0], b[0]]), "y": np.concatenate([a[1], b[1]]), "age": both(inputs["place"][:, 2]), "night": both(night), "plain": len(xy)}


def jobs(files):
    for f in files:
        d = Dataset.load(f)
        nights = np.unique(d.night)
        for some in np.array_split(nights, max(1, round(len(nights) / PART))):
            q = d.pick(np.isin(d.night, some))
            yield q.inputs, q.xy, q.night


class Team(nn.Module):
    """Networks of one shape side by side: the first axis of every weight counts them. Each draws one ellipse."""

    def __init__(self, mean, scale):
        super().__init__()
        self.features = Features(True, idea())
        self.register_buffer("mean", mean)
        self.register_buffer("scale", scale)
        n = [len(mean), *SIZES, 12]
        self.weights = nn.ParameterList([nn.Parameter(torch.rand(MEMBERS, a, b)) for a, b in zip(n, n[1:])])
        self.shifts = nn.ParameterList([nn.Parameter(torch.rand(MEMBERS, 1, b)) for b in n[1:]])

    def forward(self, *x):
        f = self.features(**dict(zip(INPUTS, x)))
        h = ((full_view(f) - self.mean) / self.scale).clamp(-FAR, FAR)
        for i, (w, b) in enumerate(zip(self.weights, self.shifts)):
            h = h @ w + b
            if i < len(SIZES):
                h = torch.relu(h)
        maps = torch.cat([to_map(h[k].reshape(-1, 3, 4), f) for k in range(MEMBERS)], 2)
        return torch.cat([maps[..., :1] / MEMBERS, maps[..., 1:]], -1)


def empty_file(mean, scale):
    """The file with zeros for weights, and where each of them starts. They stand there in 16 bits, a node makes 32 of them."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    out = torch.onnx.export(Team(mean, scale).eval(), tuple(torch.rand(1, *s) + 0.5 for s in SHAPES), input_names=list(INPUTS), output_names=["maps"],
                            opset_version=18, dynamo=True, verbose=False)
    m = out.model_proto
    del m.metadata_props[:], m.graph.value_info[:]
    m.producer_name, m.doc_string = "lastping", ""
    for node in m.graph.node:                    # names of files and lines on this computer
        del node.metadata_props[:]
        node.doc_string = ""
    names, casts = [f"{kind}.{i}" for i in range(len(SIZES) + 1) for kind in ("weights", "shifts")], []
    for t in [t for t in m.graph.initializer if t.name in names]:
        zeros = numpy_helper.from_array(np.zeros(tuple(t.dims), "f2"), t.name + ".16")
        m.graph.initializer.remove(t)
        m.graph.initializer.append(zeros)
        casts.append(helper.make_node("Cast", [t.name + ".16"], [t.name], to=TensorProto.FLOAT))
    assert len(casts) == len(names)
    nodes = casts + list(m.graph.node)
    del m.graph.node[:]
    m.graph.node.extend(nodes)
    onnx.checker.check_model(m)
    body = bytearray(m.SerializeToString())
    places, k = [], 0
    for name in names:                           # find each piece by filling it with numbers that stand nowhere else
        t = next(t for t in m.graph.initializer if t.name == name + ".16")
        sign = hashlib.sha256(name.encode()).digest()
        t.raw_data, zero = (sign * (len(t.raw_data) // 32 + 1))[:len(t.raw_data)], t.raw_data
        at = m.SerializeToString().index(sign)
        assert body[at:at + len(zero)] == zero
        places.append({"name": name, "at": at, "shape": list(t.dims)})
        t.raw_data = zero
    return bytes(body), places


def write(out, name, body):
    packed = gzip.compress(body, 9, mtime=0)
    name = f"{name}-{hashlib.sha256(packed).hexdigest()[:8]}.gz"          # a new content has a new name, so no old copy is ever taken for it
    (out / name).write_bytes(packed)
    return {"name": name, "bytes": len(packed)}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("out", type=pathlib.Path)
    p.add_argument("data", nargs="+")
    p.add_argument("--record", required=True)
    p.add_argument("--until", default="2026-11-21", help="the last night of the lessons that count as practice")
    p.add_argument("--steps", type=int, default=STEPS)
    p.add_argument("--jobs", type=int, default=os.cpu_count())
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with multiprocessing.get_context("spawn").Pool(a.jobs) as pool:
        got = []
        for g in pool.imap(some_nights, jobs(a.data)):
            got.append(g)
            print(g["night"][0], "to", g["night"][-1], len(g["x"]), "rows", flush=True)
    got.sort(key=lambda g: g["night"][0])
    seen = np.concatenate([g["x"][:g["plain"]][g["night"][:g["plain"]] <= np.datetime64(a.until)] for g in got])
    mean, scale = seen.mean(0, dtype="f8").astype("f4"), seen.std(0, dtype="f8").astype("f4") + 1e-6
    del seen
    unit = FAR / a.steps
    nights = np.unique(np.concatenate([g["night"] for g in got]))
    parts = []
    for g in got:
        codes = np.rint(np.clip((g["x"] - mean) / scale, -FAR, FAR) / unit).astype("i1")
        first, last = g["night"].min(), g["night"].max()
        parts.append({**write(a.out, f"{first}_{last}", codes.T.tobytes() + g["y"].astype("<f4").tobytes() + g["age"].astype("<f4").tobytes()
                              + (g["night"] - first).astype("<u2").tobytes()),                 # days since the first night of the part
                      "rows": len(codes), "plain": g["plain"], "nights": [str(first), str(last)]})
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
    index = {"id": hashlib.sha256(" ".join(p["name"] for p in parts).encode()).hexdigest()[:12], "unit": unit, "columns": len(mean), "nights": nights.astype(str).tolist(), "parts": parts, "practice_until": a.until,
             "choice": choice.astype(str).tolist(), "exam": exam.astype(str).tolist(),
             "record": "".join(f"{p}/" for p in record.root.relative_to(a.record).parts), "best": best, "bar": bar,
             "yard": write(a.out, "yard", np.concatenate(yard).astype("<f4").tobytes()),
             "turn": write(a.out, "turn", turn.astype("<f4").tobytes()),
             "file": {**write(a.out, "file", body), "size": len(body), "members": MEMBERS, "layers": list(SIZES), "places": places}}
    (a.out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    print(len(nights), "nights,", sum(x["rows"] for x in parts), "rows,", round(sum(x["bytes"] for x in parts) / 1e6, 1), "MB, file", len(body), "bytes")


def to_beat(record, best):
    return next(e["sha256"] for e in record.read("index.json")["line"] if e["key"] == best)


if __name__ == "__main__":
    main()
