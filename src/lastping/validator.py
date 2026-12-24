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

from .config import (BUILD_DELAY_H, GUEST_NIGHTS, HORIZONS, LOCK_PREFIX, MAX_FILE_BYTES, MAX_PACE, MIN_CASES, RULES,
                     TRUTH_DELAY_H, YARDSTICK)
from .geo import content_hash
from .line import best, covered, decide, pay, pay_window
from .locks import BadLock, fits, mark, parse
from .package import build, truth
from .record import fingerprint
from .runner import AT_LEAST, BadModel, TooSlow, machine, predict
from .score import area90_km2, limited, loss, swept_km2
from .sources import SourceNotReady, midnight

GIVE_UP_DAYS = 8                       # after this the ocean forecast is gone for good
TRIES = 3                              # a file that needs too long may have met a busy machine
BASES = ("starter", "plain", "strong", "past-winds", "five-networks")     # all that the kit can make is on the line, unpaid
BASE_FILES = pathlib.Path(__file__).with_name("files")
SLOW = f"takes more than {MAX_PACE:g} times as long as {YARDSTICK}"
GONE = "the miner has left the subnet"
UNASKED = "it could not be asked in time"
LATE = "it was finished after a later night"


def run_once(now, record, sources, chain=None, log=print, others=(), sign=True):
    """One pass over everything. Returns the line of champions, the payments and what a person has to look at.

    `others` are records of other validators, for a file that its miner gave to them and not to us. Without `sign` nothing is sent to the chain, so
    that a machine that keeps nothing can publish its record first."""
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
    nights = [first + dt.timedelta(days=k) for k in range((now.date() - first).days + 1)]
    locked = {n for n in nights if chain is None or careful(n, lambda: know_locks(n, now, record, chain, log, others))}
    for night in nights:
        if night not in locked or night > newest_night(now):          # tonight's locks are known at midnight, its question six hours later
            continue
        if chain is None or members is not None:                      # a file whose miner has left is not asked, so the chain has to say who is there
            careful(night, lambda: ask(night, now, record, sources, members, log))
        careful(night, lambda: announce(night, now, record, chain, log, sign))
        careful(night, lambda: learn(night, now, record, sources, log))
        if night + dt.timedelta(hours=HORIZONS[-1]) in locked:        # who is still in the race depends on the locks of the midnight of its last truth
            careful(night, lambda: judge(night, record, log))
    asked = max((n for n in record.nights() if (record.night(n) or {}).get("package")), default=first - dt.timedelta(days=1))
    if (newest_night(now) - asked).days >= 2:
        trouble.append(f"no night has been asked since {asked}")
    line = settle(now, record, chain if sign else None, log)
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


def know_locks(night, now, record, chain, log=print, others=()):
    """True when the locks of a midnight are in the record. A night that was asked before the job knew its subnet is asked once more, now with
    the files of the miners, as long as nobody can know the truth. Later its locks are written down all the same, because the chain forgets a lock
    when the next one of that miner comes."""
    note = record.night(night)
    alone = note and note["valid"] and "on_chain" not in note
    if note and not alone:
        return True
    see_locks(night, record, chain, log, others)
    if alone and now < midnight(night) + dt.timedelta(hours=HORIZONS[0]):
        (record.root / f"nights/{night}/night.json").unlink()
    elif alone:
        record.write(f"nights/{night}/night.json", {**note, "on_chain": None})
    return True


def see_locks(night, record, chain, log=print, others=()):
    """Write down the locks that stood on the chain when the night began, and keep a copy of every file."""
    entries = record.entries()
    for lock in chain.locks(midnight(night), {(e["hotkey"], e["block"]) for e in entries}):
        if lock["text"].startswith(LOCK_PREFIX + ":"):
            entries.append({**lock, "key": f"{lock['hotkey']}-{lock['block']}", "sha256": "", "url": "", "status": "new", "note": ""})
            log(f"new lock by {lock['hotkey'][:8]} in block {lock['block']}")
    new, disk = [e for e in entries if e["status"] == "new"], threading.Lock()
    with ThreadPoolExecutor(16) as pool:                              # a crowd of slow servers must not hold the job for hours
        files = list(pool.map(lambda e: _fetch_file(e, record, chain, disk, others), new))
    for e, (sha, note) in zip(new, files):
        e.update(sha256=sha, note=note, status="ok" if sha else "new")
        log(f"file of {e['hotkey'][:8]}: {note or 'kept'}")
    record.write("entries.json", entries)


