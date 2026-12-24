"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.

A place on the line is a patent, not a pension: a file is paid for what it added to the files before it, in full at first and less
with every night. And no bit of the way is paid twice: each has a meter that runs on every night when a file on the line holds it, and
is never set back.
"""

import dataclasses
import math

from .config import EXAM_DAYS, FULL_PAY, HALF_LIFE_DAYS, HORIZONS, MARGIN, PAY_DAYS, RACE_FILES, TRUTH_DELAY_H
from .sources import midnight

LAST_TRUTH = HORIZONS[-1] * 3600                             # seconds from the midnight of a night to its last truth, a midnight again
KNOWN_AFTER = LAST_TRUTH + TRUTH_DELAY_H * 3600              # and to its scores
TWIN = 0.002                                                 # files that differ by less than this much sea may be copies of each other


@dataclasses.dataclass(frozen=True)
class Entry:
    key: str                # hotkey and file, never a UID
    hotkey: str
    locked_at: float        # time of the block that holds the lock, seconds since 1970
    block: int
    index: int              # place inside the block
    base: bool = False      # published by us before the start: a bar to beat, never paid
    here: bool = True       # its file arrived in time


@dataclasses.dataclass(frozen=True)
class Verdict:
    status: str             # "base", "waiting", "champion" or "failed"
    days: tuple = ()        # the last nights in the race, five at most. For a champion: those that opened the line
    ratio: float = None     # search area compared with the best file before it
    against: str = None     # key of that file
    asks: float = None      # so much less sea has to be there
    note: str = ""
    silent: object = None   # the last night without a valid answer, as long as it holds the file back


def _place(e):
    return not e.base, e.block, e.index, e.key


def in_order(entries):
    return sorted(entries, key=_place)


def _pushed_out(e, entries):
    """The three newest locks of a miner are in the race, whether their files arrive or not. This is the time of the lock that pushes `e` out."""
    newer = sorted(o.locked_at for o in entries if o.hotkey == e.hotkey and _place(o) > _place(e))
    return newer[RACE_FILES - 1] if len(newer) >= RACE_FILES else math.inf


def decide(entries, scores, days, late=()):
    """One verdict per file, worked out night after night as the scores came in. Who is on the line stays there.

    `days` are the nights whose three answers are all known, `late` those that still wait for them. Nothing that becomes known later changes
    what was decided. That is why a lock counts from the next midnight on, also against the older files of its miner: the scores come at
    six in the morning, and at that time nobody has seen the locks of that day.
    """
    order, days = in_order(entries), sorted(days)
    out = {e.key: _pushed_out(e, order) for e in order if e.here and not e.base}
    order = [e for e in order if e.here]
    verdicts = {e.key: Verdict("base" if e.base else "waiting") for e in order}
    for k, today in enumerate(days):
        nights, start, before = days[max(0, k + 1 - EXAM_DAYS):k + 1], midnight(today).timestamp(), []
        for e in order:
            if verdicts[e.key].status == "waiting":
                if e.locked_at >= start or start + LAST_TRUTH > out[e.key]:
                    continue
                verdicts[e.key] = _race(e, before, scores, nights)
            if verdicts[e.key].status != "failed":
                before.append((e.key, verdicts[e.key].status))
    for key, time in out.items():
        if verdicts[key].status == "waiting" and time < math.inf and not any(midnight(n).timestamp() + LAST_TRUTH <= time for n in late):
            verdicts[key] = Verdict("failed", verdicts[key].days, note=f"the same miner has locked {RACE_FILES} newer files")
    return verdicts


def _race(e, before, scores, days):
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
    mine = {d: scores[d][e.key] for d in days}
    missing, _, gap, against = max(_gaps(mine, _bars(mine, before, scores), scores))
    return Verdict("champion" if missing <= 0 else "waiting", days, math.exp(gap), against, 1 - math.exp(gap - missing))


def _gaps(mine, bars, scores):
    """[(what is missing, place, distance, key), ...] for each bar. A bar counts on the nights that its file has answered, so a night that it missed
    makes it neither weaker nor stronger."""
    found = []
    for i, (key, asks) in enumerate(bars):
        gaps = [v - scores[d][key] for d, v in mine.items() if key in scores[d]]
        if gaps:
            gap = math.fsum(gaps) / len(gaps)
            found.append((gap - asks, -i, gap, key))
    return found


def _bars(mine, before, scores):
    """[(key, asks), ...]: what a file has to beat, and by how much. `before` holds (key, status) of all files that were locked earlier.

    Our own files ask for 2%. A file on the line asks for as much as it brings itself on the same nights, and for 2% at most. So neither copies, nor a
    lucky file, nor one that came in while the best one was silent hold up anybody who brings more.

    Whoever would be on the line but for a missed night or two has to wait for five good ones in a row. Nobody overtakes it meanwhile who is not
    better: a missed night counts as if it had done as well as the file that wants to pass. For a copy that is the truth, so it never passes its original.
    But whoever has the 2% only because of the nights that were filled in stops nobody but a twin, because a better file is no copy.

    And whoever misses most of the nights holds up nobody, or it would do so without working."""
    all_of_it, bars = math.log(1 - MARGIN), []
    for key, status in before:
        own, asks = {d: scores[d][key] for d in mine if key in scores[d]}, all_of_it
        if status != "base":
            if len(own) <= EXAM_DAYS / 2:
                continue
            gaps = _gaps(own, bars, scores)
            if status == "champion":
                asks = min(0.0, max(all_of_it, max(gap for _, _, gap, _ in gaps)))
            elif len(own) == EXAM_DAYS or max(_gaps({**mine, **own}, bars, scores))[0] > 0:
                continue
            elif max(gaps)[0] > 0:
                asks = math.log(1 - TWIN)
        bars.append((key, asks))
    return bars


def pay_window(entries, verdicts, days):
    """All champions are compared on the same nights: after the newest lock, the latest 14 at most."""
    locks = [e.locked_at for e in entries if verdicts[e.key].status == "champion"]
    if not locks:
        return []
    return [d for d in sorted(days) if midnight(d).timestamp() > max(locks)][-PAY_DAYS:]


def fading(paid):
    """What is left of the pay for a bit of the way that has been paid for so many days."""
    return 0.5 ** (paid / HALF_LIFE_DAYS)


def stretches(entries, verdicts, scores, days):
    """(key, from, to) for every champion after the last of `days`: its stretch of the line, as a lead over the best file of ours.
    On a night without a valid answer a file adds nothing: it counts like the best file before it."""
    on = [e for e in in_order(entries) if verdicts[e.key].status == "base"
          or verdicts[e.key].status == "champion" and verdicts[e.key].days[-1] <= days[-1]]
    window = pay_window(on, verdicts, days)
    if not window:
        return []
    ours = ahead = min((_filled(scores, e.key, window, on[0].key) for e in on if verdicts[e.key].status == "base"), key=math.fsum)
    lead, found = lambda own: (math.fsum(ours) - math.fsum(own)) / len(window), []
    for e in on:
        own = [scores[d].get(e.key, x) for d, x in zip(window, ahead)]
        if math.fsum(own) < math.fsum(ahead):
            found.append((e.key, lead(ahead), lead(own)))
            ahead = own
    return found


def _filled(scores, key, days, start):
    """The scores of one of our own files. For a night that it missed it gets the starter's."""
    return [scores[d].get(key, scores[d][start]) for d in days]


