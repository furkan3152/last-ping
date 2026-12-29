"""The public record: a folder that holds everything needed to recompute every payment.

    entries.json              every lock, as first seen
    files/<sha256>.onnx       every locked file, as first downloaded
    raw/                      source data that its owners delete after some days, here for 16 days, then in the history
    nights/<date>/            package.npz, maps/<entry>.npz, truth-24/48/72.npz, night.json, scores.json
    payments.jsonl            one line for every time weights were sent to the chain
    index.json                summary, read by the site
    watch/, status.svg        the maps of buoys adrift for other software, and a small picture of how the nights stand
"""

import datetime as dt
import fnmatch
import http.client
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, BinaryIO

import numpy as np

from .config import HORIZONS, KEEP_DAYS
from .geo import content_hash
from .line import Entry, Scores
from .package import Package
from .sources import AGENT, whole

Folder = str | os.PathLike          # plain text or a pathlib.Path


def _replace(path: pathlib.Path, write: Callable[[BinaryIO], object]) -> None:
    """Never leave half a file: a job can be killed at any moment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    with open(tmp, "wb") as f:
        write(f)
    os.replace(tmp, path)


def _object(text: str) -> dict | None:
    """One line of a list in the record. None if it is no object, for the record may come from a stranger."""
    try:
        row = json.loads(text)
    except ValueError:
        return None
    return row if isinstance(row, dict) else None


class Record:
    def __init__(self, root: Folder) -> None:
        self.root = pathlib.Path(root)

    def has(self, name: str) -> bool:
        return (self.root / name).exists()

    # --- plain files -----------------------------------------------------------------
    def read(self, name: str, default: Any = None) -> Any:
        return json.loads((self.root / name).read_text()) if self.has(name) else default

    def write(self, name: str, value: Any) -> None:
        # no browser reads NaN
        body = json.dumps(value, indent=1, sort_keys=True, default=str, allow_nan=False).encode() + b"\n"
        _replace(self.root / name, lambda f: f.write(body))

    def append(self, name: str, value: dict) -> None:
        line = json.dumps(value, sort_keys=True, default=str, allow_nan=False) + "\n"
        with open(self.root / name, "a") as f:
            f.write(line)

    def lines(self, name: str) -> list[dict]:
        rows = [_object(x) for x in (self.root / name).read_text().splitlines()] if self.has(name) else []
        if None in rows:
            raise ValueError(f"line {rows.index(None) + 1} of {name} cannot be read")
        return rows

    def body(self, name: str) -> bytes:
        if not self.has(name):
            raise FileNotFoundError(name)
        return (self.root / name).read_bytes()

    def save_bytes(self, name: str, body: bytes) -> None:
        _replace(self.root / name, lambda f: f.write(body))

    def save_arrays(self, name: str, **arrays: Any) -> None:
        _replace(self.root / name, lambda f: np.savez_compressed(f, **arrays))

    def arrays(self, name: str) -> dict[str, np.ndarray]:
        if not self.has(name):
            raise FileNotFoundError(name)
        with np.load(self.root / name) as z:
            return {k: z[k] for k in z.files}

    def tidy(self, now: dt.datetime) -> None:
        """The page can hold 1 GB. Old source data, old world maps and files out of the race leave the folder, not the
        history."""
        oldest = f"{now - dt.timedelta(days=KEEP_DAYS):%Y%m%d}"
        for path in [*self.root.glob("raw/*/*"), *self.root.glob("nights/*/world.bin")]:
            day = path.parent.name if path.name == "world.bin" else path.name
            if day.replace("-", "")[:8] < oldest:
                path.unlink()
        for sha in self.leaving(now, self.read("line.json", {"verdicts": {}})["verdicts"]):
            self.file(sha).unlink(missing_ok=True)

    def leaving(self, now: dt.datetime, verdicts: dict[str, dict]) -> set[str]:
        """The files that nobody can win with any more, and that have been out of the race long enough for everybody to
        look at them."""
        oldest, gone, needed = f"{now - dt.timedelta(days=KEEP_DAYS):%Y%m%d}", set(), set()
        for e in self.entries():
            v = verdicts.get(e["key"], {"status": "new"})
            nights = [n for n in (*v.get("days", ()), v.get("silent")) if n]           # with and without an answer
            last = (max(nights).replace("-", "") if nights
                    else f"{dt.datetime.fromtimestamp(e['locked_at'], dt.timezone.utc):%Y%m%d}")
            (gone if v["status"] == "failed" and last < oldest else needed).add(e["sha256"])
        return gone - needed

    # --- entries -----------------------------------------------------------------------
    def entries(self) -> list[dict]:
        return self.read("entries.json", [])

    def locks(self, before: float = float("inf")) -> list[Entry]:
        """Every lock as the pay rule sees it, or those from before a moment."""
        return [Entry(e["key"], e["hotkey"], e["locked_at"], e["block"], e["index"], e.get("base", False),
                      e["status"] == "ok")
                for e in self.entries() if e["locked_at"] < before]

    def unfinished(self, before: dt.date = dt.date.max) -> list[dt.date]:
        """The nights that still wait for their truth."""
        return [n for n in self.nights() if n < before and (self.night(n) or {}).get("valid")
                and not self.has(f"nights/{n}/scores.json")]

    def file(self, sha256: str) -> pathlib.Path:
        self.has(f"files/{sha256}.onnx")
        return self.root / "files" / f"{sha256}.onnx"

    def keep_file(self, sha256: str, body: bytes) -> None:
        _replace(self.file(sha256), lambda f: f.write(body))

    # --- nights -----------------------------------------------------------------------
    def nights(self) -> list[dt.date]:
        folder = self.root / "nights"
        return sorted(dt.date.fromisoformat(p.name) for p in folder.iterdir()) if folder.exists() else []

    def night(self, night: dt.date) -> dict | None:
        return self.read(f"nights/{night}/night.json")

    def package(self, night: dt.date) -> Package:
        name = f"nights/{night}/package.npz"
        if not self.has(name):
            raise FileNotFoundError(name)
        return Package.load(self.root / name)

    def maps(self, night: dt.date, key: str) -> np.ndarray | None:
        path = f"nights/{night}/maps/{key}.npz"
        return self.arrays(path)["maps"] if self.has(path) else None

    def seconds(self, night: dt.date, key: str) -> float:
        """How long the validator's machine worked on the answers of one file."""
        return float(self.arrays(f"nights/{night}/maps/{key}.npz").get("seconds", "nan"))

    def truth(self, night: dt.date) -> np.ndarray | None:
        """Places at all three horizons, or None while one is still unknown."""
        parts = [f"nights/{night}/truth-{h}.npz" for h in HORIZONS]
        if not all(self.has(p) for p in parts):
            return None
        return np.stack([self.arrays(p)["xy"] for p in parts], 1)

    def scores(self) -> Scores:
        """{night: {entry: mean loss}} for all finished nights."""
        out = {}
        for n in self.nights():
            s = self.read(f"nights/{n}/scores.json")
            if s:
                out[n] = {k: v["score"] for k, v in s.items()}
        return out