def _fetch_file(e, record, chain, disk, others):
    """Checksum of the file behind a lock, once the file is in the record. Or no checksum and the reason."""
    lock = body = None
    try:
        lock = parse(e["text"])
        e["url"] = lock.url
        body = chain.fetch(lock.url)
        if not fits(lock, e["hotkey"], body):
            raise BadLock("the file does not match the lock of this hotkey")
    except BadLock as why:
        body = lock and next(filter(None, (_from_another(r, e, lock) for r in others)), None)
        if not body:
            return "", str(why)
    sha = hashlib.sha256(body).hexdigest()
    with disk:                                                        # two locks may lead to the same file
        record.keep_file(sha, body)
    return sha, ""


def _from_another(other, e, lock):
    """The file from the record of another validator, who need not be trusted: the seal on the chain says whether it is the right one.
    Without this a miner could make honest validators pay differently, by showing the file to some of them only."""
    try:
        shas = [x["sha256"] for x in other.entries() if x["key"] == e["key"] and x["sha256"]]
        body = other.body(f"files/{shas[0]}.onnx") if shas else b""
        return body if len(body) <= MAX_FILE_BYTES and fits(lock, e["hotkey"], body) else None
    except Exception:                                                   # their server is no reason to stop our job
        return None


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
    if now - midnight(night) > patience(night, record):
        record.write(f"nights/{night}/night.json",
                     {"night": str(night), "rules": RULES, "valid": False, "note": UNASKED})
        return
    if not (folder / "package.npz").exists():
        p = build(night, sources, archive=bool((record.read("start.json") or {}).get("replay")))
        folder.mkdir(parents=True, exist_ok=True)
        p.save(folder / "package.part")
        (folder / "package.part").replace(folder / "package.npz")
        log(f"{night}: package with {len(p)} buoys")
    p = record.package(night)
    note = {"night": str(night), "rules": RULES, "valid": len(p) >= MIN_CASES, "cases": len(p), "package": p.sha256(),
            "dropped": p.dropped, "sources": p.sources, "built_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "machine": machine(),
            "answers": {}, "files": {}, "broken": {}}
    if note["valid"]:
        _close_late_files(night, record)
        scores = {n: s for n, s in record.scores().items() if n < night}
        verdicts = decide(record.locks(midnight(night).timestamp()), scores, sorted(scores), record.unfinished(night))
        for e in record.entries():
            if e["key"] not in verdicts:
                continue
            status = verdicts[e["key"]].status
            if status == "waiting" and members is not None and e["hotkey"] not in members and not guest(e, night):
                note["broken"][e["key"]] = GONE
            elif status != "failed":
                _answer(night, e, p, note, record, log)
        note["fingerprint"] = fingerprint(note["package"], note["answers"])
    else:
        note["note"] = f"only {len(p)} buoys could be asked about"
    record.write(f"nights/{night}/night.json", note)


def guest(e, night):
    """In its first ten nights a file is asked even if its miner is no longer in the subnet. The chain protects a newcomer for nine days and not again,
    and a file needs eight until it is decided. So in a full subnet others could push a miner out who comes back with a new file, and lock that file as their own."""
    return midnight(night).timestamp() - e["locked_at"] <= GUEST_NIGHTS * 86400


def announce(night, now, record, chain, log=print, sign=True):
    """Write the fingerprint of the question and all answers to the chain, as long as nobody can know the truth. Later it proves nothing,
    so a night without it does not count. What the chain holds decides: its answer can get lost, and a slow pass can end too late."""
    note, known = record.night(night), midnight(night) + dt.timedelta(hours=HORIZONS[0])
    if chain is None or not note or not note["valid"] or (note.get("on_chain") or {}).get("ok"):
        return
    if now < known and not sign:
        note["on_chain"] = None                                       # it follows as soon as the night is public
    elif now < known:
        sent = chain.publish_fingerprint(night, note["fingerprint"])
        note["on_chain"] = {**sent, "ok": sent["ok"] and dt.datetime.fromisoformat(sent["at"]) < known}
    elif not needs_fingerprint(night, record):
        return
    elif chain.fingerprint(chain.hotkey, known) == mark(night, chain.hotkey, note["fingerprint"]):
        note["on_chain"] = {"ok": True, "hotkey": chain.hotkey, "note": "found on the chain later"}
    else:
        note.update(valid=False, note="its fingerprint did not reach the chain before the truth could be known")
        log(f"{night} does not count: {note['note']}")
    record.write(f"nights/{night}/night.json", note)


