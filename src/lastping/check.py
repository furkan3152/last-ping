"""Anyone can check: recompute a night from the public record, compare it with NOAA's list and with the chain, or compare two validators."""

import datetime as dt
import hashlib
import pathlib

import numpy as np

from .config import HORIZONS, LOCK_PREFIX, MAX_PACE, MIN_CASES, TRUTH_DELAY_H, YARDSTICK
from . import validator
from .geo import content_hash, offset_km
from .line import KNOWN_AFTER, decide
from .locks import parse, seal
from .package import build, pick, truth
from .record import fingerprint
from .runner import BadModel, TooSlow, pace, predict
from .score import limited, loss
from .sources import Sources, SourceNotReady, midnight
from .validator import GONE, SLOW, TRIES, grade, needs_fingerprint, standing, to_weights, yardstick

OVERDUE_DAYS = 2                       # a truth that comes later than this has to be explained
ON_ITS_WAY = 3600                      # seconds until a record with a new payment is published
SAME_KM, CORRECTED = 1.0, 0.03         # two copies of the public list agree this well, but for the few places NOAA corrects later
SAME_LEAD = 0.002                      # and those must not move any file against the others: a tenth of what it takes to get in


def _same(a, b, by=1e-4):
    return all(abs(a.get(k, 0) - b.get(k, 0)) < by for k in {*a, *b})


def _listed(record, night, p, fresh, scores, say, log):
    """The buoys of the record against the public list as it is today, so that nobody has to trust our copy of it."""
    def judge(what, tail, km, codes, more):
        same = km < SAME_KM
        say(same.mean() >= 1 - CORRECTED and more <= CORRECTED * len(km), f"{what} are the ones NOAA lists")
        others = ", ".join(f"{c} ({'gone' if np.isnan(d) else f'{d:.0f} km'})" for c, d in list(zip(codes[~same], km[~same]))[:9])
        log(f"      {same.sum()} of {len(km)} {tail}" + (f", not {others}" if others else "") + (f". {more} more are on its list" if more else ""))

    now = pick(fresh.track_reports(night), midnight(night).timestamp())
    at, km = {c: j for j, c in enumerate(now.code)}, np.full(len(p), np.nan)
    for i, c in enumerate(p.code):
        if c in at:
            j = at[c]
            both = (p.inputs["track_ok"][i] > 0) & now.ok[j]
            km[i] = max(np.hypot(*offset_km(p.lat[i], p.lon[i], now.lat[j], now.lon[j])),
                        np.hypot(*(p.inputs["track"][i] - now.track[j])[both].T).mean())
    judge("the last pings and tracks", "buoys were on this way", km, p.code, len(at.keys() - set(p.code)))
    today = []
    for h in HORIZONS:
        name = f"nights/{night}/truth-{h}.npz"
        if record.has(name):
            xy = record.arrays(name)["xy"]
            again, _ = truth(p, h, fresh.reports(night + dt.timedelta(hours=h)))
            known = np.isfinite(xy[:, 0])
            judge(f"the places after {h} hours", f"places after {h} hours", np.hypot(*(again - xy)[known].T), p.code[known],
                  int((np.isfinite(again[:, 0]) & ~known).sum()))
            today.append(again)
    if scores and len(today) == len(HORIZONS):
        xy, maps = np.stack(today, 1), {k: record.maps(night, k) for k in scores}
        ours = loss(maps[YARDSTICK], xy)
        lead = {k: float(np.nanmean(limited(loss(m, xy), ours)) - np.nanmean(ours)) for k, m in maps.items()}
        say(_same(lead, {k: v["score"] - scores[YARDSTICK]["score"] for k, v in scores.items()}, SAME_LEAD), "the scores that NOAA's places give today")


