"""Two ideas that every network of the button has: the currents around the object, and what the wind does to the top layer of the sea.

An idea of your own has the same shape: a class with `forward(self, f, **inputs)` that returns arrows and plain numbers. docs/miner.md tells how to try one.
"""

import math

import torch

from .features import KM_DAY, solve, turn

SIDE = (-80.0, -40.0, 0.0, 40.0, 80.0)                                  # km, the grid of the exam
FADE = (8.0, 24.0, 72.0)                                                # hours until a push is down to a third
FIRST, LAST = -120.0, 72.0                                              # hours of the wind in the exam, six hours apart


class Around(torch.nn.Module):
    """How the current changes around the object: where it will probably be, minus where it is, and how the flow turns and stretches."""

    def __init__(self):
        super().__init__()
        side = torch.tensor(SIDE)
        north, east = torch.meshgrid(side, side, indexing="ij")
        self.register_buffer("corners", torch.stack([torch.ones(25), east.ravel() / 80, north.ravel() / 80], 1))
        self.register_buffer("side", side)
        self.register_buffer("ridge", 0.5 * torch.eye(3))

    def forward(self, f, current, current_ok, satellite, satellite_ok, **x):
        go = f["vectors"][:, 29:77].reshape(-1, 16, 3, 2)[:, 5] * f["days"][..., None]       # drift plus inertial circles, 60 h memory
        go = turn(go * f["flip"][:, None], f["u"][:, None], back=True).clamp(-79.99, 79.99)
        e = (1 - (go[..., :1] - self.side).abs() / 40).clamp(min=0)                          # [N, 3, 5] weights of the corners
        n = (1 - (go[..., 1:] - self.side).abs() / 40).clamp(min=0)
        near = (n[..., :, None] * e[..., None, :]).flatten(2)                                # [N, 3, 25]
        ahead = f["u"]
        left = torch.stack([-ahead[:, 1], ahead[:, 0]], 1) * f["flip"][:, 1:]
        arrows, numbers = [], []
        for v, ok in ((current[:, 0], current_ok[:, 0]), (satellite, satellite_ok)):
            v, ok = v.flatten(1, 2) * KM_DAY, ok.flatten(1)
            here = v[:, 12]
            k = near * ok[:, None]
            w = k.sum(2, keepdim=True)
            arrows.append(torch.where(w > 0.3, (k @ v) / w.clamp(min=1e-3), here[:, None]) - here[:, None])
            a = (ok[:, None] * self.corners.T) @ self.corners + self.ridge                   # least squares on the known corners
            b = (ok[:, None] * self.corners.T) @ (v - here[:, None])
            slope = solve(a[:, None].expand(-1, 2, -1, -1), b.transpose(1, 2))[..., 1:].transpose(1, 2)    # change of (u, v) per 80 km east and north
            arrows.append(torch.stack([(ahead[:, :, None] * slope).sum(1), (left[:, :, None] * slope).sum(1)], 1))
            miss = (v - here[:, None]) * ok[..., None]
            spread = torch.log1p(torch.sqrt((miss * miss).sum((1, 2)) / ok.sum(1).clamp(min=1)))
            numbers += [spread, ok.sum(1) / 25]
        return torch.cat(arrows, 1), torch.stack(numbers, 1)


class Slab(Around):
    """The wind in steps of six hours as well, and what it does to the top layer of the sea: it pushes that layer, the turning of the earth bends the push
    into circles, and friction ends it."""

    def __init__(self):
        super().__init__()
        hours, knots = torch.arange(FIRST, LAST + 1), torch.arange(FIRST, LAST + 1, 6.0)
        self.register_buffer("hours", hours)
        self.register_buffer("tent", (1 - (hours[:, None] - knots).abs() / 6).clamp(min=0))          # the wind of every hour from the one of every sixth

    def forward(self, f, **x):
        arrows, numbers = super().forward(f, **x)
        wind = self.tent @ x["wind"]                                                                 # [N, 193, 2]
        turn = -4 * math.pi / 23.9345 * torch.sin(torch.deg2rad(x["place"][:, :1]))                  # radians an hour, clockwise in the north
        moved = [self.layer(wind, turn, 1 / fade, day) for fade in FADE for day in (0, 24, 48)]
        return torch.cat([arrows, torch.stack(moved, 1), x["wind"][:, 12:]], 1), numbers

    def layer(self, wind, turn, fade, start):
        """Mean speed of the layer during the 24 hours after `start`. Every hour of wind goes on for hours, turning and fading: the sum of z ** m, z = exp(-fade + i turn)."""
        first = self.hours.clamp(min=start + 1) - self.hours                                         # from here on that wind counts, and until the end of the day
        a, b = self.power(turn, fade, first)
        c, d = self.power(turn, fade, start + 25 - self.hours)
        x, y = 1 - math.exp(-fade) * torch.cos(turn), -math.exp(-fade) * torch.sin(turn)
        there = (self.hours <= start + 24).float() / (x * x + y * y)
        re, im = ((a - c) * x + (b - d) * y) * there, ((b - d) * x - (a - c) * y) * there
        east, north = wind[..., 0], wind[..., 1]
        return torch.stack([(re * east - im * north).sum(1), (re * north + im * east).sum(1)], 1) * fade / 24

    @staticmethod
    def power(turn, fade, m):
        size = torch.exp(-fade * m.clamp(min=0))
        return size * torch.cos(turn * m), size * torch.sin(turn * m)
