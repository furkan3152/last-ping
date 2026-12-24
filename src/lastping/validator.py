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

from .config import BUILD_DELAY_H, HORIZONS, LOCK_PREFIX, MIN_CASES, PAY_DAYS, TRUTH_DELAY_H, YARDSTICK
from .geo import content_hash, offset_km
from .line import decide, in_order, pay, pay_window
from .locks import BadLock, fits, parse
from .package import build, pick, truth
from .record import fingerprint
from .runner import BadModel, predict
from .score import area90_km2, limited, loss, swept_km2
from .sources import SourceNotReady, midnight

GIVE_UP_DAYS = 8                       # after this the ocean forecast is gone for good
PATIENCE = 60.0                        # seconds for a file when somebody checks us on a computer of their own
SAME_KM, CORRECTED = 1.0, 0.03         # two copies of the public list agree this well, but for the few places NOAA corrects later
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

    careful("locks", lambda: see_locks(record, chain, log))
    if chain is not None:
        members = careful("members", chain.uids)
    for k in range((newest_night(now) - first).days + 1):
        night = first + dt.timedelta(days=k)
        careful(night, lambda: ask(night, now, record, sources, members, log))
        careful(night, lambda: announce(night, now, record, chain))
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


def see_locks(record, chain, log=print):
    """Write down every lock at first sight and keep a copy of its file."""
    entries = record.entries()
    if not entries:
        for place, key in enumerate(BASES):
            body = (BASE_FILES / f"{key}.onnx").read_bytes()
            sha = hashlib.sha256(body).hexdigest()
            record.keep_file(sha, body)
            entries.append({"key": key, "hotkey": "", "text": "", "block": -1, "index": place, "locked_at": 0.0, "sha256": sha,
                            "url": "", "status": "ok", "note": "published before the start, never paid", "base": True})
        record.write("entries.json", entries)
    if chain is None:
        return
    known = {(e["hotkey"], e["block"]) for e in entries}
    for lock in chain.locks(known):
        if (lock["hotkey"], lock["block"]) not in known and lock["text"].startswith(LOCK_PREFIX + ":"):
            second = any(o["hotkey"] == lock["hotkey"] and o["status"] == "ok" and _day(o) == _day(lock) for o in entries)
            entries.append({**lock, "key": f"{lock['hotkey']}-{lock['block']}", "sha256": "", "url": "",
                            "status": "void" if second else "new", "note": "one file a day, and there was one already" if second else ""})
            log(f"new lock by {lock['hotkey'][:8]} in block {lock['block']}")
    new, disk = [e for e in entries if e["status"] == "new"], threading.Lock()
    with ThreadPoolExecutor(16) as pool:                              # a crowd of slow servers must not hold the job for hours
        files = list(pool.map(lambda e: _fetch_file(e, record, chain, disk), new))
    for e, (sha, note) in zip(new, files):
        e.update(sha256=sha, note=note, status="ok" if sha else "new")
        log(f"file of {e['hotkey'][:8]}: {note or 'kept'}")
    record.write("entries.json", entries)


def _day(lock):
    return dt.datetime.fromtimestamp(lock["locked_at"], dt.timezone.utc).date()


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
        verdicts = standing(record, night)["verdicts"]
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


def announce(night, now, record, chain):
    """Write the fingerprint of the question and all answers to the chain, as long as nobody can know the truth."""
    note = record.night(night)
    if chain is None or not note or not note["valid"] or (note.get("on_chain") or {}).get("ok"):
        return
    if now < midnight(night) + dt.timedelta(hours=HORIZONS[0]):
        record.write(f"nights/{night}/night.json", {**note, "on_chain": chain.publish_fingerprint(night, note["fingerprint"])})


def _answer(night, e, p, note, record, log):
    key = e["key"]
    note["files"][key] = e["sha256"]
    maps = record.maps(night, key)
    if maps is None:
        try:
            run = predict(record.file(e["sha256"]), p.inputs)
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
    xy = record.truth(night) if record.night(night) else None
    if xy is None:
        return
    scores, ours = {}, yardstick(record, night, xy)
    for key in record.night(night)["answers"]:
        scores[key] = grade(record.maps(night, key), xy, ours)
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
        record.append("payments.jsonl", {"at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "nights": line["nights"], "shares": line["shares"],
                                         "weights": weights, **sent})
        if sent["ok"]:
            log(f"weights sent: {weights}")
        else:
            trouble.append(f"the chain did not take the weights: {sent.get('note', '')}")
    return {**line, "trouble": trouble}


