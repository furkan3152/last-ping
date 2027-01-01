import sys

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper, numpy_helper

from lastping import runner
from lastping.runner import BadModel, predict

N = 40
needs_limits = pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such limits, a validator runs on Linux")
only_linux = pytest.mark.skipif(sys.platform != "linux", reason="only Linux limits the memory beforehand, a validator runs on Linux")


def package(n=N):
    r = np.random.default_rng(0)
    shapes = {"track": (121, 2), "track_ok": (121,), "wind": (33, 2), "current": (4, 5, 5, 2), "current_ok": (4, 5, 5),
              "satellite": (5, 5, 2), "satellite_ok": (5, 5), "place": (3,)}
    return {k: r.normal(size=(n,) + s).astype("f4") for k, s in shapes.items()}


def model(path, nodes, constants=(), inputs=("place",), opset=17, domains=(), out=(1, 3, 1, 6)):
    x = package(1)
    graph = helper.make_graph(
        list(nodes), "g", [helper.make_tensor_value_info(k, TensorProto.FLOAT, x.get(k, x["place"]).shape) for k in inputs],
        [helper.make_tensor_value_info("maps", TensorProto.FLOAT, out)],
        [numpy_helper.from_array(np.asarray(v), k) for k, v in constants])
    m = helper.make_model(graph, opset_imports=[helper.make_opsetid("", opset), *domains])
    m.ir_version = 8
    onnx.save(m, path)
    return path


def simple(path, row=(1, 0, 0, 5, 5, 0), extra=(), k=1, **kw):
    """Every case gets the same map, moved east by its latitude."""
    base = np.tile(np.array(row, "f4"), (1, 3, k, 1))
    base[..., 0] /= k
    pick = np.zeros((3, 6), "f4")
    pick[0, 1] = 1
    nodes = [helper.make_node("MatMul", ["place", "pick"], ["shift"]),
             helper.make_node("Reshape", ["shift", "shape"], ["s4"]),
             helper.make_node("Add", ["base", "s4"], ["maps"]), *extra]
    return model(path, nodes, [("pick", pick), ("shape", np.array([1, 1, 1, 6])), ("base", base)], **kw)


def test_a_good_file_answers_every_case(tmp_path):
    x = package()
    run = predict(simple(tmp_path / "m.onnx"), x)
    assert run.maps.shape == (N, 3, 5, 6) and run.maps.dtype == np.float32
    assert np.allclose(run.maps[:, 1, 0, 1], x["place"][:, 0], atol=1e-6)
    assert np.allclose(run.maps[:, :, 0, 0], 1) and (run.maps[:, :, 1:, 0] == 0).all()
    assert 0 <= run.seconds < 5 and run.memory_mb < 1024                      # Windows counts the time of a process in steps of 16 ms


@pytest.mark.parametrize("row", [(0.9, 0, 0, 5, 5, 0), (1, 0, 0, -5, 5, 0), (1, 0, 0, 5, float("nan"), 0),
                                 (1, 0, 0, float("inf"), 5, 0), (1, 1e9, 0, 5, 5, 0)])
def test_answers_that_are_not_maps_are_refused(tmp_path, row):
    with pytest.raises(BadModel, match="map"):
        predict(simple(tmp_path / "m.onnx", row), package())


def test_six_ellipses_are_refused(tmp_path):
    with pytest.raises(BadModel, match="shape"):
        predict(simple(tmp_path / "m.onnx", k=6, out=(1, 3, 6, 6)), package())


def test_only_known_inputs(tmp_path):
    with pytest.raises(BadModel, match="input"):
        predict(simple(tmp_path / "m.onnx", inputs=("place", "buoy_id")), package())


def test_only_standard_operators(tmp_path):
    odd = helper.make_node("Gelu", ["place"], ["unused"], domain="com.microsoft")
    with pytest.raises(BadModel, match="operator"):
        predict(simple(tmp_path / "m.onnx", extra=[odd], domains=[helper.make_opsetid("com.microsoft", 1)]), package())


@pytest.mark.parametrize("dice", [
    helper.make_node("RandomNormal", [], ["unused"], shape=[2]), helper.make_node("RandomUniformLike", ["place"], ["unused"]),
    helper.make_node("Multinomial", ["place"], ["unused"]), helper.make_node("Bernoulli", ["place"], ["unused"]),
    helper.make_node("Dropout", ["place", "", "yes"], ["unused"])], ids=lambda n: n.op_type)
