"""Ask one locked file all questions of a night, safely."""

import dataclasses
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from .config import COMPONENTS, FIELDS, HORIZONS, MAX_FILE_BYTES, MAX_MEMORY_BYTES, MAX_SECONDS

SANDBOX = pathlib.Path(__file__).with_name("sandbox.py")
MAX_CENTRE_KM = 20000.0


class BadModel(Exception):
    """The file breaks a rule. The text says which one."""


@dataclasses.dataclass(frozen=True)
class Run:
    maps: np.ndarray          # [N, 3, 5, 6]
    seconds: float
    memory_mb: float
    onnxruntime: str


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


def predict(path, inputs):
    """Maps for all cases. Raises BadModel if the file breaks any rule."""
    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise BadModel("the file is larger than 10 MB")
    n = len(inputs["place"])
    size = n * len(HORIZONS) * COMPONENTS * FIELDS * 4
    limits = {"seconds": MAX_SECONDS, "cpu": int(MAX_SECONDS) + 2, "memory": 2 * MAX_MEMORY_BYTES,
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
    if "bad" in head:
        raise BadModel(head["bad"])
    if done.returncode in (-24, -9):
        raise BadModel(f"needs more than {MAX_SECONDS:g} seconds")
    if done.returncode or len(body) != size:
        raise BadModel(f"crashed (code {done.returncode}), often a sign of too much memory")
    if head["memory"] > MAX_MEMORY_BYTES:
        raise BadModel(f"needs more memory than allowed ({head['memory'] / 2 ** 20:.0f} MB)")
    maps = np.frombuffer(body, "<f4").reshape(n, len(HORIZONS), COMPONENTS, FIELDS)
    _check_maps(maps)
    return Run(maps, head["seconds"], head["memory"] / 2 ** 20, head["onnxruntime"])


def _check_maps(m):
    w = m[..., 0]
    if not np.isfinite(m).all():
        raise BadModel("a map holds a value that is not a number")
    if (w < 0).any() or np.abs(w.sum(-1) - 1).max() > 1e-3:
        raise BadModel("the weights of a map must be positive and sum to 1")
    used = w > 0
    if (m[..., 3:5][used] <= 0).any() or np.abs(m[..., 1:5][used]).max() > MAX_CENTRE_KM:
        raise BadModel("a map has an ellipse with an impossible place or size")
