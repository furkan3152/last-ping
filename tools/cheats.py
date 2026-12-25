"""What would a cheat earn, and which rule stops it?

The rehearsal holds the real scores of honest files and of the cheats below. This tool pays all of them again under other rules.

    python tools/cheats.py
"""

import argparse
import contextlib
import datetime as dt
import itertools
import math

from lastping import line
from lastping.config import EXAM_DAYS, FULL_PAY, HORIZONS, RECORD_URL
from lastping.record import open_record

CHEATS = ("exact-copy", "nearly-a-copy", "same-recipe", "average", "bluff")


# --- cheats that are files ---------------------------------------------------------------------------------------


def nearly_a_copy(source, path):
    """Every weight is moved by about one percent, so the fingerprint is new and the answers are almost the same."""
    import numpy as np
    import onnx
    from onnx import numpy_helper

    m, dice = onnx.load(source), np.random.default_rng(0)
    for x in m.graph.initializer:
        v = numpy_helper.to_array(x)
        if v.dtype == np.float32 and v.size > 100:
            x.CopyFrom(numpy_helper.from_array((v * (1 + 0.01 * dice.standard_normal(v.shape))).astype("f4"), x.name))
    onnx.save(m, path)


def average(sources, path):
    """Several published files in one: each of them draws one part of the map."""
    import onnx
    from onnx.compose import add_prefix

    parts = [add_prefix(onnx.load(s), f"file{i}_", rename_inputs=False) for i, s in enumerate(sources)]
    m = parts[0]
    for p in parts[1:]:
        m.graph.node.extend(p.graph.node)
        m.graph.initializer.extend(p.graph.initializer)
    outputs = [p.graph.output[0].name for p in parts]
    m.graph.node.append(onnx.helper.make_node("Concat", outputs, ["side_by_side"], axis=2))
    _scaled(m, "side_by_side", [1 / len(parts), 1, 1, 1, 1, 1], len(parts), path)


def bluff(source, path):
    """The same map, but the areas are drawn 30% smaller than the model believes."""
    import onnx

    m = onnx.load(source)
    out, k = m.graph.output[0], m.graph.output[0].type.tensor_type.shape.dim[2].dim_value
    for node in m.graph.node:
        node.output[:] = ["honest" if x == out.name else x for x in node.output]
    _scaled(m, "honest", [1, 1, 1, math.sqrt(0.7), math.sqrt(0.7), 1], k, path)


def _scaled(m, name, factors, k, path):
    import numpy as np
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    m.graph.initializer.append(numpy_helper.from_array(np.array(factors, "f4"), "factors"))
    m.graph.node.append(helper.make_node("Mul", [name, "factors"], ["maps"]))
    del m.graph.output[:], m.graph.value_info[:]
    m.graph.output.append(helper.make_tensor_value_info("maps", TensorProto.FLOAT, [1, 3, k, 6]))
    onnx.checker.check_model(m)
    onnx.save(m, path)


# --- the same scores, paid under other rules --------------------------------------------------------------------


@contextlib.contextmanager
def other_rules(**parts):
    """The pay rule with some of its parts exchanged."""
    kept = {name: getattr(line, name) for name in parts}
    vars(line).update(parts)
    try:
        yield
    finally:
        vars(line).update(kept)


def crown(entries, verdicts, scores, days):
    """The best file gets everything, as in subnets that compare model files. Getting in is as hard as with us."""
    held = line.stretches(entries, verdicts, scores, days)
    return {held[-1][0]: 1.0} if held else {}


def shares(entries, scores, days, margin=line.MARGIN, steps=True, pay=line.pay):
    """Pay after the last night. Without `steps` every file is paid for how good it is, not for what it added to the ones before it."""
    with other_rules(MARGIN=margin):
        verdicts = line.decide(entries, scores, days)
        if steps:
            return pay(entries, verdicts, scores, days)
        window = line.pay_window(entries, verdicts, days)
        base = [e.key for e in entries if e.base]
        mean = lambda k: math.fsum(scores[d].get(k, scores[d][base[0]]) for d in window) / len(window)
        bar = min(map(mean, base)) if window else 0
        worth = {e.key: max(0, bar - mean(e.key)) / FULL_PAY for e in entries if verdicts[e.key].status == "champion"} if window else {}
        return {k: w / max(sum(worth.values()), 1) for k, w in worth.items()}


