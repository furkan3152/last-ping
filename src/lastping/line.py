"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.

A place on the line is a patent, not a pension: a file is paid for what it added to the files before it, in full at first and less
with time. And every stretch of progress is paid once: its clock starts on the night when the line first gets there, and never again.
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
    """What a file on the line asks of a newcomer. A night that it missed counts with its usual lead over the starter: otherwise one
    missed night would open the door for its copy."""
    leads = [scores[d][start] - scores[d][key] for d in days if key in scores[d]]
    lead = math.fsum(leads) / max(1, len(leads))
    return math.fsum(scores[d].get(key, scores[d][start] - lead) for d in days) / len(days)


def _best(line, scores, days):
    return min((_asked(scores, k, days, line[0]), i, k) for i, k in enumerate(line))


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


def fading(night, today):
    """What is left of the pay for a stretch of progress that the line first reached on `night`."""
    return 0.5 ** ((today - night).days / HALF_LIFE_DAYS)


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


def reached(entries, verdicts, scores, days):
    """[(lead, night), ...], rising: how far ahead of our own files the line has been paid for, and the night it first got there.

    Like the high water mark on a pier. It never falls, so a file that turns bad and comes back finds its old clock still running."""
    marks, days = [], sorted(days)
    for k, night in enumerate(days, 1):
        far = max((to for _, _, to in _held(entries, verdicts, scores, days[max(0, k - PAY_DAYS):k])), default=0.0)
        if far > (marks[-1][0] if marks else 0.0):
            marks.append((far, night))
    return marks


def pay(entries, verdicts, scores, days):
    """Share of the miners' emission per entry. What is missing to 1 is burned."""
    days = sorted(days)
    if not days:
        return {}
    marks, shares = reached(entries, verdicts, scores, days), {}
    for key, low, high in _held(entries, verdicts, scores, days):
        shares[key], under = 0.0, 0.0
        for lead, night in marks:                                    # each part of the stretch has the clock of its own mark
            shares[key] += max(0.0, min(high, lead) - max(low, under)) / FULL_PAY * fading(night, days[-1])
            under = lead
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
