"""Can somebody win with many accounts and good luck alone?

Trains one recipe again and again with other random numbers. All these files know the same, so none of them deserves a coin. One is
the file to beat, every other one is locked by an account of its own before the first night. Then the real scores of real nights
decide, by our rules and by weaker ones.

    python tools/luck.py --data training/2026-*.npz --until 2026-11-21 --seeds 24
"""

import argparse
import datetime as dt
import itertools

import numpy as np

from lastping import line
from lastping.config import EXAM_DAYS, MARGIN, YARDSTICK
from lastping.kit.dataset import Dataset
from lastping.kit.train import KINDS, draw, features, fit, lessons
from lastping.runner import predict
from lastping.score import limited, loss
from lastping.sources import midnight
from lastping.validator import BASE_FILES


def race(table, days, exam=EXAM_DAYS, margin=MARGIN):
    """The first file is on the line, all others challenge it. Who gets in, and what does luck earn on an average day?"""
    kept, line.EXAM_DAYS, line.MARGIN = (line.EXAM_DAYS, line.MARGIN), exam, margin
    try:
        start = midnight(days[0]).timestamp() - 3600
        entries = [line.Entry(f"f{i}", f"account {i}", start, 0, i, base=i == 0) for i in range(len(table))]
        scores = {d: {f"f{i}": float(v) for i, v in enumerate(table[:, k])} for k, d in enumerate(days)}
        paid = []
        for k in range(len(days)):
            verdicts = line.decide(entries, scores, days[:k + 1])
            paid.append(sum(line.pay(entries, verdicts, scores, days[:k + 1]).values()))
        return sum(v.status == "champion" for v in verdicts.values()), np.mean(paid), np.max(paid)
    finally:
        line.EXAM_DAYS, line.MARGIN = kept


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", nargs="+", required=True)
    a.add_argument("--until", default="2026-11-21", help="learn from nights up to here")
    a.add_argument("--test", default="2026-11-25", help="examine nights from here on")
    a.add_argument("--kind", default="wind")
    a.add_argument("--seeds", type=int, default=24)
    a = a.parse_args()
    d = Dataset.load(*a.data)
    old, new = d.pick((d.night <= np.datetime64(a.until)) & (d.hour == 0)), d.pick((d.night >= np.datetime64(a.test)) & (d.hour == 0))
    nights = [n for n in np.unique(new.night) if np.isfinite(new.xy[new.night == n]).any((0, 2)).all()]       # all three truths are in
    (f, xy), g = lessons(a.kind, old.inputs, old.xy), features(KINDS[a.kind][0], new.inputs)
    ours = np.full(new.xy.shape[:2], np.nan)                                       # what the limit per question is counted from
    for n in nights:
        k = new.night == n
        ours[k] = loss(predict(BASE_FILES / f"{YARDSTICK}.onnx", {name: v[k] for name, v in new.inputs.items()}, seconds=60).maps, new.xy[k])
    table = []
    for seed in range(a.seeds):
        v = limited(loss(draw([fit(a.kind, f, xy, seed)], [g]), new.xy), ours)
        table.append([np.nanmean(v[new.night == n]) for n in nights])
        print(f"file {seed}: mean score {np.mean(table[-1]):.4f}", flush=True)
    table, days = np.array(table), [dt.date.fromisoformat(str(n)) for n in nights]

    exams = 1 - np.exp([table[j, k:k + EXAM_DAYS].mean() - table[i, k:k + EXAM_DAYS].mean()
                        for i, j in itertools.permutations(range(len(table)), 2) for k in range(len(days) - EXAM_DAYS + 1)])
    print(f"\n{len(days)} nights, {len(table)} equal files. If each one had to beat each other one: {(exams >= MARGIN).sum()} of {len(exams):,} "
          f"exams passed. The luckiest file needed {exams.max():.2%} less sea, {MARGIN:.0%} is asked for.\n")
    print(f"| {len(table) - 1} accounts, equal files | get in | of the pool, average day | luckiest day |\n|---|--:|--:|--:|")
    for name, rules in (("**Our rules**: all nights, five at least, 2% less sea", {}), ("One night is enough", {"exam": 1}),
                        ("Any step counts", {"margin": 0.0}), ("One night is enough and any step counts", {"exam": 1, "margin": 0.0})):
        n, mean, most = race(table, days, **rules)
        print(f"| {name} | {n} | {mean:.2%} | {most:.2%} |")


if __name__ == "__main__":
    main()
