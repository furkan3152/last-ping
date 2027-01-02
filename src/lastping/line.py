"""The line of champions: who enters, and who is paid what. Pure arithmetic, no chain, no files.

Scores are mean losses per night (lower is better). A difference of ln(2) means half the search area.

A place on the line is a patent, not a pension: a file is paid for what it added to the files before it, in full at
first and less with every night. And no bit of the way is paid twice: each has a meter that runs on every night when a
file on the line holds it, and is never set back.
"""

import bisect
import dataclasses
import datetime as dt
import math
from collections.abc import Iterator, Sequence

from .config import (EXAM_DAYS, FULL_PAY, HALF_LIFE_DAYS, HORIZONS, MARGIN, PAY_DAYS, PRESENT, RACE_FILES, RACE_NIGHTS,
                     TRUTH_DELAY_H, TWIN)
from .sources import midnight

LAST_TRUTH = HORIZONS[-1] * 3600                             # seconds from the midnight of a night to its last truth, a midnight again
KNOWN_AFTER = LAST_TRUTH + TRUTH_DELAY_H * 3600              # and to its scores

Nights = Sequence[dt.date]
Scores = dict[dt.date, dict[str, float]]                     # by night and by key of the file: its mean loss
Earlier = list[tuple[str, str]]                              # key and status of all files that were locked earlier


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
    status: str                     # "base", "waiting", "champion" or "failed"
    days: Nights = ()               # the nights since its lock on which it has answered, the newest thirty.
                                    # For a champion: those that opened the line
    ratio: float | None = None      # search area compared with the best file before it
    against: str | None = None      # key of that file
    asks: float | None = None       # so much less sea has to be there
    note: str = ""
    silent: dt.date | None = None   # the last night without a valid answer, as long as the file is not on the line


Verdicts = dict[str, Verdict]       # by the key of the file


def _place(e: Entry) -> tuple[bool, int, int, str]:
    return not e.base, e.block, e.index, e.key


def in_order(entries: Sequence[Entry]) -> list[Entry]:
    return sorted(entries, key=_place)


def _pushed_out(e: Entry, entries: Sequence[Entry]) -> float:
    """The three newest locks of a miner are in the race, whether their files arrive or not. This is the time of the
    lock that pushes `e` out."""
    newer = sorted(o.locked_at for o in entries if o.hotkey == e.hotkey and _place(o) > _place(e))
    return newer[RACE_FILES - 1] if len(newer) >= RACE_FILES else math.inf


def decide(entries: Sequence[Entry], scores: Scores, days: Nights, late: Nights = ()) -> Verdicts:
    """One verdict per file, worked out night after night as the scores came in. Who is on the line stays there.

    `days` are the nights whose three answers are all known, `late` those that still wait for them. Nothing that becomes
    known later changes what was decided. That is why a lock counts from the next midnight on, also against the older
    files of its miner: the scores come at six in the morning, and at that time nobody has seen the locks of that day.
    """
    order, days = in_order(entries), sorted(days)
    midnights = [midnight(d).timestamp() for d in days]
    out = {e.key: _pushed_out(e, order) for e in order if e.here and not e.base}
    order = [e for e in order if e.here]
    verdicts = {e.key: Verdict("base" if e.base else "waiting") for e in order}
    for k, start in enumerate(midnights):
        before: Earlier = []
        for e in order:
            if verdicts[e.key].status == "waiting":
                if e.locked_at >= start or start + LAST_TRUTH > out[e.key]:
                    continue
                verdicts[e.key] = _race(e.key, before, scores, days[bisect.bisect_right(midnights, e.locked_at):k + 1])
            if verdicts[e.key].status != "failed":
                before.append((e.key, verdicts[e.key].status))
    for key, time in out.items():
        if (verdicts[key].status == "waiting" and time < math.inf
                and not any(midnight(n).timestamp() + LAST_TRUTH <= time for n in late)):
            verdicts[key] = Verdict("failed", verdicts[key].days,
                                    note=f"the same miner has locked {RACE_FILES} newer files")
    return verdicts


