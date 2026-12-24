"""Anyone can check: recompute a night from the public record, compare it with the public sources and with the chain, or compare two validators."""

import collections
import datetime as dt
import functools
import gzip
import hashlib
import json
import pathlib
import random
import types
import zipfile
import zlib

import numpy as np

from .config import (BUILD_DELAY_H, COMPONENTS, CURRENT_LEADS, FIELDS, HORIZONS, KEEP_DAYS, LOCK_PREFIX, MAX_PACE,
                     MIN_CASES, PROGRAM_URL, RULES, TRUTH_DELAY_H, YARDSTICK)
from . import follow, validator, view
from .chain import TooEarly
from .geo import content_hash
from .line import KNOWN_AFTER, decide, in_order
from .locks import BadLock, parse, seal
from .package import build, pick, truth
from .record import fingerprint
from .runner import AT_LEAST, BadModel, TooSlow, clean, machine, pace, predict
from .score import limited, loss
from .sources import COVERED, LAST_CALL, Sources, SourceNotReady, copies, heard, midnight
from .validator import GONE, LATE, SLOW, TRIES, grade, guest, needs_fingerprint, newest_night, patience, standing, to_weights, yardstick

OVERDUE_DAYS = 2                       # a truth that comes later than this has to be explained
LEFT_AWAY = 12                         # hours: so long a payment may leave out a night whose places could be known. One pass of the job may fail
ON_ITS_WAY = 3600                      # seconds until a record with a new payment is published
LONGEST_PASS = 6 * 3600                # seconds from the start of a pass, which the record names, to its payment
CORRECTED = 0.03                       # so many buoys may be others in NOAA's list of today, because it was late or has been corrected. So far it was 5 of 1,164 at most
SAME_LEAD = 0.01                       # asked again with the public data of today, no file moves by so much against another: half of what an exam asks for
TOLD_LEAD = 0.005                      # and from here on the check says by how much
SAME_MAP = 0.6                         # NOAA replaces a satellite map five days in a row. The first new one was another by 24%, the next by 10, 6, 5 and 5% more
SAME_GAPS = 0.01                       # and one of 2,000 places had a value in only one of the two
MAP_LEAD = 0.03                        # so much a file on the line may move by such a new map alone. So far it was 0.8% at most, and 1.9% with the map of another day
SAME_ANSWER = np.array([1e-4, 1e-2, 1e-2, 1e-2, 1e-2, 1e-2])     # weight, km, km, km, km, angle: so far answers may differ between two machines
REPEATS = 100                          # so often the right weights may be sent again without a word in the record
LOOKS = 8                              # so many moments before the first payment, chosen by chance, show whether somebody else had paid miners by then
SAME_VOTE = 0.01                       # two honest validators have copies of their own. So far they gave 0.03% of the pay at most to somebody else
UNIT = 1 / 65535                       # the chain keeps weights as whole numbers of these, measured against the largest one
DELETED = "HYCOM deletes its forecasts after some days, so for older nights the copies in the record have to be believed"
HOLE = ". The copy of its list in this record had a hole that evening"
UNREADABLE = LookupError, TypeError, ValueError, AttributeError, OverflowError, FileNotFoundError, EOFError, zipfile.BadZipFile, zlib.error


def verify(record, night, sources=None, log=print, chain=None, fresh=None, now=None, doubts=None):
    """Recompute one night from the record. Returns the list of differences, empty if all is right."""
    c = Check(record, sources, log, chain, fresh, now, doubts)
    c.night(night)
    return c.wrong


def whole(record, chain=None, log=print, now=None, doubts=None):
    """What no single night can show. Returns the list of differences."""
    c = Check(record, None, log, chain, None, now, doubts)
    c.whole()
    return c.wrong


class OtherRules(RuntimeError):
    """A record was made with rules that this copy of the program does not know. That is neither right nor wrong, so this
    is no ValueError: the check calls those WRONG."""


def known_rules(record):
    """Stop, before anything is called right or wrong, when a night or a payment names another version of the rules than
    this copy has.

    It looks at all of them, whatever night somebody asks for, because the line and the shares follow from all nights.
    What it says must never sound like a good result. Otherwise a validator could hide whatever it has done behind one
    number in one night. So it repeats no words of the record either."""
    for what, version in _versions(record):
        if version == RULES:
            continue
        what = f"{what} in the record at {getattr(record, 'url', record.root)}"
        if not isinstance(version, int) or not RULES < version < 1000:      # a text, a zero, a number that fills the screen
            raise OtherRules(f"{what} names a version of the rules that does not exist, so nobody can check that record")
        raise OtherRules(
            f"{what} was made with version {version} of the rules, and this copy of the program knows version {RULES}, "
            f"so nothing was checked. If this is the newest copy, there is no version {version}, and nobody can check "
            f"that record. If not, please update it: pip install --force-reinstall --no-deps {PROGRAM_URL}")


def _versions(record):
    """(where it stands, version of the rules) for every night and every payment. The oldest ones name none, and they were
    made with version 1. What nobody can read is left out here, because the check itself says so."""
    for night in record.nights():
        try:
            note = record.night(night)
        except ValueError:
            continue
        if isinstance(note, dict):
            yield f"the night of {night}", note.get("rules", 1)
    try:
        rows = record.lines("payments.jsonl")
    except ValueError:
        return
    for k, row in enumerate(rows, 1):
        if isinstance(row, dict):
            yield f"the payment in line {k} of payments.jsonl", row.get("rules", 1)