def standing(record, last=None):
    """The line as of the finished nights in the record (up to `last`)."""
    scores = {n: s for n, s in record.scores().items() if last is None or n <= last}
    entries, days = record.on_the_line(), sorted(scores)
    verdicts = decide(entries, scores, days)
    shares = pay(entries, verdicts, scores, days)
    recent = days[-PAY_DAYS:]
    line = [e.key for e in in_order(entries) if verdicts[e.key].status in ("base", "champion")]
    best = min(line, key=lambda k: math.fsum(scores[d].get(k, scores[d][line[0]]) for d in recent)) if line and recent else None
    why = {k: record.night(v.silent)["broken"].get(k) for k, v in verdicts.items() if v.silent}
    return {"nights": [str(d) for d in days], "best": best, "window": [str(d) for d in pay_window(entries, verdicts, days)],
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


def _listed(record, night, p, fresh, say, log):
    """The buoys of the record against the public list as it is today, so that nobody has to trust our copy of it."""
    def judge(what, tail, km, codes):
        same = km < SAME_KM
        say(same.mean() >= 1 - CORRECTED, f"{what} are the ones NOAA lists")
        others = ", ".join(f"{c} ({'gone' if np.isnan(d) else f'{d:.0f} km'})" for c, d in list(zip(codes[~same], km[~same]))[:9])
        log(f"      {same.sum()} of {len(km)} {tail}" + (f", not {others}" if others else ""))

    now = pick(fresh.track_reports(night), midnight(night).timestamp())
    at, km = {c: j for j, c in enumerate(now.code)}, np.full(len(p), np.nan)
    for i, c in enumerate(p.code):
        if c in at:
            j = at[c]
            both = (p.inputs["track_ok"][i] > 0) & now.ok[j]
            km[i] = max(np.hypot(*offset_km(p.lat[i], p.lon[i], now.lat[j], now.lon[j])),
                        np.hypot(*(p.inputs["track"][i] - now.track[j])[both].T).mean())
    judge("the last pings and tracks", "buoys were on this way", km, p.code)
    for h in HORIZONS:
        name = f"nights/{night}/truth-{h}.npz"
        if record.has(name):
            xy = record.arrays(name)["xy"]
            again, _ = truth(p, h, fresh.reports(night + dt.timedelta(hours=h)))
            known = np.isfinite(xy[:, 0])
            judge(f"the places after {h} hours", f"places after {h} hours", np.hypot(*(again - xy)[known].T), p.code[known])


def verify(record, night, sources=None, log=print, chain=None, fresh=None):
    """Recompute one night from the record. Returns the list of differences, empty if all is right.

    `sources` builds the question and the truth again from the copies of the reports in the record and the public maps,
    `fresh` compares those copies with the public list, `chain` looks up the date of the fingerprint."""
    bad = []
    say = lambda ok, what: (log(("ok    " if ok else "WRONG ") + what), ok or bad.append(what))
    note = record.night(night)
    if not note or not note["valid"]:
        say(False, f"this record has no valid night {night}")
        return bad
    p = record.package(night)
    say(p.sha256() == note["package"], "the package is the one that was announced")
    if sources is not None:
        q = build(night, sources, archive=bool((record.read("start.json") or {}).get("replay")))
        say(q.sha256() == note["package"], "the package follows from the buoy reports and the public maps")
    if fresh is not None:
        try:
            _listed(record, night, p, fresh, say, log)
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
                log(f"-     {key}: no answer in the record because it {told}. Here it took {run.seconds:.1f}")
                continue
            if told:
                say(False, f"{key}: the validator says it gave no valid answer, here it gives one")
                continue
            maps = run.maps
            same = old is not None and np.allclose(maps[:, :, :old.shape[2]], old, atol=1e-2, rtol=1e-3)
            say(same, f"{key}: answers")
            if old is not None and not same:
                log(f"      here they are up to {np.abs(maps[:, :, :old.shape[2], 1:5] - old[..., 1:5]).max():.1f} km away from the record")
        else:
            log(f"-     {key}: its file is not here. Either it is held back, or it left the race long ago and is in the history")
        if key not in note["broken"]:
            say(old is not None and content_hash({"maps": old}) == note["answers"].get(key), f"{key}: answers are the announced ones")
    say(fingerprint(note["package"], note["answers"]) == note["fingerprint"], "the fingerprint")
    if chain is not None and not note.get("on_chain"):
        log("-     no fingerprint of this night was written to the chain, so nothing proves its date")
    elif chain is not None:
        sent = note["on_chain"]
        at = chain.witness(night, note["fingerprint"], sent["hotkey"], sent["extrinsic"]) if sent["ok"] else None
        say(at is not None, "the fingerprint is on the chain")
        if at is not None:
            say(at < midnight(night) + dt.timedelta(hours=HORIZONS[0]), "the fingerprint was on the chain before anybody knew the truth")
    xy = record.truth(night)
    scores = record.read(f"nights/{night}/scores.json")
    if xy is None or not scores:
        log("the truth of this night is not complete yet")
        return bad
    if sources is not None:
        for i, h in enumerate(HORIZONS):
            again, _ = truth(p, h, sources.reports(night + dt.timedelta(hours=h)))
            say(np.array_equal(again, xy[:, i], equal_nan=True), f"the places after {h} hours")
    ours = yardstick(record, night, xy)
    for key in note["answers"]:
        say(abs(grade(record.maps(night, key), xy, ours)["score"] - scores[key]["score"]) < 1e-4, f"{key}: score")
    for row in record.lines("payments.jsonl"):
        if row["nights"] and row["nights"][-1] == str(night):
            again = standing(record, night)["shares"]
            what = "the payment sent" if row.get("ok") and not row.get("rehearsal") else "the shares worked out"
            say(set(again) == set(row["shares"]) and all(abs(again[k] - row["shares"][k]) < 1e-4 for k in again), f"{what} at {row['at']}")
    return bad
