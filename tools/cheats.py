"""What would a cheat earn, and which rule stops it?

The rehearsal holds the real scores of honest files and of the cheats below. This tool pays all of them again under other rules.

    python tools/cheats.py
"""

import argparse
import datetime as dt
import math

from lastping import line
from lastping.config import FULL_PAY, RECORD_URL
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


def shares(entries, scores, days, margin=line.MARGIN, steps=True):
    """Pay after the last night. Without `steps` every file is paid for how good it is, not for what it added to the ones before it."""
    kept, line.MARGIN = line.MARGIN, margin
    try:
        verdicts = line.decide(entries, scores, days)
        if steps:
            return line.pay(entries, verdicts, scores, days)
        window = line.pay_window(entries, verdicts, days)
        base = [e.key for e in entries if e.base]
        bar = line._best(base, scores, window)[0] if window else 0
        worth = {e.key: max(0, bar - line._mean(scores, e.key, window, base[0])) / FULL_PAY
                 for e in entries if verdicts[e.key].status == "champion"} if window else {}
        return {k: w / max(sum(worth.values()), 1) for k, w in worth.items()}
    finally:
        line.MARGIN = kept


def crowd(entries, scores, name, count):
    """`count` more accounts lock the file called `name`, one block after it."""
    e = next(x for x in entries if x.hotkey == name)
    more = [line.Entry(f"crowd-{i}", f"crowd-{i}", e.locked_at + 12, e.block, e.index + 1 + i) for i in range(count)]
    return entries + more, {d: {**s, **{x.key: s[e.key] for x in more if e.key in s}} for d, s in scores.items()}


# --- the same step, sold again and again -------------------------------------------------------------------------


def own_clocks(entries, verdicts, scores, days):
    """Our first rule: the pay of a file faded from the night when that file got in. An independent review broke it on 24 December 2026."""
    shares = {k: (high - low) / FULL_PAY * line.fading(verdicts[k].days[-1], days[-1]) for k, low, high in line._held(entries, verdicts, scores, days)}
    return {k: v / max(sum(shares.values()), 1) for k, v in shares.items()}


def twins(nights, every=3, good=5, lead=0.09):
    """The same good file, locked anew every few days. Each twin knows its age and is no better than ours after its fifth night."""
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp() + 86400 * k
    files = [line.Entry(f"twin-{k}", f"twin-{k}", noon(k), k + 1, 0) for k in range(0, nights, every or nights)]
    scores = {d: {"ours": 8.0, **{f"twin-{k}": 8.0 - lead * (not every or n - k < good) for k in range(0, n + 1, every or nights)}} for n, d in enumerate(days)}
    return [line.Entry("ours", "ours", 0, 0, 0, True), *files], scores, days


def pool_days(entries, scores, days, pay):
    """What all files together received, counted in days of the whole miners' pool."""
    total = 0.0
    for n in range(1, len(days) + 1):
        seen = {d: scores[d] for d in days[:n]}
        there = [e for e in entries if e.base or e.key in seen[days[n - 1]]]
        total += sum(pay(there, line.decide(there, seen, days[:n]), seen, days[:n]).values())
    return total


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
    entries = record.on_the_line()
    names = {e["key"]: e["label"].get("name", e["key"]) for e in index["line"]}
    scores = {dt.date.fromisoformat(d): {k: v[0] for k, v in s.items()} for d, s in index["scores"].items()}
    days = sorted(scores)
    base = [e for e in entries if e.base]
    honest = [e for e in entries if not e.base and not is_cheat(e)]
    last = days[-line.EXAM_DAYS:]
    best = min(honest, key=lambda e: line._mean(scores, e.key, last, base[0].key))
    many, more = crowd(entries, scores, best.hotkey, a.crowd)
    print(f"{len(days)} nights, {days[0]} to {days[-1]}\n")

    print("| Cheat | search area against the best file before it, last five nights | paid |\n|---|--:|--:|")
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
    row("Any step counts, not only 2% and more", entries, scores, margin=0.0)
    row("Our own better files do not stand on the line", first + [e for e in entries if not e.base], scores)
    row("What nobody has earned is handed out as well", entries, scores, burn=False)

    print(f"\n| A step of {1 - math.exp(-0.09):.0%}, {a.nights} nights | one honest file | a new twin every three days |\n|---|--:|--:|")
    for text, rule in ("Every file has its own clock, our first rule", own_clocks), ("**Every stretch has one clock, our rule now**", line.pay):
        print(f"| {text} | " + " | ".join(f"{pool_days(*twins(a.nights, every), rule):.1f} days of the pool" for every in (0, 3)) + " |")


if __name__ == "__main__":
    main()