class Check:
    """One look at a record. `wrong` collects what does not match, `doubts` what only the validator can know.

    `sources` builds the question and the truth again from the copies in the record and the public winds,
    `fresh` compares those copies with what the public sources hold today, `chain` compares locks, fingerprints and weights with the chain,
    `now` tells whether something is overdue."""

    def __init__(self, record, sources=None, log=print, chain=None, fresh=None, now=None, doubts=None):
        known_rules(record)
        self.record, self.sources, self.chain, self.fresh, self.now = record, sources, chain, fresh, now
        self.log = lambda text: log(text[:6] + clean(text[6:], 400))                    # the record may come from a stranger
        self.wrong, self.doubts, self.lines = [], [] if doubts is None else doubts, {}
        self.rows, self.finished = record.lines("payments.jsonl"), record.scores()
        self.paid, self.entries = [r for r in self.rows if not r.get("rehearsal")], {e["key"]: e for e in record.entries()}
        self.hotkeys = {key: e["hotkey"] for key, e in self.entries.items()}
        self.start, self.page = record.read("start.json") or {}, record.read("index.json") or {}
        self.replay = bool(self.start.get("replay")) and chain is None and not self.paid
        self.kept = getattr(sources, "kept", lambda name: True)                         # is there still a copy in the record?
        self.replaced = set()                                                           # the nights whose satellite map is another one today
        self.uids, self.owner, self.votes = (functools.cache(getattr(chain, name, None) or (lambda block: None)) for name in ("uids", "owner_uid", "weights"))

    def say(self, ok, what):
        self.log(("ok    " if ok else "WRONG ") + what)
        if not ok:
            self.wrong.append(clean(what, 400))
        return ok

    def doubt(self, what, why=None):
        """Said once at the end, and beside it here, perhaps with the reason of this night."""
        self.log("-     " + (why or what))
        if clean(what, 400) not in self.doubts:
            self.doubts.append(clean(what, 400))

    def careful(self, what, step):
        """A record with a hole in it is wrong. It must not stop the check of everything else."""
        try:
            step()
        except UNREADABLE as e:
            self.say(False, f"{what} can be read ({type(e).__name__}: {e})")

    def line(self, nights=None):
        """The line after some of the nights, worked out once."""
        key = None if nights is None else tuple(nights)
        if key not in self.lines:
            self.lines[key] = standing(self.record, nights)
        return self.lines[key]

    # --- the record as a whole ------------------------------------------------------------------

    def whole(self):
        """That no night, no name and no payment is missing, and that the page says the same as the record."""
        self.careful("the record", self._whole)
        self.careful("the page", self._page)

    def _whole(self):
        there, entries = [n for n in self.record.nights() if self.record.night(n)], self.record.entries()
        locks = [e for e in entries if not e.get("base")]
        self.say(not self.start.get("replay") or self.replay, "a record that pays is not a rehearsal")
        self._no_night_is_missing(there)
        self.say(all(e["key"] == f"{e['hotkey']}-{e['block']}" for e in locks) and len({e["key"] for e in entries}) == len(entries), "every lock has a name of its own")
        for e in locks:
            if e["status"] == "void":
                self.doubt(f"{e['key']}: void, because {e['note']}")
            if not _as_locked(e):                                           # with these a rival finds the file, on the page and by its name
                self.say(False, f"{e['key']}: its address and checksum follow from its lock")
        asked = max((midnight(n).timestamp() for n in there if self.record.night(n)["valid"]), default=0)
        for e in locks:
            if e["status"] not in ("ok", "void") and e["locked_at"] < asked:
                self.say(False, f"{e['key']}: its file has come, or the record says why not")
        self.say(all(not r["nights"] or r["nights"][-1] in {str(n) for n in self.finished} for r in self.rows), "every payment belongs to a finished night")
        sent = [(_time(r["at"]), _block(r) if r.get("ok") and not r.get("rehearsal") else 0) for r in self.rows]
        self.say(all(a[0] <= b[0] and (not b[1] or a[1] < b[1]) for a, b in zip(sent, sent[1:])), "the payments stand in the order in which they were sent")
        if self.chain is not None:
            self._every_lock(there[0], locks)
            self._before_the_first_payment()
            arrived = [k for k, r in enumerate(self.rows) if r.get("ok") and not r.get("rehearsal")]
            for k in sorted({*range(len(self.rows))[-1:], *arrived[-1:]}):   # what the chain holds now, whatever nights somebody looks at
                self._payment(k, self.rows[k])

    def _every_lock(self, first, locks):
        """Each lock stood on the chain at the first midnight after it, with the same text, time and place. This does not depend on the nights that
        somebody looks at. And not on today, because the chain keeps only the newest lock of a hotkey."""
        nights, known = collections.defaultdict(list), {(e["hotkey"], e["block"]) for e in locks}
        for e in locks:
            nights[max(first, dt.datetime.fromtimestamp(e["locked_at"], dt.timezone.utc).date() + dt.timedelta(days=1))].append(e)
        for night, new in sorted(nights.items()):
            to_come = self.now is not None and midnight(night) > self.now
            found = [] if to_come else self.chain.locks(midnight(night), known - {(e["hotkey"], e["block"]) for e in new})
            there = {(x["hotkey"], x["block"]): x for x in found}
            for e in new:
                x = there.get((e["hotkey"], e["block"]))
                if self.say(x is not None, f"{e['key']} stood on the chain at midnight"):
                    self.say(all(e[k] == x[k] for k in ("text", "locked_at", "index")), f"{e['key']} is in the record as it is on the chain")

    def _no_night_is_missing(self, there):
        """Whoever leaves a night away could choose who wins. Whoever asks nothing any more, and pays on, could pay the same files for ever."""
        first, seen = dt.date.fromisoformat(self.start.get("first_night") or str(there[0])), self._last_pass()
        last = max(there[-1], newest_night(seen)) if seen else there[-1]
        gaps = [n for n in (first + dt.timedelta(days=k) for k in range((last - first).days + 1)) if n not in set(there)]
        waiting = [n for n in gaps if (seen or self.now) and (seen or self.now) - midnight(n) <= patience(n, self.record)]
        for n in waiting:
            self.doubt(f"the night of {n} still waits for a source")
        self.say(first == there[0] and gaps == waiting, f"every night since {first} is in the record")

    def _last_pass(self):
        """When this validator was last at work, as its newest payment shows, in the record or on the chain."""
        times = [_time(r["at"]) for r in self.rows[-1:]]
        if self.chain is not None and self.paid:
            _, moment = self.chain.last_vote(self.paid[-1]["hotkey"])
            times += [moment - dt.timedelta(seconds=LONGEST_PASS)] if moment else []
        return max(times, default=None)

    def _before_the_first_payment(self):
        """Whoever leaves the beginning away could pay every step in full once more, and whoever leaves everything away could pay anybody."""
        self.say(bool(self.paid), "the record holds the payments of a validator")
        for me in dict.fromkeys(r["hotkey"] for r in self.paid):
            mine = [r for r in self.paid if r["hotkey"] == me]
            k = next((k for k, r in enumerate(mine) if r.get("ok")), len(mine))
            until = _block(mine[k]) - 1 if k < len(mine) else None
            self.say(not self._others(me, 0, until, mine[:k]), f"the chain holds no weights before the first payment of {me} in this record")
            newest = me == self.paid[-1]["hotkey"]
            self.log(f"-     this is the record of the validator {me} from {mine[0]['at']} " + ("on" if newest else f"to {mine[-1]['at']}"))
            if me == self.paid[0]["hotkey"] and until:
                self._somebody_before(until)
            if not newest:
                self._later(me, mine[-1])
        if self.paid:
            self._somebody_beside()

    def _voters(self, block=None):
        """Everybody who had given weights to miners after a block, and does not belong to this record."""
        given = {uid: held for uid, held in self.votes(block).items() if held}
        names, ours, owner = {uid: hotkey for hotkey, uid in self.uids(block).items()} if given else {}, {r["hotkey"] for r in self.paid}, self.owner(block) if given else None
        there = {names.get(uid, str(uid)): held for uid, held in given.items() if any(w > 0 and to != owner for to, w in held.items())}
        return {who: held for who, held in sorted(there.items()) if who not in ours}

    def _somebody_before(self, until):
        """Whoever starts again under a new name could pay every step in full once more. Its old name could burn everything on its last day, so this looks at
        some moments before that too. Or it is a second validator that did not go on from a copy."""
        start = self.chain.opened()
        looks = {until, *(start + int((k + random.random()) * (until - start) / LOOKS) for k in range(LOOKS))}
        for other in sorted({who for block in looks if block > start for who in self._voters(block)}):
            self.doubt(f"before the first payment in this record, {other} had already paid miners of this subnet")

    def _somebody_beside(self):
        """What a miner gets is decided by all validators together, each with its stake. This record explains the payments of one of them."""
        for other, held in self._voters().items():
            _, moment = self.chain.last_vote(other)
            moved = min(self._moved(self.line(nights)["shares"], held) for nights in (None, *self._known(moment)))
            text = f"{other} gives weights in this subnet too, and {moved:.1%} of the pay goes to somebody else than by this record"
            self.log("-     " + text) if moved <= SAME_VOTE else self.doubt(text)

    def _later(self, me, row):
        """A record can change hands. What the first one pays from then on is in no line of it."""
        block, moment, held = self._vote(me)
        same = not block or self._pays(row["shares"], held, block) or self._was_right(held, block, moment)
        self.doubt(f"what {me} has paid since {row['at']} is not in this record" + (". What it pays now follows from it" if same else ", and what it pays now does not follow from it"))

    def _held(self, me, block):
        """{number: weight} of one validator after a block."""
        return self.votes(block).get(self.uids(block).get(me), {})

    def _vote(self, me, until=None):
        """(block, time, {number: weight}) of the newest weights of one validator, now or after a block. (0, None, {}) if it has sent none: then the chain
        names the block in which it joined."""
        block, moment = self.chain.last_vote(me, until)
        held = self._held(me, block) if block else {}
        return (block, moment, held) if held or block and me in self.uids(block - 1) else (0, None, {})

    def _pays(self, shares, held, block):
        """Are these the weights that a validator with these shares had to send? Who the owner is and who has which number is what the chain says, never the record."""
        weights, _ = to_weights(shares, self.hotkeys, self.uids(block), self.owner(block))
        top, most = max(weights.values()), max(held.values(), default=0)
        return most > 0 and all(uid in weights for uid, w in held.items() if w) and all(abs(w / top - held.get(uid, 0) / most) < 1.01 * UNIT for uid, w in weights.items())

    def _moved(self, shares, held):
        """The part of the pay that these weights give to others than these shares do."""
        weights, _ = to_weights(shares, self.hotkeys, self.uids(None), self.owner(None))
        ours, theirs = sum(weights.values()), sum(held.values())
        return sum(abs(weights.get(uid, 0) / ours - held.get(uid, 0) / theirs) for uid in {*weights, *held}) / 2

    def _known(self, moment):
        """The nights that were known at a moment. The newest of them may not have been scored yet."""
        known = [n for n in sorted(self.finished) if midnight(n).timestamp() + KNOWN_AFTER <= moment.timestamp()]
        return known, known[:-1]

    def _was_right(self, held, block, moment):
        """Do weights without a line follow from the nights that were known when they were sent?"""
        return any(self._pays(self.line(nights)["shares"], held, block) for nights in self._known(moment))

    def _others(self, me, after, until, rows):
        """(block, time) of the newest weights that a validator sent between two blocks and that do not follow from the shares of these `rows`. None if there are none.

        The answer of the chain can get lost, or a whole pass before it was published, and the weights stand there all the same. So it is nothing to hide
        when they follow from the newest row of their time. And what was right at its time is only named."""
        for again in range(REPEATS):
            block, moment, held = self._vote(me, until) if until is None or until > after else (0, None, {})
            if block <= after:
                return None
            row = max((r for r in rows if _time(r["at"]) <= moment), key=lambda r: _time(r["at"]), default=None)
            if not after and not any(w for uid, w in held.items() if uid != self.owner(block)):
                self.doubt(f"before its first payment in this record, {me} had given everything to the owner, so nothing to anybody")
            elif not (row and self._pays(row["shares"], held, block)):
                if not self._was_right(held, block, moment):
                    break
                self.doubt("some weights were sent without a line in this record. They are the right ones for their time", f"the weights of {moment:%Y-%m-%d %H:%M} UTC have no line in this record, but they are the right ones")
            until = block - 1
        return block, moment

    def _page(self):
        """The numbers of the page follow from the record."""
        if not self.page:
            return self.log("-     this record has no page yet")
        ours, page = view.board(self.record), dict(self.page)
        page["nights"] = [{k: v for k, v in row.items() if k not in ("known", "shown", "world")} for row in page.get("nights", [])]
        other = [k for k in ours if not _alike(ours[k], page.get(k))]
        if not self.say(not other, "the page shows these numbers"):
            self.log(f"      it was made at {page.get('updated_at')} and says something else about: {', '.join(other)}")
        self.careful("what others can follow", lambda: self._followed((page.get("adrift") or {}).get("watch")))
        if self.record.has("status.svg"):
            self.say(self.record.body("status.svg").decode() == follow.picture(page), "the small picture says the same as the page")

    def _followed(self, told):
        """The maps and the feed of the buoys adrift, which the software of others reads, follow from the record. `told`: the index says that they are there."""
        now, newest = self.record.read("adrift/now.json", []), follow.newest(self.record)
        if not told and not any(map(self.record.has, ["watch/feed.xml", *(f"watch/{code}.geojson" for code in newest)])):
            return                                                               # an older record does not have these files yet
        other = [code for code, (_, row) in newest.items()
                 if not _alike(json.loads(follow.geojson(row, now)), self.record.read(f"watch/{code}.geojson"), 2e-5)]
        if self.record.body("watch/feed.xml").decode() != follow.feed(self.record):
            other.append("the feed")
        if not self.say(not other, "the maps and the feed of the buoys adrift say the same as the record"):
            self.log(f"      something else is said about: {', '.join(other)}")

    # --- one night ----------------------------------------------------------------------------

    def night(self, night):
        """Recompute one night: the question, who was asked, all answers, the places, the scores, and the payments of that day."""
        note = self.record.night(night)
        if note:
            self.careful("this night", lambda: self._night(night, note))
        else:
            self.log("-     this night has not been asked yet")

    def _night(self, night, note):
        if self.chain is not None:
            self._locks(night)
        if not note["valid"]:
            self._lost(night, note)
            return self._payments(night)
        p, scores = self.record.package(night), self.record.read(f"nights/{night}/scores.json")
        self._question(night, note, p, scores)
        self._asked(night, note)
        self._answers(night, note, p)
        self._announced(night, note)
        self._payments(night)
        self._truth(night, note, p, scores)
        self._night_on_the_page(night, note, p)

    def _lost(self, night, note):
        """A night that does not count. Whoever could strike out the nights that he does not like could choose who wins."""
        why = note.get("note") or "no reason is given"
        self.log(f"-     this night does not count: {why}")
        self.say(night not in self.finished, "a night that does not count has no scores")
        p = self.record.package(night) if note.get("package") else None
        xy = self.record.truth(night) if p is not None else None
        few = p is not None and (len(p) < MIN_CASES or xy is not None and (np.isfinite(xy[..., 0]).sum(0) < MIN_CASES).any())
        if few and self._question(night, note, p, None):                    # its own numbers say it, and they are those of the public list
            return
        if self.chain is not None and not few and why != LATE and needs_fingerprint(night, self.record):
            known, marks = midnight(night) + dt.timedelta(hours=HORIZONS[0]), [me for me, words in self._marks(night)[:1] if words]
            heir = next((r["hotkey"] for r in self.paid if _time(r["at"]) >= known), None)
            if marks and heir and all(_time(r["at"]) >= known for r in self.paid if r["hotkey"] == heir):
                self.doubt(f"{marks[0]} had announced {night}, but {heir} went on from a copy of this record only later, and could not ask it any more")
            else:
                self.say(not marks, "the chain holds no fingerprint of a night that does not count")
        self.doubt(f"{night} does not count: {why}")

    def _question(self, night, note, p, scores):
        """The question is made of the copies in the record, and those are what the public sources hold. True if the buoys could be compared."""
        self.say(p.sha256() == note["package"], "the package is the one that was announced")
        self.say(len(p) == note["cases"] and (len(p) >= MIN_CASES or not note["valid"]), "the number of buoys")
        moment = _time(note["built_at"]) - midnight(night)
        self.say(dt.timedelta(hours=BUILD_DELAY_H) <= moment <= patience(night, self.record), "the question was frozen in time")
        if self.sources is not None:
            self._copies(night)
            try:
                self._rebuilt(night, note, p)
            except SourceNotReady as e:
                self.log(f"-     the question of this night cannot be built again now: {e}")
        if self.fresh is not None:
            try:
                self._listed(night, note, p, scores)
                return True
            except SourceNotReady as e:
                self.log(f"-     the reports of this night cannot be compared with the public list now: {e}")
        return False

    def _copies(self, night):
        """The copies of the public data are there as long as they have to be, and the maps among them are what their owners publish today.
        The winds are never taken from the record."""
        if self.now is not None and not self.replay:
            oldest = f"{self.now - dt.timedelta(days=KEEP_DAYS):%Y%m%d}"
            known = [f"reports/{night + dt.timedelta(hours=h)}.csv.gz" for h in HORIZONS if self.record.has(f"nights/{night}/truth-{h}.npz")]
            gone = [n for n in copies(night) + known if n.split("/")[1].replace("-", "")[:8] >= oldest and not self.kept(n)]
            if not self.say(not gone, "the record holds copies of the reports and maps of this night"):
                self.log(f"      not of {', '.join(gone)}")
        if self.fresh is not None:
            self._maps(night, night - dt.timedelta(days=2))

    def _rebuilt(self, night, note, p):
        """What has left the record is downloaded again, and by then NOAA has corrected some places and the satellite map. All the rest has to be the same.

        HYCOM deletes its forecasts after some days, but it keeps the first hour of every run for years, and NOAA keeps its winds."""
        what, day, old = "the package follows from the buoy reports and the public maps", night - dt.timedelta(days=2), self.replay
        try:
            q = build(night, self.sources, archive=old)
        except SourceNotReady as e:
            if old:
                raise
            q, old = build(night, self.sources, archive=True), True
            self.doubt(DELETED, f"the forecasts of the ocean currents have to be believed now: {e}")
        if q.sha256() == note["package"]:
            return self.say(True, what)
        reports = all(self.kept(n) for n in copies(night) if n.startswith("reports/"))
        i, j = _as_then(p, q)
        part = {k: slice(None) if self.replay or not old or not k.startswith("current") else slice(1) for k in p.inputs}
        other = {k for k in p.inputs if not np.array_equal(p.inputs[k][i][:, part[k]], q.inputs[k][j][:, part[k]])}
        seen = lambda x, k: np.where(x.inputs["satellite_ok"][k][..., None] > 0, x.inputs["satellite"][k], np.nan)
        replaced = set() < other <= {"satellite", "satellite_ok"} and not self.kept(f"satellite/{day:%Y%m%d}.npz") and _apart(seen(q, j), seen(p, i)) < SAME_MAP
        if replaced:
            self.replaced.add(night)
            self.doubt(f"NOAA has replaced the satellite map of {day}, and the record no longer holds a copy of the old one")
        self.say((replaced or not other) and (not reports or len(i) == len(p) == len(q)), what)
        if not reports:
            self.log(f"      its reports have left the record. NOAA lists {len(i)} of {len(p)} buoys exactly as it did then, and those were compared")

    def _maps(self, night, day):
        same = []
        for h in CURRENT_LEADS:
            if not self.kept(f"current/{day:%Y%m%d}12_{36 + h:03d}.npz"):
                continue
            try:
                a, b = self.fresh.current(night, h), self.sources.current(night, h)
                same.append(_axes(a) == _axes(b) and np.array_equal(a.values, b.values, equal_nan=True))
            except SourceNotReady as e:
                self.doubt(DELETED, f"the ocean currents {h:+d} hours from this midnight cannot be compared now: {e}")
        if same:
            self.say(all(same), "the ocean currents are the ones HYCOM publishes")
        if not self.kept(f"satellite/{day:%Y%m%d}.npz"):
            return
        try:
            a, b = self.fresh.satellite(night), self.sources.satellite(night)
            gap = _apart(a.values, b.values) if _axes(a) == _axes(b) else 1.0
        except SourceNotReady as e:
            return self.log(f"-     the satellite map cannot be compared now: {e}")
        if not 0 < gap < SAME_MAP:
            return self.say(not gap, "the satellite map is the one NOAA publishes")
        self.replaced.add(night)
        self.doubt("NOAA replaces each satellite map once a day for about five days, so for older nights the copies in the record have to be believed",
                   f"NOAA has replaced this satellite map since. The new one differs by {gap:.1%}")

    def _hole(self, night):
        """Did NOAA's list have a hole on that evening, when the job could wait no longer? The copy in the record says so."""
        try:
            before, after = heard(self.sources.reports(night), night) if self.sources is not None else (0, 0)
        except SourceNotReady:
            return False
        return after < COVERED * before

    def _listed(self, night, note, p, scores):
        """The buoys of the record against the public list as it is today, so that nobody has to trust our copy of it. To the last digit, because a validator
        could write words for a friend into the digits, and into the gaps."""
        def judge(what, same, codes, more, hole, filled=False):
            self.say((filled or same.mean() >= 1 - CORRECTED) and (hole or more <= CORRECTED * len(same)), f"{what} are the ones NOAA lists")
            self.log(f"      {same.sum()} of {len(same)} to the last digit" + (f", not {', '.join(codes[~same][:9])}" if not same.all() else "")
                     + (f". {more} more are on its list" if more else ""))

        now = pick(self.fresh.track_reports(night), midnight(night).timestamp())
        more, late = len(set(now.code) - set(p.code)), _time(note["built_at"]) - midnight(night) >= LAST_CALL
        holes = [f"{more} buoys that NOAA lists today were not asked about on {night}"] if more > CORRECTED * len(p) and late and self._hole(night) else []
        same = np.isin(np.arange(len(p)), _as_then(p, now)[0])
        filled = same.mean() < 1 - CORRECTED and any(self._hole(night - dt.timedelta(days=k)) for k in range(6))      # it stands in the tracks of five nights
        judge("the last pings and tracks", same, p.code, more, bool(holes), filled)
        if filled:
            self.doubt("NOAA filled a hole in its list only later, so some tracks have other gaps now" + HOLE, f"NOAA has filled gaps in the tracks of {(~same).sum()} buoys since")
        for h in HORIZONS:
            name = f"nights/{night}/truth-{h}.npz"
            if self.record.has(name):
                xy = self.record.arrays(name)["xy"]
                again, _ = truth(p, h, self.fresh.reports(night + dt.timedelta(hours=h)))
                known = np.isfinite(xy[:, 0])
                more = int((np.isfinite(again[:, 0]) & ~known).sum())
                hole = more > CORRECTED * known.sum() and self._hole(night + dt.timedelta(hours=h))
                judge(f"the places after {h} hours", (again == xy)[known].all(1), p.code[known], more, hole)
                if hole:
                    holes.append(f"{more} places that NOAA lists today were not known {h} hours after {night}")
        for what in holes:                                                  # NOAA was late, or somebody left out what speaks against a friend. Nobody can tell
            self.doubt(what + HOLE)
        if scores and self.sources is not None:
            self._again(night, note, p, scores, filled or bool(holes))

    def _again(self, night, note, p, scores, hole):
        """Ask the night once more, with the public data as they are today. Whatever a validator has changed in its question, left out or hidden in it: no file
        may do better with that than with what everybody can download.

        When NOAA has replaced the satellite map, the honest old one moves the files as well. So it may move those on the line a little, and nothing else may.
        A file that would have come in with the new map is only named: that may be bad luck, and anybody could lock one that is made for it. It would earn
        nothing, and make an honest validator look like a liar."""
        far, won, others, words = self._lead(night, note, p, scores)
        fine, new = far < SAME_LEAD or hole, night in self.replaced
        if not fine and new and won < MAP_LEAD:
            fine = self._lead(night, note, p, scores, old_map=True)[0] < SAME_LEAD
        self.say(fine, "every file keeps its lead when this night is asked again with the public data of today")
        self.log(f"      {others} questions are others today, and no file that counts moves by more than {far:.2%} against another")
        if far >= (SAME_LEAD if new else TOLD_LEAD):
            self.doubt(words)

    def _lead(self, night, note, p, scores, old_map=False):
        """(how far one file gets ahead of another by the question of the validator, the same without those that only the data of today would let in,
        how many questions are others today, the first one in words). With `old_map` every question keeps what it said about the satellite map.

        A file counts if it was ever on the line or paid, or if with one of the two questions it does better than those on the line that were locked before it."""
        today = types.SimpleNamespace(track_reports=self.fresh.track_reports, wind=self.sources.wind,
                                      **{k: _either(getattr(self.fresh, k), getattr(self.sources, k)) for k in ("current", "satellite")})
        try:
            q = build(night, today, archive=self.replay)
        except SourceNotReady:                                              # the maps are gone for good, the places are not
            q = p
        i, j = _as_then(p, q)
        for k in ("satellite", "satellite_ok") if old_map else ():
            q.inputs[k][j] = p.inputs[k][i]
        same = np.all([_rows(p.inputs[k][i], q.inputs[k][j]) for k in p.inputs], 0)
        i, j = i[same], j[same]
        new, maps = np.setdiff1d(np.arange(len(q)), j), {}
        for key in scores:
            old, sha = self.record.maps(night, key), note["files"][key]
            if not len(new) or self.record.has(f"files/{sha}.onnx"):
                maps[key] = np.zeros((len(q), len(HORIZONS), COMPONENTS, FIELDS), "f4")
                maps[key][j, :, :old.shape[2]] = old[i]                     # every question is answered on its own, so the same one gets the same answer
                if len(new):
                    try:
                        maps[key][new] = predict(self.record.file(sha), {k: v[new] for k, v in q.inputs.items()}).maps
                    except BadModel:
                        pass                                                # like in the exam, no answer
        xy = np.stack([truth(q, h, self.fresh.reports(night + dt.timedelta(hours=h)))[0] for h in HORIZONS], 1)
        ours = loss(maps[YARDSTICK], xy)
        now = {k: float(np.nanmean(limited(loss(m, xy), ours)) - np.nanmean(ours)) for k, m in maps.items()}
        then = {k: scores[k]["score"] - scores[YARDSTICK]["score"] for k in now}
        moved, verdicts = {k: now[k] - then[k] for k in now}, self.line()["verdicts"]
        order = [e.key for e in in_order(self.record.locks()) if e.key in now]
        line = {k for k, v in verdicts.items() if v["status"] in ("base", "champion")} | {k for r in self.rows for k, v in r["shares"].items() if v > 0}
        good = lambda x, n: x[order[n]] < min((x[k] for k in order[:n] if k in line), default=np.inf)
        won = [k for n, k in enumerate(order) if k in line or good(then, n)]
        all_of_them = won + [k for n, k in enumerate(order) if k not in won and good(now, n)]
        apart = lambda keys: max(moved[k] for k in keys) - min(moved[k] for k in keys)
        friend, other = max(all_of_them, key=moved.get), min(all_of_them, key=moved.get)
        return apart(all_of_them), apart(won), len(new), (
            f"on {night} {friend} did better with the question of the validator than with the public data of today: "
            f"{then[friend] - then[other]:+.1%} and {now[friend] - now[other]:+.1%} against {other}")

    def _locks(self, night):
        """Every lock that stood on the chain when the night began is in the record. Whether those in the record are right is said once, for all nights."""
        missing = self.chain.locks(midnight(night), {(e["hotkey"], e["block"]) for e in self.entries.values() if not e.get("base")})
        self.say(not missing, "every lock that stood on the chain at this midnight is in the record")
        for x in missing:
            self.log(f"      not the one of {x['hotkey']} in block {x['block']}")

    def _asked(self, night, note):
        """Everybody whose lock was there in time was asked. Or the record gives a reason that others can look at."""
        start, moment, early = midnight(night).timestamp(), _time(note["built_at"]), not needs_fingerprint(night, self.record)
        known = {n: s for n, s in self.finished.items() if n < night and midnight(n).timestamp() + KNOWN_AFTER <= moment.timestamp()}
        verdicts = decide(self.record.locks(start), known, sorted(known))
        for key, v in verdicts.items():
            if v.status != "failed" and key not in note["files"] and key not in note["broken"]:
                if early and v.status == "waiting":                         # the job may have learned the number of its subnet too late
                    self.doubt(f"{key} was not asked on {night}, before this record paid anybody")
                else:
                    self.say(False, f"{key}: it was in the race, so it was asked")
        waiting = {k for k, v in verdicts.items() if v.status == "waiting" and not guest(self.entries[k], night)}       # a guest is asked in any case
        for key in sorted(note["broken"].keys() - note["files"].keys()):
            if self.chain is None and key in waiting:
                self.doubt(f"{key}: {GONE}")
            else:
                self.say(key in waiting and not self._member(key, moment), f"{key}: {GONE}")
        for key in sorted(waiting & note["files"].keys()) if self.chain is not None and "on_chain" in note else ():
            if not self._member(key, moment):                               # it may have left while everybody was being asked
                self.say(self._member(key, moment - dt.timedelta(hours=1)), f"{key}: it was asked, so its miner was in the subnet")

    def _member(self, key, moment):
        return self.entries[key]["hotkey"] in self.uids(self.chain.last_block_before(moment))

    def _answers(self, night, note, p):
        """Every file is the one it has to be, and gives these answers. Or it breaks the rule that the record names."""
        if not self.replay:                                                 # the files of a rehearsal have learned less
            ours = {k: ("ok", "", -1, i, 0.0, hashlib.sha256((validator.BASE_FILES / f"{k}.onnx").read_bytes()).hexdigest()) for i, k in enumerate(validator.BASES)}
            there = {k: tuple(e[x] for x in ("status", "hotkey", "block", "index", "locked_at", "sha256")) for k, e in self.entries.items() if e.get("base")}
            self.say(there == ours, "our own files are the published ones, and stand on the line from the start")
        self.say(note["answers"].keys() <= note["files"].keys(), "only files that were asked have answered")
        took = {}
        for key, sha in note["files"].items():
            e, told, old = self.entries.get(key), note["broken"].get(key), self.record.maps(night, key)
            if e and e.get("base"):
                self.say(e["sha256"] == sha, f"{key}: the file is the one of every night")
            else:
                self.say(bool(e) and _sealed(e) == seal(e["hotkey"], sha), f"{key}: the file is the one in its lock")
            self.say((key in note["answers"]) != (key in note["broken"]), f"{key}: it gave answers or broke a rule, and not both")
            if not told:
                self.say(old is not None and content_hash({"maps": old}) == note["answers"].get(key), f"{key}: answers are the announced ones")
            if not self.record.has(f"files/{sha}.onnx"):
                self._missing(key, sha)
                continue
            path = self.record.file(sha)
            if not self.say(hashlib.sha256(path.read_bytes()).hexdigest() == sha, f"{key}: file"):
                continue
            try:
                if told == SLOW and self.record.has(f"files/{note['files'][YARDSTICK]}.onnx"):
                    times = self._pace(key, path, note, p)
                    if self.say(times > MAX_PACE / 2, f"{key}: too slow, as the validator says") and times <= MAX_PACE:        # two machines differ, but not by so much
                        self.doubt(f"{key}: too slow, says the validator. Here it takes {times:.1f} times as long as {YARDSTICK}, and {MAX_PACE:g} times are allowed")
                    continue
                run = predict(path, p.inputs)                              # with patience: this machine may be a slower one
                took[key] = run.seconds
            except BadModel as why:
                slow = isinstance(why, TooSlow)
                self._answered(told is not None, key, "too slow" if slow else f"breaks a rule ({why})", note)
            else:
                if told and not run.memory_mb and told.startswith(("needs more memory", "crashed")):
                    self.doubt(f"{key}: {told}. This computer cannot measure that")
                elif told:
                    self._answered(False, key, "the validator says it gave no valid answer, here it gives one", note)
                elif old is not None:                                       # what the record leaves away has to be empty
                    mine, rest = np.split(run.maps, [old.shape[2]], 2)
                    near = SAME_ANSWER + 1e-3 * np.abs(old) * (np.arange(old.shape[3]) > 0)
                    if not self._answered((np.abs(mine - old) <= near).all() and not rest[..., 0].any(), key, "answers", note):
                        self.log(f"      here they are up to {np.abs(mine[..., 1:5] - old[..., 1:5]).max():.1f} km away from the record")
        for key, seconds in took.items():
            if key in note["answers"] and not self.entries.get(key, {}).get("base") and YARDSTICK in took and seconds > MAX_PACE * max(took[YARDSTICK], AT_LEAST):
                times = self._pace(key, self.record.file(note["files"][key]), note, p)
                if self._answered(times <= 2 * MAX_PACE, key, "fast enough, as the validator says", note) and times > MAX_PACE:
                    self.doubt(f"{key}: fast enough, says the validator. Here it takes {times:.1f} times as long as {YARDSTICK}, and {MAX_PACE:g} times are allowed")

    def _pace(self, key, path, note, p):
        """How many times as long as our strong formula a file takes here. This machine too can be busy for a moment."""
        times = min(pace(path, self.record.file(note["files"][YARDSTICK]), p.inputs)[0] for _ in range(TRIES))
        self.log(f"      {key} takes {times:.1f} times as long as {YARDSTICK} here, {MAX_PACE:g} times are allowed")
        return times

    def _answered(self, ok, key, what, note):
        """The file of a miner can be made so that it answers otherwise on another kind of machine. Then the word of the validator is all there is, until
        somebody tries it on such a machine. Our own files give the same answers everywhere."""
        theirs = note.get("machine")
        if ok or self.entries.get(key, {}).get("base") or not theirs or theirs == machine():
            return self.say(ok, f"{key}: {what}")
        self.doubt(f"{key}: on this kind of machine it does not give what the record says. The validator asked it on another one: {theirs}", f"{key}: {what}, but the validator asked it on another kind of machine")
        return False

    def _missing(self, key, sha):
        """A validator that strikes out a good file, or invents its answers, would like nobody to try that file."""
        if self.replay:
            self.doubt(f"{key}: its file is not in the record, so its answers cannot be run again")
        elif self.now and sha in self.record.leaving(self.now, self.line()["verdicts"]):
            self.doubt(f"{key}: its file has left the folder, only the history of the record holds it")
        else:
            self.say(False, f"{key}: its file is in the record")

    def _marks(self, night):
        """[(hotkey, seal), ...]: what the validators of this record had written to the chain about a night before anybody knew the truth, the newest first.

        A second validator goes on from a copy of the public record. So the older nights in it belong to another hotkey, and the day of its start to both."""
        start, known, text = midnight(night), midnight(night) + dt.timedelta(hours=HORIZONS[0]), f"{LOCK_PREFIX}:{night}:"
        rows = [r for r in reversed(self.paid) if r.get("hotkey") and _time(r["at"]) < known]
        words = {me: self._said(me, known) or "" for me in dict.fromkeys(r["hotkey"] for k, r in enumerate(rows) if not k or _time(r["at"]) >= start)}
        return [(me, said[len(text):] if said.startswith(text) else None) for me, said in words.items()]

    def _said(self, me, known):
        """The last fingerprint before the truth could be known. For the newest night that moment is still to come, so this is the last one so far."""
        try:
            return self.chain.fingerprint(me, known)
        except TooEarly:
            return self.chain.fingerprint(me)

    def _announced(self, night, note):
        self.say(fingerprint(note["package"], note["answers"]) == note["fingerprint"], "the fingerprint")
        if self.chain is None:
            return
        if self.now and self.now < midnight(night) + dt.timedelta(hours=HORIZONS[0]) and not note.get("on_chain"):
            self.log("-     its fingerprint is not on the chain yet. Nobody can know the truth yet either")
        elif needs_fingerprint(night, self.record):
            self.say(any(words == seal(me, note["fingerprint"]) for me, words in self._marks(night)), "the fingerprint was on the chain before anybody knew the truth")
        else:
            self.log("-     no fingerprint of this night was needed on the chain: it began before this record paid anybody")

    def _payments(self, night):
        """Those that were sent on the day of this night, whatever nights they count. So the newest nights show the newest payments."""
        there = self.record.nights()
        for i, row in enumerate(self.rows):
            if night == max((n for n in there if midnight(n) <= _time(row["at"])), default=there[0]):
                self._payment(i, row)

    def _payment(self, i, row):
        """The shares follow from the scores, the weights from the shares, and the chain held these weights until the next payment."""
        finished, nights, what = sorted(self.finished), [dt.date.fromisoformat(n) for n in row["nights"]], row["at"]
        sent = row.get("ok") and not row.get("rehearsal")
        complete = self.say(nights == [n for n in finished if nights and n <= nights[-1]], f"the payment at {what} counts every finished night")
        due = _time(what) - dt.timedelta(seconds=KNOWN_AFTER, hours=LEFT_AWAY)
        for n in finished if complete else ():
            if midnight(n) < due and n not in nights:
                self.doubt(f"the places of {n} could be known more than {LEFT_AWAY} hours before a payment that does not count them", f"the payment at {what} does not count {n}")
        shares = self.line(nights)["shares"]
        self.say(set(shares) == set(row["shares"]) and _same(shares, row["shares"]), f"{'the payment sent' if sent else 'the shares worked out'} at {what}")
        weights, lost = to_weights(shares, self.hotkeys, {hotkey: int(uid) for uid, hotkey in row["to"].items()}, row["owner"])
        self.say(_same(weights, {int(uid): w for uid, w in row["weights"].items()}), f"the weights of the payment at {what}")
        if lost:
            self.log(f"-     nothing was paid for {', '.join(lost)}: the record says that its miner had left the subnet")
        if self.chain is None:
            return
        if not sent and not row.get("rehearsal"):
            return self.log(f"-     the chain did not take the payment at {what}, and the record says why: {row.get('note', '')}")
        self.say(sent, f"the payment at {what} was sent to the chain")
        if not sent:
            return
        block, me = _block(row), row["hotkey"]
        last, moment = self.chain.last_vote(me, block)
        self.say(last == block and -3600 < (moment - _time(what)).total_seconds() < LONGEST_PASS, f"the payment at {what} was sent at that time")
        right = self._pays(shares, self._held(me, block), block)
        if not right and self._pays(shares, self._held(me, block), self.chain.last_block_before(_time(what))):       # right for the members of the minute before
            self.doubt(f"numbers of miners went to others while the payment at {what} was on its way")
        else:
            self.say(right, f"the chain holds these weights since {what}")
        after = [r for r in self.rows[i + 1:] if r.get("hotkey") == me]
        k = next((k for k, r in enumerate(after) if r.get("ok")), len(after))
        if k == len(after) and self.rows[-1].get("hotkey") != me:
            return self.log(f"-     from here on this record belongs to another validator, {self.rows[-1].get('hotkey')}")
        until = _block(after[k]) - 1 if k < len(after) else None
        other = self._others(me, block, until, [row, *after[:k + 1]])
        while other and until is None and ((self.now or dt.datetime.now(dt.timezone.utc)) - other[1]).total_seconds() < ON_ITS_WAY:
            self.log("-     new weights were sent a moment ago, the record with them is on its way")
            other = self._others(me, block, other[0] - 1, [row, *after[:k + 1]])         # and what was there before them?
        self.say(not other, f"no other weights were sent after the payment at {what}")

    def _truth(self, night, note, p, scores):
        """Where the buoys really were, and the score of every answer."""
        xy = self.record.truth(night)
        if xy is None or not scores:
            self.log("      the truth of this night is not complete yet")
            if self.now is not None and not self.replay:                    # a rehearsal has ended, its last truths do not come
                self._overdue(night)
            return
        if self.sources is not None:
            for i, h in enumerate(HORIZONS):
                if not self.kept(f"reports/{night + dt.timedelta(hours=h)}.csv.gz"):
                    self.log(f"-     the reports of the places after {h} hours have left the record, so only NOAA's list of today can be compared")
                    continue
                try:
                    again, _ = truth(p, h, self.sources.reports(night + dt.timedelta(hours=h)))
                    self.say(np.array_equal(again, xy[:, i], equal_nan=True), f"the places after {h} hours")
                except SourceNotReady as e:
                    self.log(f"-     the places after {h} hours cannot be built again now: {e}")
        self.say((np.isfinite(xy[..., 0]).sum(0) >= MIN_CASES).all(), "so many places are known that the night counts")
        ours = yardstick(self.record, night, xy)
        self.say(set(scores) == set(note["answers"]), "scores for the files that answered, and for no others")
        for key in note["answers"]:
            self.say(key in scores and _equal(grade(self.record.maps(night, key), xy, ours), scores[key]), f"{key}: score")

    def _overdue(self, night):
        """Whoever does not like a night could leave it open for ever. But who has stopped paying gains nothing by it, and that is what the chain says."""
        stopped = self._last_pass() if self.chain is not None else None
        late = min(self.now, stopped or self.now) >= midnight(night) + dt.timedelta(hours=HORIZONS[-1] + TRUTH_DELAY_H, days=OVERDUE_DAYS)
        if late and self.fresh is not None:
            try:
                for h in HORIZONS:
                    self.fresh.reports(night + dt.timedelta(hours=h))
            except SourceNotReady as e:
                return self.doubt(f"the truth of {night} is overdue, but the public list does not have it either: {e}")
        self.say(not late, "the truth of this night is not overdue")
        if late and self.fresh is None:
            self.log("      with --rebuild you see whether the public list is the reason")

    def _night_on_the_page(self, night, note, p):
        """What the page draws of a night: places, tracks, and the maps of one file."""
        if not self.record.has(f"nights/{night}/view.json"):
            return
        seen, loose = self.record.read(f"nights/{night}/view.json"), {"area90": 1.0, "swept": 0.11, "wind": 0.11, "maps": 0.011}         # it holds rounded numbers
        ok = seen.get("shown") in note["answers"] and len(seen.get("truth", ())) == len(HORIZONS)
        row = next((x for x in self.page.get("nights", ()) if x.get("night") == str(night)), None)
        if ok and row:                                                      # how many buoys were heard again
            ok = row.get("known") == [sum(place is not None for place in places) if places else None for places in seen["truth"]]
        if ok:
            ours = view.picture(self.record, night, seen["shown"], [h for h, t in zip(HORIZONS, seen["truth"]) if t is not None])
            ok = ours.keys() == seen.keys() and all(_alike(v, seen[k], loose.get(k, 1e-4), 2e-3 * (k in loose)) for k, v in ours.items())
        name = f"nights/{night}/tracks.bin"
        self.say(ok and self.record.has(name) and gzip.decompress(self.record.body(name)) == view.tracks(p), "the page shows this night as it was")


