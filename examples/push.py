"""An own idea in a few lines: twice the wind pushes four times as hard. The networks see the wind itself, so tell them about the push as well.

    lastping train my.onnx --kind button --idea push.py --until exam
    lastping exam my.onnx

`f` holds what the kit has worked out already. Every input of the exam (docs/miner.md) comes by its own name, here `wind`. Give back arrows,
[questions, any number, 2] east and north, and plain numbers, [questions, any number]. The kit turns the arrows so that all drifts point the same way.
"""

import torch


class Idea(torch.nn.Module):
    def forward(self, f, wind, **x):
        # wind: [questions, 33, 2] in m/s, every six hours. Number 20 is midnight
        speed = torch.sqrt((wind * wind).sum(-1, keepdim=True) + 1e-6)
        push = wind * speed
        # three days before midnight and three after it
        days = [slice(20 + 4 * d, 25 + 4 * d) for d in range(-3, 3)]
        arrows = torch.stack([push[:, d].mean(1) for d in days], 1)
        # the strongest wind of each day
        numbers = torch.cat([speed[:, d].amax(1) for d in days], 1)
        return arrows, numbers