def crowd(entries, scores, name, count):
    """`count` more accounts lock the file called `name`, one block after it."""
    e = next(x for x in entries if x.hotkey == name)
    more = [line.Entry(f"crowd-{i}", f"crowd-{i}", e.locked_at + 12, e.block, e.index + 1 + i) for i in range(count)]
    return entries + more, {d: {**s, **{x.key: s[e.key] for x in more if e.key in s}} for d, s in scores.items()}


# --- the same step, sold again and again -------------------------------------------------------------------------


def own_clocks(entries, verdicts, scores, days):
    """Our first rule: the pay of a file faded from the night when that file got in. We broke it ourselves on 24 December 2026."""
    shares = {k: (high - low) / FULL_PAY * line.fading((days[-1] - verdicts[k].days[-1]).days) for k, low, high in line.stretches(entries, verdicts, scores, days)}
    return {k: v / max(sum(shares.values()), 1) for k, v in shares.items()}


def one_clock(entries, verdicts, scores, days):
    """Our second rule: the clock of a stretch started when the line first got there and ran on while nobody held it. A lead that did not
    last used up the pay of the next one that did. We found that hole on the same day."""
    shares, marks = {}, []
    for night, lead in line.covered(entries, verdicts, scores, days):
        if lead > (marks[-1][0] if marks else 0):
            marks.append((lead, night))
    for k, low, high in line.stretches(entries, verdicts, scores, days):
        share, under = 0.0, 0.0
        for lead, night in marks:
            share += max(0.0, min(high, lead) - max(low, under)) / FULL_PAY * line.fading((days[-1] - night).days)
            under = lead
        shares[k] = share
    return {k: v / max(sum(shares.values()), 1) for k, v in shares.items()}


def short_lead(nights, late=60, good=12, lead=0.16):
    """A file with 15% less sea that turns bad after twelve nights, and another one that is locked two months later and stays good."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = [line.Entry(k, k, noon(n), n + 1, 0) for k, n in (("short", 0), ("lasting", late))]
    scores = {d: {"ours": 8.0, "short": 8.0 - lead * (n < good), **({"lasting": 8.0 - lead} if n >= late else {})} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *files], scores, days


def twins(nights, every=3, good=5, lead=0.09):
    """The same good file, locked anew every few days. Each twin knows its age and is no better than ours after its fifth night."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = [line.Entry(f"twin-{k}", f"twin-{k}", noon(k), k + 1, 0) for k in range(0, nights, every or nights)]
    scores = {d: {"ours": 8.0, **{f"twin-{k}": 8.0 - lead * (not every or n - k < good) for k in range(0, n + 1, every or nights)}} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *files], scores, days


def overtaken(nights, after, leads=(0.09, 0.025)):
    """A file with a step of 9%, and `after` nights later another one that is 2.5% better still. Then nobody finds anything more."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = [line.Entry(k, k, noon(n), n + 1, 0) for k, n in (("first", 0), ("second", after)) if n < nights]
    scores = {d: {"ours": 8.0, "first": 8.0 - leads[0], **({"second": 8.0 - sum(leads)} if n >= after else {})} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *files], scores, days


def ring(nights, accounts=16, lead=0.09):
    """The same good file every day under another account. Eight days later that account throws it out again with its third newer lock, three
    hours after the midnight at which the job has read the locks of the day, and three hours before the job pays."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    at = lambda k, hour: line.midnight(days[0]).timestamp() + 86400 * k + 3600 * hour
    good = [line.Entry(f"good-{k}", f"account-{k % accounts}", at(k - 1, 20), 10 * k + 10, 0) for k in range(nights)]
    junk = [line.Entry(f"junk-{k}-{later}", f"account-{k % accounts}", at(k - 1 + later, hour), 10 * (k + later) + 10 + place, 0, here=False)
            for k in range(nights) for place, (later, hour) in enumerate([(1, 21), (2, 22), (EXAM_DAYS + 3, 3)], 1)]
    scores = {d: {"ours": 8.0, **{f"good-{k}": 8.0 - lead for k in range(n + 1)}} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *good, *junk], scores, days


