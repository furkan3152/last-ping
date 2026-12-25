"""How the current changes around the object: where it will probably be, minus where it is, and how the flow turns and stretches.

    lastping train my.onnx --kind wind --size 384 --autumn --idea around.py --until exam
    lastping exam my.onnx

Our own entries with this idea: around.onnx, one small network, and currents-around.onnx, five of them.
"""

import torch

from lastping.kit.features import KM_DAY, solve, turn

SIDE = (-80.0, -40.0, 0.0, 40.0, 80.0)                                  # km, the grid of the exam


class Idea(torch.nn.Module):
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