def patience(night, record):
    """So long a night waits for its sources. Later its fingerprint would come after the truth, or its maps are gone for good."""
    return dt.timedelta(hours=HORIZONS[0]) if needs_fingerprint(night, record) else dt.timedelta(days=GIVE_UP_DAYS)


def needs_fingerprint(night, record):
    """Every night does whose truth nobody knew yet when this record first paid."""
    paid = min((dt.datetime.fromisoformat(r["at"]) for r in record.lines("payments.jsonl") if not r.get("rehearsal")), default=None)
    return paid is not None and paid < midnight(night) + dt.timedelta(hours=HORIZONS[0])


def _answer(night, e, p, note, record, log):
    key = e["key"]
    note["files"][key] = e["sha256"]
    maps = record.maps(night, key)
    if maps is None:
        try:
            run = _patiently(night, e, p, note, record)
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


def _patiently(night, e, p, note, record):
    """Our own strong formula sets the pace, on this very machine. So anybody can find out on another one whether a file really is too slow.

    A machine can be busy for a moment. Then both run again, one right after the other."""
    path = record.file(e["sha256"])
    if e.get("base"):
        return predict(path, p.inputs)
    ours = record.seconds(night, YARDSTICK)
    for left in reversed(range(TRIES)):
        try:
            return predict(path, p.inputs, seconds=MAX_PACE * max(ours, AT_LEAST))
        except TooSlow:
            if not left:
                raise TooSlow(SLOW) from None
        ours = predict(record.file(note["files"][YARDSTICK]), p.inputs).seconds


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
    late = LATE if any(n > night for n in record.scores()) else None       # a payment stays as it was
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
    try:
        uids, owner = (chain.uids(), chain.owner_uid()) if chain is not None else (None, None)
    except Exception as e:                                            # what has been asked and scored is published all the same
        trouble.append(f"the chain did not answer, so nothing was paid: {type(e).__name__}: {e}"[:300])
        chain = None
    if chain is not None:
        weights, lost = to_weights(line["shares"], {e.key: e.hotkey for e in record.locks()}, uids, owner)
        if lost:
            log(f"no longer registered, share burned: {', '.join(lost)}")
        sent = chain.set_weights(weights)
        names = {uid: hotkey for hotkey, uid in uids.items()}
        record.append("payments.jsonl", {
            "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "rules": RULES, "nights": line["nights"], "shares": line["shares"],
            "weights": weights, "to": {uid: names[uid] for uid in weights}, "owner": owner, **sent})
        if sent["ok"]:
            log(f"weights sent: {weights}")
        else:
            trouble.append(f"the chain did not take the weights: {sent.get('note', '')}")
    return {**line, "trouble": trouble}


def standing(record, nights=None):
    """The line after the finished nights in the record, or after some of them."""
    scores = {n: s for n, s in record.scores().items() if nights is None or n in nights}
    entries, days = record.locks(), sorted(scores)
    verdicts = decide(entries, scores, days, record.unfinished())
    entries = [e for e in entries if e.here]
    shares, window = pay(entries, verdicts, scores, days), pay_window(entries, verdicts, days)
    why = {k: record.night(v.silent)["broken"].get(k) for k, v in verdicts.items() if v.silent}
    night, lead = max(covered(entries, verdicts, scores, days), key=lambda x: x[1], default=(None, 0.0))
    return {"nights": [str(d) for d in days], "best": best(entries, verdicts, scores, days), "window": [str(d) for d in window],
            "reached": {"less": 1 - math.exp(-lead), "night": str(night)} if lead else None,
            "verdicts": {k: {"status": v.status, "days": [str(d) for d in v.days], "ratio": v.ratio, "against": v.against, "asks": v.asks,
                             "silent": v.silent and str(v.silent), "note": f"{v.note}: {why[k]}" if why.get(k) else v.note} for k, v in verdicts.items()},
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
