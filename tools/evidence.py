"""The tables of docs/evidence.md, computed from a record.

    python tools/evidence.py --record https://furkan3152.github.io/last-ping-record/rehearsal

Only nights that every champion and every published file have answered are used, so all rows are about the same questions.
"""

import argparse

import numpy as np

from lastping.config import HORIZONS
from lastping.record import open_record
from lastping.score import area90_km2, loss, swept_km2


def middle(maps):
    w = maps[..., :1]
    return (w * maps[..., 1:3]).sum(2) / np.maximum(w.sum(2), 1e-9)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", required=True)
    record = open_record(a.parse_args().record)
    index = record.read("index.json")
    names = {e["key"]: e["label"].get("name", e["key"]) for e in index["line"] if e["status"] in ("base", "champion")}
    nights = [n["night"] for n in index["nights"] if all(k in index["scores"].get(n["night"], {}) for k in names)]
    miss, swept, inside, score, codes, still, going = {}, {}, {}, {}, set(), [], []
    for n in nights:
        p, xy = record.package(n), record.truth(n)
        codes |= set(p.code.tolist())
        day = -p.inputs["track"][:, 24]
        still.append(np.hypot(*np.moveaxis(xy, -1, 0)))
        going.append(np.stack([np.hypot(*(xy[:, i] - day * h / 24).T) for i, h in enumerate(HORIZONS)], 1))
        for k in names:
            m = record.maps(n, k)
            s = swept_km2(m, xy)
            miss.setdefault(k, []).append(np.hypot(*np.moveaxis(xy - middle(m), -1, 0)))
            swept.setdefault(k, []).append(s)
            inside.setdefault(k, []).append(np.where(np.isfinite(s), s <= area90_km2(m), np.nan))
            score.setdefault(k, []).append(np.nanmean(loss(m, xy)))
    asked = int(np.isfinite(np.concatenate(still)).sum())
    print(f"{len(nights)} nights, {nights[0]} to {nights[-1]}, {len(codes):,} buoys, {asked:,} places known\n")
    show = lambda v, d=1: " | ".join(f"{x:,.{d}f}" for x in v)
    print("Typical miss of the single best guess, km (median)\n\n| | 24 h | 48 h | 72 h |\n|---|--:|--:|--:|")
    print(f"| It stayed where it was | {show(np.nanmedian(np.concatenate(still), 0))} |")
    print(f"| It kept yesterday's speed | {show(np.nanmedian(np.concatenate(going), 0))} |")
    for k, name in names.items():
        print(f"| {name} | {show(np.nanmedian(np.concatenate(miss[k]), 0))} |")
    print("\nSea to search until it is found, km2 (median of a night, mean of the nights)\n\n| | 24 h | 48 h | 72 h |\n|---|--:|--:|--:|")
    for k in names:
        print(f"| {names[k]} | {show(np.mean([np.nanmedian(s, 0) for s in swept[k]], 0), 0)} |")
    print("\nFound inside the area said to hold 90%\n\n| | 24 h | 48 h | 72 h |\n|---|--:|--:|--:|")
    for k in names:
        print(f"| {names[k]} | {' | '.join(f'{x:.1%}' for x in np.nanmean(np.concatenate(inside[k]), 0))} |")
    print("\nWhole score: size of the search area compared with the file above it, and nights on which it was smaller\n\n| | area | nights |\n|---|--:|--:|")
    keys = list(names)
    for before, k in zip(keys, keys[1:]):
        d = np.array(score[k]) - np.array(score[before])
        print(f"| {names[k]} against {names[before]} | {np.exp(d.mean()) - 1:+.1%} | {(d < 0).sum()} of {len(d)} |")


if __name__ == "__main__":
    main()