def test_no_random_numbers(tmp_path, dice):
    """The same question must always get the same answer. Otherwise nobody can check the record."""
    with pytest.raises(BadModel, match="random"):
        predict(simple(tmp_path / "m.onnx", extra=[dice]), package())


def test_no_outside_files(tmp_path):
    path = simple(tmp_path / "m.onnx")
    m = onnx.load(path)
    onnx.external_data_helper.convert_model_to_external_data(m, location="weights.bin", size_threshold=0)
    onnx.save(m, path)
    with pytest.raises(BadModel, match="outside"):
        predict(path, package())


def test_too_big(tmp_path):
    path = simple(tmp_path / "m.onnx")
    path.write_bytes(path.read_bytes() + b"\0" * (10 * 1024 * 1024))
    with pytest.raises(BadModel, match="3 MB"):
        predict(path, package())


def test_garbage_is_refused(tmp_path):
    (tmp_path / "m.onnx").write_bytes(b"MZ\x90\0" * 500)
    with pytest.raises(BadModel):
        predict(tmp_path / "m.onnx", package())


@only_linux
def test_a_file_that_wants_much_memory_is_stopped_before_it_has_it(tmp_path):
    """The job runs on a machine with 2 GB. A file of a few hundred bytes must not fill it."""
    base = np.tile(np.array([1, 0, 0, 5, 5, 0], "f4"), (1, 3, 1, 1))
    nodes = [helper.make_node("ConstantOfShape", ["many"], ["big"], value=helper.make_tensor("v", TensorProto.FLOAT, [1], [0.0])),
             helper.make_node("ReduceMax", ["big"], ["zero"], keepdims=0), helper.make_node("Add", ["base", "zero"], ["maps"])]
    for gb, words in (0.4, None), (0.98, "needs more memory than allowed$"):           # with a number behind it, it had been allowed to take it
        path = model(tmp_path / "m.onnx", nodes, [("many", np.array([int(gb * 2 ** 30 / 4)])), ("base", base)])
        if words:
            with pytest.raises(BadModel, match=words):
                predict(path, package(2))
        else:
            assert predict(path, package(2)).memory_mb > 400


def loop(path, turns, body):
    """A file that repeats `body` on a matrix before it answers."""
    cond = helper.make_tensor_value_info("c_in", TensorProto.BOOL, [])
    it = helper.make_tensor_value_info("i", TensorProto.INT64, [])
    v = helper.make_tensor_value_info("v_in", TensorProto.FLOAT, None)
    g = helper.make_graph([helper.make_node("Identity", ["c_in"], ["c_out"]), *body], "body", [it, cond, v],
                          [helper.make_tensor_value_info("c_out", TensorProto.BOOL, []),
                           helper.make_tensor_value_info("v_out", TensorProto.FLOAT, None)])
    nodes = [helper.make_node("Loop", ["turns", "yes", "start"], ["end"], body=g),
             helper.make_node("ReduceMean", ["end"], ["m"], keepdims=0),
             helper.make_node("Mul", ["m", "zero"], ["z"]), helper.make_node("Add", ["base", "z"], ["maps"])]
    base = np.tile(np.array([1, 0, 0, 5, 5, 0], "f4"), (1, 3, 1, 1))
    return model(path, nodes, [("turns", np.array(turns)), ("yes", np.array(True)), ("zero", np.array(0, "f4")),
                               ("start", np.ones((256, 256), "f4") / 256), ("base", base)])


@needs_limits
def test_an_endless_file_is_stopped(tmp_path):
    slow = loop(tmp_path / "m.onnx", 10 ** 12, [helper.make_node("MatMul", ["v_in", "v_in"], ["v_out"])])
    with pytest.raises(BadModel, match="second|three minutes"):                   # on a busy computer the clock on the wall stops it first
        predict(slow, package(2))


@only_linux
def test_a_greedy_file_is_stopped(tmp_path):
    grow = loop(tmp_path / "m.onnx", 14, [helper.make_node("Concat", ["v_in", "v_in"], ["v_out"], axis=0)])
    with pytest.raises(BadModel, match="memory"):
        predict(grow, package(2))


