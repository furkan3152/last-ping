"""The browser's miner repeats three things of the kit: a step of training, the home exam and numbers in 16 bits. The right values for
site/tests/mine.test.mjs are made here:   python tests/test_mine.py   writes site/tests/mine.json"""

import json
import math
import pathlib

import numpy as np
import pytest
import torch
from torch import nn

from lastping.kit.net import surprise, to_map
from lastping.score import day_score, limited, loss

FILE = pathlib.Path(__file__).parents[1] / "site/tests/mine.json"


def numbers(a, digits=7):
    return [None if math.isnan(v) else float(f"{v:.{digits}g}") for v in np.asarray(a, float).ravel()]


def steps(n=9, a=16, b=8, batch=8, unit=6 / 127, rate=2e-3, decay=0.1):
    """Three steps of AdamW on one small batch. The weights stand in the order of mine/learn.c: every matrix by its inputs, then its shift."""
    r = np.random.default_rng(4)
    x, y = r.integers(-127, 128, (batch, n)).astype("i1"), r.normal(0, 1, (batch, 3, 2)).astype("f4")
    y[2, 1], days = np.nan, r.uniform(1, 3.2, (batch, 3)).astype("f4")
    net = nn.Sequential(nn.Linear(n, a), nn.ReLU(), nn.Linear(a, b), nn.ReLU(), nn.Linear(b, 12))
    with torch.no_grad():
        for p in net.parameters():
            p.copy_(torch.from_numpy(r.normal(0, 0.3, tuple(p.shape)).astype("f4")))
    flat = lambda: np.concatenate([v for i in (0, 2, 4) for v in (net[i].weight.detach().numpy().T.ravel(), net[i].bias.detach().numpy())])
    start, losses = flat(), []
    adam = torch.optim.AdamW([{"params": [p for p in net.parameters() if p.ndim > 1], "weight_decay": decay},
                              {"params": [p for p in net.parameters() if p.ndim == 1], "weight_decay": 0.0}], lr=rate)
    for _ in range(3):
        v, known = surprise(net(torch.from_numpy(x * np.float32(unit))).reshape(-1, 3, 4), torch.from_numpy(y), torch.from_numpy(days))
        cost = v.sum() / known.sum()
        adam.zero_grad()
        cost.backward()
        adam.step()
        losses.append(float(cost.detach()))
    return {"layers": [n, a, b], "batch": batch, "unit": unit, "rate": rate, "decay": decay, "x": x.ravel().tolist(), "y": numbers(y), "days": numbers(days),
            "start": numbers(start), "losses": numbers(losses), "end": numbers(flat())}


def exam(members=3, nights=4, each=9):
    """The marks of a team as `lastping exam` gives them. The page never turns the ellipses back to east and north, which changes no density."""
    r = np.random.default_rng(5)
    q = nights * each
    answers = r.normal(0, 0.6, (members, q, 12)).astype("f4")
    answers[0, 3, 2], answers[1, 7, 3], answers[2, 5, 0] = -5.0, 4.4, 9.0                  # sizes beyond the limits and one place far away
    y, age, angle = r.normal(0, 0.8, (q, 3, 2)).astype("f4"), r.uniform(0, 3, (q, 1)), r.uniform(-3, 3, q)
    y[4, 2] = np.nan
    days = ((24 * np.arange(1, 4) + age) / 24).astype("f4")
    u, flip = np.stack([np.cos(angle), np.sin(angle)], 1).astype("f4"), r.choice([-1.0, 1.0], (q, 1)).astype("f4")
    flip = np.concatenate([np.ones((q, 1), "f4"), flip], 1)
    f = {k: torch.from_numpy(v) for k, v in {"u": u, "flip": flip, "days": days}.items()}
    maps = np.concatenate([to_map(torch.from_numpy(a).reshape(-1, 3, 4), f).numpy() for a in answers], 2)
    maps[..., 0] /= members
    # the true place, turned back like the centre of an ellipse: aim() is the way there
    c = y * 10 * days[..., None] * flip[:, None]
    xy = np.stack([c[..., 0] * u[:, None, 0] - c[..., 1] * u[:, None, 1], c[..., 0] * u[:, None, 1] + c[..., 1] * u[:, None, 0]], -1)
    night, yard = np.repeat(np.arange(nights), each), loss(maps, xy) + r.normal(0, 2.5, (q, 3))
    mark = lambda m: [day_score(limited(loss(m, xy), yard)[night == k]) for k in range(nights)]
    alone = maps[:, :, :1].copy()
    alone[..., 0] = 1
    bar = [v + 0.1 for v in mark(maps)]
    return {"answers": [numbers(a) for a in answers], "y": numbers(y), "days": numbers(days), "night": night.tolist(), "nights": nights, "yard": numbers(yard), "bar": numbers(bar),
            "marks": numbers(mark(maps)), "alone": numbers(mark(alone)), "ahead": math.exp(np.mean(np.subtract(mark(maps), bar))) - 1}


def halves():
    x = np.array([0, -0.0, 1, -1, 0.1, 65504, 65519.9, 65520, 1e9, 6e-8, 3e-8, 2.9e-8, 5.96e-8, 6.1e-5, 6.09e-5, 1.00048828125, 1.0004882813, 1.00146484375, 0.333333343], "f4")
    with np.errstate(over="ignore"):
        return [[float(v), int(c)] for v, c in zip(x, x.astype("f2").view("u2"))]


def made():
    return {"half": halves(), "steps": steps(), "exam": exam()}


def test_the_values_for_the_page():
    right, now = json.loads(FILE.read_text()), json.loads(json.dumps(made()))
    assert right["half"] == now["half"]
    for part in ("steps", "exam"):
        assert right[part].keys() == now[part].keys()
        for k, v in right[part].items():
            flat = lambda a: np.array(a, "f8").ravel()
            assert flat(now[part][k]) == pytest.approx(flat(v), abs=1e-5, rel=1e-5, nan_ok=True), (part, k)


if __name__ == "__main__":
    FILE.write_text(json.dumps(made()) + "\n")
