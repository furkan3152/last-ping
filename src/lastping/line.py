"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.

A place on the line is a patent, not a pension: a file is paid for what it added to the files before it, in full at first and less
with time. The bar for the next file never falls.
"""

import dataclasses
import math

from .config import EXAM_DAYS, FULL_PAY, HALF_LIFE_DAYS, HORIZONS, MARGIN, PAY_DAYS, RACE_FILES, TRUTH_DELAY_H
from .sources import midnight

KNOWN_AFTER = (HORIZONS[-1] + TRUTH_DELAY_H) * 3600          # seconds from the midnight of a night to its scores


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
    days: tuple = ()        # the last nights in the race, five at most. For a champion: those that opened the line
    ratio: float = None     # search area compared with the best file before it
    against: str = None     # key of that file
    note: str = ""
    silent: object = None   # the last night without a valid answer, as long as it holds the file back


def _place(e):
    return not e.base, e.block, e.index, e.key


def in_order(entries):
    return sorted(entries, key=_place)


def _pushed_out(e, entries):
    """The three newest files of a miner are in the race. This is the time of the lock that pushes `e` out."""
    newer = sorted(o.locked_at for o in entries if o.hotkey == e.hotkey and _place(o) > _place(e))
    return newer[RACE_FILES - 1] if len(newer) >= RACE_FILES else math.inf


def _mean(scores, key, days, start):
    """Mean over nights. A file that gave no valid answer one night gets the starter's answer that night."""
    return math.fsum(scores[d].get(key, scores[d][start]) for d in days) / len(days)


def _best(line, scores, days):
    return min((_mean(scores, k, days, line[0]), i, k) for i, k in enumerate(line))


def decide(entries, scores, days):
    """One verdict per entry, worked out night after night as the scores came in. Who is on the line stays there.

    `days` are the nights whose three answers are all known. A copy sees the same nights as its original and stands behind it,
    so it can never get in first.
    """
    order, days = in_order(entries), sorted(days)
    verdicts = {e.key: Verdict("base" if e.base else "waiting") for e in order}
    out = {e.key: _pushed_out(e, order) for e in order if not e.base}
    for k, today in enumerate(days):
        line, known = [], midnight(today).timestamp() + KNOWN_AFTER
        for e in order:
            if verdicts[e.key].status == "waiting" and known <= out[e.key] and midnight(today).timestamp() > e.locked_at:
                verdicts[e.key] = _race(e, line, scores, days[max(0, k + 1 - EXAM_DAYS):k + 1])
            if verdicts[e.key].status in ("base", "champion"):
                line.append(e.key)
    for key, time in out.items():
        if verdicts[key].status == "waiting" and time < math.inf:
            verdicts[key] = Verdict("failed", verdicts[key].days, note=f"the same miner has locked {RACE_FILES} newer files")
    return verdicts


def _race(e, line, scores, days):
    """Where a file stands after the last of `days`, five at most.

    Five nights in a row with 2% less sea than the best file before it, and it is in. A night without a valid answer starts the row
    again, because even a good file can be too slow once on a busy machine. Five such nights in a row, and it is out."""
    days = tuple(d for d in days if midnight(d).timestamp() > e.locked_at)
    silent = [d for d in days if e.key not in scores[d]]
    if len(silent) == EXAM_DAYS:
        return Verdict("failed", days, note=f"no valid answer for {EXAM_DAYS} nights, the last on {silent[-1]}", silent=silent[-1])
    if silent:
        return Verdict("waiting", days[days.index(silent[-1]) + 1:], note=f"no valid answer on {silent[-1]}", silent=silent[-1])
    if len(days) < EXAM_DAYS:
        return Verdict("waiting", days)
    bar, _, against = _best(line, scores, days)
    ratio = math.exp(_mean(scores, e.key, days, line[0]) - bar)
    return Verdict("champion" if ratio <= 1 - MARGIN else "waiting", days, ratio, against)


def pay_window(entries, verdicts, days):
    """All champions are compared on the same nights: after the newest lock, the latest 14 at most."""
    locks = [e.locked_at for e in entries if verdicts[e.key].status == "champion"]
    if not locks:
        return []
    return [d for d in sorted(days) if midnight(d).timestamp() > max(locks)][-PAY_DAYS:]


def fading(verdict, today):
    """What is left of the pay for a step, counted from the fifth night of its exam."""
    return 0.5 ** ((today - verdict.days[-1]).days / HALF_LIFE_DAYS)


def pay(entries, verdicts, scores, days):
    """Share of the miners' emission per entry. What is missing to 1 is burned."""
    window = pay_window(entries, verdicts, days)
    if not window:
        return {}
    shares, before = {}, []
    for e in in_order(entries):
        v = verdicts[e.key]
        if v.status == "champion":
            step = _best(before, scores, window)[0] - _mean(scores, e.key, window, before[0])
            if step > 0:
                shares[e.key] = step / FULL_PAY * fading(v, window[-1])
        if v.status in ("base", "champion"):
            before.append(e.key)
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
