"""The recipe of the one-button miner (https://lastping.org/mine) for your own computer, with room for an idea of your own.

    lastping train my.onnx --kind button --idea mine.py

Five networks learn side by side. The page does the same with mine/learn.c, and tools/lessons.py makes its empty file from the class below.
Change whatever you like here: only the file that comes out counts.
"""

import math

import numpy as np
import torch
from torch import nn

from ..config import HORIZONS, MAX_FILE_BYTES, NU
from .dataset import Dataset
from .features import Features
from .net import INPUTS, UNIT, aim, full_view, to_map
from .sea import Slab
from .train import features

MEMBERS, SIZES = 5, (384, 384)
PAIRS = 128                    # cells of the first layer whose value is multiplied by that of another
LEAN = 0.95                    # how far an ellipse may lean, 1 would be a line
FAR = 6.0                      # standard deviations: farther out every number counts the same
MORE, LOUD = 11, 2.0           # the numbers of globe(), and how loud they are beside the others
RATE, DECAY, DROP, BATCH = 2e-3, 0.3, 0.02, 512
LOOKS = 4_000_000              # questions that one network sees. The longer ways of the page: 12 and 24 million, with --older
SHAPES = (121, 2), (121,), (33, 2), (4, 5, 5, 2), (4, 5, 5), (5, 5, 2), (5, 5), (3,)


class Both(nn.Module):
    """The ideas of the button, and yours after them."""

    def __init__(self, *ideas):
        super().__init__()
        self.ideas = nn.ModuleList(ideas)

    def forward(self, f, **x):
        copy = lambda d: {k: v.clone() for k, v in d.items()}                    # so that one idea cannot spoil what the next one sees
        arrows, numbers = zip(*[i(copy(f), **copy(x)) for i in self.ideas])
        return torch.cat(arrows, 1), torch.cat(numbers, 1)


def with_ours(idea=None):
    return Slab() if idea is None else Both(Slab(), idea)


def season(night):
    """1 in the middle of July, -1 in the middle of January."""
    night = np.asarray(night, "M8[D]")
    return np.cos(2 * np.pi * ((night - night.astype("M8[Y]")).astype(int) - 196) / 365).astype("f4")


def globe(place, u, season):
    """Eleven numbers. South of the equator the seasons are the other way round. The place is a point on a ball, so that no edge runs through an ocean,
    and it is multiplied with the direction of the last day's drift, because the networks see every question turned into that direction."""
    south = torch.where(place[:, :1] < 0, -1.0, 1.0)
    lat, lon = place[:, :1] * (math.pi / 180), place[:, 1:2] * (math.pi / 180)
    a, b = torch.cos(lat) * torch.cos(lon), torch.cos(lat) * torch.sin(lon)
    return LOUD * torch.cat([south, south * season, a, b, torch.sin(lat), u, a * u, b * u], 1)


def leaning_map(out, f):
    """One ellipse for every horizon, from five numbers: place, two sizes as logarithms, and how much the two go together. The file, site/js/mine/team.js and mine/learn.c agree on this."""
    plain = to_map(out[..., :4], f)[..., 0, :]
    a, b, lean = plain[..., 3] ** 2, plain[..., 4] ** 2, LEAN * torch.tanh(out[..., 4])
    half, side = (a - b) / 2, lean * torch.sqrt(a * b)
    middle = torch.sqrt(half * half + side * side)
    long = (a + b) / 2 + middle
    turn = torch.where(half >= 0, torch.atan(side / (middle + half + 1e-9)), math.pi / 2 - torch.atan(side / (middle - half + 1e-9)))
    return torch.stack([plain[..., 0], plain[..., 1], plain[..., 2], torch.sqrt(long), torch.sqrt(a * b * (1 - lean * lean) / long), plain[..., 5] + turn * f["flip"][:, 1:]], -1)[:, :, None]


def surprise(out, y, days):
    """-ln(density) in km for the ellipse of leaning_map, the loss of the exam. NaN truths are left out."""
    known = torch.isfinite(y).all(-1)
    size, lean = out[..., 2:4].clamp(-4, 4), LEAN * torch.tanh(out[..., 4])
    a, b = ((torch.where(known[..., None], y, 0.0) - out[..., :2]) * torch.exp(-size)).unbind(-1)
    rest = 1 - lean * lean
    v = size.sum(-1) + 0.5 * torch.log(rest) + (NU / 2 + 1) * torch.log1p((a * a + b * b - 2 * lean * a * b) / rest / NU) + math.log(2 * math.pi) + 2 * torch.log(UNIT * days)
    v = v + (out[..., 2:4].abs() - 4).clamp(min=0).sum(-1)                       # beyond the limits nothing else pulls a size back
    return torch.where(known, v, 0.0), known


