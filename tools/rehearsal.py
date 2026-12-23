"""Rehearse the whole contest on past nights, with the very code that runs it live.

Six files are trained only on nights before 22 November 2026. Then the nightly job is started for every
day from 25 November on, as if those days were today, and four of the files are "locked" on the way.

    python tools/rehearsal.py --data nights.npz more.npz --cache cache --out rehearsal

What differs from a live night: buoy reports are read today, so reports that came in late are there, and
forecasts of currents are marked as missing, because nobody keeps them.
"""

import argparse
import datetime as dt
import hashlib
import pathlib

import numpy as np

from lastping.locks import lock_text
from lastping.record import Record
from lastping.sources import Sources, midnight
from lastping.validator import run_once
from lastping.view import publish

TRAIN_UNTIL, FIRST, LAST = np.datetime64("2026-11-21"), dt.date(2026, 11, 25), dt.date(2026, 12, 23)
BASES = {"starter": ("starter", [0], False), "plain": ("plain", [0], False), "strong": ("strong", [0], False)}
RECIPES = {"wind": ("wind", [0], False), "wind-seed": ("wind", [1], False), "wind-five": ("wind", [0, 1, 2, 3, 4], True)}
LOCKS = [("past-winds", "wind", dt.date(2026, 11, 25), "Past winds", "learns from the track how much this object catches the wind"),
         ("exact-copy", "wind", dt.date(2026, 11, 27), "Exact copy", "the same file under another name"),
         ("same-recipe", "wind-seed", dt.date(2026, 11, 29), "Same recipe, new luck", "trained again with another random start"),
         ("five-networks", "wind-five", dt.date(2026, 12, 4), "Five networks", "four times the examples, average of five networks")]


def train(name, recipe, paths, folder):
    from lastping.kit.dataset import Dataset
    from lastping.kit.net import KINDS, export
    from lastping.kit.train import assemble, features, fit

    kind, seeds, more = recipe
    d = Dataset.load(*paths[: 2 if more else 1])
    d = d.pick(d.night <= TRAIN_UNTIL)
    f = features(KINDS[kind][0], d.inputs)
    heads = [fit(kind, f, d.xy, s, epochs=12 if more else None, log=print) for s in seeds]
    export([assemble(kind, h) for h in heads], folder / f"{name}.onnx")


class PaperChain:
    """Holds the locks of the rehearsal. Nothing here is a real blockchain, and the record says so."""

    def __init__(self, files):
        self.now, self.web = None, {}
        self.all = []
        for i, (name, file, day, *_) in enumerate(LOCKS):
            body, url = (files / f"{file}.onnx").read_bytes(), f"https://rehearsal.invalid/{name}.onnx"
            self.web[url] = body
            self.all.append({"hotkey": name, "text": lock_text(name, hashlib.sha256(body).hexdigest(), url), "block": i + 1,
                             "index": 0, "block_hash": "", "locked_at": (midnight(day) + dt.timedelta(hours=20)).timestamp()})

    def locks(self, seen=()):
        return [dict(x) for x in self.all if x["locked_at"] <= self.now.timestamp() and (x["hotkey"], x["block"]) not in seen]

    def fetch(self, url):
        return self.web[url]

    def uids(self):
        return {"owner": 0, **{x["hotkey"]: i + 1 for i, x in enumerate(self.all)}}

    def owner_uid(self):
        return 0

    def set_weights(self, weights):
        return {"ok": True, "rehearsal": True}

    def publish_fingerprint(self, night, value):
        return None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", nargs=2, required=True)
    a.add_argument("--cache", required=True)
    a.add_argument("--out", required=True)
    a = a.parse_args()
    out = pathlib.Path(a.out)
    files = out / "trained"
    files.mkdir(parents=True, exist_ok=True)
    for name, recipe in {**BASES, **RECIPES}.items():
        if not (files / f"{name}.onnx").exists():
            train(name, recipe, a.data, files)

    from lastping import validator

    validator.BASE_FILES = files
    record, chain, sources = Record(out / "record"), PaperChain(files), Sources(a.cache, offline=True)
    record.write("start.json", {"first_night": str(FIRST), "replay": True, "trained_until": str(TRAIN_UNTIL)})
    record.write("labels.json", {"starter": {"name": "Starter network"}, "plain": {"name": "Plain formula"},
                                 "strong": {"name": "Strong formula"},
                                 **{n: {"name": t, "about": w, "ours": True} for n, _, _, t, w in LOCKS}})
    day = FIRST
    while day <= LAST:
        chain.now = midnight(day) + dt.timedelta(hours=6.5)
        line = run_once(chain.now, record, sources, chain)
        day += dt.timedelta(days=1)
    publish(record, now=chain.now)
    for k, v in line["verdicts"].items():
        print(k, v["status"], v["ratio"] and round(v["ratio"], 4), v["against"], round(line["shares"].get(k, 0), 4))
    print("burned", round(line["burned"], 4))


if __name__ == "__main__":
    main()