def borrowed(record, folder, fresh=None):
    """The copies in the record, and the public sources for what has left it. All of it goes into `folder`: a check changes nothing that it checks.

    NOAA keeps its winds, so a copy of those is never used. What `fresh` has just downloaded is not downloaded twice."""
    folder = pathlib.Path(folder)

    def have(name):
        copy, theirs = folder / name, fresh and fresh.cache / name
        if not copy.exists() and not name.startswith("wind/"):
            body = record.body("raw/" + name) if record.has("raw/" + name) else theirs.read_bytes() if theirs and theirs.exists() else None
            if body:
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(body)
        return copy.exists()

    sources = Sources(folder, have=have)
    sources.kept = lambda name: record.has("raw/" + name)
    return sources


def _as_then(p, q):
    """The places of those buoys in two lists that have the same way in both, hour by hour and to the last digit."""
    at, way = {c: j for j, c in enumerate(q.code)}, lambda x: (x.inputs["track"], x.inputs["track_ok"]) if hasattr(x, "inputs") else (x.track, x.ok)
    i, j = np.array([(i, at[c]) for i, c in enumerate(p.code) if c in at], int).reshape(-1, 2).T
    same = (p.start[i] == q.start[j]) & (np.round(p.lat[i], 5) == np.round(q.lat[j], 5)) & (np.round(p.lon[i], 5) == np.round(q.lon[j], 5))
    for a, b in zip(way(p), way(q)):
        same &= _rows(a[i].astype("f4"), b[j].astype("f4"))
    return i[same], j[same]


