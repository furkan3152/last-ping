"""How often does a file pass the exam by luck alone?

Trains one recipe again and again with other random numbers, on the same nights. Every file then challenges every other one
in every window of five nights. None of them knows more than the others, so whoever passes was only lucky.

    python tools/luck.py --data training/*.npz --until 2026-11-21 --seeds 8
"""

import argparse
import itertools

import numpy as np

from lastping.config import EXAM_DAYS, FULL_PAY, MARGIN, PAY_DAYS
from lastping.kit.dataset import Dataset
from lastping.kit.train import KINDS, draw, features, fit
from lastping.score import loss


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", nargs="+", required=True)
    a.add_argument("--until", default="2026-11-21", help="learn from nights up to here")
    a.add_argument("--test", default="2026-11-25", help="examine nights from here on")
    a.add_argument("--kind", default="wind")
    a.add_argument("--seeds", type=int, default=8)
    a = a.parse_args()
    d = Dataset.load(*a.data)
    old, new = d.pick(d.night <= np.datetime64(a.until)), d.pick((d.night >= np.datetime64(a.test)) & (d.hour == 0))
    wind = KINDS[a.kind][0]
    f, g, nights = features(wind, old.inputs), features(wind, new.inputs), np.unique(new.night)
    table = []
    for seed in range(a.seeds):
        v = loss(draw([fit(a.kind, f, old.xy, seed)], [g]), new.xy)
        table.append([np.nanmean(v[new.night == n]) for n in nights])
        print(f"seed {seed}: mean score {np.nanmean(v):.4f}", flush=True)
    table = np.array(table)

    def steps(days):
        """How much better one file looks than another, over every window of so many nights."""
        return np.array([(table[j, k:k + days] - table[i, k:k + days]).mean() for i, j in itertools.permutations(range(a.seeds), 2)
                         for k in range(len(nights) - days + 1)])

    exam = 1 - np.exp(-steps(EXAM_DAYS))
    print(f"{len(exam)} exams of equal files: {(exam >= MARGIN).sum()} passed. The luckiest one was {exam.max():.2%} smaller, "
          f"{MARGIN:.0%} is needed.")
    share = np.maximum(steps(PAY_DAYS), 0) / FULL_PAY
    print(f"If all of them had been let in, luck would have earned {share.mean():.2%} of the pool on average, {share.max():.2%} at best.")


if __name__ == "__main__":
    main()
