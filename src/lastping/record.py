"""The public record: a folder that holds everything needed to recompute every payment.

    entries.json              every lock, as first seen
    files/<sha256>.onnx       every locked file, as first downloaded
    raw/reports, raw/current  source data that its owner deletes after some days
    nights/<date>/            package.npz, maps/<entry>.npz, truth-24/48/72.npz, night.json, scores.json
    payments.jsonl            one line for every time weights were sent to the chain
    index.json                summary, read by the site
"""

import datetime as dt
import json
import os
import pathlib

import numpy as np

from .config import HORIZONS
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

    # --- plain files -----------------------------------------------------------------
    def read(self, name, default=None):
        path = self.root / name
        return json.loads(path.read_text()) if path.exists() else default

    def write(self, name, value):
        body = json.dumps(value, indent=1, sort_keys=True, default=str).encode() + b"\n"
        _replace(self.root / name, lambda f: f.write(body))

    def append(self, name, value):
        with open(self.root / name, "a") as f:
            f.write(json.dumps(value, sort_keys=True, default=str) + "\n")

    def lines(self, name):
        path = self.root / name
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def save_arrays(self, name, **arrays):
        _replace(self.root / name, lambda f: np.savez_compressed(f, **arrays))

    def arrays(self, name):
        with np.load(self.root / name) as z:
            return {k: z[k] for k in z.files}

    # --- entries -----------------------------------------------------------------------
    def entries(self):
        return self.read("entries.json", [])

    def on_the_line(self):
        """Entries whose file was downloaded and fits its lock."""
        return [Entry(e["key"], e["hotkey"], e["locked_at"], e["block"], e["index"], e.get("base", False))
                for e in self.entries() if e["status"] == "ok"]

    def file(self, sha256):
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
        return Package.load(self.root / f"nights/{night}/package.npz")

    def maps(self, night, key):
        path = f"nights/{night}/maps/{key}.npz"
        return self.arrays(path)["maps"] if (self.root / path).exists() else None

    def truth(self, night):
        """Places at all three horizons, or None while one is still unknown."""
        parts = [f"nights/{night}/truth-{h}.npz" for h in HORIZONS]
        if not all((self.root / p).exists() for p in parts):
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


def fingerprint(package_sha256, answers):
    """One hash for a night's question and all answers, written to the chain before the truth is known."""
    keys = sorted(answers)
    return content_hash({"package": np.array([package_sha256]), "keys": np.array(keys),
                         "answers": np.array([answers[k] for k in keys])})
