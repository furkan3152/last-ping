"""From features to a map, and from a network to one ONNX file."""

import math

import torch
from torch import nn

from ..config import HORIZONS, NU
from .features import RAD, Features, turn

KINDS = {                    # name: (past winds, hidden layers, hand-made products)
    "plain": (False, (), ""),
    "strong": (True, (), "all"),
    "starter": (False, (128, 128), ""),
    "wind": (True, (128, 128), ""),
}
UNIT = 10.0                  # km per day
NUMBERS = 40                 # what a formula may see. The last two say how much of the track is known, for networks only
FLAGS = [9, 10]              # the two numbers that say whether a map of currents is there
REST = [i for i in range(NUMBERS) if i not in FLAGS]
INPUTS = ("track", "track_ok", "wind", "current", "current_ok", "satellite", "satellite_ok", "place")


def plain_view(f):
    """The short list: drift at every lag, current, wind, satellite, and their sizes."""
    v, n = f["vectors"], f["numbers"]
    base = torch.cat([v[:, :29].flatten(1), n[:, :11]], 1)
    return torch.cat([base, v[:, :29].flatten(1) * n[:, :1]], 1)            # allowed to change with latitude


def full_view(f):
    return torch.cat([f["vectors"].flatten(1), f["numbers"]], 1)


class Products(nn.Module):
    """The strongest formula we could build: every vector times smooth steps of latitude and times every number.

    Few buoys live beyond 60 degrees or where a map is missing. They get no weights of their own: a first version had some,
    and drew areas there that were a hundred times too large.
    """

    def __init__(self):
        super().__init__()
        self.register_buffer("centre", torch.arange(0.0, 61.0, 5.0))
        self.register_buffer("mean", torch.zeros(NUMBERS))
        self.register_buffer("scale", torch.ones(NUMBERS))

    def forward(self, f):
        v, n = f["vectors"].flatten(1), f["numbers"][:, :NUMBERS]
        lat = torch.asin(n[:, :1].clamp(0, 1)) / RAD
        step = torch.exp(-0.5 * ((lat - self.centre) / 4) ** 2) + 1e-6
        step = step / step.sum(1, keepdim=True)
        z = ((n - self.mean) / self.scale).clamp(-4, 4)[:, REST]
        return torch.cat([v, z, z * z, (v[:, :, None] * step[:, None]).flatten(1), (v[:, :, None] * z[:, None]).flatten(1),
                          n[:, FLAGS]], 1)


class Head(nn.Module):
    """Standardise, a small network (or none: then it is a formula), and four numbers per horizon."""

    def __init__(self, kind, vectors=None, numbers=None, size=None):
        super().__init__()
        self.kind = kind
        wind, hidden, products = KINDS[kind]
        hidden = [size or h for h in hidden]
        self.products = Products() if products else None
        f = {"vectors": torch.zeros(1, vectors or (83 if wind else 62), 2),
             "numbers": torch.zeros(1, numbers or (NUMBERS + 2 if wind else NUMBERS - 5))}
        n = self.view(f).shape[1]
        self.register_buffer("mean", torch.zeros(n))
        self.register_buffer("scale", torch.ones(n))
        layers = []
        for h in hidden:
            layers += [nn.Linear(n, h), nn.ReLU(), nn.Dropout(0.15)]
            n = h
        self.net = nn.Sequential(*layers, nn.Linear(n, 4 * len(HORIZONS)))
        nn.init.normal_(self.net[-1].weight, 0, 0.01 if hidden else 1e-6)
        nn.init.zeros_(self.net[-1].bias)

    def view(self, f):
        if self.products is not None:
            return self.products(f)
        return plain_view(f) if self.kind == "plain" else full_view(f)

    def fit_scale(self, f):
        if self.products is not None:
            n = f["numbers"][:, :NUMBERS]
            self.products.mean.copy_(n.mean(0))
            self.products.scale.copy_(n.std(0) + 1e-6)
        x = self.view(f)
        self.mean.copy_(x.mean(0))
        self.scale.copy_(x.std(0) + 1e-6)

    def forward(self, f):
        x = ((self.view(f) - self.mean) / self.scale).clamp(-6, 6)
        return self.net(x).reshape(-1, len(HORIZONS), 4)