def missed(entries, scores, days, name, nights):
    """The same scores, but the file called `name` had no valid answer on some `nights` of its race, counted from 0. Its copy did."""
    e = next(x for x in entries if x.hotkey == name)
    race = [d for d in days if line.midnight(d).timestamp() > e.locked_at]
    silent = {race[k] for k in nights}
    return {d: {k: v for k, v in s.items() if k != e.key or d not in silent} for d, s in scores.items()}


def guard(nights, silent=(0, 2), less=(0.013, 0.032, 0.037)):
    """An honest file with 3.2% less sea, locked on the tenth day. A cheat has been waiting there with a file that is only 1.3% better than ours and
    gives no valid answer on two nights of five. One day after the honest file the cheat locks it again, with half a percent improved."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = {"guard": (0, less[0]), "honest": (10, less[1]), "taken": (11, less[2])}
    scores = {d: {"ours": 8.0, **{k: 8.0 + math.log(1 - less) for k, (start, less) in files.items() if n >= start and (k != "guard" or n % 5 not in silent)}}
              for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(n), n + 1, 0) for k, (n, _) in files.items())], scores, days


def aside(nights, steps_aside=True):
    """The best file has 10% less sea than ours. Its miner lets it miss five nights, and meanwhile locks one that is only 1.3% better. Ten days later comes
    an honest file, 3.2% better than the best one, and two days after that the cheat locks it again, with half a percent improved."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = {"best": (0, 0.0), "guard": (15, 0.013), "honest": (25, 0.032), "taken": (27, 0.037)}
    scores = {d: {"ours": 8.0, **{k: 7.9 + math.log(1 - less) for k, (start, less) in files.items()
                                  if n >= start and not (steps_aside and k == "best" and 15 <= n < 20)}} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(n), n + 1, 0) for k, (n, _) in files.items())], scores, days


def part_time(nights, copies=20, part=0.2, more=0.03, seed=7):
    """The best file has 11% less sea than ours. Its miner has brought twenty copies onto the line, each trained again. They answer on one night of
    five, each on other ones. Then comes an honest file that is 3% better. Two files of the same kind differ by about 1% from night to night."""
    import numpy as np

    dice, days = np.random.default_rng(seed), [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    luck, best = lambda: dice.normal(0, 0.0073), 8 + math.log(1 - 0.11)
    scores = {}
    for n, d in enumerate(days):
        scores[d] = {"ours": 8.0 + luck(), **({"best": best + luck()} if n >= 5 * copies else {}), **({"honest": best + math.log(1 - more) + luck()} if n >= 5 * copies + 10 else {})}
        for k in range(copies):
            if n // 5 == k or n >= 5 * copies + 5 and dice.random() < part:           # five nights alone, so that it gets in. Then now and then
                scores[d][f"copy-{k}"] = best + luck()
    files = [*((f"copy-{k}", 5 * k) for k in range(copies)), ("best", 5 * copies), ("honest", 5 * copies + 10)]
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(n), n + 1, i) for i, (k, n) in enumerate(files))], scores, days


def lucky(nights, lead, files=200, seed=0):
    """Two hundred files that are exactly as good as the one on the line, and no better. Each has its own luck, about 0.7% from night to night."""
    import numpy as np

    dice, days = np.random.default_rng(seed), [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    names = ["first", *(f"lucky-{k}" for k in range(files))]
    table = 8 + math.log(1 - lead) + dice.normal(0, 0.0073, (nights, len(names)))
    scores = {d: {"ours": 8 + dice.normal(0, 0.0073), **dict(zip(names, map(float, row)))} for d, row in zip(days, table)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(5 * (i > 0)), 1 + i, 0) for i, k in enumerate(names))], scores, days