def best(entries, verdicts, scores, days):
    """The file that has got furthest: the end of the line, or the best one of ours."""
    found, ours, days = stretches(entries, verdicts, scores, days), [e.key for e in in_order(entries) if e.base], sorted(days)[-PAY_DAYS:]
    return found[-1][0] if found else min(ours, key=lambda k: math.fsum(_filled(scores, k, days, ours[0]))) if ours and days else None


def covered(entries, verdicts, scores, days):
    """[(night, lead), ...]: how far ahead of our own files the line was after each night. So far somebody was paid, and no further."""
    days = sorted(days)
    return [(night, max((high for _, _, high in stretches(entries, verdicts, scores, days[max(0, k - PAY_DAYS):k])), default=0.0))
            for k, night in enumerate(days, 1)]


def pay(entries, verdicts, scores, days):
    """Share of the miners' emission per entry. What is missing to 1 is burned.

    However files come, go, turn bad and return: a bit of the way earns 44 days of its part of the pool in all, whoever holds it."""
    days = sorted(days)
    if not days:
        return {}
    line, shares = covered(entries, verdicts, scores, days), {}
    past = [(lead, (following - night).days) for (night, lead), (following, _) in zip(line, line[1:])]       # a payment stands until the next one
    for key, low, high in stretches(entries, verdicts, scores, days):
        cuts = sorted({low, high, *(lead for lead, _ in past if low < lead < high)})
        shares[key] = math.fsum((b - a) / FULL_PAY * fading(sum(n for lead, n in past if lead >= b)) for a, b in zip(cuts, cuts[1:]))
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
