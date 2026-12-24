"""Doubts a scientist would raise, answered with the published training set.

    python tools/checks.py --data training/2026-*.npz --anchor training/anchor.csv

All files learn from nights up to 21 November and are examined from 25 November on, on the same questions.
"""

import argparse
import csv
import zlib

import numpy as np

from lastping.config import HORIZONS, WIND_HOURS
from lastping.kit.dataset import Dataset
from lastping.kit.train import KINDS, draw, features, fit, lessons
from lastping.score import loss

PAST = [i for i, h in enumerate(WIND_HOURS) if h < 0]


def borrowed_winds(d):
    """The same questions, but the past winds are those of another buoy on the same night."""
    wind, order = d.inputs["wind"].copy(), np.random.default_rng(0)
    for night in np.unique(d.night):
        i = np.flatnonzero(d.night == night)
        wind[np.ix_(i, PAST)] = d.inputs["wind"][np.ix_(order.permutation(i), PAST)]
    return Dataset({**d.inputs, "wind": wind}, d.xy, d.buoy, d.night, d.hour)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", nargs="+", required=True)
    a.add_argument("--anchor", required=True, help="table of buoy and reading of its sea anchor sensor")
    a.add_argument("--only", type=int, help="number of one check")
    a = a.parse_args()
    d = Dataset.load(*a.data)
    d = d.pick(d.hour == 0)
    pull = {code: float(v) for code, v in list(csv.reader(open(a.anchor)))[1:]}
    pull = np.array([pull.get(b, np.nan) for b in d.buoy])
    half = np.array([zlib.crc32(b.encode()) % 2 for b in d.buoy])
    old, new = d.night <= np.datetime64("2026-11-21"), d.night >= np.datetime64("2026-11-25")
    ready = {}

    def losses(kind, learn, test, data=d, name="real"):
        """Loss of a file that learned from some questions as `lastping train` does it, on others."""
        wind = KINDS[kind][0]
        if (name, wind) not in ready:
            ready[name, wind] = features(wind, data.inputs)
        head = fit(kind, *lessons(kind, {k: v[learn] for k, v in data.inputs.items()}, data.xy[learn]))
        return loss(draw([head], [{k: v[test] for k, v in ready[name, wind].items()}]), data.xy[test])

    def show(text, one, other):
        m = np.isfinite(one)
        change = np.exp(one[m].mean() - other[m].mean()) - 1
        print(f"{text}: {change:+.1%} area ({m.any(1).sum():,} questions)", flush=True)

    if a.only in (None, 1):
        never_seen_buoys(losses, show, old, new, half)
    if a.only in (None, 2):
        never_seen_kind(losses, show, old, new, pull)
    if a.only in (None, 3):
        borrowed(losses, show, old, new, d)
    if a.only in (None, 4):
        ageing(losses, show, d)
    if a.only in (None, 5):
        maps_only(d, old, new, pull)


def never_seen_buoys(losses, show, old, new, half):
    print("\n1. Buoys it has never seen: learned from one half of the buoys, examined on the other half")
    never = losses("wind", old & (half == 0), new & (half == 1))
    show("   network against plain formula", never, losses("plain", old & (half == 0), new & (half == 1)))
    show("   network that knew these buoys against one that did not", losses("wind", old, new & (half == 1)), never)


def never_seen_kind(losses, show, old, new, pull):
    print("\n2. A kind it has never seen: learned only from buoys that hang on a sea anchor, examined on buoys that float freely")
    fixed, free = pull >= 20, pull < 10
    never = losses("wind", old & fixed, new & free)
    show("   network against plain formula", never, losses("plain", old & fixed, new & free))
    show("   network that learned from all old buoys, free ones among them, against one that learned from sea anchors only", losses("wind", old, new & free), never)


def borrowed(losses, show, old, new, d):
    print("\n3. Does it really learn how the object follows the wind? Past winds taken from another buoy of the same night")
    starter = losses("starter", old, new)
    show("   with its own past winds, against the starter network that sees none", losses("wind", old, new), starter)
    show("   with borrowed past winds, against the starter network", losses("wind", old, new, borrowed_winds(d), "borrowed"), starter)


def ageing(losses, show, d):
    print("\n4. Does a file grow old? Examined from 9 December on")
    late, day = d.night >= np.datetime64("2026-12-09"), np.datetime64
    early = losses("wind", d.night <= day("2026-11-03"), late)
    show("   21 nights from 14 October on, against 21 nights from 1 November on", early,
         losses("wind", (d.night >= day("2026-11-01")) & (d.night <= day("2026-11-21")), late))
    show("   21 nights from 14 October on, against all 39 nights until 21 November", early,
         losses("wind", d.night <= day("2026-11-21"), late))


def maps_only(d, old, new, pull):
    """The best formula that knows no track: current and wind, each turned and stretched as fits best, for all buoys or for each kind."""
    print("\n5. What a drift calculator does: only the maps of current and wind, with the best possible settings. Typical miss")
    south = d.inputs["place"][:, 0] < 0
    number = lambda v: np.where(south, v[..., 0] - 1j * v[..., 1], v[..., 0] + 1j * v[..., 1])     # the south turns the other way
    wind, every = d.inputs["wind"], np.ones(len(pull), bool)
    kinds = [pull >= 20, pull < 10, ~(pull >= 20) & ~(pull < 10)]                                 # on a sea anchor, free, unknown
    for i, h in enumerate(HORIZONS):
        ahead = wind[:, [k for k, x in enumerate(WIND_HOURS) if 0 <= x <= h]].mean(1)
        x = np.stack([number(v) for v in (d.inputs["current"][:, 0, 2, 2], d.inputs["satellite"][:, 2, 2], ahead)], 1)
        y = number(d.xy[:, i])
        known, miss = np.isfinite(y), []
        for groups in ([every], kinds):
            far = np.full(len(y), np.nan)
            for g in groups:
                best = np.linalg.lstsq(x[known & old & g], y[known & old & g], rcond=None)[0]
                far[g] = np.abs(y - x @ best)[g]
            miss.append(np.median(far[known & new]))
        print(f"   after {h} hours: {miss[0]:.1f} km with one setting for all, {miss[1]:.1f} km with one for each kind of buoy", flush=True)


if __name__ == "__main__":
    main()