def _asked(record, night, note, entries, chain, say, doubts):
    """Everybody whose lock was there in time was asked. Or the record gives a reason that others can look at."""
    start, moment = midnight(night).timestamp(), dt.datetime.fromisoformat(note["built_at"])
    known = {n: s for n, s in record.scores().items() if n < night and midnight(n).timestamp() + KNOWN_AFTER <= moment.timestamp()}
    verdicts = decide([e for e in record.on_the_line() if e.locked_at < start], known, sorted(known))
    for key, v in verdicts.items():
        if v.status != "failed" and key not in note["files"] and key not in note["broken"]:
            say(False, f"{key}: it was in the race, so it was asked")
    for key in sorted(note["broken"].keys() - note["files"].keys()):
        if chain is None:
            doubts.append(f"{key}: {GONE}")
        else:
            members = chain.uids(chain.last_block_before(moment))
            say(verdicts[key].status == "waiting" and entries[key]["hotkey"] not in members, f"{key}: {GONE}")


def _answers(record, night, note, entries, p, say, log):
    """Every file is the one it has to be, and gives these answers. Or it breaks the rule that the record names."""
    if not (record.read("start.json") or {}).get("replay"):                # the files of a rehearsal have learned less
        ours = {k: hashlib.sha256((validator.BASE_FILES / f"{k}.onnx").read_bytes()).hexdigest() for k in validator.BASES}
        say({k: e["sha256"] for k, e in entries.items() if e.get("base")} == ours, "our own files are the published ones")
    for key, sha in note["files"].items():
        e, told, old = entries.get(key), note["broken"].get(key), record.maps(night, key)
        if e and e.get("base"):
            say(e["sha256"] == sha, f"{key}: the file is the one of every night")
        else:
            say(bool(e) and parse(e["text"]).seal == seal(e["hotkey"], sha), f"{key}: the file is the one in its lock")
        if not told:
            say(old is not None and content_hash({"maps": old}) == note["answers"].get(key), f"{key}: answers are the announced ones")
        if not record.has(f"files/{sha}.onnx"):
            log(f"-     {key}: its file is not here. Either it is held back, or it left the race long ago and is in the history")
            continue
        say(hashlib.sha256(record.file(sha).read_bytes()).hexdigest() == sha, f"{key}: file")
        try:
            if told == SLOW and record.has(f"files/{note['files'][YARDSTICK]}.onnx"):
                times = min(pace(record.file(sha), record.file(note["files"][YARDSTICK]), p.inputs)[0] for _ in range(TRIES))
                log(f"      {key} takes {times:.1f} times as long as {YARDSTICK} here, {MAX_PACE:g} times are allowed")
                say(times > MAX_PACE / 2, f"{key}: too slow, as the validator says")
                continue
            run = predict(record.file(sha), p.inputs)                      # with patience: this machine may be a slower one
        except TooSlow:
            say(told is not None, f"{key}: too slow")
        except BadModel as why:
            say(told is not None, f"{key}: breaks a rule ({why})")
        else:
            if told:
                say(False, f"{key}: the validator says it gave no valid answer, here it gives one")
                continue
            same = old is not None and np.allclose(run.maps[:, :, :old.shape[2]], old, atol=1e-2, rtol=1e-3)
            say(same, f"{key}: answers")
            if old is not None and not same:
                log(f"      here they are up to {np.abs(run.maps[:, :, :old.shape[2], 1:5] - old[..., 1:5]).max():.1f} km away from the record")


def _locks_on_chain(record, night, chain, say, doubts):
    """Every lock that stood on the chain when the night began is in the record, with its own text and time, and no other one."""
    start = midnight(night).timestamp()
    ours = {(e["hotkey"], e["block"]): e for e in record.entries() if not e.get("base")}
    old = {k for k, e in ours.items() if e["locked_at"] < start - 86400}                    # looked at with the night before
    there = {(x["hotkey"], x["block"]): x for x in chain.locks(midnight(night), old)}
    for (hotkey, block), x in there.items():
        e = ours.get((hotkey, block))
        if say(e is not None, f"the lock of {hotkey[:8]} in block {block} is in the record"):
            say(all(e[k] == x[k] for k in ("text", "locked_at", "index")), f"the lock of {hotkey[:8]} in block {block} is in the record as it is on the chain")
            if e["status"] == "void":
                doubts.append(f"{e['key']}: void, because {e['note']}")
    for k, e in ours.items():
        if start - 86400 <= e["locked_at"] < start and k not in there:
            say(False, f"{e['key']} stood on the chain at midnight")


