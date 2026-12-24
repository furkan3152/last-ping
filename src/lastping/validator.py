"""The nightly job. Safe to start at any time, as often as you like, and to kill at any moment.

Every step looks at what is already in the record and does only what is missing. A source that is
late stops only the steps that need it; the next start picks them up. Whatever happens, the payment is reached.
"""

import datetime as dt
import hashlib
import math
import pathlib
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .config import BUILD_DELAY_H, HORIZONS, LOCK_PREFIX, MAX_SECONDS, MIN_CASES, PAY_DAYS, TRUTH_DELAY_H, YARDSTICK
from .geo import content_hash, offset_km
from .line import decide, in_order, pay, pay_window
from .locks import BadLock, fits, parse
from .package import build, pick, truth
from .record import fingerprint
from .runner import BadModel, TooSlow, predict
from .score import area90_km2, limited, loss, swept_km2
from .sources import SourceNotReady, midnight

GIVE_UP_DAYS = 8                       # after this the ocean forecast is gone for good
OVERDUE_DAYS = 2                       # a truth that comes later than this has to be explained
TRIES = 3                              # a file that needs too long may have met a busy machine
PATIENCE = 60.0                        # seconds for a file when somebody checks us on a computer of their own
SAME_KM, CORRECTED = 1.0, 0.03         # two copies of the public list agree this well, but for the few places NOAA corrects later
SAME_LEAD = 0.002                      # and those must not move any file against the others: a tenth of what it takes to get in
BASES = ("starter", "plain", "strong", "past-winds", "five-networks")     # all that the kit can make is on the line, unpaid
BASE_FILES = pathlib.Path(__file__).with_name("files")


def run_once(now, record, sources, chain=None, log=print):
    """One pass over everything. Returns the line of champions, the payments and what a person has to look at."""
    first = record.read("start.json") or {"first_night": str(newest_night(now))}
    record.write("start.json", first)
    trouble, members, first = [], None, dt.date.fromisoformat(first["first_night"])

    def careful(what, step):
        """One bad lock, night or answer of a server must not stop the rest."""
        try:
            return step()
        except SourceNotReady as e:
            log(f"{what}: waiting for a source: {e}")
        except Exception as e:
            log(f"{what}: {type(e).__name__}: {e}")
            trouble.append(f"{what}: {type(e).__name__}: {e}"[:300])

    careful("our own files", lambda: start_line(record))
    if chain is not None:
        members = careful("members", chain.uids)
    for k in range((now.date() - first).days + 1):
        night = first + dt.timedelta(days=k)
        locked = chain is None or record.night(night) or careful(night, lambda: see_locks(night, record, chain, log))
        if not locked or night > newest_night(now):                   # tonight's locks are known at midnight, its question six hours later
            continue
        careful(night, lambda: ask(night, now, record, sources, members, log))
        careful(night, lambda: announce(night, now, record, chain, log))
        careful(night, lambda: learn(night, now, record, sources, log))
        careful(night, lambda: judge(night, record, log))
    asked = max((n for n in record.nights() if record.night(n)), default=first - dt.timedelta(days=1))
    if (newest_night(now) - asked).days >= 2:
        trouble.append(f"no night has been asked since {asked}")
    line = settle(now, record, chain, log)
    for what in trouble + line["trouble"]:
        log(f"LOOK HERE: {what}")
    return {**line, "trouble": trouble + line["trouble"]}


def newest_night(now):
    return (now - dt.timedelta(hours=BUILD_DELAY_H)).date()


# --- 1. locks ------------------------------------------------------------------------------


def start_line(record):
    """Our own files stand on the line from the start."""
    if record.entries():
        return
    entries = []
    for place, key in enumerate(BASES):
        body = (BASE_FILES / f"{key}.onnx").read_bytes()
        sha = hashlib.sha256(body).hexdigest()
        record.keep_file(sha, body)
        entries.append({"key": key, "hotkey": "", "text": "", "block": -1, "index": place, "locked_at": 0.0, "sha256": sha,
                        "url": "", "status": "ok", "note": "published before the start, never paid", "base": True})
    record.write("entries.json", entries)


