"""The command line: `lastping --help`."""

import argparse
import datetime as dt
import hashlib
import math
import pathlib
import sys
import time

from . import config
from .config import EXAM_DAYS, HORIZONS, MARGIN, NETWORK, RECORD_URL, TRAINING

UTC = dt.timezone.utc


def main(argv=None):
    p = argparse.ArgumentParser(prog="lastping", description="Where is it now? Find drifting objects after their last signal.")
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    def add(name, call, text, *options):
        c = sub.add_parser(name, help=text, description=text)
        for flags, more in options:
            c.add_argument(*flags, **more)
        c.set_defaults(call=call)

    record = (["--record"], {"default": RECORD_URL, "help": "folder or web address of a record"})
    net = [(["--network"], {"default": NETWORK}), (["--netuid"], {"type": int, "default": config.NETUID})]
    keys = [(["--wallet"], {"default": "default", "help": "name of your wallet (coldkey)"}),
            (["--hotkey"], {"default": "default"}), (["--wallet-path"], {})]
    file = (["file"], {"type": pathlib.Path, "help": "your ONNX file"})
    add("exam", exam, "examine a file on recorded nights, exactly as the subnet does", file, record,
        (["--nights"], {"type": int, "default": 14}))
    add("train", train, "train the starter network and write one ONNX file", (["out"], {"type": pathlib.Path}),
        (["--data"], {"nargs": "+", "default": TRAINING, "help": "training set files or addresses, by default the published set"}),
        (["--kind"], {"default": "starter", "choices": ["starter", "wind", "plain", "strong"]}),
        (["--seed"], {"type": int, "default": 0}), (["--until"], {"help": "last night to learn from, for example 2026-12-05"}))
    add("dataset", dataset, "make a training set from the public sources, or from the finished nights of a record",
        (["first"], {"help": "first night, 2026-12-01"}), (["last"], {"help": "last night"}), (["out"], {}),
        (["--from-record"], {"metavar": "RECORD", "help": "take the nights of this record, no other download is needed"}),
        (["--cache"], {"default": "cache"}), (["--hours"], {"default": "0", "help": "start hours, for example 0,6,12,18"}))
    add("join", join, "register your hotkey in the subnet", *net, *keys)
    add("lock", lock, "write the fingerprint of your file to the chain", file,
        (["--url"], {"required": True, "help": "https address where everyone can download this very file"}), record, *net, *keys)
    add("status", status, "show the line of champions", record)
    add("verify", verify, "recompute one night, or all of them, from the record", (["night"], {"help": "2027-01-02, or all"}), record,
        (["--rebuild"], {"action": "store_true", "help": "also rebuild the question from the public sources"}),
        (["--chain"], {"action": "store_true", "help": "also look up on the chain when the fingerprint was written"}), *net)
    add("run", run, "do the validator's work: ask, answer, score, pay", (["--record"], {"required": True}), *net, *keys,
        (["--no-chain"], {"action": "store_true", "help": "keep the record only, send nothing"}),
        (["--every"], {"type": float, "help": "repeat after so many hours"}))
    a = p.parse_args(argv)
    try:
        return a.call(a) or 0
    except (OSError, ValueError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


# --- for miners ----------------------------------------------------------------------------


def _finished(record, count):
    """Finished nights of a record. While the live one is young, the rehearsal beside it is used."""
    from .record import open_record

    done = [n for n in record.nights() if record.has(f"nights/{n}/scores.json")]
    if len(done) < EXAM_DAYS and hasattr(record, "url"):
        old = open_record(record.url + "/rehearsal")
        nights = [n for n in old.nights() if old.has(f"nights/{n}/scores.json")]
        if nights:
            print("the live record has fewer than five finished nights, using the rehearsal nights")
            return old, nights[-count:]
    return record, done[-count:]


def exam(a):
    from .record import open_record
    from .runner import BadModel, predict
    from .validator import grade

    record, nights = _finished(open_record(a.record), a.nights)
    if not nights:
        raise ValueError("this record has no finished night yet")
    best = record.read("index.json")["best"] if record.has("index.json") else record.read("line.json")["best"]
    print(f"{'night':12}{'yours':>9}{'best':>9}{'area':>9}   km2 to search after 24 / 48 / 72 h, seconds")
    mine, bar = [], []
    for n in nights:
        try:
            answer = predict(a.file, record.package(n).inputs)
        except BadModel as why:
            print(f"{n}: this file would fail: {why}")
            return 1
        g, theirs = grade(answer.maps, record.truth(n)), record.read(f"nights/{n}/scores.json")
        mine.append(g["score"])
        bar.append(theirs.get(best, theirs["starter"])["score"])
        print(f"{n!s:12}{mine[-1]:9.4f}{bar[-1]:9.4f}{math.exp(mine[-1] - bar[-1]) - 1:+9.1%}   "
              + " / ".join(f"{v:.0f}" for v in g["swept_km2"]) + f", {answer.seconds:.1f}")
    ratio = [math.exp(sum(mine[i:i + EXAM_DAYS]) / EXAM_DAYS - sum(bar[i:i + EXAM_DAYS]) / EXAM_DAYS)
             for i in range(len(nights) - EXAM_DAYS + 1)]
    print(f"\nagainst the best file ({best}): {math.exp((sum(mine) - sum(bar)) / len(mine)) - 1:+.1%} search area")
    if ratio:
        print(f"an exam needs {-MARGIN:+.0%} over {EXAM_DAYS} nights: {sum(r <= 1 - MARGIN for r in ratio)} of {len(ratio)} windows pass")


def _local(where):
    """A file on this computer. Published parts of the training set are downloaded once."""
    if not str(where).startswith(("https://", "http://")):
        return where
    from .record import open_record

    folder, name = str(where).rsplit("/", 1)
    store = open_record(folder)
    if not store.has(name):
        raise ValueError(f"there is no {where}")
    return store.root / name


def train(a):
    import numpy as np

    from .kit.dataset import Dataset
    from .kit.net import KINDS, export
    from .kit.train import assemble, features, fit

    d = Dataset.load(*[_local(x) for x in a.data])
    if a.until:
        d = d.pick(d.night <= np.datetime64(a.until))
    print(f"{len(d)} questions from {len(np.unique(d.night))} nights, the last one {d.night.max()}")
    head = fit(a.kind, features(KINDS[a.kind][0], d.inputs), d.xy, a.seed, log=print)
    export([assemble(a.kind, head)], a.out)
    print(f"written: {a.out}. Next: lastping exam {a.out}")


def dataset(a):
    from .kit.dataset import from_record, make
    from .record import open_record
    from .sources import Sources

    first, last = dt.date.fromisoformat(a.first), dt.date.fromisoformat(a.last)
    nights = [first + dt.timedelta(days=k) for k in range((last - first).days + 1)]
    if a.from_record:
        d, missing = from_record(nights, open_record(a.from_record))
    else:
        d, missing = make(nights, Sources(a.cache), [int(h) for h in a.hours.split(",")])
    d.save(a.out)
    print(f"{len(d)} questions written to {a.out}")
    for night, hour, why in missing:
        print(f"left out {night} {hour:02d}:00: {why}")


def _chain(a, sign=True):
    from .chain import Chain, open_wallet
    from .record import open_record

    netuid = a.netuid
    if netuid is None:
        netuid = (open_record(getattr(a, "record", None) or RECORD_URL).read("index.json") or {}).get("netuid")
    if netuid is None:
        raise ValueError("no subnet number: give it with --netuid")
    return Chain(a.network, netuid, open_wallet(a.wallet, a.hotkey, a.wallet_path) if sign else None)


def join(a):
    chain = _chain(a)
    if chain.wallet.hotkey.ss58_address in chain.uids():
        print("this hotkey is already registered")
        return 0
    done = chain.join(chain.wallet)
    print("registered" if done["ok"] else f"failed: {done['note']}")
    return 0 if done["ok"] else 1


def lock(a):
    from .locks import fetch
    from .record import open_record
    from .runner import predict
    from .sources import midnight

    body = a.file.read_bytes()
    sha = hashlib.sha256(body).hexdigest()
    if fetch(a.url) != body:
        raise ValueError("the address does not serve this very file")
    record, nights = _finished(open_record(a.record), 1)
    if nights:
        predict(a.file, record.package(nights[-1]).inputs)
        print("the file answers a whole night within the limits")
    chain = _chain(a)
    done = chain.lock(chain.wallet, sha, a.url)
    if not done["ok"]:
        print(f"failed: {done['note']}")
        return 1
    night = dt.datetime.now(UTC).date() + dt.timedelta(days=1)
    result = midnight(night) + dt.timedelta(days=EXAM_DAYS - 1, hours=HORIZONS[-1] + 6)
    print(f"locked {sha[:16]}... First exam night: {night}. Verdict: {result:%Y-%m-%d %H:%M} UTC, if no night is skipped.")
    print("Keep the file at its address until the first night has been asked.")


def status(a):
    from .record import open_record

    x = open_record(a.record).read("index.json")
    if not x:
        raise ValueError("no record there")
    where = "rehearsal on past nights, without a chain" if x["replay"] else "not on the chain yet"
    print((f"subnet {x['netuid']} on {x['network']}" if x["netuid"] is not None else where) + f", updated {x['updated_at']}")
    for r in x["line"]:
        name = r["label"].get("name") or r["key"][:12]
        if r["status"] == "base":
            print(f"  {name:24}{r['note']}")
            continue
        area = "" if r["ratio"] is None else f"{r['ratio'] - 1:+.1%} area"
        print(f"  {name:24}{r['status'] or '':10}{len(r['days'])} nights  {area:14}{r['share']:7.2%}  {r['why'] or r['note'] or ''}")
    print(f"  {'burned':49}{x['burned']:16.2%}")


# --- for everyone who does not want to believe us -----------------------------------------------


def verify(a):
    from . import validator
    from .record import open_record
    from .sources import Sources

    record = open_record(a.record)
    sources = Sources(record.root / "raw", have=lambda name: record.has("raw/" + name)) if a.rebuild else None
    nights = [n for n in record.nights() if (record.night(n) or {}).get("valid")]
    if a.night != "all":
        nights = [dt.date.fromisoformat(a.night)]
    bad = 0
    chain = _chain(a, sign=False) if a.chain else None
    for n in nights:
        print(n)
        bad += len(validator.verify(record, n, sources, chain=chain))
    print("everything matches" if not bad else f"does not match in {bad} place{'s' * (bad > 1)}")
    return 1 if bad else 0


# --- for the validator ------------------------------------------------------------------------------


def run(a):
    from .record import Record
    from .sources import Sources
    from .validator import run_once
    from .view import publish

    record = Record(a.record)
    sources = Sources(record.root / "raw")
    while True:
        chain = None if a.no_chain else _chain(a)
        now = dt.datetime.now(UTC)
        run_once(now, record, sources, chain, lambda text: print(f"{dt.datetime.now(UTC):%H:%M:%S} {text}", flush=True))
        publish(record, sources, a.network if chain else None, chain and chain.netuid)
        record.tidy(now)
        if not a.every:
            return 0
        time.sleep(a.every * 3600)


if __name__ == "__main__":
    sys.exit(main())