class Model(nn.Module):
    def __init__(self, kind, head=None, idea=None):
        super().__init__()
        self.features = Features(KINDS[kind][0], idea)
        self.head = head or Head(kind)

    def forward(self, **x):
        f = self.features(**x)
        return to_map(self.head(f), f)


def to_map(out, f):
    """Turn the answer back to east and north: one ellipse along the last day's drift per horizon."""
    days = f["days"][..., None]
    centre = turn(out[..., :2] * UNIT * days * f["flip"][:, None], f["u"][:, None], back=True)
    size = torch.exp(out[..., 2:].clamp(-4, 4)) * UNIT * days
    east = torch.where(f["u"][:, 0].abs() < 1e-6, 1e-6, f["u"][:, 0])
    angle = torch.atan(f["u"][:, 1] / east)[:, None, None].expand(-1, len(HORIZONS), 1)
    return torch.cat([torch.ones_like(angle), centre, size, angle], -1)[:, :, None]


def aim(xy, f):
    """The true place in the turned frame, in the units of the head."""
    return turn(xy, f["u"][:, None]) * f["flip"][:, None] / (UNIT * f["days"][..., None])


def surprise(out, y, days):
    """-ln(density) in km, the same loss as the exam's for one ellipse. NaN truths are left out."""
    known = torch.isfinite(y).all(-1)
    e = (torch.where(known[..., None], y, 0.0) - out[..., :2]) * torch.exp(-out[..., 2:].clamp(-4, 4))
    v = out[..., 2:].clamp(-4, 4).sum(-1) + (NU / 2 + 1) * torch.log1p((e * e).sum(-1) / NU)
    v = v + math.log(2 * math.pi) + 2 * torch.log(UNIT * days)
    v = v + (out[..., 2:].abs() - 4).clamp(min=0).sum(-1)          # beyond the limits nothing else pulls a size back
    return torch.where(known, v, 0.0), known


class Average(nn.Module):
    """Several networks, one map: every network draws its own ellipse with the same weight."""

    def __init__(self, models):
        super().__init__()
        self.models = nn.ModuleList(models)
        first = {}                                    # networks that look at the same things share the look
        self.look = [first.setdefault((m.features.wind, id(m.features.idea)), i) for i, m in enumerate(models)]

    def forward(self, track, track_ok, wind, current, current_ok, satellite, satellite_ok, place):
        x = dict(zip(INPUTS, (track, track_ok, wind, current, current_ok, satellite, satellite_ok, place)))
        shared, maps = {}, []
        for m, i in zip(self.models, self.look):
            if i not in shared:
                shared[i] = m.features(**x)
            maps.append(to_map(m.head(shared[i]), shared[i]))
        maps = torch.cat(maps, 2)
        return torch.cat([maps[..., :1] / len(self.models), maps[..., 1:]], -1)


def export(models, path, until=None):
    """Write one self-contained ONNX file that answers one case at a time. It carries a note of the last night it has learned from."""
    import logging

    import onnx

    logging.getLogger("torch.onnx").setLevel(logging.ERROR)
    shapes = ((121, 2), (121,), (33, 2), (4, 5, 5, 2), (4, 5, 5), (5, 5, 2), (5, 5), (3,))
    example = tuple(torch.rand(1, *s) + 0.5 for s in shapes)
    out = torch.onnx.export(Average(models).eval(), example, input_names=list(INPUTS), output_names=["maps"],
                            opset_version=18, dynamo=True, verbose=False)
    m = out.model_proto
    del m.metadata_props[:]
    m.producer_name, m.doc_string = "lastping", ""
    for node in m.graph.node:                    # names of files and lines on this computer
        del node.metadata_props[:]
        node.doc_string = ""
    if until is not None:
        onnx.helper.set_model_props(m, {"learned_until": str(until)})
    onnx.checker.check_model(m)
    with open(path, "wb") as f:
        f.write(m.SerializeToString())
