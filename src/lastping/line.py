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
TWIN = 0.005                                                 # files that differ by less than this much sea may be copies of each other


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


def _mean(scores, key, days, start):
    """Mean over nights. A file that gave no valid answer one night gets the starter's answer that night."""
    return math.fsum(scores[d].get(key, scores[d][start]) for d in days) / len(days)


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
            if verdicts[e.key].status == "waiting" and e.locked_at < start and start + LAST_TRUTH <= out[e.key]:
                verdicts[e.key] = _race(e, before, scores, nights)
                if verdicts[e.key].status == "waiting" and EXAM_DAYS / 2 < sum(e.key in scores[d] for d in nights) < EXAM_DAYS:
                    before.append((e.key, False))
            if verdicts[e.key].status in ("base", "champion"):
                before.append((e.key, True))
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
    ratio, _, against = _hardest(mine, _bars(mine, before, scores), scores)
    return Verdict("champion" if ratio <= 1 - MARGIN else "waiting", days, ratio, against)


def _hardest(mine, others, scores):
    """(search area compared with it, place, key) for the file that is hardest to beat. Each counts on the nights that it has answered.
    So a night that it missed makes it neither weaker nor stronger."""
    found = []
    for i, k in enumerate(others):
        gaps = [v - scores[d][k] for d, v in mine.items() if k in scores[d]]
        if gaps:
            found.append((math.exp(math.fsum(gaps) / len(gaps)), -i, k))
    return max(found)


def _bars(mine, before, scores):
    """What a file has to beat: the line, and whoever would be on it but for a missed night or two.

    `before` holds (key, is it on the line) of the files locked earlier. Those that missed a night have to wait for five good ones in a row. But
    nobody overtakes them meanwhile who is not better: a missed night counts as if they had done as well as the file that wants to pass. For a
    copy that is the truth, so it never passes its original. Whoever misses most nights holds no place, or it would do so without working.
    And whoever has the 2% only because of the nights that were filled in stops nobody but a twin. A better file is no copy, and need not wait."""
    bars = []
    for key, there in before:
        if not there:
            own = {d: scores[d][key] for d in mine if key in scores[d]}
            if not own or _hardest({**mine, **own}, bars, scores)[0] > 1 - MARGIN:
                continue
            if _hardest(own, bars, scores)[0] > 1 - MARGIN and _hardest(mine, [key], scores)[0] <= 1 - TWIN:
                continue
        bars.append(key)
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
