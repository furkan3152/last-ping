"""The command line: `lastping --help`."""

import argparse
import datetime as dt
import hashlib
import math
import pathlib
import runpy
import sys
import tempfile
import time

from . import __version__, config
from .config import (AUTUMN, BUILD_DELAY_H, DOWNLOAD_SECONDS, EXAM_DAYS, HORIZONS, MARGIN, MAX_PACE, NETWORK, OLDER, RACE_FILES, RECORD_URL, TRAINING,
                     TRUTH_DELAY_H, TWIN)
from .line import in_order
from .sources import midnight

UTC = dt.timezone.utc
_now = lambda: dt.datetime.now(UTC)
EXAM_NIGHTS = 14                # nights of the exam at home
EXTRAS = {"eccodes": "data", "netCDF4": "data", "torch": "train", "onnxscript": "train", "bittensor": "chain"}
TABLE = "table with the columns time (UTC), latitude, longitude, and id for more than one tracker, or a GPX file"
MODEL = "an ONNX file, for example one that `lastping train` has written"


def main(argv=None):
    p = argparse.ArgumentParser(prog="lastping", description="Where is it now? Find drifting objects after their last ping.")
    p.add_argument("--version", action="version", version=f"lastping {__version__}, version {config.RULES} of the rules")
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
    add("find", find, "map where silent trackers are now, from a table of their positions",
        (["track"], {"type": pathlib.Path, "help": TABLE}), record,
        (["--silent"], {"type": float, "default": 0, "metavar": "HOURS", "help": "only trackers that have sent nothing for so long"}),
        (["--hours"], {"type": float, "help": "hours after the last ping, by default until now"}),
        (["--file"], {"type": pathlib.Path, "help": "use this model file, not the best one of the record"}),
        (["--out"], {"type": pathlib.Path, "help": "write the maps to this JSON file"}), (["--now"], {"help": "pretend that it is this time (UTC)"}))
    add("trial", trial, "how good would the maps have been for your own trackers? Your tracks stay on this computer",
        (["track"], {"type": pathlib.Path, "help": TABLE}), record,
        (["--file"], {"type": pathlib.Path, "help": "use this model file, not the best one of the record"}),
        (["--out"], {"type": pathlib.Path, "help": "write every single case to this JSON file"}))
    add("exam", exam, "examine a file on recorded nights, exactly as the subnet does", file, record,
        (["--nights"], {"type": int, "default": EXAM_NIGHTS}),
        (["--practice"], {"action": "store_true", "help": "examine on the 14 nights that the page of the miner uses. They never change, so marks of different days can be compared"}))
    add("train", train, "train one of our networks or formulas and write it as one ONNX file", (["out"], {"type": pathlib.Path}),
        (["--data"], {"nargs": "+", "default": TRAINING, "help": "training set files or addresses, by default the published set"}),
        (["--autumn"], {"action": "store_true", "help": "learn from October to December 2025 too, another 59 MB. The five unpaid files have not"}),
        (["--more"], {"nargs": "+", "default": [], "metavar": "FILE", "help": "learn from these nights too, for example from `lastping dataset`"}),
        (["--kind"], {"default": "starter", "choices": ["starter", "wind", "button", "plain", "strong"],
                       "help": "button is the recipe of https://lastping.org/mine, the best that we know: five networks, and your idea in them"}),
        (["--networks"], {"type": int, "choices": range(1, config.COMPONENTS + 1), "metavar": "N",
                           "help": "average so many networks, each from another random start. A map has room for five. button takes five, the others one"}),
        (["--size"], {"type": int, "help": "how wide the two layers of a network are, 128 if you say nothing, 384 for button. A larger one needs more nights to learn from"}),
        (["--older"], {"action": "store_true", "help": "for button: learn from the nights of April to August too, and three times as long, as the longer ways of the page do"}),
        (["--looks"], {"type": float, "metavar": "MILLIONS", "help": "for button: so many questions each network sees, 4 if you say nothing, 12 with --older"}),
        (["--idea"], {"type": pathlib.Path, "help": "Python file with a class Idea: what your network should know as well (examples/where.py)"}),
        (["--device"], {"default": "cpu", "help": "cuda trains on a graphics card. You do not need one, but you can try more ideas in the same time"}),
        (["--seed"], {"type": int, "default": 0}), (["--until"], {"help": "last night to learn from, for example 2026-11-21, or the word exam: "
                                                                                "then your file knows as much as the one it meets in the exam at home, and no more"}))
    add("dataset", dataset, "make a training set from the public sources, or from the finished nights of a record",
        (["first"], {"help": "first night, 2026-12-01"}), (["last"], {"help": "last night"}), (["out"], {}),
        (["--from-record"], {"metavar": "RECORD", "help": "take the nights of this record, no other download is needed"}),
        (["--cache"], {"default": "cache"}), (["--hours"], {"default": "0", "help": "start hours, for example 0,6,12,18"}))
    add("join", join, "register your hotkey in the subnet", *net, *keys)
    add("lock", lock, "write the fingerprint of your file to the chain, before anybody can see the file", file,
        (["--url"], {"required": True, "help": "https address where you will put this very file afterwards"}),
        (["--check"], {"action": "store_true", "help": "send nothing, only check that the address serves the file"}),
        (["--force"], {"action": "store_true", "help": "lock even if that takes the place of an earlier file of yours"}), record, *net, *keys)
    add("say", say, "tell everybody how it went: your miner signs your words and writes them to the chain. Without words: read what all have said",
        (["words"], {"nargs": "?", "help": "up to 498 letters, and nothing private: nobody can take it back"}), record, *net, *keys)
    add("status", status, "show the line of champions", record)
    add("verify", verify, "recompute nights from the record", (["night"], {"help": "2027-01-02, or all, or a number: so many of the newest nights"}), record,
        (["--rebuild"], {"action": "store_true", "help": "also rebuild the question from the public sources and compare every buoy with NOAA's list"}),
        (["--chain"], {"action": "store_true", "help": "also compare the locks, the fingerprints and the weights with the chain"}), *net)
    add("compare", compare, "compare the records of two validators: do they pay the same?", (["record"], {}), (["other"], {}))
    add("run", run, "do the validator's work: ask, answer, score, pay", (["--record"], {"required": True}), *net, *keys,
        (["--no-chain"], {"action": "store_true", "help": "keep the record only, send nothing"}),
        (["--beside"], {"nargs": "+", "default": [RECORD_URL], "metavar": "RECORD",
                        "help": "records of other validators, for a file that its miner gave to them and not to us"}),
        (["--unsigned"], {"action": "store_true", "help": "ask, answer and score, but sign nothing, so that the record can be published first"}),
        (["--exam-only"], {"action": "store_true", "help": "no maps for silent buoys and for visitors of a page, only the exam"}),
        (["--every"], {"type": float, "help": "repeat after so many hours"}))
    a = p.parse_args(argv)
    try:
        return a.call(a) or 0
    except ImportError as e:
        extra = EXTRAS.get((e.name or "").split(".")[0])
        if not extra:
            raise
        print(f'error: {e.name} is missing. Install it with: pip install "lastping[{extra}]"', file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def _must_be_there(path, what):
    """Asked before anything else, so that nobody waits for a download or reads the head of a table because of a wrong
    file name."""
    if path.is_dir() or not path.exists():
        raise ValueError(f"{path}: there is no such file. It has to be {what}")


def _trackers(a):
    from . import tables

    _must_be_there(a.track, f"a {TABLE}")
    if a.file:
        _must_be_there(a.file, MODEL)
    trackers, zone = tables.read(a.track)
    if not zone:
        print(f"{a.track} names no time zone, its times are read as UTC", file=sys.stderr)
    return trackers


# --- for whoever has lost something -----------------------------------------------------------


def find(a):
    import json

    import numpy as np

    from . import watch
    from .record import open_record

    trackers = _trackers(a)
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(UTC)
    now = now.replace(tzinfo=now.tzinfo or UTC).timestamp()
    record, out, refused = open_record(a.record), [], 0
    for code in np.unique(trackers.code):
        r = type(trackers)(*(v[trackers.code == code] for v in (trackers.code, trackers.time, trackers.lat, trackers.lon)))
        silent = (now - r.time.max()) / 3600
        if silent < a.silent:
            print(f"{code} is not silent, its last ping came {silent:.0f} h ago")
            continue
        hour = a.hours or max(silent, 1)
        try:
            m = watch.find(record, str(code), r, min(hour, HORIZONS[-1]), a.file)
        except ValueError as e:
            refused += 1
            print(f"{code}: no map, because {e}")
            continue
        out.append(m)
        print(f"{code}: last ping {silent:.0f} h ago at {m['last_lat']}, {m['last_lon']}\n"
              f"  {m['hours']:.0f} h after it, look here first: {m['lat']}, {m['lon']}\n"
              f"  50% chance within {m['km2_half']:,} km2, 90% within {m['km2_90']:,} km2")
        if hour > HORIZONS[-1]:
            print(f"  the map ends {HORIZONS[-1]} hours after the last ping, so by now it is farther away and the area larger")
    if a.out:
        a.out.write_text(json.dumps(out, indent=1))
        print(f"written: {a.out}")
    return 1 if refused and not out else 0


def trial(a):
    import json

    import numpy as np

    from . import trial as own
    from . import watch
    from .record import open_record

    trackers = _trackers(a)
    record = open_record(a.record)
    rows, left = own.trial(record, trackers, a.file)
    print("\n".join(own.told(rows, left, len(np.unique(trackers.code)), next(iter(watch.nights_with_maps(record)), "never"))))
    if a.out:
        a.out.write_text(json.dumps(rows, indent=1))
        print(f"written: {a.out}")
    return 0 if rows else 1


# --- for miners ----------------------------------------------------------------------------


def _finished(record, count, practice=False):
    """Finished nights of a record. While the live one is young, or for practice, the rehearsal beside it is used: always the same nights, those of the page of the miner."""
    from .record import open_record

    done = [n for n in record.nights() if record.has(f"nights/{n}/scores.json")]
    if practice or len(done) < EXAM_DAYS:
        old = open_record(f"{getattr(record, 'url', record.root)}/rehearsal")
        nights = [n for n in old.nights() if old.has(f"nights/{n}/scores.json")]
        if nights:
            print("using the nights of the rehearsal" + ("" if practice else ", because the live record has fewer than five finished ones"))
            return old, nights[-count:]
    return record, done[-count:]


def _to_beat(live, record):
    """The best file of the live line. On rehearsal nights that is the same recipe, trained without those nights."""
    from .validator import BASES

    x = record.read("index.json") or record.read("line.json")
    if record is live:
        return x["best"]
    twins = {name: e["key"] for e in x["line"] for name in (e["key"], e["hotkey"]) if name}
    today = (live.read("index.json") or {}).get("best") or BASES[-1]        # before the first finished night: the best file we give away
    return twins.get(today, x["best"])


def _learned_until(path):
    """The last night a file has learned from, if its notes tell it."""
    import onnx

    return {p.key: p.value for p in onnx.load(str(path), load_external_data=False).metadata_props}.get("learned_until")


def _may_know(record, nights):
    """The last night a file may have learned from, so that its home exam says something about the real one."""
    start = record.read("start.json") or {}
    if start.get("replay"):
        return start["trained_until"]                                       # all files of the rehearsal had learned from the same nights
    published = TRAINING[-1].removesuffix(".npz").rsplit("_", 1)[1]         # everybody has this set, the unpaid files of the line learned from it too
    return max(published, str(nights[0] - dt.timedelta(days=HORIZONS[-1] // 24 + 1)))


def _home_exam(where, count, practice=False):
    """The record and the nights of an exam at home, the file to beat, and what it scored."""
    from .record import open_record

    live = open_record(where)
    record, nights = _finished(live, count, practice)
    if not nights:
        raise ValueError("this record has no finished night yet")
    best = _to_beat(live, record)
    bars = {n: record.read(f"nights/{n}/scores.json").get(best) for n in nights}
    nights = [n for n in nights if bars[n]]
    if not nights:
        raise ValueError(f"no finished night yet with an answer of the file to beat ({best})")
    return record, nights, best, bars


def _beside_ours(path, inputs):
    """How long a file takes beside our strong formula on this computer, and its answers. A file that is too slow for the subnet is refused."""
    from .runner import BadModel, pace
    from .validator import BASE_FILES, YARDSTICK

    times, run = pace(path, BASE_FILES / f"{YARDSTICK}.onnx", inputs)
    if times > MAX_PACE:
        raise BadModel(f"it takes {times:.1f} times as long as our strong formula, {MAX_PACE:g} times are allowed")
    return times, run


def _called(row):
    """The name of a file of the line, and for a miner without one the beginning of the address."""
    return row["label"].get("name") or (row["key"] if row["base"] else row["key"][:12])


def _in_front(where, nights, mine):
    """Lines about the files that were locked before and still wait, and how a new file does against each of them on the nights that both have answered."""
    from .record import open_record

    record, ours = open_record(where), dict(zip(map(str, nights), mine))
    x = record.read("index.json") or {"line": []}
    rows = [r for r in x["line"] if not r["base"] and r["status"] in ("ok", "waiting")]     # "ok" is a file before its first night
    if rows:
        yield (f"locked before yours and still waiting: {len(rows)}. Each of them has to be beaten too, "
               f"by {TWIN:.1%} while it waits, by up to {MARGIN:.0%} once it is in")
    for r in rows:
        both = [(ours[n], s[r["key"]][0]) for n, s in x["scores"].items() if n in ours and r["key"] in s]
        ahead = f"{math.exp(sum(a - b for a, b in both) / len(both)) - 1:+.1%} search area on {len(both)} night{'s' * (len(both) > 1)}" if both else "no night in common yet"
        yield f"  {_called(r):32}{ahead}"


def exam(a):
    return 1 if _examine(a.file, a.record, a.nights, a.practice) is None else 0


def _examine(file, where, count, practice=False):
    """The exam at home in words. Gives how much less sea the file needs than the one to beat, -0.26 for 26% less, or None if it would fail."""
    from .runner import BadModel, predict
    from .validator import grade, yardstick

    _must_be_there(file, MODEL)
    record, nights, best, bars = _home_exam(where, count, practice)
    print(f"{'night':12}{'yours':>9}{'best':>9}{'area':>9}   km2 to search after 24 / 48 / 72 h, seconds")
    mine, bar, times = [], [], None
    for n in nights:
        inputs = record.package(n).inputs
        try:
            times, answer = (times, predict(file, inputs)) if times else _beside_ours(file, inputs)
        except BadModel as why:
            print(f"{n}: this file would fail: {why}")
            return None
        xy = record.truth(n)
        g = grade(answer.maps, xy, yardstick(record, n, xy))
        mine.append(g["score"])
        bar.append(bars[n]["score"])
        print(f"{n!s:12}{mine[-1]:9.4f}{bar[-1]:9.4f}{math.exp(mine[-1] - bar[-1]) - 1:+9.1%}   "
              + " / ".join(f"{v:.0f}" for v in g["swept_km2"]) + f", {answer.seconds:.1f}")
    ratio = [math.exp(sum(mine[i:i + EXAM_DAYS]) / EXAM_DAYS - sum(bar[i:i + EXAM_DAYS]) / EXAM_DAYS)
             for i in range(len(nights) - EXAM_DAYS + 1)]
    ahead = math.exp((sum(mine) - sum(bar)) / len(mine))
    print(f"\nagainst the file to beat ({best}): {ahead - 1:+.1%} search area")
    if ratio:
        got = sum(r <= 1 - MARGIN for r in ratio)
        print(f"to get in, a file needs {-MARGIN:+.0%} or better over all its nights, {EXAM_DAYS} at least: {EXAM_DAYS} were enough in {got} of {len(ratio)} tries")
    if ahead > 1 - MARGIN:
        print("do not lock this file: it would become public without earning anything, and somebody else could build on it")
    for line in _in_front(where, nights, mine):
        print(line)
    print(f"your file takes {times:.1f} times as long as our strong formula on this computer, {MAX_PACE:g} times are allowed"
          + (f". It may enter, because {MAX_PACE:g} is the only limit. Below {MAX_PACE / 2:g} is advice, no rule: up to there nobody can call it too slow without being noticed" if times > MAX_PACE / 2 else ""))
    knows, fair = _learned_until(file), _may_know(record, nights)
    if knows is None:
        print(f"this counts only if your file has learned from no night after {fair}")
    elif knows > fair:
        print(f"too easy: your file has learned from nights up to {knows}. Compare with --until exam ({fair}), and learn from all nights again before you lock")
    return ahead - 1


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
    import torch

    from .kit.dataset import Dataset
    from .kit.net import export
    from .kit.train import train as learn

    try:
        torch.zeros(1).to(a.device)                                    # before the downloads
    except (RuntimeError, AssertionError):
        raise ValueError(f"PyTorch cannot use {a.device} here. Take its version for your graphics card from https://pytorch.org/get-started/locally, "
                         "or leave out --device") from None
    if a.kind != "button" and (a.older or a.looks):
        raise ValueError("--older and --looks belong to --kind button")
    idea = runpy.run_path(str(a.idea))["Idea"]() if a.idea else None   # first, for a wrong name costs a long download otherwise
    if idea is not None and any(p.requires_grad for p in idea.parameters()):
        print("note: nothing inside Idea is trained. Its layers stay as they start")
    if a.kind == "button":
        return _train_button(a, idea)
    d = Dataset.load(*[_local(x) for x in (*a.data, *[AUTUMN] * a.autumn, *a.more)])
    if a.until:
        until = _may_know(*_home_exam(RECORD_URL, EXAM_NIGHTS)[:2]) if a.until == "exam" else a.until
        d = d.pick(d.night <= np.datetime64(until))
    print(f"{len(d)} questions from {len(np.unique(d.night))} nights, the last one {d.night.max()}")
    export(learn(a.kind, d, range(a.seed, a.seed + (a.networks or 1)), log=print, idea=idea, size=a.size, device=a.device), a.out, d.night.max())
    print(f"written: {a.out}. Next: lastping exam {a.out}")


def _train_button(a, idea):
    """As the page does it: first a team that has not seen the nights of the exam at home, so that its mark is honest, and then the same from all nights for the race."""
    import numpy as np

    from .kit import button

    if a.size and a.size < 2 * button.PAIRS:                                     # before the downloads
        raise ValueError(f"--size has to be {2 * button.PAIRS} or more for --kind button")
    print("trying your idea on one question" if idea else "trying the recipe on one question")
    button.check(idea, a.networks or button.MEMBERS, a.size)
    older = _local(OLDER + "index.txt").read_text().split()
    if not a.older:                                      # the quick way of the page: the months from September to March
        older = [name for name in older if not 4 <= int(name[5:7]) <= 8]
    print(f"looking at every night once, this takes some minutes. The first time it downloads {670 if a.older else 410} MB")
    lessons = button.look([_local(x) for x in (*a.data, AUTUMN, *[OLDER + name for name in older], *a.more)], idea, print)
    until = _may_know(*_home_exam(RECORD_URL, EXAM_NIGHTS, practice=True)[:2]) if a.until in (None, "exam") else a.until
    learn = lambda **k: button.train(lessons, idea=idea, seed=a.seed, members=a.networks or button.MEMBERS, size=a.size, device=a.device, log=print,
                                     looks=1e6 * a.looks if a.looks else (3 if a.older else 1) * button.LOOKS, **k)
    print(f"learning from the nights up to {until}")
    team, last = learn(until=until)
    if a.until:
        a.out.write_bytes(button.to_file(team, {"learned_until": last}))
        print(f"written: {a.out}. Next: lastping exam {a.out} --practice")
        return
    trial = a.out.with_name(f"{a.out.stem}-trial.onnx")
    trial.write_bytes(button.to_file(team, {"learned_until": last}))
    ahead = _examine(trial, RECORD_URL, EXAM_NIGHTS, practice=True)
    if ahead is None:
        return 1
    print("\nlearning once more, now from all nights")
    team, last = learn(when=np.datetime64(dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=14)))
    a.out.write_bytes(button.to_file(team, {"learned_until": last, "practice": f"{ahead:.4f}", "way": "own"}))
    print(f"written: {a.out}, the file for the race. What it can do was measured with {trial}: {ahead:+.1%}. "
          "Hand it in with your miner at https://lastping.org/mine#own, or with lastping lock")


def dataset(a):
    from .kit.dataset import from_record, make
    from .record import open_record
    from .sources import Sources

    first, last = dt.date.fromisoformat(a.first), dt.date.fromisoformat(a.last)
    nights = [first + dt.timedelta(days=k) for k in range((last - first).days + 1)]
    if a.from_record:
        d, missing = from_record(nights, open_record(a.from_record))
    else:
        import eccodes, netCDF4  # noqa: E401, F401  (say what is missing before the long downloads)

        d, missing = make(nights, Sources(a.cache), [int(h) for h in a.hours.split(",")], lambda line: print(line, flush=True))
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
        raise ValueError("the subnet of this record is not open yet. If you know its number, give it with --netuid")
    return Chain(a.network, netuid, open_wallet(a.wallet, a.hotkey, a.wallet_path) if sign else None)


def join(a):
    chain = _chain(a)
    if chain.wallet.hotkey.ss58_address in chain.uids():
        print("this hotkey is already registered")
        return 0
    free, price = chain.purse(chain.wallet)
    if free <= price:
        raise ValueError(f"a place in the subnet costs {price:.4f} TAO now, and this wallet has {free:.4f}. Its address is {chain.wallet.coldkeypub.ss58_address}"
                         + (". Test TAO is free: https://taoswap.org/testnet-faucet" if a.network == "test" else ""))
    done = chain.join(chain.wallet)
    print("registered" if done["ok"] else f"failed: {done['note']}")
    return 0 if done["ok"] else 1


def _keep_own_files(record, chain, me):
    """A new lock replaces the one of the same day, and throws the fourth newest file of its miner out of the race. Nobody should do that by accident."""
    today, newest, mine = midnight(_now().date()), chain.newest_lock(me), [e for e in in_order(record.locks()) if e.hotkey == me]
    if newest and newest[1] >= today:
        raise ValueError(f"this hotkey has written a lock at {newest[1]:%H:%M} UTC today. The chain keeps only its newest lock, and the validators read it at midnight, "
                         "so a second one replaces the first. If you want that: --force")
    unread = bool(newest) and newest[0] not in [e.block for e in mine]                        # from yesterday, and the record has not been written since
    verdicts, oldest = (record.read("line.json") or {}).get("verdicts", {}), mine[unread - RACE_FILES:][0] if len(mine) >= RACE_FILES - unread else None
    if oldest and oldest.here and verdicts.get(oldest.key, {"status": "waiting"})["status"] == "waiting":
        raise ValueError(f"only the {RACE_FILES} newest files of a hotkey are in the race, so this lock throws out the one of {dt.datetime.fromtimestamp(oldest.locked_at, UTC):%Y-%m-%d} "
                         f"({oldest.key[-12:]}). It is still waiting, and whoever has locked a copy of it could get in with that. If you want that: --force")


def lock(a):
    from . import locks
    from .record import open_record

    _must_be_there(a.file, MODEL)
    body = a.file.read_bytes()
    sha = hashlib.sha256(body).hexdigest()
    if a.check:
        if locks.fetch(a.url) != body:
            raise ValueError("the address does not serve this very file")
        print("the address serves this very file")
        return 0
    locks.lock_text("", sha, a.url)                                    # refuses an address nobody could use
    record, nights = _finished(open_record(a.record), 1)
    if nights:
        _beside_ours(a.file, record.package(nights[-1]).inputs)
        print("the file answers a whole night within the limits")
    chain = _chain(a)
    if chain.wallet.hotkey.ss58_address not in chain.uids():
        raise ValueError("this hotkey is not in the subnet yet. First: lastping join")
    if not a.force:
        _keep_own_files(open_record(a.record), chain, chain.wallet.hotkey.ss58_address)
    done = chain.lock(chain.wallet, sha, a.url)
    if not done["ok"]:
        print(f"failed: {done['note']}")
        return 1
    night = _now().date() + dt.timedelta(days=1)
    result = midnight(night) + dt.timedelta(days=EXAM_DAYS - 1, hours=HORIZONS[-1] + TRUTH_DELAY_H)
    print(f"locked {sha[:16]}...\n\nNow put the file at {a.url}\nIt has to be there before {night} {BUILD_DELAY_H:02d}:00 UTC and may go when "
          f"`lastping status` lists it. Look with: lastping lock {a.file} --url {a.url} --check\n\n"
          f"Its first night is {night}. It can get in from {result:%Y-%m-%d %H:%M} UTC on, and stays in the race until it does, or until you have locked "
          "three newer files. That takes eight days: whoever locks more often than every third day throws out their own files before they can get in.")


def say(a):
    if a.words is None:
        for hotkey, words, block in _chain(a, sign=False).said():
            print(f"{hotkey}, block {block}:\n  " + "".join(c if c.isprintable() or c == "\n" else " " for c in words).replace("\n", "\n  ") + "\n")
        return 0
    chain = _chain(a)
    if chain.wallet.hotkey.ss58_address not in chain.uids():
        raise ValueError("this hotkey is not in the subnet yet. First: lastping join")
    done = chain.say(chain.wallet, a.words)
    print("It stands on the chain. Everybody can read it: https://lastping.org/feedback" if done["ok"] else f"failed: {done['note']}")
    return 0 if done["ok"] else 1


def status(a):
    from .record import open_record

    x = open_record(a.record).read("index.json")
    if not x:
        raise ValueError("no record there")
    where = "rehearsal on past nights, without a chain" if x["replay"] else "not on the chain yet"
    print((f"subnet {x['netuid']} on {x['network']}" if x["netuid"] is not None else where) + f", updated {x['updated_at']}")
    for r in x["line"]:
        if r["status"] == "base":
            print(f"  {_called(r):24}{r['note']}")
            continue
        area = "" if r["ratio"] is None else f"{r['ratio'] - 1:+.1%} area"
        print(f"  {_called(r):24}{r['status'] or '':10}{len(r['days'])} nights  {area:14}{r['share']:7.2%}  {r['why'] or r['note'] or ''}")
    print(f"  {'burned':49}{x['burned']:16.2%}")
    if x.get("reached"):
        print(f"paid so far: up to {x['reached']['less']:.1%} less sea than our own best file, reached on {x['reached']['night']}. Every night on which a bit of that way is paid makes it worth a little less")


# --- for everyone who does not want to believe us -----------------------------------------------

def verify(a):
    from . import check
    from .record import open_record
    from .sources import Sources

    record = open_record(a.record)
    there = record.nights()
    if not there:
        raise ValueError(f"there is no record at {a.record}")
    if a.night == "all":
        nights = there
    elif a.night.isdigit():
        nights = there[-int(a.night):]
    else:
        nights = [dt.date.fromisoformat(a.night)]
        if nights[0] not in there:
            raise ValueError(f"this record has no night {nights[0]}, only {there[0]} to {there[-1]}")
    check.known_rules(record)
    bad, doubts, now, chain = 0, [], _now(), None
    if a.chain and (record.read("index.json") or {}).get("netuid") is None:
        paid = any(not r.get("rehearsal") for r in record.lines("payments.jsonl"))
        bad += paid
        print("WRONG this record holds payments, so it names its subnet" if paid else "-     this record is not on a chain yet, so there is nothing to compare")
    elif a.chain:
        chain = _chain(a, sign=False)
    with tempfile.TemporaryDirectory() as empty, tempfile.TemporaryDirectory() as copies:              # nothing of ours is in the first one
        fresh = Sources(empty) if a.rebuild else None
        sources = check.borrowed(record, copies, fresh) if a.rebuild else None
        print("the whole record")
        bad += len(check.whole(record, chain, now=now, doubts=doubts))
        for n in nights:
            print(n)
            bad += len(check.verify(record, n, sources, chain=chain, fresh=fresh, now=now, doubts=doubts))
    print(f"does not match in {bad} place{'s' * (bad > 1)}" if bad else "everything that can be proven matches" if doubts else "everything matches")
    for x in dict.fromkeys(doubts):
        print(f"      only the word of the validator: {x}")
    return 1 if bad else 0


def compare(a):
    from .check import compare as both
    from .record import open_record

    answer = both(open_record(a.record), open_record(a.other))
    return 0 if answer["nights"] and answer["same_line"] else 1


# --- for the validator ------------------------------------------------------------------------------


def run(a):
    from .record import Record, open_record
    from .sources import Sources
    from .validator import run_once
    from .view import publish
    from .voters import board

    record = Record(a.record)
    sources = Sources(record.root / "raw")

    def one_pass():
        """1 if a person has to look at something. The host of the job reports that."""
        chain = None if a.no_chain else _chain(a)
        now = dt.datetime.now(UTC)
        log = lambda text: print(f"{dt.datetime.now(UTC):%H:%M:%S} {text}", flush=True)
        line = run_once(now, record, sources, chain, log, [open_record(x, seconds=DOWNLOAD_SECONDS, most=1 << 25) for x in a.beside], not a.unsigned)
        votes = None
        try:                                                           # a table for people, it must never stop the exam
            votes = chain and board(chain, record)
        except Exception as e:
            log(f"table of the validators: {type(e).__name__}: {e}")
        publish(record, None if a.exam_only else sources, a.network if chain else None, chain and chain.netuid, log=log, votes=votes)
        record.tidy(now)
        return 1 if line["trouble"] else 0

    if not a.every:
        return one_pass()
    while True:
        try:
            one_pass()
        except Exception as e:                                         # the next pass does what is missing
            print(f"{dt.datetime.now(UTC):%H:%M:%S} this pass broke off: {type(e).__name__}: {e}", flush=True)
        time.sleep(a.every * 3600)


if __name__ == "__main__":
    sys.exit(main())
