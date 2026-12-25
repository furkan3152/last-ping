"""Train a map network on past nights. A laptop is enough."""

import math
import os
import tempfile

import numpy as np
import torch

from ..config import MAX_FILE_BYTES
from ..score import area90_km2, loss, swept_km2
from .dataset import thin
from .net import KINDS, Head, Model, aim, export, surprise, to_map

LOOKS = 4_000_000            # so many questions a network sees in all, more examples mean fewer passes
DEFAULTS = {                 # learning rate, weight decay, passes over the data at most
    "plain": (5e-3, 0.1, 30),
    "strong": (4e-3, 2.0, 60),
    "starter": (2e-3, 1e-2, 40),
    "wind": (2e-3, 1e-2, 40),
}


RARE = (1.5, 25.0)           # hours between two reports of a tracker that saves its battery


def lessons(kind, inputs, xy, seed=0, idea=None):
    """What to learn from. A network sees half of the questions once more, as a tracker that reports rarely would ask them."""
    wind, hidden, _ = KINDS[kind]
    if idea is not None and not hidden:
        raise ValueError("an own idea needs a network: starter or wind")
    f = features(wind, inputs, idea)
    if not hidden:
        return f, xy
    r = np.random.default_rng(seed)
    i = np.sort(r.choice(len(xy), len(xy) // 2, replace=False))
    g = features(wind, thin(rows(inputs, i), np.exp(r.uniform(*np.log(RARE), len(i)))), idea)
    return {k: torch.cat([f[k], g[k]]) for k in f}, np.concatenate([xy, xy[i]])


def features(wind, inputs, idea=None, size=2048):
    """Features of many cases, worked out once because nothing in them is learned."""
    from .features import Features

    net, parts = Features(wind, idea).eval(), []
    with torch.no_grad():
        for i in range(0, len(inputs["place"]), size):
            parts.append(net(**{k: torch.from_numpy(v[i:i + size]) for k, v in inputs.items()}))
    return {k: torch.cat([p[k] for p in parts]) for k in parts[0]}


def rows(f, i):
    return {k: v[i] for k, v in f.items()}


def fit(kind, f, xy, seed=0, lr=None, decay=None, epochs=None, batch=512, log=None, size=None, device="cpu"):
    """Fit one network or formula on features `f` and true places `xy` [N, 3, 2]. It stays on `device`."""
    d = DEFAULTS[kind]
    lr, decay, batch = lr or d[0], d[1] if decay is None else decay, min(batch, len(xy))
    epochs = epochs or (min(d[2], max(8, round(LOOKS / len(xy)))) if KINDS[kind][1] else d[2])
    torch.manual_seed(seed)
    order = torch.Generator().manual_seed(seed)
    f = {k: v.to(device) for k, v in f.items()}
    head = Head(kind, f["vectors"].shape[1], f["numbers"].shape[1], size).to(device)
    y = aim(torch.from_numpy(np.asarray(xy, "f4")).to(device), f)
    few = torch.randperm(len(y), generator=order)[:40000].to(device)
    head.fit_scale(rows(f, few))
    groups = [{"params": [p for p in head.parameters() if p.ndim > 1], "weight_decay": decay},
              {"params": [p for p in head.parameters() if p.ndim == 1], "weight_decay": 0.0}]
    opt = torch.optim.AdamW(groups, lr=lr)
    steps = epochs * (len(y) // batch)
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda k: 0.5 * (1 + math.cos(math.pi * min(k / steps, 1))) + 1e-3)
    head.train()
    for epoch in range(epochs):
        total = torch.zeros((), device=device)
        for i in torch.randperm(len(y), generator=order).to(device).split(batch):
            if len(i) < batch:
                continue
            part = rows(f, i)
            v, known = surprise(head(part), y[i], part["days"])
            cost = v.sum() / known.sum()
            opt.zero_grad(set_to_none=True)
            cost.backward()
            opt.step()
            plan.step()
            total += cost.detach()
        if log:
            log(f"pass {epoch + 1}/{epochs}: loss {float(total) / (len(y) // batch):.3f}")
    return head.eval()


def draw(heads, fs):
    """Maps of an average of heads. `fs` holds the features for each head."""
    with torch.no_grad():
        maps = torch.cat([torch.cat([to_map(h(p), p) for p in (rows(f, slice(i, i + 4096)) for i in range(0, len(f["u"]), 4096))])
                          for h, f in zip(heads, fs)], 2).numpy()
    maps = maps.astype(float)
    maps[..., 0] /= len(heads)
    return maps


def report(maps, xy):
    """The numbers of an exam: loss, middle error, middle swept area, share of truths inside the 90% area."""
    v = loss(maps, xy)
    centre = (maps[..., :1] * maps[..., 1:3]).sum(-2)
    miss = np.hypot(*np.moveaxis(centre - xy, -1, 0))
    swept, area = swept_km2(maps, xy), area90_km2(maps)
    known = np.isfinite(v)
    return {"score": float(np.nanmean(v)), "loss": np.nanmean(v, 0), "miss_km": np.nanmedian(miss, 0),
            "swept_km2": np.nanmedian(swept, 0), "area90_km2": np.median(area, 0),
            "inside90": [float((swept <= area)[known[:, i], i].mean()) for i in range(3)], "cases": known.sum(0)}


def assemble(kind, head, idea=None):
    return Model(kind, head, idea).eval()


def too_large(kind, seeds, size, idea, few):
    """Whether the file would break the limit. Known before the training: the same networks are written once without having learned anything."""
    heads = [Head(kind, few["vectors"].shape[1], few["numbers"].shape[1], size) for _ in seeds]
    weights = 4 * sum(p.numel() for h in heads for p in h.parameters())
    if weights > MAX_FILE_BYTES or idea is None and weights + 500_000 < MAX_FILE_BYTES:         # what else is in a file takes 175 kB
        return weights > MAX_FILE_BYTES
    with torch.no_grad(), tempfile.TemporaryDirectory() as folder:
        for x in (x for h in heads for x in (*h.parameters(), *h.buffers())):
            x.uniform_(1, 2)                                                                    # equal numbers would be written only once
        export([assemble(kind, h, idea) for h in heads], f"{folder}/empty.onnx", "2026-12-24")
        return os.path.getsize(f"{folder}/empty.onnx") > MAX_FILE_BYTES


def train(kind, d, seeds=(0,), log=None, idea=None, size=None, device="cpu"):
    """From a training set to finished networks, one per seed. Ready for `export`. `size` is how wide the two layers of a network are."""
    if too_large(kind, seeds, size, idea, features(KINDS[kind][0], rows(d.inputs, slice(1)), idea)):
        raise ValueError(f"the file would be larger than {MAX_FILE_BYTES >> 20} MB. Take fewer or smaller networks")
    f, xy = lessons(kind, d.inputs, d.xy, seeds[0], idea)
    return [assemble(kind, fit(kind, f, xy, s, log=log, size=size, device=device).cpu(), idea) for s in seeds]


__all__ = ["KINDS", "assemble", "draw", "features", "fit", "lessons", "report", "train"]
