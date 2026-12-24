"""Anyone can check: recompute a night from the public record, compare it with the public sources and with the chain, or compare two validators."""

import collections
import datetime as dt
import functools
import gzip
import hashlib
import pathlib
import zipfile
import zlib

import numpy as np

from .config import BUILD_DELAY_H, CURRENT_LEADS, HORIZONS, KEEP_DAYS, LOCK_PREFIX, MAX_PACE, MIN_CASES, TRUTH_DELAY_H, YARDSTICK
from . import validator, view
from .geo import content_hash, offset_km
from .line import KNOWN_AFTER, decide
from .locks import BadLock, parse, seal
from .package import build, pick, truth
from .record import fingerprint
from .runner import BadModel, TooSlow, clean, machine, pace, predict
from .score import limited, loss
from .sources import COVERED, LAST_CALL, Sources, SourceNotReady, copies, heard, midnight
from .validator import GONE, LATE, SLOW, TRIES, grade, needs_fingerprint, newest_night, patience, standing, to_weights, yardstick

OVERDUE_DAYS = 2                       # a truth that comes later than this has to be explained
LEFT_AWAY = 12                         # hours: so long a payment may leave out a night whose places could be known. One pass of the job may fail
ON_ITS_WAY = 3600                      # seconds until a record with a new payment is published
LONGEST_PASS = 6 * 3600                # seconds from the start of a pass, which the record names, to its payment
SAME_KM, CORRECTED = 1.0, 0.03         # two copies of the public list agree this well, but for the few places NOAA corrects later
SAME_LEAD = 0.002                      # and those must not move any file against the others: a tenth of what it takes to get in
SAME_MAP = 0.3                         # NOAA replaces a satellite map some days later. So far that changed up to a tenth of it, and the map of the next day differs by a third
SAME_ANSWER = np.array([1e-4, 1e-2, 1e-2, 1e-2, 1e-2, 1e-2])     # weight, km, km, km, km, angle: so far answers may differ between two machines
REPEATS = 100                          # so often the right weights may be sent again without a word in the record
DELETED = "HYCOM deletes its forecasts after some days, so for older nights the copies in the record have to be believed"
HOLE = ". The copy of its list in this record had a hole that evening"
UNREADABLE = LookupError, TypeError, ValueError, AttributeError, FileNotFoundError, EOFError, zipfile.BadZipFile, zlib.error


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