def _rows(a, b):
    """Which rows are the same in both."""
    return (a == b).all(tuple(range(1, a.ndim)))


def _either(one, other):
    """What its owner has deleted comes from the copies in the record."""
    def read(*a, **k):
        try:
            return one(*a, **k)
        except SourceNotReady:
            return other(*a, **k)
    return read


def _axes(grid):
    return grid.lat0, grid.dlat, grid.lon0, grid.dlon


def _time(text):
    return dt.datetime.fromisoformat(text)


def _block(row):
    return int(row["extrinsic"].split("-")[0])


def _as_locked(entry):
    """Whoever writes the text of a lock names the address of the file, and seals its checksum."""
    try:
        lock = parse(entry["text"])
    except BadLock:
        return entry["status"] != "ok"
    return entry["url"] == lock.url and (seal(entry["hotkey"], entry["sha256"]) == lock.seal if entry["status"] == "ok" else not entry["sha256"])


def _sealed(entry):
    try:
        return parse(entry["text"]).seal
    except BadLock:
        return None


def _apart(a, b):
    """How much two maps differ where both have a value, as a part of how strong they are. 0 only if they are the same, gaps included."""
    if a.shape != b.shape or (np.isfinite(a) != np.isfinite(b)).mean() > SAME_GAPS:
        return 1.0
    both = np.isfinite(a) & np.isfinite(b)
    x, y = a[both].astype(float), b[both].astype(float)
    return 0.0 if np.array_equal(a, b, equal_nan=True) else max(1e-9, float(np.sqrt(np.sum((x - y) ** 2) / max(np.sum(x ** 2), 1e-12))))


