"""What the first one-button miner looked at (the one of today knows the place and the season as well): the currents around the object as in around.py, the wind in steps of six hours, and what the wind
does to the top layer of the sea. It pushes that layer, the turning of the earth bends the push into circles, and friction ends it.

    lastping train my.onnx --kind wind --size 350 --networks 3 --autumn --idea button.py --until exam
    lastping exam my.onnx

Keep around.py in the same folder.
"""

import math
import pathlib
import runpy

import torch

Around = runpy.run_path(str(pathlib.Path(__file__).with_name("around.py")))["Idea"]
FADE = (8.0, 24.0, 72.0)                                                # hours until a push is down to a third
FIRST, LAST = -120.0, 72.0                                              # hours of the wind in the exam, six hours apart


class Idea(Around):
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
