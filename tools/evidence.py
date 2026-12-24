"""The tables of docs/evidence.md, computed from a record.

    python tools/evidence.py

Only nights that every champion and every published file have answered are used, so all rows are about the same questions.
With --rare, the last table asks one file again, as trackers that report only every few hours would ask it (some minutes).
"""

import argparse

import numpy as np

from lastping.config import HORIZONS, RECORD_URL
from lastping.kit.dataset import thin
from lastping.record import open_record
from lastping.runner import predict
from lastping.score import area90_km2, limited, loss, swept_km2
from lastping.validator import yardstick


def middle(maps):
    w = maps[..., :1]
    return (w * maps[..., 1:3]).sum(2) / np.maximum(w.sum(2), 1e-9)


def same_nights(index):
    """The files on the line, best last, and the nights that all of them have answered."""
    names = {e["key"]: e["label"].get("name", e["key"]) for e in index["line"] if e["status"] in ("base", "champion")}
    return names, [n["night"] for n in index["nights"] if all(k in index["scores"].get(n["night"], {}) for k in names)]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--rare", metavar="FILE", help="also examine this file, for example five-networks, on rare reports")
    a = a.parse_args()
    record = open_record(a.record)
    index = record.read("index.json")
    names, nights = same_nights(index)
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
            score.setdefault(k, []).append(index["scores"][n][k][0])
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
    gaps(record, index, names)
    one, five = halves(record, nights, keys[-1])
    print(f"\nOne and the same file on two random halves of the buoys: {one:.1%} apart on a typical night, {five:.1%} over five nights")
    if a.rare:
        rare(record, nights, next(e for e in index["line"] if a.rare in (e["key"], e["hotkey"])))


def gaps(record, index, names):
    """Some buoys of the exam cannot be found after 24 hours and turn up later. Are the maps as honest for them as for the others?"""
    print("\nNot found after 24 hours, found after 48 or 72\n\n| | how often | inside the area said to hold 90% | all other buoys |\n|---|--:|--:|--:|")
    for k, name in names.items():
        quiet, other, times = [], [], 0
        for n in (n["night"] for n in index["nights"] if k in index["scores"].get(n["night"], {})):
            m, xy = record.maps(n, k), record.truth(n)
            s = swept_km2(m, xy)
            inside, late = np.where(np.isfinite(s), s <= area90_km2(m), np.nan)[:, 1:], np.isnan(xy[:, 0, 0]) & np.isfinite(xy[:, 1:, 0]).any(1)
            quiet.append(inside[late].ravel()), other.append(inside[~late].ravel())
            times += late.sum()
        print(f"| {name} | {times} | {np.nanmean(np.concatenate(quiet)):.0%} | {np.nanmean(np.concatenate(other)):.0%} |")


def halves(record, nights, key):
    """How much luck would decide if every file got questions of its own."""
    dice, ours = np.random.default_rng(1), []
    for n in nights:
        xy = record.truth(n)
        v = limited(loss(record.maps(n, key), xy), yardstick(record, n, xy))
        ours.append(np.nanmean(v[np.isfinite(v).any(1)], 1))

    def apart(v):
        i, half = dice.permutation(len(v)), len(v) // 2
        return v[i[:half]].mean() - v[i[half:]].mean()

    typical = lambda d: float(np.median(np.abs(np.exp(d) - 1)))
    return (typical([apart(v) for v in ours for _ in range(300)]),
            typical([np.mean([apart(v) for v in ours[k:k + 5]]) for k in range(len(ours) - 4) for _ in range(300)]))


def rare(record, nights, entry):
    """The same nights for a tracker that saves its battery: of every so many hours only the first report stays."""
    print(f"\nReports are rare, {entry['label'].get('name', entry['key'])}\n\n| one report every | typical miss after 24 h | 48 h | 72 h | area by the whole score "
          "| inside its 90% area, 24 h | 48 h | 72 h |\n|---|--:|--:|--:|--:|--:|--:|--:|")
    first = None
    for every in (1, 3, 6, 12, 24):
        maps, truth = [], []
        for n in nights:
            p = record.package(n)
            maps.append(predict(record.file(entry["sha256"]), thin(p.inputs, np.full(len(p), float(every)))).maps)
            truth.append(record.truth(n))
        m, xy = np.concatenate(maps), np.concatenate(truth)
        value, swept = np.nanmean(loss(m, xy)), swept_km2(m, xy)
        inside = np.nanmean(np.where(np.isfinite(swept), swept <= area90_km2(m), np.nan), 0)
        first = value if first is None else first
        miss = np.nanmedian(np.hypot(*np.moveaxis(xy - middle(m), -1, 0)), 0)
        print(f"| {'hour' if every == 1 else f'{every} hours'} | {' | '.join(f'{x:.1f} km' for x in miss)} | "
              f"{'' if every == 1 else f'{np.exp(value - first) - 1:+.0%}'} | {' | '.join(f'{x:.0%}' for x in inside)} |", flush=True)


if __name__ == "__main__":
    main()