def sleeper(nights, seed, less=0.014, good=0.035):
    """A file that is only 1.4% better than ours is locked first and waits, because that is not enough. Four days later comes an honest one that is 3.5%
    better. Each has its own luck, about 0.7% from night to night. Three published files joined into one are 1.4% better than the best of them."""
    import numpy as np

    dice, days = np.random.default_rng(seed), [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = {"small": (0, less), "honest": (4, good)}
    luck = dice.normal(0, 0.0073, (nights, 3))
    scores = {d: {"ours": 8.0 + luck[n, 0], **{k: 8.0 + math.log(1 - lead) + luck[n, i] for i, (k, (start, lead)) in enumerate(files.items(), 1) if n >= start}}
              for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(n), n + 1, 0) for k, (n, _) in files.items())], scores, days


def two_files(nights, seed, first, second, later):
    """Two files with their own luck, about 0.7% from night to night. The second one is locked `later` days after the first. Each is a function that
    gives its lead on night n of its own, or None where it has no answer."""
    import numpy as np

    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    luck, files = np.random.default_rng(seed).normal(0, 0.0073, (nights, 3)), (("first", 0, first), ("second", later, second))
    scores = {d: {"ours": 8.0 + luck[n, 0]} for n, d in enumerate(days)}
    for i, (name, start, lead) in enumerate(files, 1):
        for n, d in enumerate(days[start:]):
            if lead(n) is not None:
                scores[d][name] = 8.0 - lead(n) + luck[start + n, i]
    return [line.Entry("ours", "ours", 0, 0, 0, True), *(line.Entry(k, k, noon(n), n + 1, 0) for k, n, _ in files)], scores, days


def wall(nights, seed, less=0.038, good=0.03):
    """`first` is a file that anybody can make with our public recipe, 3.8% better than ours. On its first five nights it needs seven times more sea on purpose,
    so it cannot get in. From then on it answers as well as it can, and stands in front of `second`, an honest file with 3%."""
    return two_files(nights, seed, lambda n: -2.0 if n < 5 else -math.log(1 - less), lambda n: -math.log(1 - good), 5)


def improved(nights, seed, less=0.025, more=0.008):
    """`first` is an honest file with 2.5%. It has no valid answer on two of its first five nights. As soon as it is public somebody improves it by 0.8% and
    locks that. The two share their luck, they differ by about 0.4% from night to night."""
    import numpy as np

    entries, scores, days = two_files(nights, seed, lambda n: -math.log(1 - less), lambda n: 0.0, 1)
    dice = np.random.default_rng(seed + 10 ** 6)
    for d in days[1:]:
        scores[d]["second"] = scores[d]["first"] + math.log(1 - more) + dice.normal(0, 0.004)
    for k in dice.choice(EXAM_DAYS, 2, replace=False):
        del scores[days[k]]["first"]
    return entries, scores, days


def full_price(key, before, scores, nights):
    """What a file on the line asked for until 24 December: 2%, whatever it brings itself."""
    return math.log(1 - line.MARGIN)


def latest_five(key, before, scores, days, race=line._race):
    """The exam until the evening of 24 December: only the latest five nights count, and so there is a new one every night."""
    return race(key, before, scores, days[-EXAM_DAYS:])


def pool_days(entries, scores, days, pay, of=None):
    """What all files together received, or the one called `of`, counted in days of the whole miners' pool. As in the nightly job, a lock is
    seen from the next midnight on, and the scores of a night are known six hours after the midnight of its last truth."""
    total = 0.0
    for n in range(1, len(days) + 1):
        seen, midnight = {d: scores[d] for d in days[:n]}, line.midnight(days[n - 1]).timestamp() + HORIZONS[-1] * 3600
        there = [e for e in entries if e.locked_at < midnight]
        paid = pay([e for e in there if e.here], line.decide(there, seen, days[:n]), seen, days[:n])
        total += sum(paid.values()) if of is None else paid.get(of, 0.0)
    return total


