"""Who votes in this subnet, and whose answers stand behind each vote.

Every night a validator writes a fingerprint of all answers to the chain, hours before the sea tells the truth, and seals it to its own key.
So the chain itself shows who had answers at that time, and who has copied the fingerprint of somebody else along with the vote. It shows no
more than that: our answers are public on the same morning, and whoever takes them from there can seal them too. Nobody is paid or punished
because of this table, it is there for people to read."""

import datetime as dt
import re

from .config import DOWNLOAD_SECONDS, LOCK_PREFIX
from .locks import mark
from .record import open_record

SEALED = re.compile(re.escape(LOCK_PREFIX) + r":(\d{4}-\d\d-\d\d):[0-9a-f]{64}")


def board(chain, record):
    """The table for the page. Everything in it is read after one block, so anybody can ask the chain for the same later."""
    block, labels = chain.block(), record.read("labels.json", {})
    elsewhere = {hotkey: open_record(x["record"], seconds=DOWNLOAD_SECONDS, most=1 << 20) for hotkey, x in labels.items() if x.get("record")}
    return {"block": block, "rows": [{**row, "label": labels.get(row["hotkey"], {})} for row in look(chain, record, elsewhere, block)]}


def look(chain, record, elsewhere=None, block=None):
    """One row for each validator that has voted, the largest stake first. `elsewhere` holds the records of those who keep their own.

    `work` says whose answers its newest fingerprint seals: those of "this record", of its "own record", "unknown" ones, or "none" at all.
    "copied" is a fingerprint that fits only the key of another validator, "unread" one of a record that could not be read just now."""
    names = {uid: hotkey for hotkey, uid in chain.uids(block).items()}
    texts = {uid: chain.fingerprint(names[uid], block=block) or "" for uid, votes in chain.weights(block).items() if votes and uid in names}
    found = {uid: _whose(names[uid], text, record, (elsewhere or {}).get(names[uid])) for uid, text in texts.items()}
    voices, rows = chain.voices(block), []
    whole = sum(stake for stake, _, _ in voices.values()) or 1
    for uid, text in texts.items():
        night, work = found[uid]
        first = next((u for u, x in texts.items() if x == text and found[u][1] in ("this record", "own record")), None) if work == "unknown" else None
        stake, trust, last = voices[uid]
        rows.append({"uid": uid, "hotkey": names[uid], "stake": stake / whole, "trust": trust, "voted_at": f"{chain.time_of(last):%Y-%m-%dT%H:%M:%SZ}",
                     "night": night, "work": work if first is None else "copied", "copied_from": first})
    return sorted(rows, key=lambda r: (-r["stake"], r["uid"]))


def _whose(hotkey, text, record, own):
    """(night, whose answers) of a fingerprint."""
    match = SEALED.fullmatch(text)
    try:
        night = dt.date.fromisoformat(match[1])
    except (TypeError, ValueError):
        return None, "none"
    for source, name in ((record, "this record"), (own, "own record")):
        try:
            value = source and (source.night(night) or {}).get("fingerprint")
        except Exception:                                              # it may belong to a stranger, and its server may be down
            return str(night), "unread"
        if value and text == mark(night, hotkey, value):
            return str(night), name
    return str(night), "unknown"
