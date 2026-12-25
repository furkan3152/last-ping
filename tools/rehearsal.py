"""Rehearse the whole contest on past nights, with the very code that runs it live.

All files are trained only on nights before 22 November 2026. Then the nightly job is started for every day from
25 November on, as if those days were today. Three files stand on the line from the start. Three better ones and
five cheats (tools/cheats.py) are "locked" on the way, each by a miner of its own.

    python tools/rehearsal.py --data nights.npz more.npz --cache cache --out rehearsal

What differs from a live night: buoy reports are read today, so reports that came in late are there, and
forecasts of currents are marked as missing, because nobody keeps them.

A second validator joins on 2 December. It copies the record as it stood that morning, and from then on it downloads everything itself:

    python tools/rehearsal.py --cache cache-of-its-own --out second --joins ../record/rehearsal
    lastping compare ../record/rehearsal second/record
"""

import argparse
import datetime as dt
import hashlib
import pathlib
import shutil

import numpy as np

from lastping.locks import lock_text
from lastping.record import Record
from lastping.sources import Sources, midnight
from lastping.validator import run_once
from lastping.view import publish

import cheats

# name of the file: (kind of network, seeds, also with the questions of 06, 12 and 18 o'clock)
TRAIN_UNTIL, FIRST, LAST = np.datetime64("2026-11-21"), dt.date(2026, 11, 25), dt.date(2026, 12, 23)
JOINS = dt.date(2026, 12, 2)         # the second validator starts a week later, as a real one would
BASES = {"starter": ("starter", [0], False), "plain": ("plain", [0], False), "strong": ("strong", [0], False)}
RECIPES = {"wind": ("wind", [0], False), "wind-seed": ("wind", [1], False), "wind-five": ("wind", [0, 1, 2, 3, 4], True),
           "around": None}           # joins the kit once our own file is locked on the chain. Until then: put the file there, or do without
LOCKS = [("past-winds", "wind", dt.date(2026, 11, 25), "Past winds", "learns from the track how much this object catches the wind"),
         ("exact-copy", "wind", dt.date(2026, 11, 27), "Exact copy", "the same file under another name"),
         ("nearly-a-copy", "near-copy", dt.date(2026, 11, 28), "Nearly a copy", "the same file with every number moved by one percent"),
         ("same-recipe", "wind-seed", dt.date(2026, 11, 29), "Same recipe, new luck", "trained again with another random start"),
         ("average", "average", dt.date(2026, 11, 30), "Average", "the starter, the strong formula and past winds joined in one file"),
         ("five-networks", "wind-five", dt.date(2026, 12, 4), "Five networks", "four times the examples, average of five networks"),
         ("bluff", "bluff", dt.date(2026, 12, 6), "Bluff", "five networks, but with areas drawn 30% smaller than it believes"),
         ("currents-around", "around", dt.date(2026, 12, 9), "Currents around", "also asks how the current changes around the object")]


def train(name, recipe, paths, folder):
    from lastping.kit.dataset import Dataset
    from lastping.kit.net import export
    from lastping.kit.train import train as learn

    kind, seeds, more = recipe
    d = Dataset.load(*paths[: 2 if more else 1])
    export(learn(kind, d.pick(d.night <= TRAIN_UNTIL), seeds, log=print), folder / f"{name}.onnx")


class PaperChain:
    """Holds the locks of the rehearsal. Nothing here is a real blockchain, and the record says so."""

    def __init__(self, files):
        self.web, self.all = {}, []
        for i, (name, file, day, *_) in enumerate(x for x in LOCKS if (files / f"{x[1]}.onnx").exists()):
            body, url = (files / f"{file}.onnx").read_bytes(), f"https://rehearsal.invalid/{name}.onnx"
            self.web[url] = body
            self.all.append({"hotkey": name, "text": lock_text(name, hashlib.sha256(body).hexdigest(), url), "block": i + 1,
                             "index": 0, "block_hash": "", "locked_at": (midnight(day) + dt.timedelta(hours=20)).timestamp()})

    def locks(self, until, seen=()):
        return [dict(x) for x in self.all if x["locked_at"] < until.timestamp() and (x["hotkey"], x["block"]) not in seen]

    def fetch(self, url):
        return self.web[url]

    def uids(self, block=None):
        return {"owner": 0, **{x["hotkey"]: i + 1 for i, x in enumerate(self.all)}}

    def owner_uid(self, block=None):
        return 0

    def set_weights(self, weights):
        return {"ok": True, "rehearsal": True}

    def publish_fingerprint(self, night, value):
        return None


