"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.
"""

import dataclasses
import datetime as dt
import math

from .config import EXAM_DAYS, FULL_PAY, MARGIN, PAY_DAYS
from .sources import midnight


@dataclasses.dataclass(frozen=True)
class Entry:
    key: str                # hotkey and file, never a UID
    hotkey: str
    locked_at: float        # time of the block that holds the lock, seconds since 1970
    block: int
    index: int              # place inside the block
    base: bool = False      # published by us before the start: a bar to beat, never paid


@dataclasses.dataclass(frozen=True)
class Verdict:
    status: str             # "base", "waiting", "champion" or "failed"
    days: tuple = ()        # exam days so far
    ratio: float = None     # search area compared with the best file before it
    against: str = None     # key of that file
    note: str = ""


def exam_days(entry, days):
    """The first five valid nights that began after the lock."""
    return [d for d in sorted(days) if midnight(d).timestamp() > entry.locked_at][:EXAM_DAYS]


def _replaced(entry, entries):
    """A miner has one file in the exam at a time: a new lock takes the place of the old one until its fifth night has begun."""
    first = dt.datetime.fromtimestamp(entry.locked_at, dt.timezone.utc).date() + dt.timedelta(days=1)
    fifth = midnight(first + dt.timedelta(days=EXAM_DAYS - 1)).timestamp()
    return any(o.hotkey == entry.hotkey and (o.block, o.index, o.key) > (entry.block, entry.index, entry.key) and o.locked_at < fifth
               for o in entries)


def _mean(scores, key, days, start):
    """Mean over nights. A file that gave no valid answer one night gets the starter's answer that night."""
    return math.fsum(scores[d].get(key, scores[d][start]) for d in days) / len(days)


def _best(line, scores, days):
    return min((_mean(scores, k, days, line[0]), i, k) for i, k in enumerate(line))


def in_order(entries):
    return sorted(entries, key=lambda e: (not e.base, e.block, e.index, e.key))


def decide(entries, scores, days):
    """One verdict per entry. `days` are the nights whose three answers are all known."""
    verdicts, line = {}, []
    for e in in_order(entries):
        if e.base:
            verdicts[e.key] = Verdict("base")
            line.append(e.key)
            continue
        exam = exam_days(e, days)
        missing = [d for d in exam if e.key not in scores[d]]
        if missing:
            verdicts[e.key] = Verdict("failed", tuple(exam), note=f"no valid answer on {missing[0]}")
        elif _replaced(e, entries):
            verdicts[e.key] = Verdict("failed", tuple(exam), note="the same miner locked a newer file before this exam was over")
        elif len(exam) < EXAM_DAYS:
            verdicts[e.key] = Verdict("waiting", tuple(exam))
        else:
            bar, _, against = _best(line, scores, exam)
            ratio = math.exp(_mean(scores, e.key, exam, line[0]) - bar)
            won = ratio <= 1 - MARGIN
            verdicts[e.key] = Verdict("champion" if won else "failed", tuple(exam), ratio, against)
            if won:
                line.append(e.key)
    return verdicts


def pay_window(entries, verdicts, days):
    """All champions are compared on the same nights: after the newest lock, the latest 14 at most."""
    locks = [e.locked_at for e in entries if verdicts[e.key].status == "champion"]
    if not locks:
        return []
    return [d for d in sorted(days) if midnight(d).timestamp() > max(locks)][-PAY_DAYS:]


def pay(entries, verdicts, scores, days):
    """Share of the miners' emission per entry. What is missing to 1 is burned."""
    window = pay_window(entries, verdicts, days)
    if not window:
        return {}
    shares, before = {}, []
    for e in in_order(entries):
        status = verdicts[e.key].status
        if status == "champion":
            step = _best(before, scores, window)[0] - _mean(scores, e.key, window, before[0])
            if step > 0:
                shares[e.key] = step / FULL_PAY
        if status in ("base", "champion"):
            before.append(e.key)
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