def _announced(record, night, chain):
    """The hotkey that did this night, and what it had written to the chain about it before anybody could know the truth.

    A second validator goes on from a copy of the public record, so the older nights in its record belong to another hotkey."""
    known, start = midnight(night) + dt.timedelta(hours=HORIZONS[0]), f"{LOCK_PREFIX}:{night}:"
    rows = (r for r in reversed(record.lines("payments.jsonl")) if r.get("hotkey") and dt.datetime.fromisoformat(r["at"]) < known)
    hotkey = next(rows, {}).get("hotkey")
    text = chain.fingerprint(hotkey, known) if hotkey else None
    return hotkey, text[len(start):] if text and text.startswith(start) else None


def _payment(record, rows, i, chain, now, say, log, doubts):
    """The shares follow from the scores, the weights from the shares, and the chain held these weights until the next payment."""
    row, finished = rows[i], sorted(record.scores())
    nights, what, sent = [dt.date.fromisoformat(n) for n in row["nights"]], row["at"], row.get("ok") and not row.get("rehearsal")
    complete = say(nights == [n for n in finished if nights and n <= nights[-1]], f"the payment at {what} counts every finished night")
    due = dt.datetime.fromisoformat(what) - dt.timedelta(seconds=KNOWN_AFTER, days=OVERDUE_DAYS)
    late = [n for n in finished if midnight(n) < due and n not in nights]
    if late and complete:
        doubts.append(f"the payment at {what} does not count {late[0]}, because that night was finished too late")
    again, hotkeys = standing(record, nights)["shares"], {e.key: e.hotkey for e in record.on_the_line()}
    say(set(again) == set(row["shares"]) and _same(again, row["shares"]), f"{'the payment sent' if sent else 'the shares worked out'} at {what}")
    weights, lost = to_weights(again, hotkeys, {hotkey: int(uid) for uid, hotkey in row["to"].items()}, row["owner"])
    say(_same(weights, {int(uid): w for uid, w in row["weights"].items()}), f"the weights of the payment at {what}")
    if lost:
        log(f"-     nothing was paid for {', '.join(lost)}: the record says that its miner had left the subnet")
    if chain is None:
        return
    say(not row.get("rehearsal"), f"the payment at {what} was sent to the chain")
    if not sent:
        return
    number = lambda r: int(r["extrinsic"].split("-")[0])
    block, me = number(row), row["hotkey"]
    uids = chain.uids(block)
    names, (weights, _) = {uid: hotkey for hotkey, uid in uids.items()}, to_weights(again, hotkeys, uids, chain.owner_uid(block))
    say(_same({names[uid]: w for uid, w in weights.items()}, chain.vote(me, block), 1e-3), f"the chain holds these weights since {what}")
    after = [r for r in rows[i + 1:] if r["hotkey"] == me]
    later = next((k for k, r in enumerate(after) if r.get("ok")), None)
    last, moment = chain.last_vote(me, None if later is None else number(after[later]) - 1)
    for r in reversed(after[:later]):                                   # the answer of the chain can get lost, and the weights be there all the same
        if last > block and _same({r["to"][uid]: w for uid, w in r["weights"].items()}, chain.vote(me, last), 1e-3):
            last, moment = chain.last_vote(me, last - 1)
    if later is None and last > block and (now - moment).total_seconds() < ON_ITS_WAY:
        log("-     new weights were sent a moment ago, the record with them is on its way")
    else:
        say(last == block, f"no other weights were sent after the payment at {what}")


def borrowed(record, folder):
    """The copies in the record, and the public sources for what has left it. All of it goes into `folder`: a check changes nothing that it checks."""
    folder = pathlib.Path(folder)

    def have(name):
        if not (folder / name).exists() and record.has("raw/" + name):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(record.body("raw/" + name))
        return (folder / name).exists()

    return Sources(folder, have=have)