def see_locks(night, record, chain, log=print):
    """Write down the locks that stood on the chain when the night began, and keep a copy of every file. True when all were read."""
    entries = record.entries()
    for lock in chain.locks(midnight(night), {(e["hotkey"], e["block"]) for e in entries}):
        if lock["text"].startswith(LOCK_PREFIX + ":"):
            entries.append({**lock, "key": f"{lock['hotkey']}-{lock['block']}", "sha256": "", "url": "", "status": "new", "note": ""})
            log(f"new lock by {lock['hotkey'][:8]} in block {lock['block']}")
    new, disk = [e for e in entries if e["status"] == "new"], threading.Lock()
    with ThreadPoolExecutor(16) as pool:                              # a crowd of slow servers must not hold the job for hours
        files = list(pool.map(lambda e: _fetch_file(e, record, chain, disk), new))
    for e, (sha, note) in zip(new, files):
        e.update(sha256=sha, note=note, status="ok" if sha else "new")
        log(f"file of {e['hotkey'][:8]}: {note or 'kept'}")
    record.write("entries.json", entries)
    return True


def _fetch_file(e, record, chain, disk):
    """Checksum of the file behind a lock, once the file is in the record. Or no checksum and the reason."""
    try:
        lock = parse(e["text"])
        e["url"] = lock.url
        body = chain.fetch(lock.url)
        if not fits(lock, e["hotkey"], body):
            raise BadLock("the file does not match the lock of this hotkey")
    except BadLock as why:
        return "", str(why)
    sha = hashlib.sha256(body).hexdigest()
    with disk:                                                        # two locks may lead to the same file
        record.keep_file(sha, body)
    return sha, ""


def _close_late_files(night, record):
    """A file that could not be fetched before its first exam night is void."""
    entries, t0 = record.entries(), midnight(night).timestamp()
    late = [e for e in entries if e["status"] == "new" and e["locked_at"] < t0]
    for e in late:
        e["status"] = "void"
    if late:
        record.write("entries.json", entries)


# --- 2. the question and the answers ----------------------------------------------------------


