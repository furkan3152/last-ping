"""An own idea for the network, in one small class: tell it where on Earth it is.

    lastping train my.onnx --kind wind --idea examples/where.py --until 2026-11-21
    lastping exam my.onnx

`f` holds the features we publish. Every input of the exam (docs/miner.md) comes by its own name, here `place`. Give back
arrows, [N, any, 2] east and north, and plain numbers, [N, any]. The kit turns the arrows so that all drifts point the same way.
"""

import torch


class Idea(torch.nn.Module):
    def forward(self, f, place, **x):
        lat, lon = torch.deg2rad(place[:, 0]), torch.deg2rad(place[:, 1])
        p = torch.stack([torch.cos(lat) * torch.cos(lon), torch.cos(lat) * torch.sin(lon), torch.sin(lat)], 1)      # a point on a globe
        numbers = torch.cat([p, p * p, p[:, :1] * p[:, 1:], p[:, 1:2] * p[:, 2:]], 1)
        return f["vectors"][:, :0], numbers                                # no arrows, nine numbers
