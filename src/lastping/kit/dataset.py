"""Training set: past nights with their answers, in one file.

The same `build` and `truth` that make the real exam make this set. Forecast currents are
marked as missing for old nights, because nobody keeps old forecasts.
"""

import dataclasses
import datetime as dt

import numpy as np

from ..config import DAY_AGO_H, HORIZONS, MIN_TRACK_H
from ..package import build, truth
from ..sources import SourceNotReady

UNITS = {"track": 0.05, "wind": 0.01, "current": 0.001, "satellite": 0.001}     # stored as whole numbers


@dataclasses.dataclass
class Dataset:
    inputs: dict           # same names and shapes as in an exam
    xy: np.ndarray         # [N, 3, 2] km, NaN if unknown
    buoy: np.ndarray       # [N] public buoy number
    night: np.ndarray      # [N] datetime64[D]
    hour: np.ndarray       # [N] start hour of the question: 0 as in the exam, or 6, 12, 18

    def __len__(self):
        return len(self.xy)

    def pick(self, keep):
        return Dataset({k: v[keep] for k, v in self.inputs.items()}, *[
            getattr(self, k)[keep] for k in ("xy", "buoy", "night", "hour")])

    def save(self, path):
        out = {}
        for k, v in self.inputs.items():
            if k.endswith("_ok"):
                out[k] = np.packbits(v.reshape(len(v), -1) > 0, axis=1)
            elif k in UNITS:
                out[k] = np.clip(np.round(v / UNITS[k]), -32767, 32767).astype("i2")
            else:
                out[k] = v.astype("f4")
        with open(path, "wb") as f:
            np.savez_compressed(f, xy=self.xy.astype("f4"), buoy=self.buoy, night=self.night, hour=self.hour, **out)

    @staticmethod
    def load(*paths):
        parts = []
        for path in paths:
            with np.load(path) as z:
                x = {k: z[k] for k in z.files}
            meta = [x.pop(k) for k in ("xy", "buoy", "night", "hour")]
            for k in list(x):
                if k in UNITS:
                    x[k] = x[k].astype("f4") * np.float32(UNITS[k])
                    if k + "_ok" in x:
                        shape = x[k].shape[:2] if k == "track" else x[k].shape[:-1]
                        flat = np.unpackbits(x[k + "_ok"], axis=1)[:, : int(np.prod(shape[1:]))]
                        x[k + "_ok"] = flat.reshape(shape).astype("f4")
            parts.append(Dataset(x, *meta))
        return parts[0] if len(parts) == 1 else _join(parts, [])


def thin(inputs, every):
    """The same questions, asked about trackers that report once in `every` [N] hours: the first report of each stretch stays."""
    ok = inputs["track_ok"] > 0
    stretch = np.floor(np.arange(ok.shape[1]) / np.asarray(every, float)[:, None])
    keep, last = np.zeros_like(ok), np.full(len(ok), -1.0)
    for h in range(ok.shape[1]):
        keep[:, h] = ok[:, h] & (stretch[:, h] > last)
        last = np.where(keep[:, h], stretch[:, h], last)
    a, b = DAY_AGO_H
    enough = keep[:, a:b + 1].any(1) & keep[:, MIN_TRACK_H:].any(1)
    keep = np.where(enough[:, None], keep, ok)
    return {**inputs, "track": inputs["track"] * keep[..., None], "track_ok": keep.astype("f4")}


class _Later:
    """A start at 06, 12 or 18 o'clock may read the reports up to that hour."""

    def __init__(self, sources):
        self.sources = sources

    def __getattr__(self, name):
        return getattr(self.sources, name)

    def track_reports(self, night):
        return self.sources.track_reports(night + dt.timedelta(days=1), days=7)


def make(nights, sources, hours=(0,), log=lambda line: None):
    """Questions and answers for past nights. Nights with a missing map are left out and named. `log` hears of every night: each takes minutes of downloading."""
    parts, missing = [], []
    for night in nights:
        for hour in hours:
            try:
                p = build(night, _Later(sources) if hour else sources, max_age=3, hour=hour, archive=True)
                days = [night + dt.timedelta(days=k) for k in range(1, HORIZONS[-1] // 24 + (2 if hour else 1))]
                xy = np.full((len(p), len(HORIZONS), 2), np.nan, "f4")
                for i, h in enumerate(HORIZONS):
                    for day in days[i:i + (2 if hour else 1)]:
                        try:
                            xy_i, _ = truth(p, h, sources.reports(day), hour)
                        except SourceNotReady:
                            continue
                        xy[:, i] = np.where(np.isnan(xy[:, i]), xy_i, xy[:, i])
            except SourceNotReady as e:
                missing.append((night, hour, str(e)))
                continue
            parts.append(_part(p, xy, night, hour))
            log(f"{night} {hour:02d}:00: {len(p)} questions")
    return _join(parts, missing), missing


def from_record(nights, record):
    """The finished nights of a public record: the exam of yesterday is a lesson for tomorrow."""
    parts, missing, there = [], [], set(record.nights())
    for night in nights:
        xy = record.truth(night) if night in there else None
        if xy is None:
            missing.append((night, 0, "not finished, or not in this record"))
        else:
            parts.append(_part(record.package(night), xy.astype("f4"), night, 0))
    return _join(parts, missing), missing


def _part(p, xy, night, hour):
    n = len(p)
    return Dataset(p.inputs, xy, p.code, np.full(n, np.datetime64(night)), np.full(n, hour, "i1"))


def _join(parts, missing):
    if not parts:
        raise SourceNotReady(f"no complete night, first problem: {missing[:1]}")
    return Dataset({k: np.concatenate([p.inputs[k] for p in parts]) for k in parts[0].inputs},
                   *[np.concatenate([getattr(p, f) for p in parts]) for f in ("xy", "buoy", "night", "hour")])