def _race(key: str, before: Earlier, scores: Scores, days: Nights) -> Verdict:
    """Where a file stands after `days`, the nights since its lock.

    It is in when it needs 2% less sea than the best file before it, over all these nights and five at least. Not over
    the latest five: they come round again every night, and a file that is too small would only have to wait until it is
    lucky. When there are more than thirty, the newest thirty count. Otherwise a file could spoil its first nights on
    purpose, never get in, and stand in the way of others for years.

    A night without a valid answer does not count, because even a good file can be too slow once on a busy machine. Five
    of them in a row, and it is out."""
    nights = [d for d in days if key in scores[d]]
    silent = max(set(days) - set(nights), default=None)
    if len(days) >= EXAM_DAYS and not set(days[-EXAM_DAYS:]) & set(nights):
        return Verdict("failed", tuple(nights), note=f"no valid answer for {EXAM_DAYS} nights, the last on {silent}",
                       silent=silent)
    nights, ratio, against, asks = nights[-RACE_NIGHTS:], None, None, None
    if len(nights) >= EXAM_DAYS:
        hurdle = _bar(key, before, scores, nights)
        ratio, against, asks = math.exp(hurdle.gap), hurdle.key, 1 - math.exp(hurdle.gap - hurdle.missing)
        if hurdle.missing <= 0 and silent != days[-1]:
            return Verdict("champion", tuple(nights), ratio, against, asks)
    note = f"no valid answer on {silent}" if silent else ""
    return Verdict("waiting", tuple(nights), ratio, against, asks, note, silent)


@dataclasses.dataclass(frozen=True)
class Hurdle:
    """An earlier file, seen by one that has to get past it. Both numbers are differences of mean losses."""

    key: str
    gap: float              # so far the new file is behind this one. Below zero: it is ahead
    missing: float          # so much it lacks of what this one asks for. Above zero: this one holds it up


def _bar(key: str, before: Earlier, scores: Scores, nights: Nights) -> Hurdle:
    """The hurdle that decides about `key`: the best file on the line that holds it up, or else the first of those still
    waiting that does. If none does, the best file on the line. `before` holds (key, status) of all files that were
    locked earlier."""
    best = None
    for hurdle in _on_the_line(key, before, scores, nights):
        if hurdle.missing > 0:
            return hurdle
        best = best or hurdle
    for hurdle in _still_waiting(key, before, scores, nights):
        if hurdle.missing > 0:
            return hurdle
    if best is None:
        raise ValueError("none of our own files has answered on these nights, so there is no bar")
    return best


def _on_the_line(key: str, before: Earlier, scores: Scores, nights: Nights) -> Iterator[Hurdle]:
    """The files on the line, the best one first. One by one, because mostly the first of them decides already.

    Our own files ask for 2%. A miner's file asks for as much as it brings itself on the same nights, and for 2% at
    most. So neither copies nor files that are silent hold up anybody who brings more. A step that got in
    although it is just below 2% does hold up the next one: docs/evidence.md, "What somebody else found"."""
    ours = [k for k, status in before if status == "base" and any(k in scores[d] for d in nights)]
    on = ours + [k for k, status in before if status == "champion" and _present(k, scores, nights)]
    gaps = {k: _gap(key, k, scores, nights) for k in on}
    for k in sorted(on, key=lambda k: gaps[k], reverse=True):   # of two that are equally good the older one comes first
        asks = math.log(1 - MARGIN) if k in ours else _asks(k, on[:on.index(k)], scores, nights)
        yield Hurdle(k, gaps[k], gaps[k] - asks)


def _still_waiting(key: str, before: Earlier, scores: Scores, nights: Nights) -> Iterator[Hurdle]:
    """The files that still wait, the oldest one first. Only those who would be in without them get as far as here.

    They ask for 0.2%. A copy that was locked a day later has a day less behind it. If that was a bad one, it has the 2%
    sooner than its original. A better file is no copy, so it passes."""
    for k, status in before:
        if status == "waiting" and _present(k, scores, nights):
            gap = _gap(key, k, scores, nights)
            yield Hurdle(k, gap, gap - math.log(1 - TWIN))


def _present(key: str, scores: Scores, nights: Nights) -> bool:
    """A miner's file that has answered on fewer than half of these nights holds up nobody. Otherwise it would do so
    without working."""
    return sum(key in scores[d] for d in nights) >= len(nights) * PRESENT


def _asks(key: str, before: list[str], scores: Scores, nights: Nights) -> float:
    """What a file on the line asks for: as much as it brings itself on these nights, and 2% at most."""
    return min(0.0, max(math.log(1 - MARGIN), max((_gap(key, k, scores, nights) for k in before), default=-math.inf)))