class Team(nn.Module):
    """Networks of one shape side by side: the first axis of every weight counts them. Each draws one ellipse. With `lines` every one has room for a
    straight line from the numbers to the place, which the page needs for one of its ways."""

    def __init__(self, mean, scale, idea=None, members=MEMBERS, sizes=SIZES, lines=False):
        super().__init__()
        self.members, self.sizes = members, sizes
        self.features = Features(True, with_ours(idea))
        self.register_buffer("mean", mean[:-MORE])
        self.register_buffer("scale", scale[:-MORE])
        self.season = nn.Parameter(torch.rand(members, 1, 1))      # the same number every time: each place in the file belongs to a network
        n = [len(mean), *sizes, 5 * len(HORIZONS)]
        if lines:
            self.lines = nn.Parameter(torch.rand(members, n[0], n[-1]))
        self.weights = nn.ParameterList([nn.Parameter(torch.rand(members, a, b)) for a, b in zip(n, n[1:])])
        self.shifts = nn.ParameterList([nn.Parameter(torch.rand(members, 1, b)) for b in n[1:]])

    def begin(self, seed):
        """Every network starts from other numbers."""
        dice = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            for w, s in zip(self.weights[:-1], self.shifts[:-1]):
                for p in (w, s):
                    p.uniform_(-1, 1, generator=dice).mul_(w.shape[1] ** -0.5)
            self.weights[-1].normal_(0, 0.01, generator=dice)
            self.shifts[-1].zero_()

    def think(self, x, drop=0.0):
        """From the numbers [members, questions, columns] to five for each horizon."""
        h = x @ self.weights[0] + self.shifts[0]
        a, b = self.sizes[0] - 2 * PAIRS, self.sizes[0] - PAIRS
        h = torch.cat([torch.relu(h[..., :a]), h[..., a:b] * torch.tanh(h[..., b:]), torch.relu(h[..., b:])], -1)
        if drop:
            h = nn.functional.dropout(h, drop)
        h = torch.relu(h @ self.weights[1] + self.shifts[1])
        if drop:
            h = nn.functional.dropout(h, drop)
        h = h @ self.weights[2] + self.shifts[2]
        return h + x @ self.lines if hasattr(self, "lines") else h

    def forward(self, *x):
        f = self.features(**dict(zip(INPUTS, x)))
        seen, where = ((full_view(f) - self.mean) / self.scale).clamp(-FAR, FAR), globe(x[INPUTS.index("place")], f["u"], 0)
        each = lambda v: v.expand(self.members, -1, -1)
        x = torch.cat([each(seen), each(where[:, :1]), where[:, :1] * self.season, each(where[:, 2:])], -1)
        h = self.think(x)
        maps = torch.cat([leaning_map(h[k].reshape(-1, len(HORIZONS), 5), f) for k in range(self.members)], 2)
        return torch.cat([maps[..., :1] / self.members, maps[..., 1:]], -1)


def half_size(m):
    """The weights of a Team stand in the file in 16 bits, and a node makes 32 of them. That costs no accuracy and leaves room for five networks. Gives their names."""
    from onnx import TensorProto, helper, numpy_helper

    names = [t.name for t in m.graph.initializer if t.name.startswith(("weights.", "shifts.")) or t.name in ("lines", "season")]
    casts = []
    for t in [t for t in m.graph.initializer if t.name in names]:
        m.graph.initializer.remove(t)
        m.graph.initializer.append(numpy_helper.from_array(numpy_helper.to_array(t).astype("f2"), t.name + ".16"))
        casts.append(helper.make_node("Cast", [t.name + ".16"], [t.name], to=TensorProto.FLOAT))
    nodes = casts + list(m.graph.node)
    del m.graph.node[:]
    m.graph.node.extend(nodes)
    return names


def to_file(team, notes=None):
    """One self-contained ONNX file that answers one question at a time, as bytes."""
    import logging

    import onnx

    logging.getLogger("torch.onnx").setLevel(logging.ERROR)
    out = torch.onnx.export(team.eval(), tuple(torch.rand(1, *s) + 0.5 for s in SHAPES), input_names=list(INPUTS), output_names=["maps"], opset_version=18, dynamo=True, verbose=False)
    m = out.model_proto
    del m.metadata_props[:], m.graph.value_info[:]
    m.producer_name, m.doc_string = "lastping", ""
    for node in m.graph.node:                    # names of files and lines on this computer
        del node.metadata_props[:]
        node.doc_string = ""
    half_size(m)
    if notes:
        onnx.helper.set_model_props(m, {k: str(v) for k, v in notes.items()})
    onnx.checker.check_model(m)
    return m.SerializeToString()


# --- learning -------------------------------------------------------------------------------------------------------------

