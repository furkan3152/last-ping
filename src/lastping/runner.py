"""Ask one locked file all questions of a night, safely."""

import dataclasses
import importlib.metadata
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from .config import COMPONENTS, FIELDS, HORIZONS, MAX_FILE_BYTES, MAX_MEMORY_BYTES, MAX_UNANSWERED

SANDBOX = pathlib.Path(__file__).with_name("sandbox.py")
ABILITIES = "AVX2", "FMA3", "AVX512F", "AVX512VNNI", "AVX512FP16", "ASIMDDP", "SVE"      # of a processor, by which a runtime chooses its arithmetic
MAX_CENTRE_KM = 20000.0
PATIENCE = 60.0               # seconds on a machine that only wants to see the answers
AT_LEAST = 0.1                # seconds: some clocks count in steps of a 64th of a second, so the pace of shorter runs says nothing


class BadModel(RuntimeError):
    """The file breaks a rule. The text says which one."""


class TooSlow(BadModel):
    """Perhaps only because the machine was busy."""


def clean(text, most=200):
    """Words that came from outside, as one line of plain letters. They end in logs and reports, where other marks could look like ours."""
    return " ".join("".join(c if " " <= c <= "~" and c != "`" else " " for c in str(text)).split())[:most]


def machine():
    """What can change the last digits of an answer: the system, the processor and the program that runs the files."""
    try:
        from numpy._core._multiarray_umath import __cpu_features__ as can
    except ImportError:                                                 # numpy 1
        from numpy.core._multiarray_umath import __cpu_features__ as can
    return " ".join([platform.system(), platform.machine(), *(x for x in ABILITIES if can.get(x))]) + f", onnxruntime {importlib.metadata.version('onnxruntime')}"


@dataclasses.dataclass(frozen=True)
class Run:
    maps: np.ndarray          # [N, 3, 5, 6], all weights zero where the file gave no valid map
    seconds: float
    memory_mb: float
    onnxruntime: str
    unanswered: int = 0


def _start(folder, *args):
    """The child gets an empty folder, an empty environment and nothing else."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(folder), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    try:
        return subprocess.run([sys.executable, "-I", *args], cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=180)
    except subprocess.TimeoutExpired:
        raise BadModel("did not finish within three minutes") from None


def pace(path, yardstick, inputs):
    """How many times as long as the yardstick a file takes on this machine, one right after the other. And its answers."""
    ours = predict(yardstick, inputs).seconds
    run = predict(path, inputs)
    return run.seconds / max(ours, AT_LEAST), run


def predict(path, inputs, seconds=PATIENCE):
    """Maps for all cases. Raises BadModel if the file breaks any rule."""
    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise BadModel(f"the file is larger than {MAX_FILE_BYTES >> 20} MB")
    n = len(inputs["place"])
    size = n * len(HORIZONS) * COMPONENTS * FIELDS * 4
    limits = {"seconds": seconds, "cpu": int(seconds) + 2, "memory": MAX_MEMORY_BYTES * 5 // 4,          # beyond the rule by what a program itself takes
              "output": size + 4096, "ellipses": COMPONENTS}
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        shutil.copyfile(path, folder / "model.onnx")
        np.savez(folder / "inputs.npz", **inputs)
        done = _start(folder, str(SANDBOX), "model.onnx", "inputs.npz", "answer.bin", json.dumps(limits))
        answer = folder / "answer.bin"
        head, _, body = answer.read_bytes().partition(b"\n") if answer.exists() else (b"", b"", b"")
    try:
        head = json.loads(head)
    except ValueError:
        head = {}
    if done.returncode in (-24, -9) or head.get("slow"):
        raise TooSlow(f"needs more than {seconds:g} seconds")
    if "bad" in head:
        raise BadModel(clean(head["bad"], 400))
    if done.returncode or len(body) != size:
        raise BadModel(f"crashed (code {done.returncode}), often a sign of too much memory")
    if head["memory"] > MAX_MEMORY_BYTES:
        raise BadModel(f"needs more memory than allowed ({head['memory'] / 2 ** 20:.0f} MB)")
    maps, unanswered = _valid(np.frombuffer(body, "<f4").reshape(n, len(HORIZONS), COMPONENTS, FIELDS).copy())
    return Run(maps, head["seconds"], head["memory"] / 2 ** 20, head["onnxruntime"], unanswered)


def _valid(m):
    """One strange question must not sink a file: an invalid map counts as no answer. Many of them do."""
    w, used = m[..., 0], m[..., 0] > 0
    with np.errstate(invalid="ignore"):
        wrong = {
            "a map holds a value that is not a number": ~np.isfinite(m).all((-1, -2)),
            "the weights of a map must be positive and sum to 1": (w < 0).any(-1) | (np.abs(w.sum(-1) - 1) > 1e-3),
            "a map has an ellipse with an impossible place or size":
                (used & ((m[..., 3:5] <= 0).any(-1) | (np.abs(m[..., 1:5]) > MAX_CENTRE_KM).any(-1))).any(-1)}
    bad = np.any(list(wrong.values()), 0)
    if bad.mean() > MAX_UNANSWERED:
        raise BadModel(max(wrong, key=lambda k: wrong[k].sum()))
    m[bad] = [0, 0, 0, 1, 1, 0]
    return m, int(bad.sum())