class Check:
    """One look at a record. `wrong` collects what does not match, `doubts` what only the validator can know.

    `sources` builds the question and the truth again from the copies in the record and the public winds,
    `fresh` compares those copies with what the public sources hold today, `chain` compares locks, fingerprints and weights with the chain,
    `now` tells whether something is overdue."""

    def __init__(self, record, sources=None, log=print, chain=None, fresh=None, now=None, doubts=None):
        self.record, self.sources, self.chain, self.fresh, self.now = record, sources, chain, fresh, now
        self.log = lambda text: log(text[:6] + clean(text[6:], 400))                    # the record may come from a stranger
        self.wrong, self.doubts, self.lines = [], [] if doubts is None else doubts, {}
        self.rows, self.finished = record.lines("payments.jsonl"), record.scores()
        self.paid, self.entries = [r for r in self.rows if not r.get("rehearsal")], {e["key"]: e for e in record.entries()}
        self.hotkeys = {key: e["hotkey"] for key, e in self.entries.items()}
        self.start, self.page = record.read("start.json") or {}, record.read("index.json") or {}
        self.replay = bool(self.start.get("replay")) and chain is None and not self.paid
        self.kept = getattr(sources, "kept", lambda name: True)                         # is there still a copy in the record?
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
            if self.rows:                                                   # what the chain holds now, whatever nights somebody looks at
                self._payment(len(self.rows) - 1, self.rows[-1])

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

    def _somebody_before(self, block):
        """Whoever starts again under a new name could pay every step in full once more. Or it is a second validator that did not go on from a copy."""
        names, ours, owner = {uid: hotkey for hotkey, uid in self.uids(block).items()}, {r["hotkey"] for r in self.paid}, self.owner(block)
        others = sorted(names.get(uid, str(uid)) for uid, given in self.votes(block).items() if any(w > 0 and to != owner for to, w in given.items()))
        for other in others:
            if other not in ours:
                self.doubt(f"before the first payment in this record, {other} had already paid miners of this subnet")

    def _later(self, me, row):
        """A record can change hands. What the first one pays from then on is in no line of it."""
        block, moment = self.chain.last_vote(me)
        held = self._held(me, block) if block else {}
        same = not held or self._pays(row["shares"], held, block) or self._was_right(held, block, moment)
        self.doubt(f"what {me} has paid since {row['at']} is not in this record" + (". What it pays now follows from it" if same else ", and what it pays now does not follow from it"))

    def _held(self, me, block):
        """{number: weight} of one validator after a block."""
        return self.votes(block).get(self.uids(block).get(me), {})

    def _pays(self, shares, held, block):
        """Are these the weights that a validator with these shares had to send? Who the owner is and who has which number is what the chain says, never the record."""
        weights, _ = to_weights(shares, self.hotkeys, self.uids(block), self.owner(block))
        return _same(weights, held, 1e-3)

    def _was_right(self, held, block, moment):
        """Do weights without a line follow from the nights that were known when they were sent? The newest of those may not have been scored yet."""
        known = [n for n in sorted(self.finished) if midnight(n).timestamp() + KNOWN_AFTER <= moment.timestamp()]
        return any(self._pays(self.line(nights)["shares"], held, block) for nights in (known, known[:-1]))

    def _others(self, me, after, until, rows):
        """(block, time) of the newest weights that a validator sent between two blocks and that do not follow from the shares of these `rows`. None if there are none.

        The answer of the chain can get lost, or a whole pass before it was published, and the weights stand there all the same. So sending the same
        ones once more is nothing to hide, and what was right at its time is only named."""
        for again in range(REPEATS):
            block, moment = self.chain.last_vote(me, until) if until is None or until > after else (0, None)
            held = self._held(me, block) if block > after else {}
            if not held:
                return None
            if not any(self._pays(r["shares"], held, block) for r in rows):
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
            self.say(not any(words for _, words in self._marks(night)[:1]), "the chain holds no fingerprint of a night that does not count")
        self.doubt(f"{night} does not count: {why}")

    def _question(self, night, note, p, scores):
        """The question is made of the copies in the record, and those are what the public sources hold. True if the buoys could be compared."""
        self.say(p.sha256() == note["package"], "the package is the one that was announced")
        self.say(len(p) == note["cases"], "the number of buoys")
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
        other = [k for k in p.inputs if not np.array_equal(p.inputs[k][i][:, part[k]], q.inputs[k][j][:, part[k]])]
        replaced = other == ["satellite"] and not self.kept(f"satellite/{day:%Y%m%d}.npz") and _apart(q.inputs["satellite"][j], p.inputs["satellite"][i]) < SAME_MAP
        if replaced:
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
                same.append(np.array_equal(self.fresh.current(night, h).values, self.sources.current(night, h).values, equal_nan=True))
            except SourceNotReady as e:
                self.doubt(DELETED, f"the ocean currents {h:+d} hours from this midnight cannot be compared now: {e}")
        if same:
            self.say(all(same), "the ocean currents are the ones HYCOM publishes")
        if not self.kept(f"satellite/{day:%Y%m%d}.npz"):
            return
        try:
            gap = _apart(self.fresh.satellite(night).values, self.sources.satellite(night).values)
        except SourceNotReady as e:
            return self.log(f"-     the satellite map cannot be compared now: {e}")
        if self.say(gap < SAME_MAP, "the satellite map is the one NOAA publishes") and gap:
            self.doubt("NOAA replaces its satellite maps after some days, so for older nights the copies in the record have to be believed",
                       f"NOAA has replaced this satellite map since. The new one differs by {gap:.1%}")

    def _hole(self, night):
        """Did NOAA's list have a hole on that evening, when the job could wait no longer? The copy in the record says so."""
        try:
            before, after = heard(self.sources.reports(night), night) if self.sources is not None else (0, 0)
        except SourceNotReady:
            return False
        return after < COVERED * before

    def _listed(self, night, note, p, scores):
        """The buoys of the record against the public list as it is today, so that nobody has to trust our copy of it."""
        def judge(what, tail, km, codes, more, hole):
            same = km < SAME_KM
            self.say(same.mean() >= 1 - CORRECTED and (hole or more <= CORRECTED * len(km)), f"{what} are the ones NOAA lists")
            others = ", ".join(f"{c} ({'gone' if np.isnan(d) else f'{d:.0f} km'})" for c, d in list(zip(codes[~same], km[~same]))[:9])
            self.log(f"      {same.sum()} of {len(km)} {tail}" + (f", not {others}" if others else "") + (f". {more} more are on its list" if more else ""))

        now = pick(self.fresh.track_reports(night), midnight(night).timestamp())
        at, km = {c: j for j, c in enumerate(now.code)}, np.full(len(p), np.nan)
        for i, c in enumerate(p.code):
            if c in at:
                j = at[c]
                both = (p.inputs["track_ok"][i] > 0) & now.ok[j]
                km[i] = max(np.hypot(*offset_km(p.lat[i], p.lon[i], now.lat[j], now.lon[j])),
                            np.hypot(*(p.inputs["track"][i] - now.track[j])[both].T).mean())
        more, late = len(at.keys() - set(p.code)), _time(note["built_at"]) - midnight(night) >= LAST_CALL
        hole = more > CORRECTED * len(p) and late and self._hole(night)
        judge("the last pings and tracks", "buoys were on this way", km, p.code, more, hole)
        if more:                                                            # NOAA was late, or somebody left out what speaks against a friend. Nobody can tell
            self.doubt(f"{more} buoy{'s' * (more > 1)} that NOAA lists today {'were' if more > 1 else 'was'} not asked about on {night}" + HOLE * hole)
        today, holes = [], 0
        for h in HORIZONS:
            name = f"nights/{night}/truth-{h}.npz"
            if self.record.has(name):
                xy = self.record.arrays(name)["xy"]
                again, _ = truth(p, h, self.fresh.reports(night + dt.timedelta(hours=h)))
                known = np.isfinite(xy[:, 0])
                more = int((np.isfinite(again[:, 0]) & ~known).sum())
                hole = more > CORRECTED * known.sum() and self._hole(night + dt.timedelta(hours=h))
                judge(f"the places after {h} hours", f"places after {h} hours", np.hypot(*(again - xy)[known].T), p.code[known], more, hole)
                if hole:
                    self.doubt(f"{more} places that NOAA lists today were not known {h} hours after {night}" + HOLE)
                today, holes = [*today, again], holes + hole
        if scores and len(today) == len(HORIZONS) and not holes:
            xy, maps = np.stack(today, 1), {k: self.record.maps(night, k) for k in scores}
            ours = loss(maps[YARDSTICK], xy)
            lead = {k: float(np.nanmean(limited(loss(m, xy), ours)) - np.nanmean(ours)) for k, m in maps.items()}
            self.say(_same(lead, {k: v["score"] - scores[YARDSTICK]["score"] for k, v in scores.items()}, SAME_LEAD), "the scores that NOAA's places give today")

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
        for key in sorted(note["broken"].keys() - note["files"].keys()):
            if self.chain is None:
                self.doubt(f"{key}: {GONE}")
            else:
                members = self.uids(self.chain.last_block_before(moment))
                self.say(key in verdicts and verdicts[key].status == "waiting" and self.entries[key]["hotkey"] not in members, f"{key}: {GONE}")

    def _answers(self, night, note, p):
        """Every file is the one it has to be, and gives these answers. Or it breaks the rule that the record names."""
        if not self.replay:                                                 # the files of a rehearsal have learned less
            ours = {k: ("ok", "", -1, i, 0.0, hashlib.sha256((validator.BASE_FILES / f"{k}.onnx").read_bytes()).hexdigest()) for i, k in enumerate(validator.BASES)}
            there = {k: tuple(e[x] for x in ("status", "hotkey", "block", "index", "locked_at", "sha256")) for k, e in self.entries.items() if e.get("base")}
            self.say(there == ours, "our own files are the published ones, and stand on the line from the start")
        self.say(note["answers"].keys() <= note["files"].keys(), "only files that were asked have answered")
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
                    times = min(pace(path, self.record.file(note["files"][YARDSTICK]), p.inputs)[0] for _ in range(TRIES))
                    self.log(f"      {key} takes {times:.1f} times as long as {YARDSTICK} here, {MAX_PACE:g} times are allowed")
                    if self.say(times > MAX_PACE / 2, f"{key}: too slow, as the validator says") and times <= MAX_PACE:        # two machines differ, but not by so much
                        self.doubt(f"{key}: too slow, says the validator. Here it takes {times:.1f} times as long as {YARDSTICK}, and {MAX_PACE:g} times are allowed")
                    continue
                run = predict(path, p.inputs)                              # with patience: this machine may be a slower one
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
        words = {me: self.chain.fingerprint(me, known) or "" for me in dict.fromkeys(r["hotkey"] for k, r in enumerate(rows) if not k or _time(r["at"]) >= start)}
        return [(me, said[len(text):] if said.startswith(text) else None) for me, said in words.items()]

    def _announced(self, night, note):
        self.say(fingerprint(note["package"], note["answers"]) == note["fingerprint"], "the fingerprint")
        if self.chain is None:
            return
        if needs_fingerprint(night, self.record):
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
        self.say(not row.get("rehearsal"), f"the payment at {what} was sent to the chain")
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
        ours = yardstick(self.record, night, xy)
        self.say(set(scores) == set(note["answers"]), "scores for the files that answered, and for no others")
        for key in note["answers"]:
            self.say(key in scores and _equal(grade(self.record.maps(night, key), xy, ours), scores[key]), f"{key}: score")

    def _overdue(self, night):
        """Whoever does not like a night could leave it open for ever."""
        late = self.now >= midnight(night) + dt.timedelta(hours=HORIZONS[-1] + TRUTH_DELAY_H, days=OVERDUE_DAYS)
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
    """The places of those buoys in two packages that have the same way in both, hour by hour."""
    at = {c: j for j, c in enumerate(q.code)}
    i, j = np.array([(i, at[c]) for i, c in enumerate(p.code) if c in at], int).reshape(-1, 2).T
    same = (p.start[i] == q.start[j]) & (p.lat[i] == q.lat[j]) & (p.lon[i] == q.lon[j])
    for k in "track", "track_ok":
        same &= (p.inputs[k][i] == q.inputs[k][j]).reshape(len(i), -1).all(1)
    return i[same], j[same]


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
    """How much two maps differ, as a part of how strong they are."""
    if a.shape != b.shape or not np.array_equal(np.isfinite(a), np.isfinite(b)):
        return 1.0
    return float(np.sqrt(np.nanmean((a.astype(float) - b) ** 2) / max(np.nanmean(a.astype(float) ** 2), 1e-12)))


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