@needs_limits
def test_the_locked_child_cannot_open_anything(tmp_path):
    code = f"""
import importlib.util, os, socket
spec = importlib.util.spec_from_file_location("sandbox", {str(runner.SANDBOX)!r})
box = importlib.util.module_from_spec(spec); spec.loader.exec_module(box)
box.lock({{"cpu": 5, "output": 4096, "memory": 2 ** 30}})
for f in (lambda: open("/etc/hostname"), socket.socket, os.pipe, lambda: os.setuid(0)):
    try:
        f(); print("open")
    except OSError:
        print("shut")
print(os.geteuid() != 0)
"""
    done = runner._start(tmp_path, "-c", code)
    assert done.stdout.decode().split() == ["shut"] * 4 + ["True"], done.stderr.decode()


def test_one_strange_question_does_not_sink_a_file(tmp_path):
    """0/0 for a case at latitude 0: no answer there, all others count."""
    nodes = [helper.make_node("Div", ["place", "place"], ["ratio"]), helper.make_node("MatMul", ["ratio", "none"], ["nothing"]),
             helper.make_node("Reshape", ["nothing", "shape"], ["n4"]), helper.make_node("Add", ["base", "n4"], ["maps"])]
    base = np.tile(np.array((1, 0, 0, 5, 5, 0), "f4"), (1, 3, 1, 1))
    f = model(tmp_path / "m.onnx", nodes, [("none", np.zeros((3, 6), "f4")), ("shape", np.array([1, 1, 1, 6])), ("base", base)])
    x = package(200)
    x["place"][7] = 0
    run = predict(f, x)
    assert run.unanswered == 3 and (run.maps[7, :, :, 0] == 0).all() and np.isfinite(run.maps).all()
    assert (run.maps[8, :, 0, 0] == 1).all()
    from lastping.score import area90_km2, loss, reach_km, swept_km2
    xy = np.zeros((200, 3, 2))
    assert np.allclose(loss(run.maps, xy)[7], np.log(np.pi * reach_km() ** 2 / 0.01))
    assert np.allclose(swept_km2(run.maps, xy)[7], np.pi * reach_km() ** 2)
    assert np.isfinite(area90_km2(run.maps)).all()
    x["place"][:3] = 0
    with pytest.raises(BadModel, match="not a number"):
        predict(f, x)


def test_a_sound_file_that_the_runtime_spoils_by_itself_still_answers(tmp_path):
    """A miner from outside reported this on the chain. ONNX Runtime joins a product with a number into the matrix products behind it, and then misses the product elsewhere."""
    import onnxruntime as ort

    left, east = np.full((1, 5), 0.01, "f4"), np.array([[0, 1, 0, 0, 0, 0]], "f4")
    base = np.tile(np.array((1, 0, 0, 5, 5, 0), "f4"), (1, 3, 1, 1))
    f = model(tmp_path / "m.onnx", [
        helper.make_node("Mul", ["satellite_ok", "half"], ["scaled"]), helper.make_node("Mul", ["scaled", "half"], ["again"]),
        helper.make_node("MatMul", ["scaled", "scaled"], ["one"]), helper.make_node("MatMul", ["scaled", "again"], ["two"]),
        helper.make_node("Sum", ["one", "two"], ["both"]), helper.make_node("MatMul", ["left", "both"], ["row"]),
        helper.make_node("MatMul", ["row", "ones"], ["number"]), helper.make_node("Mul", ["number", "east"], ["shift"]),
        helper.make_node("Add", ["base", "shift"], ["maps"])],
        [("half", np.array(0.5, "f4")), ("left", left), ("ones", np.ones((5, 1), "f4")), ("east", east), ("base", base)], inputs=("satellite_ok",))
    with pytest.raises(Exception, match="scaled"):                            # if this line fails one day, the fault is repaired and the second try can go
        ort.InferenceSession(str(f), providers=["CPUExecutionProvider"])
    x = package()
    want = 0.01 * 0.375 * np.einsum("nij,njk->n", x["satellite_ok"], x["satellite_ok"])
    assert np.allclose(predict(f, x).maps[:, 1, 0, 1], want, atol=1e-5)


def test_a_file_that_cannot_be_opened_is_told_by_what(tmp_path):
    with pytest.raises(BadModel, match=r"onnxruntime \d+\.\d+\.\d+ cannot open it: "):
        predict(simple(tmp_path / "m.onnx", extra=[helper.make_node("MatMul", ["nothing", "pick"], ["x"])]), package())


def test_a_too_new_file_is_told_what_would_work(tmp_path):
    with pytest.raises(BadModel, match="opset"):
        predict(simple(tmp_path / "m.onnx", opset=99), package())