def _gap(key: str, other: str, scores: Scores, nights: Nights) -> float:
    """How far `key` is behind `other`, on the nights that both have answered. Below zero, and it is ahead."""
    gaps = [scores[d][key] - scores[d][other] for d in nights if key in scores[d] and other in scores[d]]
    return math.fsum(gaps) / len(gaps) if gaps else -math.inf


def pay_window(entries: Sequence[Entry], verdicts: Verdicts, days: Nights) -> list[dt.date]:
    """All champions are compared on the same nights: after the newest lock, the latest 14 at most."""
    locks = [e.locked_at for e in entries if verdicts[e.key].status == "champion"]
    if not locks:
        return []
    return [d for d in sorted(days) if midnight(d).timestamp() > max(locks)][-PAY_DAYS:]


def fading(paid: float) -> float:
    """What is left of the pay for a bit of the way that has been paid for so many days."""
    return 0.5 ** (paid / HALF_LIFE_DAYS)


def stretches(entries: Sequence[Entry], verdicts: Verdicts, scores: Scores,
              days: Nights) -> list[tuple[str, float, float]]:
    """(key, from, to) for every champion after the last of `days`: its stretch of the line, as a lead over the best
    file of ours. On a night without a valid answer a file adds nothing: it counts like the best file before it."""
    on = [e for e in in_order(entries) if verdicts[e.key].status == "base"
          or verdicts[e.key].status == "champion" and verdicts[e.key].days[-1] <= days[-1]]
    window = pay_window(on, verdicts, days)
    if not window:
        return []
    ours = ahead = min((_filled(scores, e.key, window, on[0].key) for e in on if verdicts[e.key].status == "base"),
                       key=math.fsum)
    lead, found = lambda own: (math.fsum(ours) - math.fsum(own)) / len(window), []
    for e in on:
        own = [scores[d].get(e.key, x) for d, x in zip(window, ahead)]
        if math.fsum(own) < math.fsum(ahead):
            found.append((e.key, lead(ahead), lead(own)))
            ahead = own
    return found


def _filled(scores: Scores, key: str, days: Nights, start: str) -> list[float]:
    """The scores of one of our own files. For a night that it missed it gets the starter's."""
    return [scores[d].get(key, scores[d][start]) for d in days]


def best(entries: Sequence[Entry], verdicts: Verdicts, scores: Scores, days: Nights) -> str | None:
    """The file that has got furthest: the end of the line, or the best one of ours."""
    found = stretches(entries, verdicts, scores, days)
    if found:
        return found[-1][0]
    ours, days = [e.key for e in in_order(entries) if e.base], sorted(days)[-PAY_DAYS:]
    return min(ours, key=lambda k: math.fsum(_filled(scores, k, days, ours[0]))) if ours and days else None


def covered(entries: Sequence[Entry], verdicts: Verdicts, scores: Scores, days: Nights) -> list[tuple[dt.date, float]]:
    """[(night, lead), ...]: how far ahead of our own files the line was after each night. So far somebody was paid, and
    no further."""
    days = sorted(days)
    return [(night, max((high for _, _, high in stretches(entries, verdicts, scores, days[max(0, k - PAY_DAYS):k])),
                        default=0.0))
            for k, night in enumerate(days, 1)]


def pay(entries: Sequence[Entry], verdicts: Verdicts, scores: Scores, days: Nights) -> dict[str, float]:
    """Share of the miners' emission per entry. What is missing to 1 is burned.

    However files come, go, turn bad and return: a bit of the way earns 44 days of its part of the pool in all, whoever
    holds it."""
    days = sorted(days)
    if not days:
        return {}
    line, shares = covered(entries, verdicts, scores, days), {}
    # a payment stands until the next one
    past = [(lead, (following - night).days) for (night, lead), (following, _) in zip(line, line[1:])]
    for key, low, high in stretches(entries, verdicts, scores, days):
        cuts = sorted({low, high, *(lead for lead, _ in past if low < lead < high)})
        shares[key] = math.fsum((b - a) / FULL_PAY * fading(sum(n for lead, n in past if lead >= b))
                                for a, b in zip(cuts, cuts[1:]))
    total = math.fsum(shares.values())
    return {k: s / max(total, 1.0) for k, s in shares.items()}
