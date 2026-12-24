"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.

A place on the line is a patent, not a pension: a file is paid for what it added to the files before it, in full at first and less
with every night. And no bit of the way is paid twice: each has a meter that runs on every night when somebody is paid for it, and
is never set back.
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


def _asked(scores, key, days, start):
    """What a file asks of those behind it. A night that it missed counts with its usual lead over the starter: otherwise one
    missed night would open the door for its copy."""
    leads = [scores[d][start] - scores[d][key] for d in days if key in scores[d]]
    lead = math.fsum(leads) / max(1, len(leads))
    return math.fsum(scores[d].get(key, scores[d][start] - lead) for d in days) / len(days)


def _best(line, scores, days):
    return min((_asked(scores, k, days, line[0]), i, k) for i, k in enumerate(line))


def decide(entries, scores, days):
    """One verdict per entry, worked out night after night as the scores came in. Who is on the line stays there.

    `days` are the nights whose three answers are all known. A copy sees the same nights as its original and stands behind it. And
    an original that missed a night keeps its place meanwhile. So the copy can never get in first.
    """
    order, days = in_order(entries), sorted(days)
    verdicts = {e.key: Verdict("base" if e.base else "waiting") for e in order}
    out = {e.key: _pushed_out(e, order) for e in order if not e.base}
    for k, today in enumerate(days):
        ahead, known = [], midnight(today).timestamp() + KNOWN_AFTER
        for e in order:
            keeps = False
            if verdicts[e.key].status == "waiting" and known <= out[e.key] and midnight(today).timestamp() > e.locked_at:
                nights = days[max(0, k + 1 - EXAM_DAYS):k + 1]
                verdicts[e.key] = _race(e, ahead, scores, nights)
                keeps = verdicts[e.key].status == "waiting" and _keeps_its_place(e, ahead, scores, nights)
            if keeps or verdicts[e.key].status in ("base", "champion"):
                ahead.append(e.key)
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


def _keeps_its_place(e, ahead, scores, days):
    """True for a file that would be in, but for a missed night. It has to wait for five good nights in a row, but whoever was locked
    after it has to beat it all the same. It needs answers on most of the last five nights, or it would hold a place without working."""
    days = [d for d in days if midnight(d).timestamp() > e.locked_at]
    if len(days) < EXAM_DAYS or 2 * sum(e.key in scores[d] for d in days) <= EXAM_DAYS:
        return False
    return math.exp(_asked(scores, e.key, days, ahead[0]) - _best(ahead, scores, days)[0]) <= 1 - MARGIN


def pay_window(entries, verdicts, days):
    """All champions are compared on the same nights: after the newest lock, the latest 14 at most."""
    locks = [e.locked_at for e in entries if verdicts[e.key].status == "champion"]
    if not locks:
        return []
    return [d for d in sorted(days) if midnight(d).timestamp() > max(locks)][-PAY_DAYS:]


def fading(paid):
    """What is left of the pay for a bit of the way that has been paid for so many days."""
    return 0.5 ** (paid / HALF_LIFE_DAYS)


def _held(entries, verdicts, scores, days):
    """(key, from, to) for every champion after the last of `days`: its stretch of the line, as a lead over the best file of ours."""
    on = [e for e in in_order(entries) if verdicts[e.key].status == "base"
          or verdicts[e.key].status == "champion" and verdicts[e.key].days[-1] <= days[-1]]
    window = pay_window(on, verdicts, days)
    if not window:
        return []
    mean = {e.key: _mean(scores, e.key, window, on[0].key) for e in on}
    ours = best = min(mean[e.key] for e in on if verdicts[e.key].status == "base")
    held = []
    for e in on:
        if mean[e.key] < best:
            held.append((e.key, ours - best, ours - mean[e.key]))
            best = mean[e.key]
    return held


def covered(entries, verdicts, scores, days):
    """[(night, lead), ...]: how far ahead of our own files the line was after each night. So far somebody was paid, and no further."""
    days = sorted(days)
    return [(night, max((high for _, _, high in _held(entries, verdicts, scores, days[max(0, k - PAY_DAYS):k])), default=0.0))
            for k, night in enumerate(days, 1)]


def pay(entries, verdicts, scores, days):
    """Share of the miners' emission per entry. What is missing to 1 is burned.

    However files come, go, turn bad and return: a bit of the way earns 44 days of its part of the pool in all, whoever holds it."""
    days = sorted(days)
    if not days:
        return {}
    line, shares = covered(entries, verdicts, scores, days), {}
    past = [(lead, (following - night).days) for (night, lead), (following, _) in zip(line, line[1:])]       # a payment stands until the next one
    for key, low, high in _held(entries, verdicts, scores, days):
        cuts = sorted({low, high, *(lead for lead, _ in past if low < lead < high)})
        shares[key] = math.fsum((b - a) / FULL_PAY * fading(sum(n for lead, n in past if lead >= b)) for a, b in zip(cuts, cuts[1:]))
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