def ask(night, now, record, sources, members=None, log=print):
    """Freeze the package of one night and let every file in the race and on the line answer it."""
    if record.night(night):
        return
    folder = record.root / f"nights/{night}"
    if now - midnight(night) > dt.timedelta(days=GIVE_UP_DAYS):
        record.write(f"nights/{night}/night.json", {"night": str(night), "valid": False, "note": "it could not be asked in time"})
        return
    if not (folder / "package.npz").exists():
        p = build(night, sources, archive=bool((record.read("start.json") or {}).get("replay")))
        folder.mkdir(parents=True, exist_ok=True)
        p.save(folder / "package.part")
        (folder / "package.part").replace(folder / "package.npz")
        log(f"{night}: package with {len(p)} buoys")
    p = record.package(night)
    note = {"night": str(night), "valid": len(p) >= MIN_CASES, "cases": len(p), "package": p.sha256(), "dropped": p.dropped,
            "sources": p.sources, "built_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "answers": {}, "files": {}, "broken": {}}
    if note["valid"]:
        _close_late_files(night, record)
        verdicts = standing(record, [n for n in record.nights() if n < night])["verdicts"]
        for e in record.entries():
            if e["status"] != "ok" or e["locked_at"] >= midnight(night).timestamp():
                continue
            status = verdicts[e["key"]]["status"]
            if status == "waiting" and members is not None and e["hotkey"] not in members:
                note["broken"][e["key"]] = "the miner has left the subnet"
            elif status != "failed":
                _answer(night, e, p, note, record, log)
        note["fingerprint"] = fingerprint(note["package"], note["answers"])
    record.write(f"nights/{night}/night.json", note)


def announce(night, now, record, chain, log=print):
    """Write the fingerprint of the question and all answers to the chain, as long as nobody can know the truth. Later it proves nothing,
    so a night without it does not count."""
    note = record.night(night)
    if chain is None or not note or not note["valid"] or (note.get("on_chain") or {}).get("ok"):
        return
    if now < midnight(night) + dt.timedelta(hours=HORIZONS[0]):
        note["on_chain"] = chain.publish_fingerprint(night, note["fingerprint"])
    elif _needs_fingerprint(night, record):
        note.update(valid=False, note="its fingerprint did not reach the chain before the truth could be known")
        log(f"{night} does not count: {note['note']}")
    else:
        return
    record.write(f"nights/{night}/night.json", note)


def _needs_fingerprint(night, record):
    """Every night does whose truth nobody knew yet when this record first paid."""
    paid = next((r["at"] for r in record.lines("payments.jsonl") if not r.get("rehearsal")), None)
    return paid is not None and dt.datetime.fromisoformat(paid) < midnight(night) + dt.timedelta(hours=HORIZONS[0])


def _answer(night, e, p, note, record, log):
    key = e["key"]
    note["files"][key] = e["sha256"]
    maps = record.maps(night, key)
    if maps is None:
        try:
            run = _patiently(record.file(e["sha256"]), p.inputs)
        except BadModel as why:
            if e.get("base"):                                 # the fault of this machine: the next start tries again
                raise RuntimeError(f"our own file {key} gives no answer: {why}") from why
            note["broken"][key] = str(why)
            log(f"{night}: {key} gave no valid answer: {why}")
            return
        used = np.flatnonzero((run.maps[..., 0] > 0).any((0, 1)))[-1] + 1
        record.save_arrays(f"nights/{night}/maps/{key}.npz", maps=run.maps[:, :, :used], seconds=run.seconds,
                           unanswered=run.unanswered)
        maps = run.maps[:, :, :used]
        log(f"{night}: {key} answered in {run.seconds:.1f} s")
    note["answers"][key] = content_hash({"maps": maps})


def _patiently(path, inputs):
    for left in reversed(range(TRIES)):
        try:
            return predict(path, inputs)
        except TooSlow:
            if not left:
                raise


# --- 3. the truth and the scores ------------------------------------------------------------------


def learn(night, now, record, sources, log=print):
    """Freeze where the buoys really were, one horizon at a time."""
    note = record.night(night)
    if not note or not note["valid"]:
        return
    for h in HORIZONS:
        name = f"nights/{night}/truth-{h}.npz"
        if (record.root / name).exists() or now < midnight(night) + dt.timedelta(hours=h + TRUTH_DELAY_H):
            continue
        xy, why = truth(record.package(night), h, sources.reports(night + dt.timedelta(hours=h)))
        record.save_arrays(name, xy=xy, reason=why)
        log(f"{night}: {int((why == 0).sum())} of {len(why)} buoys found after {h} hours")


def judge(night, record, log=print):
    """Score every answer once all three truths are known."""
    if (record.root / f"nights/{night}/scores.json").exists():
        return
    note = record.night(night)
    xy = record.truth(night) if note and note["valid"] else None
    if xy is None:
        return
    known = np.isfinite(xy[..., 0]).sum(0)
    few = next((f"only {n} of {len(xy)} buoys were heard again after {h} hours" for n, h in zip(known, HORIZONS) if n < MIN_CASES), None)
    late = "it was finished after a later night" if any(n > night for n in record.scores()) else None       # a payment stays as it was
    if few or late:
        record.write(f"nights/{night}/night.json", {**note, "valid": False, "note": few or late})
        log(f"{night} does not count: {few or late}")
        return
    ours = yardstick(record, night, xy)
    scores = {key: grade(record.maps(night, key), xy, ours) for key in note["answers"]}
    record.write(f"nights/{night}/scores.json", scores)
    log(f"{night}: scored {len(scores)} files")


def yardstick(record, night, xy):
    """The loss of our strong formula on every question of the night."""
    return loss(record.maps(night, YARDSTICK), xy)


def grade(maps, xy, ours):
    v = limited(loss(maps, xy), ours)
    known = np.isfinite(v)
    swept, area = swept_km2(maps, xy), area90_km2(maps)
    r = lambda a: [round(float(x), 6) for x in a]
    return {"score": round(float(np.nanmean(v)), 9), "loss": r(np.nanmean(v, 0)), "swept_km2": r(np.nanmedian(swept, 0)),
            "inside90": r([(swept[known[:, i], i] <= area[known[:, i], i]).mean() for i in range(3)]),
            "cases": [int(n) for n in known.sum(0)]}


# --- 4. the line and the payment ---------------------------------------------------------------------


def settle(now, record, chain=None, log=print):
    """Verdicts, shares and, if there is a chain, the weights."""
    line, trouble = standing(record), []
    record.write("line.json", {**line, "updated_at": f"{now:%Y-%m-%dT%H:%M:%SZ}"})
    if chain is not None:
        uids = chain.uids()
        weights, lost = to_weights(line["shares"], {e.key: e.hotkey for e in record.on_the_line()}, uids, chain.owner_uid())
        if lost:
            log(f"no longer registered, share burned: {', '.join(lost)}")
        sent = chain.set_weights(weights)
        names = {uid: hotkey for hotkey, uid in uids.items()}
        record.append("payments.jsonl", {"at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "nights": line["nights"], "shares": line["shares"],
                                         "weights": weights, "to": {uid: names[uid] for uid in weights}, "owner": chain.owner_uid(), **sent})
        if sent["ok"]:
            log(f"weights sent: {weights}")
        else:
            trouble.append(f"the chain did not take the weights: {sent.get('note', '')}")
    return {**line, "trouble": trouble}


def standing(record, nights=None):
    """The line after the finished nights in the record, or after some of them."""
    scores = {n: s for n, s in record.scores().items() if nights is None or n in nights}
    entries, days = record.on_the_line(), sorted(scores)
    verdicts = decide(entries, scores, days)
    shares, window = pay(entries, verdicts, scores, days), pay_window(entries, verdicts, days)
    recent = window or days[-PAY_DAYS:]                               # nights that the newest champion has seen
    line = [e.key for e in in_order(entries) if verdicts[e.key].status in ("base", "champion")]
    best = min(line, key=lambda k: math.fsum(scores[d].get(k, scores[d][line[0]]) for d in recent)) if line and recent else None
    why = {k: record.night(v.silent)["broken"].get(k) for k, v in verdicts.items() if v.silent}
    return {"nights": [str(d) for d in days], "best": best, "window": [str(d) for d in window],
            "verdicts": {k: {"status": v.status, "days": [str(d) for d in v.days], "ratio": v.ratio, "against": v.against,
                             "note": f"{v.note}: {why[k]}" if why.get(k) else v.note} for k, v in verdicts.items()},
            "shares": shares, "burned": 1 - math.fsum(shares.values())}


def to_weights(shares, hotkeys, uids, owner_uid):
    """Shares of entries become weights of UIDs. Whatever nobody earned goes to the owner, where the chain burns it."""
    weights, lost = {}, []
    for key, share in shares.items():
        uid = uids.get(hotkeys[key])
        if uid is None or uid == owner_uid:
            lost.append(key)
        else:
            weights[uid] = weights.get(uid, 0.0) + share
    weights[owner_uid] = max(0.0, 1 - math.fsum(weights.values()))
    return weights, lost


# --- anyone can check ------------------------------------------------------------------------------------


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


def _locks_on_chain(record, night, chain, say, log):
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
                log(f"-     {e['key']}: void, because {e['note']}. Whoever wrote this lock knows whether that is true")
    for k, e in ours.items():
        if start - 86400 <= e["locked_at"] < start and k not in there:
            say(False, f"{e['key']} stood on the chain at midnight")


def _announced(record, night, chain):
    """What this validator had written to the chain about a night before anybody could know its truth."""
    hotkey = next((r["hotkey"] for r in reversed(record.lines("payments.jsonl")) if r.get("hotkey")), None)
    text = chain.fingerprint(hotkey, midnight(night) + dt.timedelta(hours=HORIZONS[0])) if hotkey else None
    return text[len(f"lastping1:{night}:"):] if text and text.startswith(f"lastping1:{night}:") else None


def _payment(record, row, chain, say, log):
    """The shares follow from the scores, the weights from the shares, and the chain holds these weights."""
    again, what = standing(record, [dt.date.fromisoformat(n) for n in row["nights"]])["shares"], row["at"]
    sent, hotkeys = row.get("ok") and not row.get("rehearsal"), {e.key: e.hotkey for e in record.on_the_line()}
    say(set(again) == set(row["shares"]) and _same(again, row["shares"]), f"{'the payment sent' if sent else 'the shares worked out'} at {what}")
    due, lost = to_weights(again, hotkeys, {hotkey: int(uid) for uid, hotkey in row["to"].items()}, row["owner"])
    say(_same(due, {int(uid): w for uid, w in row["weights"].items()}), f"the weights of the payment at {what}")
    if lost:
        log(f"-     nothing was paid for {', '.join(lost)}: the record says that its miner had left the subnet")
    if chain is not None and sent:
        block = int(row["extrinsic"].split("-")[0])
        uids = chain.uids(block)
        names, (due, _) = {uid: hotkey for hotkey, uid in uids.items()}, to_weights(again, hotkeys, uids, chain.owner_uid(block))
        say(_same({names[uid]: w for uid, w in due.items()}, chain.vote(row["hotkey"], block), 1e-3), f"the chain holds these weights since {what}")


def verify(record, night, sources=None, log=print, chain=None, fresh=None, now=None):
    """Recompute one night from the record. Returns the list of differences, empty if all is right.

    `sources` builds the question and the truth again from the copies of the reports in the record and the public maps,
    `fresh` compares those copies with the public list, `chain` compares locks, fingerprint and weights with the chain,
    `now` tells whether the truth of the night is overdue."""
    bad, slow, pace = [], {}, []

    def say(ok, what):
        log(("ok    " if ok else "WRONG ") + what)
        if not ok:
            bad.append(what)
        return ok

    note = record.night(night)
    if not note:
        say(False, f"this record has no night {night}")
        return bad
    if not note["valid"]:
        log(f"-     this night does not count: {note['note']}")
        few = note.get("answers") and record.truth(night) is not None and (np.isfinite(record.truth(night)[..., 0]).sum(0) < MIN_CASES).any()
        if chain is not None and _needs_fingerprint(night, record) and not few:
            say(_announced(record, night, chain) is None, "the chain holds no fingerprint of a night that does not count")
        return bad
    p, scores = record.package(night), record.read(f"nights/{night}/scores.json")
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
    for key, sha in note["files"].items():
        old = record.maps(night, key)
        if record.has(f"files/{sha}.onnx"):
            say(hashlib.sha256(record.file(sha).read_bytes()).hexdigest() == sha, f"{key}: file")
            told = note["broken"].get(key)
            try:                                                  # the time limit is for the validator's machine, this one may be slower
                run = predict(record.file(sha), p.inputs, seconds=PATIENCE)
            except BadModel as why:
                say(told is not None, f"{key}: breaks a rule ({why})")
                continue
            if told and "seconds" in told:
                slow[key] = run.seconds
                continue
            if told:
                say(False, f"{key}: the validator says it gave no valid answer, here it gives one")
                continue
            maps = run.maps
            if old is not None:
                pace.append(record.seconds(night, key) / max(run.seconds, 1e-3))
            same = old is not None and np.allclose(maps[:, :, :old.shape[2]], old, atol=1e-2, rtol=1e-3)
            say(same, f"{key}: answers")
            if old is not None and not same:
                log(f"      here they are up to {np.abs(maps[:, :, :old.shape[2], 1:5] - old[..., 1:5]).max():.1f} km away from the record")
        else:
            log(f"-     {key}: its file is not here. Either it is held back, or it left the race long ago and is in the history")
        if key not in note["broken"]:
            say(old is not None and content_hash({"maps": old}) == note["answers"].get(key), f"{key}: answers are the announced ones")
    for key, seconds in slow.items():
        there = seconds * float(np.nanmedian(pace))
        log(f"      {key} took {seconds:.1f} seconds here, about {there:.1f} there at the pace of the other files")
        say(there > MAX_SECONDS / 2, f"{key}: too slow, as the validator says")
    say(fingerprint(note["package"], note["answers"]) == note["fingerprint"], "the fingerprint")
    if chain is not None:
        _locks_on_chain(record, night, chain, say, log)
        if _needs_fingerprint(night, record):
            say(_announced(record, night, chain) == note["fingerprint"], "the fingerprint was on the chain before anybody knew the truth")
        else:
            log("-     no fingerprint of this night was needed on the chain: it began before this record paid anybody")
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
    for row in record.lines("payments.jsonl"):
        if row["nights"] and row["nights"][-1] == str(night):
            _payment(record, row, chain, say, log)
    return bad


def _equal(a, b):
    """Two gradings of the same answers, but for the last digits that differ between machines."""
    exact = ("score", "loss", "cases")
    return a.keys() == b.keys() and all(np.allclose(a[k], b[k], rtol=0 if k in exact else 2e-3, atol=1e-4 if k in exact else 2e-3) for k in a)