class Mirror(Record):
    """A published record, copied file by file into a folder as it is needed. It changes every day, and it may belong to
    a stranger."""

    CHANGES = ("index.json", "entries.json", "payments.jsonl", "line.json", "start.json", "status.svg", "index.txt")
    CHANGES_TILL_THE_END = ("night.json", "view.json")                 # of its night
    # a buoy adrift can mark an old map whenever it is heard again
    CHANGES_EVEN_LATER = ("adrift/*", "watch/*", "nights/*/adrift.json")
    NAME = re.compile(r"[\w.-]+(/[\w.-]+)*")

    def __init__(self, url: str, folder: Folder, seconds: float = 3600, most: int = 1 << 28) -> None:
        """`seconds` and `most` bytes are the limits of one file."""
        super().__init__(folder)
        self.url, self.longest, self.most, self.failed, self.moment = url.rstrip("/"), seconds, most, {}, int(time.time())
        unfinished = [n for n in self.root.glob("nights/*") if not (n / "scores.json").exists()]
        later = [p for names in self.CHANGES_EVEN_LATER for p in self.root.glob(names) if p.is_file()]
        for path in [*(self.root / name for name in self.CHANGES),
                     *(n / name for n in unfinished for name in self.CHANGES_TILL_THE_END), *later]:
            path.unlink(missing_ok=True)

    def has(self, name: str) -> bool:
        if not self.NAME.fullmatch(name) or ".." in name.split("/"):
            raise ValueError(f"no name of a file in a record: {name[:100]!r}")
        path = self.root / name
        if path.exists():
            return True
        if name not in self.failed:
            old = (name.endswith((*self.CHANGES, *self.CHANGES_TILL_THE_END))
                   or any(fnmatch.fnmatch(name, n) for n in self.CHANGES_EVEN_LATER))
            # a server may go on showing the last one for some minutes
            request = urllib.request.Request(f"{self.url}/{name}" + f"?{self.moment}" * old, headers=AGENT)
            try:
                with urllib.request.urlopen(request, timeout=min(60, self.longest)) as r:
                    body = whole(r, self.longest, self.most)
                _replace(path, lambda f: f.write(body))
                return True
            except (OSError, http.client.HTTPException) as e:
                self.failed[name] = e
        why = self.failed[name]
        if getattr(why, "code", None) == 404:
            return False
        raise OSError(f"{name} of {self.url} cannot be read: {type(why).__name__}: {why}")

    def nights(self) -> list[dt.date]:
        return sorted(dt.date.fromisoformat(n["night"]) for n in (self.read("index.json") or {"nights": []})["nights"])


def open_record(where: Folder, cache: Folder | None = None, **limits: int) -> Record:
    """A folder, or the web address of a published record."""
    if not str(where).startswith(("https://", "http://")):
        return Record(where)
    name = str(where).split("://")[1].strip("/").replace("/", "_").replace(":", "_")
    return Mirror(str(where), pathlib.Path(cache or pathlib.Path.home() / ".cache" / "lastping") / name, **limits)


def fingerprint(package_sha256: str, answers: dict[str, str]) -> str:
    """One hash for a night's question and all answers, written to the chain before the truth is known."""
    keys = sorted(answers)
    return content_hash({"package": np.array([package_sha256]), "keys": np.array(keys),
                         "answers": np.array([answers[k] for k in keys])})