def _same(a, b, by=1e-4):
    return all(abs(a.get(k, 0) - b.get(k, 0)) < by for k in {*a, *b})


def _alike(ours, shown, by=1e-4, part=0.0):
    """The same lists, words and numbers, but for the last digits."""
    if isinstance(ours, dict):
        return isinstance(shown, dict) and ours.keys() == shown.keys() and all(_alike(v, shown[k], by, part) for k, v in ours.items())
    if isinstance(ours, (list, tuple)):
        return isinstance(shown, list) and len(ours) == len(shown) and all(_alike(a, b, by, part) for a, b in zip(ours, shown))
    if isinstance(ours, float) and isinstance(shown, (int, float)):
        return abs(ours - shown) <= max(by, part * abs(ours))
    return ours == shown or part > 0 and isinstance(ours, int) and isinstance(shown, int) and abs(ours - shown) <= max(by, part * abs(ours))


def _equal(a, b):
    """Two gradings of the same answers, but for the last digits that differ between machines."""
    exact = ("score", "loss", "cases")
    return a.keys() == b.keys() and all(np.allclose(a[k], b[k], rtol=0 if k in exact else 2e-3, atol=1e-4 if k in exact else 2e-3) for k in a)


# --- two validators side by side --------------------------------------------------------------------------


