"""The public record: a folder that holds everything needed to recompute every payment.

    entries.json              every lock, as first seen
    files/<sha256>.onnx       every locked file, as first downloaded
    raw/                      source data that its owners delete after some days, here for 16 days, then in the history
    nights/<date>/            package.npz, maps/<entry>.npz, truth-24/48/72.npz, night.json, scores.json
    payments.jsonl            one line for every time weights were sent to the chain
    index.json                summary, read by the site
"""

import datetime as dt
import json
import os
import pathlib
import urllib.error
import urllib.request

import numpy as np

from .config import HORIZONS, KEEP_DAYS
from .geo import content_hash
from .line import Entry
from .package import Package


def _replace(path, write):
    """Never leave half a file: a job can be killed at any moment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    with open(tmp, "wb") as f:
        write(f)
    os.replace(tmp, path)


class Record:
    def __init__(self, root):
        self.root = pathlib.Path(root)

    def has(self, name):
        return (self.root / name).exists()

    # --- plain files -----------------------------------------------------------------
    def read(self, name, default=None):
        return json.loads((self.root / name).read_text()) if self.has(name) else default

    def write(self, name, value):
        body = json.dumps(value, indent=1, sort_keys=True, default=str, allow_nan=False).encode() + b"\n"      # no browser reads NaN
        _replace(self.root / name, lambda f: f.write(body))

    def append(self, name, value):
        line = json.dumps(value, sort_keys=True, default=str, allow_nan=False) + "\n"
        with open(self.root / name, "a") as f:
            f.write(line)

    def lines(self, name):
        return [json.loads(x) for x in (self.root / name).read_text().splitlines()] if self.has(name) else []

    def body(self, name):
        if not self.has(name):
            raise FileNotFoundError(name)
        return (self.root / name).read_bytes()

    def save_bytes(self, name, body):
        _replace(self.root / name, lambda f: f.write(body))

    def save_arrays(self, name, **arrays):
        _replace(self.root / name, lambda f: np.savez_compressed(f, **arrays))

    def arrays(self, name):
        if not self.has(name):
            raise FileNotFoundError(name)
        with np.load(self.root / name) as z:
            return {k: z[k] for k in z.files}

    def tidy(self, now):
        """The page can hold 1 GB. Old source data, old world maps and files out of the race leave the folder, not the history."""
        oldest = f"{now - dt.timedelta(days=KEEP_DAYS):%Y%m%d}"
        for path in [*self.root.glob("raw/*/*"), *self.root.glob("nights/*/world.bin")]:
            day = path.parent.name if path.name == "world.bin" else path.name
            if day.replace("-", "")[:8] < oldest:
                path.unlink()
        verdicts, gone, needed = self.read("line.json", {"verdicts": {}})["verdicts"], set(), set()
        for e in self.entries():
            v = verdicts.get(e["key"], {"status": "new"})
            last = v["days"][-1].replace("-", "") if v.get("days") else f"{dt.datetime.fromtimestamp(e['locked_at'], dt.timezone.utc):%Y%m%d}"
            (gone if v["status"] == "failed" and last < oldest else needed).add(e["sha256"])
        for sha in gone - needed:
            self.file(sha).unlink(missing_ok=True)

    # --- entries -----------------------------------------------------------------------
    def entries(self):
        return self.read("entries.json", [])

    def on_the_line(self):
        """Entries whose file was downloaded and fits its lock."""
        return [Entry(e["key"], e["hotkey"], e["locked_at"], e["block"], e["index"], e.get("base", False))
                for e in self.entries() if e["status"] == "ok"]

    def file(self, sha256):
        self.has(f"files/{sha256}.onnx")
        return self.root / "files" / f"{sha256}.onnx"

    def keep_file(self, sha256, body):
        _replace(self.file(sha256), lambda f: f.write(body))

    # --- nights -----------------------------------------------------------------------
    def nights(self):
        folder = self.root / "nights"
        return sorted(dt.date.fromisoformat(p.name) for p in folder.iterdir()) if folder.exists() else []

    def night(self, night):
        return self.read(f"nights/{night}/night.json")

    def package(self, night):
        name = f"nights/{night}/package.npz"
        if not self.has(name):
            raise FileNotFoundError(name)
        return Package.load(self.root / name)

    def maps(self, night, key):
        path = f"nights/{night}/maps/{key}.npz"
        return self.arrays(path)["maps"] if self.has(path) else None

    def seconds(self, night, key):
        """How long the validator's machine worked on the answers of one file."""
        return float(self.arrays(f"nights/{night}/maps/{key}.npz").get("seconds", "nan"))

    def truth(self, night):
        """Places at all three horizons, or None while one is still unknown."""
        parts = [f"nights/{night}/truth-{h}.npz" for h in HORIZONS]
        if not all(self.has(p) for p in parts):
            return None
        return np.stack([self.arrays(p)["xy"] for p in parts], 1)

    def scores(self):
        """{night: {entry: mean loss}} for all finished nights."""
        out = {}
        for n in self.nights():
            s = self.read(f"nights/{n}/scores.json")
            if s:
                out[n] = {k: v["score"] for k, v in s.items()}
        return out


class Mirror(Record):
    """A published record, copied file by file into a folder as it is needed."""

    FRESH = ("index.json", "entries.json", "payments.jsonl", "line.json", "start.json")

    def __init__(self, url, folder):
        super().__init__(folder)
        self.url, self.missing = url.rstrip("/"), set()
        for name in self.FRESH:
            (self.root / name).unlink(missing_ok=True)

    def has(self, name):
        path = self.root / name
        if path.exists():
            return True
        if name in self.missing:
            return False
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{self.url}/{name}", headers={"User-Agent": "lastping"}),
                                        timeout=60) as r:
                body = r.read()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            self.missing.add(name)
            return False
        _replace(path, lambda f: f.write(body))
        return True

    def nights(self):
        return [dt.date.fromisoformat(n["night"]) for n in (self.read("index.json") or {"nights": []})["nights"]]


def open_record(where, cache=None):
    """A folder, or the web address of a published record."""
    if not str(where).startswith(("https://", "http://")):
        return Record(where)
    name = str(where).split("://")[1].strip("/").replace("/", "_").replace(":", "_")
    return Mirror(str(where), pathlib.Path(cache or pathlib.Path.home() / ".cache" / "lastping") / name)


def fingerprint(package_sha256, answers):
    """One hash for a night's question and all answers, written to the chain before the truth is known."""
    keys = sorted(answers)
    return content_hash({"package": np.array([package_sha256]), "keys": np.array(keys),
                         "answers": np.array([answers[k] for k in keys])})