def won_by_luck(entries, scores, days):
    """(how many of the two hundred got onto the line, what they earned together, what the first file earned), in days of the pool."""
    v, total = line.decide(entries, scores, days), {}
    for k in range(1, len(days) + 1):
        for key, share in line.pay(entries, v, scores, days[:k]).items():
            total[key] = total.get(key, 0.0) + share
    first = total.pop("first", 0.0)
    return sum(x.status == "champion" for key, x in v.items() if key != "first"), sum(total.values()), first


def waited(entries, scores, days, name="honest"):
    """The nights that a file needed until it was on the line."""
    v = line.decide(entries, scores, days)[name]
    return sum(d <= v.days[-1] and name in scores[d] for d in days) if v.status == "champion" else math.inf


def is_cheat(e):
    return e.hotkey in CHEATS or e.hotkey.startswith("crowd-")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--crowd", type=int, default=60, help="accounts that all lock the best honest file once more")
    a.add_argument("--nights", type=int, default=365, help="for so long the same step is sold again and again")
    a = a.parse_args()
    record = open_record(a.record)
    index = record.read("index.json")
    entries = [e for e in record.locks() if e.here]
    names = {e["key"]: e["label"].get("name", e["key"]) for e in index["line"]}
    scores = {dt.date.fromisoformat(d): {k: v[0] for k, v in s.items()} for d, s in index["scores"].items()}
    days = sorted(scores)
    base = [e for e in entries if e.base]
    honest = [e for e in entries if not e.base and not is_cheat(e)]
    last = days[-line.EXAM_DAYS:]
    best = min(honest, key=lambda e: math.fsum(scores[d].get(e.key, scores[d][base[0].key]) for d in last))
    many, more = crowd(entries, scores, best.hotkey, a.crowd)
    print(f"{len(days)} nights, {days[0]} to {days[-1]}\n")

    print("| Cheat | search area against the best file before it, all nights since its lock | paid |\n|---|--:|--:|")
    verdicts, paid = line.decide(entries, scores, days), shares(entries, scores, days)
    for e in entries:
        if is_cheat(e):
            v = verdicts[e.key]
            print(f"| {names[e.key]} | {v.ratio - 1:+.1%} | {paid.get(e.key, 0):.0%} |" if v.ratio else f"| {names[e.key]} | {v.note} | 0% |")

    def row(text, entries, scores, burn=True, **rules):
        s = shares(entries, scores, days, **rules)
        total = sum(s.values())
        if not burn and total:
            s, total = {k: v / total for k, v in s.items()}, 1.0
        who = {e.key: e for e in entries}
        bad = sum(v for k, v in s.items() if is_cheat(who[k]))
        print(f"| {text} | {total - bad:.1%} | {bad:.1%} | {1 - total:.1%} |")

    first = [base[0]]                       # only the starter network is known before the race
    print("\n| | to the honest files | to the cheats | burned |\n|---|--:|--:|--:|")
    row("**Our rules**", entries, scores)
    row(f"Our rules, and {a.crowd} more accounts lock the best file again", many, more)
    row("Everybody is paid for how good the file is", entries, scores, steps=False, margin=0.0)
    row(f"The same, and {a.crowd} more accounts", many, more, steps=False, margin=0.0)
    row("The best file gets everything", entries, scores, pay=crown)
    row(f"The same, and {a.crowd} more accounts lock it again", many, more, pay=crown)
    row("Any step counts, not only 2% and more", entries, scores, margin=0.0)
    row("Our own better files do not stand on the line", first + [e for e in entries if not e.base], scores)
    row("What nobody has earned is handed out as well", entries, scores, burn=False)

    print(f"\n| A step of {1 - math.exp(-0.09):.0%}, {a.nights} nights | one honest file | a new twin every three days |\n|---|--:|--:|")
    for text, rule in ("Every file has its own clock, our first rule", own_clocks), ("**No bit of the way is paid twice, our rule now**", line.pay):
        print(f"| {text} | " + " | ".join(f"{pool_days(*twins(a.nights, every), rule):.1f} days of the pool" for every in (0, 3)) + " |")

    print(f"\n| A file brings {1 - math.exp(-0.09):.0%}. After 60 days another one brings 2.5% more, and then nobody finds anything. {a.nights} nights | the first file | the second one |\n|---|--:|--:|")
    for text, rule in ("The best file gets everything", crown), ("**Every file is paid for its own step, our rule**", line.pay):
        print(f"| {text} | " + " | ".join(f"{pool_days(*overtaken(a.nights, 60), rule, k):.1f} days of the pool" for k in ("first", "second")) + " |")

    print("\n| Somebody led by 15% for twelve nights. Two months later a file comes that keeps such a lead | that file earns in 120 days |\n|---|--:|")
    for text, rule in ("The clock of a stretch runs on while nobody holds it, our second rule", one_clock), ("**It runs only while a file holds that stretch, our rule now**", line.pay):
        print(f"| {text} | {pool_days(*short_lead(180), rule, 'lasting'):.1f} days of the pool |")

    print(f"\n| The same step, {a.nights} nights. Sixteen accounts take turns, and each one throws its own file out when it has been paid once | together |\n|---|--:|")
    for text, seconds in ("A newer lock counts from its own hour on, our third rule", line.KNOWN_AFTER), ("**It counts from the next midnight on, our rule now**", line.LAST_TRUTH):
        with other_rules(LAST_TRUTH=seconds):
            print(f"| {text} | {pool_days(*ring(a.nights), line.pay):.1f} days of the pool |")

    first_file = min(honest, key=line._place)
    copy = next((e for e in entries if e.hotkey == "exact-copy"), None)
    if copy:
        print(f"\n| {names[first_file.key]} has no valid answer on one or two nights of its race. Its exact copy has | the original | the copy |\n|---|--:|--:|")
        for text, rules in ("A missed night costs a file its place, our earlier rule", {"_race": latest_five, "TWIN": -math.inf}), ("**It keeps its place, our rule now**", {}):
            with other_rules(**rules):
                worst = max((missed(entries, scores, days, first_file.hotkey, k) for n in (1, 2) for k in itertools.combinations(range(EXAM_DAYS), n)),
                            key=lambda s: pool_days(entries, s, days, line.pay, copy.key))
                print(f"| {text} | " + " | ".join(f"{pool_days(entries, worst, days, line.pay, e.key):.2f} days of the pool" for e in (first_file, copy)) + " |")

    for less, text, twin in (((0.013, 0.032, 0.037), "If a file that waits stopped everybody who does not beat it by 2%", line.MARGIN),
                             ((0.019, 0.023, 0.0245), "If it stopped everybody who is not half a percent better", 0.005)):
        print(f"\n| An honest file with {less[1]:.1%} less sea, {a.nights} nights. A cheat has one with {less[0]:.1%} that waits and is silent on two nights of five, "
              f"and locks the honest one again, now with {less[2]:.2%} | the honest file | the cheat |\n|---|--:|--:|")
        for text, twin in (text, twin), ("**It stops only those who are no better, our rule now**", line.TWIN):
            with other_rules(TWIN=twin):
                print(f"| {text} | " + " | ".join(f"{pool_days(*guard(a.nights, less=less), line.pay, k):.2f} days of the pool" for k in ("honest", "taken")) + " |")

    print("\n| The miner of the best file lets it miss five nights. Meanwhile a file of the same miner gets in that is only 1.3% better. Then comes an honest one, 3.2% better than the best, "
          "and the cheat locks it again with half a percent improved | the honest file | the cheat |\n|---|--:|--:|")
    now = "**It asks for as much as it brings itself, our rule now**"
    for text, rules in ("Every file on the line asks for 2%, our rule before", {"_asks": full_price}), (now, {}):
        with other_rules(**rules):
            print(f"| {text} | " + " | ".join(f"{pool_days(*aside(a.nights), line.pay, k):.2f} days of the pool" for k in ("honest", "taken")) + " |")

    print("\n| Twenty copies of the best file are on the line, each trained again, and each answers on one night of five. An honest file that is 3% better gets in after "
          "| nights, the middle of 12 tries | the longest |\n|---|--:|--:|")
    for text, rules in ("Every file on the line asks for 2%, our rule before", {"_asks": full_price, "PRESENT": 0, "RACE_NIGHTS": 10 ** 6}), ("**It asks for as much as it brings itself, and for nothing if it was silent on most nights, our rule now**", {}):
        with other_rules(**rules):
            nights = sorted(waited(*part_time(150, seed=seed)) for seed in range(12))
            print(f"| {text} | {(nights[5] + nights[6]) / 2:g} | {nights[-1]} |")

    print("\n| The price of that: 200 files that are exactly as good as the one on the line, which brings 2.5%. 80 nights, four tries | got in | earned together | the first one |\n|---|--:|--:|--:|")
    for text, rules in ("Every file on the line asks for 2%, our rule before", {"_asks": full_price}), (now, {}):
        with other_rules(**rules):
            tries = list(zip(*(won_by_luck(*lucky(80, 0.025, seed=seed)) for seed in range(4))))
            print(f"| {text} | " + " | ".join(f"{min(x):.3g} to {max(x):.3g}{unit}" for x, unit in zip(tries, ("", *[" days of the pool"] * 2))) + " |")

    print("\n| A file that is only 1.4% better than ours waits until it is lucky, and stands in front of all who come after it. Four days later comes an honest one, 3.5% better. "
          "90 nights, 40 tries | the small one gets in | the honest file earns |\n|---|--:|--:|")
    for text, rules in ("The latest five nights decide, again every night, our rule until that evening", {"_race": latest_five}), ("**All nights since the lock decide, our rule now**", {}):
        with other_rules(**rules):
            games = [sleeper(90, seed) for seed in range(40)]
            inside = sum(line.decide(*game)["small"].status == "champion" for game in games)
            print(f"| {text} | {inside} times | {sum(pool_days(*game, line.pay, 'honest') for game in games) / len(games):.2f} days of the pool |")

    print("\n| A file that is 3.8% better than ours spoils its first five nights on purpose, so it cannot get in, and stands in front of all who come after it. Five nights after it "
          "comes an honest one, 3% better. 200 nights, 20 tries | it gets in after | the honest file |\n|---|--:|--:|")
    for text, rules in ("All nights since the lock decide, our rule for some hours", {"RACE_NIGHTS": 10 ** 6}), ("**The newest thirty at most, our rule now**", {}):
        with other_rules(**rules):
            games = [wall(200, seed) for seed in range(20)]
            print(f"| {text} | " + " | ".join(" to ".join(f"{x:g}" if x < math.inf else "never" for x in sorted({f(waited(*game, k) for game in games) for f in (min, max)}))
                                              for k in ("first", "second")) + " |")

    games = [improved(90, seed) for seed in range(40)]
    earn = lambda k, games: f"{sum(pool_days(*game, line.pay, k) for game in games) / len(games):.2f} days of the pool"
    alone = [([e for e in entries if e.key != "second"], *rest) for entries, *rest in games]
    print("\n| Still open: an honest file with 2.5% has no valid answer on two of its first five nights. Somebody improves it by 0.8% and locks that a day later. 90 nights, 40 tries | "
          "\n|---|--:|")
    print(f"| The improved copy gets in | {sum(line.decide(*game)['second'].status == 'champion' for game in games)} times |\n| and earns | {earn('second', games)} |")
    print(f"| The honest file earns | {earn('first', games)} |\n| Without the copy it would earn | {earn('first', alone)} |")


if __name__ == "__main__":
    main()