def compare(a, b, log=print):
    """Each validator downloads for itself, and the public list is corrected all the time. Do they still pay the same?"""
    known_rules(a)
    known_rules(b)
    nights = sorted(set(a.scores()) & set(b.scores()))
    leads, answer = [], {"nights": len(nights), "lead": 0.0, "share": 0.0, "same_line": True}
    for n in nights:
        p, q, s, t = a.package(n), b.package(n), a.scores()[n], b.scores()[n]
        x, y = a.truth(n), b.truth(n)
        shift = max((abs((s[k] - s[YARDSTICK]) - (t[k] - t[YARDSTICK])) for k in set(s) & set(t)), default=0.0)
        leads.append(shift)
        same = "the same question" if a.night(n)["package"] == b.night(n)["package"] else f"{len(set(p.code) & set(q.code))} of them the same"
        log(f"{n}: {len(p)} and {len(q)} buoys, {same}, {np.isfinite(x[..., 0]).sum()} and {np.isfinite(y[..., 0]).sum()} places known, "
            f"no file moved by more than {shift:.2%}")
    if not nights:
        log("these two have finished no night in common")
        return answer
    one, two = standing(a, nights), standing(b, nights)
    line = lambda v: {k for k, x in v["verdicts"].items() if x["status"] == "champion"}
    answer.update(lead=max(leads), same_line=line(one) == line(two),
                  share=max((abs(one["shares"].get(k, 0) - two["shares"].get(k, 0)) for k in {*one["shares"], *two["shares"]}), default=0.0))
    for k in sorted({*one["shares"], *two["shares"]}):
        log(f"{k}: {one['shares'].get(k, 0):.2%} and {two['shares'].get(k, 0):.2%} of the pool")
    log(f"{len(nights)} night{'s' * (len(nights) > 1)}. {'The same files are on the line' if answer['same_line'] else 'THE LINES DIFFER'}, "
        f"and no payment differs by more than {answer['share']:.2%} of the pool")
    return answer
