"""Runs one model file. Started by runner.py as a separate process.

The file is treated as hostile: before a single byte of it is parsed, this process gives up
root (if it had it) and the right to open any file, socket or pipe. All it can do afterwards
is compute and write its answer into a file that is already open.
"""

import json
import os
import sys
import time

try:
    import resource
except ImportError:            # Windows: fine for testing your own file, not for a validator
    resource = None

import numpy as np
import onnx
import onnxruntime as ort


def lock(limits):
    if resource is None:
        return
    now = resource.getrusage(resource.RUSAGE_SELF)
    spent = int(now.ru_utime + now.ru_stime)
    resource.setrlimit(resource.RLIMIT_CPU, (spent + limits["cpu"], spent + limits["cpu"] + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["output"], limits["output"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if sys.platform == "linux":
        with open("/proc/self/statm") as f:
            space = int(f.read().split()[0]) * resource.getpagesize() + limits["memory"]
        resource.setrlimit(resource.RLIMIT_AS, (space, space))
    resource.setrlimit(resource.RLIMIT_NOFILE, (0, 0))
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)


class Refused(Exception):
    pass


class Slow(Refused):
    pass


RANDOM = {"RandomNormal", "RandomNormalLike", "RandomUniform", "RandomUniformLike", "Multinomial", "Bernoulli"}


def check(model, known):
    """Names of the inputs the file wants. Raises Refused if it is not plain, self-contained ONNX."""
    def inside(*tensors):
        if any(t.data_location == onnx.TensorProto.EXTERNAL or t.external_data for t in tensors):
            raise Refused("weights kept outside the file")

    def walk(graph):
        inside(*graph.initializer, *[t for s in graph.sparse_initializer for t in (s.values, s.indices)])
        for node in graph.node:
            if node.domain not in ("", "ai.onnx"):
                raise Refused(f"operator {node.domain}.{node.op_type} is not a standard operator")
            if node.op_type in RANDOM or (node.op_type == "Dropout" and any(node.input[2:])):
                raise Refused(f"operator {node.op_type} draws random numbers, but a file must always give the same answer")
            for a in node.attribute:
                inside(a.t, *a.tensors)
                for g in [a.g, *a.graphs]:
                    walk(g)

    walk(model.graph)
    if model.functions:
        raise Refused("operator functions are not standard operators")
    own = {t.name for t in model.graph.initializer}
    names = [i.name for i in model.graph.input if i.name not in own]
    for name in names:
        if name not in known:
            raise Refused(f"unknown input {name}")
    if [o.name for o in model.graph.output] != ["maps"]:
        raise Refused("the only output must be called maps")
    return names


def ready(blob, options):
    """ONNX Runtime rewrites a file before it runs it, and one of these rewrites spoils some sound files. So one that does not open gets a second try with the simple rewrites only."""
    try:
        return ort.InferenceSession(blob, options, providers=["CPUExecutionProvider"])
    except Exception as e:
        first = e
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    try:
        return ort.InferenceSession(blob, options, providers=["CPUExecutionProvider"])
    except Exception:
        raise Refused(f"onnxruntime {ort.__version__} cannot open it: {first}") from None


def answer_all(blob, inputs, limits):
    start = time.process_time()
    names = check(onnx.load_model_from_string(blob), inputs)
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ready(blob, options)
    n = len(inputs["place"])
    maps = np.zeros((n, 3, limits["ellipses"], 6), "f4")
    for i in range(n):                                  # one question at a time, like in real life
        out = session.run(["maps"], {k: inputs[k][i:i + 1] for k in names})[0]
        if out.ndim != 4 or out.shape[:2] != (1, 3) or out.shape[2] > maps.shape[2] or out.shape[3] != 6:
            raise Refused(f"maps has the wrong shape {out.shape}")
        maps[i, :, :out.shape[2]] = out[0]
        if time.process_time() - start > limits["seconds"]:
            raise Slow("needs more time than allowed")
    return maps, time.process_time() - start


def peak_memory(status):
    if status:
        status.seek(0)
        return next(int(x.split()[1]) * 1024 for x in status if x.startswith("VmHWM"))
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else 0


def main(model_path, input_path, output_path, limits):
    limits = json.loads(limits)
    with open(model_path, "rb") as f:
        blob = f.read()
    with np.load(input_path) as z:
        inputs = {k: z[k] for k in z.files}
    ort.set_default_logger_severity(4)
    status = open("/proc/self/status") if sys.platform == "linux" else None      # read again at the end
    with open(output_path, "wb", buffering=0) as answer:
        lock(limits)
        try:
            maps, seconds = answer_all(blob, inputs, limits)
            head = {"seconds": round(seconds, 3), "memory": peak_memory(status), "onnxruntime": ort.__version__}
            body = maps.astype("<f4").tobytes()
        except BaseException as e:
            text = str(e) if isinstance(e, Refused) else f"{type(e).__name__}: {e}"
            if isinstance(e, MemoryError) or "alloc" in text.lower():
                text = "needs more memory than allowed"
            if len(text) > 400:                             # the useful part of a long message is often its end
                text = f"{text[:150]} ... {text[-250:]}"
            head, body = {"bad": text, "slow": isinstance(e, Slow)}, b""
        for part in (json.dumps(head).encode() + b"\n", body):
            while part:
                part = part[answer.write(part):]
        os._exit(0)


if __name__ == "__main__":
    main(*sys.argv[1:5])