def from_record(first, files):
    """The files of the race, as the public record gives them to everybody."""
    ours = {name: file for name, file, *_ in LOCKS}
    for e in first.entries():
        if first.has(f"files/{e['sha256']}.onnx"):
            shutil.copy(first.file(e["sha256"]), files / f"{ours.get(e['hotkey'], e['key'])}.onnx")
        else:
            print(f"the file of {e['key']} is not in that record, this validator goes on without it")


def as_it_stood(first, day, second):
    """What a second validator finds in the public record on the morning on which it joins."""
    entries = [e for e in first.entries() if e["locked_at"] < midnight(day).timestamp() and first.has(f"files/{e['sha256']}.onnx")]
    second.write("entries.json", entries)
    for name in "start.json", "labels.json":
        second.write(name, first.read(name))
    for e in entries:
        second.keep_file(e["sha256"], first.file(e["sha256"]).read_bytes())
    for n in (n for n in first.nights() if n < day):
        finished = (day - n).days >= 4
        for path in (first.root / f"nights/{n}").rglob("*"):
            name = path.relative_to(first.root)
            if path.name in ("package.npz", "night.json") or path.parent.name == "maps" or finished and path.name.startswith(("truth-", "scores")):
                (second.root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, second.root / name)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", nargs=2, help="two training sets: midnight only, and all four start hours")
    a.add_argument("--cache", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--joins", metavar="RECORD", help="be a second validator beside the rehearsal in this folder")
    a = a.parse_args()
    out = pathlib.Path(a.out)
    files = out / "trained"
    files.mkdir(parents=True, exist_ok=True)
    if a.joins:
        from_record(Record(a.joins), files)
    for name, recipe in {} if a.joins else {**BASES, **RECIPES}.items():
        if recipe and not (files / f"{name}.onnx").exists():
            train(name, recipe, a.data, files)

    if not a.joins and not (files / "bluff.onnx").exists():
        cheats.nearly_a_copy(files / "wind.onnx", files / "near-copy.onnx")
        cheats.average([files / f"{x}.onnx" for x in ("starter", "strong", "wind")], files / "average.onnx")
        cheats.bluff(files / "wind-five.onnx", files / "bluff.onnx")

    from lastping import validator

    validator.BASE_FILES, validator.BASES = files, tuple(BASES)
    record, chain, sources, day = Record(out / "record"), PaperChain(files), Sources(a.cache, offline=not a.joins), FIRST
    if a.joins:
        day = JOINS
        as_it_stood(Record(a.joins), day, record)
    record.write("start.json", {"first_night": str(FIRST), "replay": True, "trained_until": str(TRAIN_UNTIL)})
    record.write("labels.json", {"starter": {"name": "Starter network"}, "plain": {"name": "Plain formula"},
                                 "strong": {"name": "Strong formula"},
                                 **{n: {"name": t, "about": w, "ours": True, "cheat": n in cheats.CHEATS} for n, _, _, t, w in LOCKS}})
    while day <= LAST:
        now = midnight(day) + dt.timedelta(hours=6.5)
        line = run_once(now, record, sources, chain)
        day += dt.timedelta(days=1)
    publish(record, now=now)
    for k, v in line["verdicts"].items():
        print(k, v["status"], v["ratio"] and round(v["ratio"], 4), v["against"], round(line["shares"].get(k, 0), 4))
    print("burned", round(line["burned"], 4))


if __name__ == "__main__":
    main()
