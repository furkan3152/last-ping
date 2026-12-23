"""What would a cheat earn, and which rule stops it?

The rehearsal holds the real scores of honest files and of the cheats below. This tool pays all of them again, each time with one
rule switched off.

    python tools/cheats.py --record https://furkan3152.github.io/last-ping-record/rehearsal
"""

import argparse
import datetime as dt
import math

from lastping import line
from lastping.config import FULL_PAY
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


# --- the same scores, paid with one rule less -------------------------------------------------------------------


def shares(entries, scores, days, margin=line.MARGIN, exam=line.EXAM_DAYS, steps=True):
    """Pay after the last night. Without `steps` everybody on the line is paid for what the file is worth, not for what it added."""
    kept, line.MARGIN, line.EXAM_DAYS = (line.MARGIN, line.EXAM_DAYS), margin, exam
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
        line.MARGIN, line.EXAM_DAYS = kept


def crowd(entries, scores, name, count):
    """`count` more accounts lock the file called `name`, one block after it."""
    e = next(x for x in entries if x.hotkey == name)
    more = [line.Entry(f"crowd-{i}", f"crowd-{i}", e.locked_at + 12, e.block, e.index + 1 + i) for i in range(count)]
    return entries + more, {d: {**s, **{x.key: s[e.key] for x in more if e.key in s}} for d, s in scores.items()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", required=True)
    a.add_argument("--crowd", type=int, default=60, help="accounts that all lock the best honest file once more")
    a = a.parse_args()
    record = open_record(a.record)
    index = record.read("index.json")
    entries = record.on_the_line()
    scores = {dt.date.fromisoformat(d): {k: v[0] for k, v in s.items()} for d, s in index["scores"].items()}
    days = sorted(scores)
    base = [e for e in entries if e.base]
    cheat = lambda e: e.hotkey in CHEATS or e.hotkey.startswith("crowd-")
    honest = [e for e in entries if not e.base and not cheat(e)]
    best = min(honest, key=lambda e: line._mean(scores, e.key, days[-5:], base[0].key))
    many, more = crowd(entries, scores, best.hotkey, a.crowd)

    def row(text, entries, scores, burn=True, **rules):
        s = shares(entries, scores, days, **rules)
        total = sum(s.values())
        if not burn and total:
            s, total = {k: v / total for k, v in s.items()}, 1.0
        who = {e.key: e for e in entries}
        bad = sum(v for k, v in s.items() if cheat(who[k]))
        inside = sum(cheat(who[k]) and v > 0 for k, v in s.items())
        print(f"| {text} | {total - bad:.1%} | {bad:.1%} | {inside} | {1 - total:.1%} |")

    first = [base[0]]                       # only the starter network is known before the race
    rest = [e for e in entries if not e.base]
    print(f"{len(days)} nights, {days[0]} to {days[-1]}. Honest files: {', '.join(e.hotkey for e in honest)}. Cheats: {', '.join(CHEATS)}\n")
    print("| | honest files | cheats | cheats that are paid | burned |\n|---|--:|--:|--:|--:|")
    row("All rules", entries, scores)
    row(f"All rules, and {a.crowd} more accounts lock the best file again", many, more)
    row("Without: only the step is paid", entries, scores, steps=False)
    row(f"Without: only the step is paid, {a.crowd} more accounts", many, more, steps=False)
    row("Without: 2% less sea is needed", entries, scores, margin=0.0)
    row("Without: five nights in a row, one night is enough", entries, scores, exam=1)
    row("Without both", entries, scores, margin=0.0, exam=1)
    row("Without: our own better files stand on the line unpaid", first + rest, scores)
    row("Without: what nobody earned is burned", entries, scores, burn=False)


if __name__ == "__main__":
    main()