def verify(record, night, sources=None, log=print, chain=None, fresh=None, now=None, doubts=None):
    """Recompute one night from the record. Returns the list of differences, empty if all is right.

    `sources` builds the question and the truth again from the copies of the reports in the record and the public maps,
    `fresh` compares those copies with the public list, `chain` compares locks, fingerprint and weights with the chain,
    `now` tells whether the truth of the night is overdue. `doubts` collects what the validator says and nobody else can know."""
    bad, doubts = [], [] if doubts is None else doubts

    def say(ok, what):
        log(("ok    " if ok else "WRONG ") + what)
        if not ok:
            bad.append(what)
        return ok

    note, there = record.night(night), record.nights()
    if not note:
        say(False, f"this record has no night {night}")
        return bad
    say(night == there[0] or night - dt.timedelta(days=1) in there, "the night before is in the record")
    if not note["valid"]:
        log(f"-     this night does not count: {note['note']}")
        few = note.get("answers") and record.truth(night) is not None and (np.isfinite(record.truth(night)[..., 0]).sum(0) < MIN_CASES).any()
        if chain is not None and needs_fingerprint(night, record) and not few:
            say(_announced(record, night, chain)[1] is None, "the chain holds no fingerprint of a night that does not count")
        return bad
    p, scores, entries = record.package(night), record.read(f"nights/{night}/scores.json"), {e["key"]: e for e in record.entries()}
    say(p.sha256() == note["package"], "the package is the one that was announced")
    if sources is not None:
        try:
            q = build(night, sources, archive=bool((record.read("start.json") or {}).get("replay")))
            say(q.sha256() == note["package"], "the package follows from the buoy reports and the public maps")
        except SourceNotReady as e:
            log(f"-     the question of this night cannot be built again now: {e}")
    if fresh is not None:
        try:
            _listed(record, night, p, fresh, scores, say, log)
        except SourceNotReady as e:
            log(f"-     the reports of this night cannot be compared with the public list now: {e}")
    _asked(record, night, note, entries, chain, say, doubts)
    _answers(record, night, note, entries, p, say, log)
    say(fingerprint(note["package"], note["answers"]) == note["fingerprint"], "the fingerprint")
    if chain is not None:
        _locks_on_chain(record, night, chain, say, doubts)
        if needs_fingerprint(night, record):
            hotkey, words = _announced(record, night, chain)
            say(words is not None and words == seal(hotkey, note["fingerprint"]), "the fingerprint was on the chain before anybody knew the truth")
        else:
            log("-     no fingerprint of this night was needed on the chain: it began before this record paid anybody")
    rows = record.lines("payments.jsonl")
    for i, row in enumerate(rows):                                          # the payments before the first finished night go with the first night
        if row["nights"][-1] == str(night) if row["nights"] else night == there[0]:
            _payment(record, rows, i, chain, now or dt.datetime.now(dt.timezone.utc), say, log, doubts)
    xy = record.truth(night)
    if xy is None or not scores:
        log("the truth of this night is not complete yet")
        if now is not None:
            say(now < midnight(night) + dt.timedelta(hours=HORIZONS[-1] + TRUTH_DELAY_H, days=OVERDUE_DAYS), "the truth of this night is not overdue")
        return bad
    if sources is not None:
        for i, h in enumerate(HORIZONS):
            try:
                again, _ = truth(p, h, sources.reports(night + dt.timedelta(hours=h)))
                say(np.array_equal(again, xy[:, i], equal_nan=True), f"the places after {h} hours")
            except SourceNotReady as e:
                log(f"-     the places after {h} hours cannot be built again now: {e}")
    ours = yardstick(record, night, xy)
    say(set(scores) == set(note["answers"]), "scores for the files that answered, and for no others")
    for key in note["answers"]:
        say(key in scores and _equal(grade(record.maps(night, key), xy, ours), scores[key]), f"{key}: score")
    if night == max(record.scores()) and record.has("index.json"):
        page, line = {r["key"]: r for r in record.read("index.json")["line"]}, standing(record)
        say(_same({k: r["share"] for k, r in page.items()}, line["shares"])
            and all(k in page and page[k]["status"] == v["status"] for k, v in line["verdicts"].items()), "the page shows these shares")
    return bad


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