def look(paths, idea=None, log=None):
    """What the networks learn from: the numbers they see [questions, columns], the true places in their units, days, nights. One file after the other,
    because the raw tracks of all nights together would fill the memory."""
    parts = []
    for path in paths:
        d = Dataset.load(path)
        f = features(True, d.inputs, with_ours(idea), size=512)
        x = torch.cat([full_view(f), globe(torch.from_numpy(d.inputs["place"]), f["u"], torch.from_numpy(season(d.night))[:, None])], 1)
        if not torch.isfinite(x).all():
            raise ValueError("an idea gives a number that is not finite (NaN or infinite)")
        parts.append((x, aim(torch.from_numpy(np.asarray(d.xy, "f4")), f), f["days"], d.night))
        if log:
            log(f"{d.night.min()} to {d.night.max()}: {len(d)} questions")
    x, y, days, night = zip(*parts)
    return torch.cat(x), torch.cat(y), torch.cat(days), np.concatenate(night)


def fit(team, x, y, days, seed=0, looks=LOOKS, log=None):
    """All networks of a team at once, each with its own start and its own order of the questions. Everything stays on the device of `x`."""
    team.begin(seed)
    team.to(x.device)
    torch.manual_seed(seed)
    mean, scale = (torch.cat([v, v.new_full((MORE,), rest)]) for v, rest in ((team.mean, 0), (team.scale, 1)))
    k, rows, batch = team.members, len(x), min(BATCH, len(x))
    each = rows // batch
    steps = max(1, round(looks / rows)) * each
    opt = torch.optim.AdamW([{"params": [*team.weights], "weight_decay": DECAY}, {"params": [*team.shifts], "weight_decay": 0.0}], lr=RATE)
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda i: 0.5 * (1 + math.cos(math.pi * min(i / steps, 1))) + 1e-3)
    total, every = 0.0, max(1, steps // 10)
    for i in range(steps):
        if i % each == 0:
            order = torch.stack([torch.randperm(rows, device=x.device) for _ in range(k)])
        q = order[:, i % each * batch:][:, :batch].reshape(-1)
        seen = ((x[q].float() - mean) / scale).clamp(-FAR, FAR).reshape(k, batch, -1)
        v, known = surprise(team.think(seen, DROP).reshape(k, batch, len(HORIZONS), 5), y[q].reshape(k, batch, -1, 2), days[q].reshape(k, batch, -1))
        cost = (v.sum((1, 2)) / known.sum((1, 2))).sum()                         # the networks do not touch each other, so the sum teaches every one of them alone
        opt.zero_grad(set_to_none=True)
        cost.backward()
        opt.step()
        plan.step()
        total += cost.detach() / k
        if log and (i + 1) % every == 0:
            log(f"{(i + 1) / steps:4.0%}: loss {float(total) / every:.3f}")
            total = 0.0
    return team.cpu().eval()


def _fits(team):
    if len(to_file(team)) > MAX_FILE_BYTES:                                      # known before the training: the weights are random, but as many as later
        raise ValueError(f"the file would be larger than {MAX_FILE_BYTES >> 20} MB. Take fewer or smaller networks (--size 350), or fewer numbers in your idea")


def check(idea=None, members=MEMBERS, size=None):
    """Lets an idea answer one made-up question, before the long downloads: does it run, and does the file stay small enough?"""
    x = [torch.rand(1, *s) + 0.5 for s in SHAPES]
    n = full_view(Features(True, with_ours(idea))(**dict(zip(INPUTS, x)))).shape[1] + MORE
    _fits(Team(torch.zeros(n), torch.ones(n), idea, members, (size or SIZES[0],) * 2))


def train(lessons, until=None, when=None, idea=None, seed=0, members=MEMBERS, size=None, looks=LOOKS, device="cpu", log=None):
    """From look() to a finished team. `until`: the last night to learn from. `when`: the night for which the file is meant, because a file is never told the date."""
    x, y, days, night = lessons
    keep = slice(None) if until is None else torch.from_numpy(night <= np.datetime64(until))
    x, y, days, last = x[keep], y[keep], days[keep], night.max() if until is None else night[night <= np.datetime64(until)].max()
    some = x[:: max(1, len(x) // 100_000)].float()
    low, high = some.aminmax(dim=0)
    mean, scale = some.double().mean(0).float(), some.double().std(0).float() + 1e-6
    # what never changed teaches nothing, and what changes by less than that is mostly rounding. If it does change later, the networks must not see it
    still = (high - low <= 1e-6 * torch.maximum(low.abs(), high.abs())) | (scale < 2e-6)
    scale[still] = 1e30
    if log and still[:-MORE].any():
        log(f"{int(still[:-MORE].sum())} of the numbers are the same in every question, or differ by less than a millionth. They are left out")
    team = Team(mean, scale, idea, members, (size or SIZES[0],) * 2)
    _fits(team)
    fit(team, *(v.to(device) for v in (x, y, days)), seed, looks, log)
    with torch.no_grad():
        team.season.fill_(float(season(when or last + np.timedelta64(21, "D"))))
    return team, last
