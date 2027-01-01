"""The experiment with ships: what the layer for ships learns, that no ship is in lessons and exam, and that our texts say what the published file does."""
import importlib
import pathlib
import re
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).parents[1]


@pytest.fixture
def ships(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    yield importlib.import_module("ships")
    sys.modules.pop("ships", None)
    sys.modules.pop("adrift", None)


def some(n, names, north=True, seed=0):
    """Questions whose answer is the map for buoys plus 3% of the coming wind, a little to the left of it. Nothing else is filled in."""
    rng = np.random.default_rng(seed)
    wind = np.repeat(rng.normal(size=(n, 1, 2)) * 8, 33, 1)                     # the same wind all week
    maps = np.tile([1.0, 0, 0, 2.0, 2.0, 0], (n, 3, 1, 1))
    hours, side = np.array([24, 48, 72])[:, None], 1 if north else -1
    push = (wind[:, :1] + side * 0.2 * np.stack([-wind[:, :1, 1], wind[:, :1, 0]], -1)) * 0.03 * 3.6 * hours
    return {"wind": wind, "place": np.tile([40.0 * side, 0, 0], (n, 1)), "truth": push + rng.normal(size=push.shape), "ship": np.array([names[i % len(names)] for i in range(n)])}, maps


def test_the_push_of_the_wind_is_found_again_on_both_sides_of_the_equator(ships):
    pytest.importorskip("torch")
    q, maps = some(80, "abcd")
    layer = ships.learn(q, maps, ridge=1e-6)
    there, flat = some(20, "e", north=False, seed=1)
    for asked, m in ((q, maps), (there, flat)):
        assert np.abs(ships.middle(ships.put_on(layer, m, asked)) - asked["truth"]).mean() < 1.2       # the noise alone is 0.8


def test_an_area_that_is_too_small_grows(ships):
    pytest.importorskip("torch")
    q, maps = some(80, "abcd")
    maps[..., 3:5] = 0.2 * 10
    q["truth"] = q["truth"] * 0 + np.random.default_rng(2).normal(size=q["truth"].shape) * 10
    assert ships.put_on(ships.learn(q, maps), maps, q)[..., 3].mean() > 6


def test_every_ship_counts_once(ships):
    q = {"truth": np.zeros((10, 3, 2)), "ship": np.array(["a"] * 9 + ["b"])}
    maps = np.tile([1.0, 0, 0, 5.0, 5.0, 0], (10, 3, 1, 1))
    maps[:9, :, :, 1], maps[9, :, :, 1] = 10.0, 30.0
    a = ships.each_ship(q, maps)
    assert "| 24 h | 2 | 10 | x | 20.0 km |" in ships.table({"x": a}, a)


def test_no_ship_is_in_the_lessons_and_in_the_exam(ships):
    lessons, exam = ships.read(exam=False), ships.read()
    autumn = {line.split("-")[0] for line in (ROOT / "docs/data/ships-2024.csv").read_text().splitlines()[1:]}
    assert set(exam["ship"]) <= autumn and not set(lessons["ship"]) & autumn
    assert (len(set(lessons["ship"])), len(lessons["ship"]), len(set(exam["ship"])), len(exam["ship"])) == (96, 555, 10, 90)


def test_the_published_file_does_what_our_texts_say(ships):
    q = ships.read()
    of = {n: ships.each_ship(q, ships.maps_of(f, q)) for n, f in (("buoys", ships.BUOYS), ("ship", ROOT / "examples/ship.onnx"))}
    mean = lambda n, j, k: np.mean([v[k] for v in of[n][j].values()])
    text = (ROOT / "docs/evidence.md").read_text(encoding="utf-8").split("## Ships that could not steer")[1].split("\n## ")[0].replace("**", "")
    guess = re.findall(r"was ([\d.]+) km off, the speed of its last day ([\d.]+) km", ships.simple(q))
    for j, hours in enumerate((24, 48, 72)):
        known = np.isfinite(q["truth"][:, j, 0])
        assert (f"| {hours} hours | {len(of['ship'][j])} | {known.sum()} | {guess[j][0]} km | {guess[j][1]} km | {mean('buoys', j, 0):.1f} km | {mean('ship', j, 0):.1f} km "
                f"| {mean('buoys', j, 2):.0%} | {mean('ship', j, 2):.0%} |") in text
    off, buoys, speed = mean("ship", 0, 0), mean("buoys", 0, 0), float(guess[0][1])
    page = lambda name: (ROOT / "site" / f"{name}.html").read_text(encoding="utf-8").replace("&nbsp;", " ")
    assert f"typically {off:.1f} km off after a day, the file for buoys {buoys:.1f} km, and the old speed {speed:.1f} km" in page("build") and f"after a day it did so in {mean('ship', 0, 2):.0%}" in page("build")
    for name in ("index", "mine"):
        assert re.search(rf"typically {off:.0f} km off(?: after a day)?, and a guess from (?:the|their) old speed {speed:.0f} km", page(name)), name


@pytest.mark.parametrize("track_only", [False, True])
def test_a_layer_goes_on_any_file_that_the_race_takes(ships, tmp_path, track_only):
    """Also on a file that has a layer already, and on one that reads nothing but the track."""
    torch, onnx = pytest.importorskip("torch"), pytest.importorskip("onnx")
    base, q = ROOT / "examples/ship.onnx", {k: v[:6] for k, v in ships.read().items()}
    if track_only:
        h, base = onnx.helper, tmp_path / "base.onnx"
        one = np.tile(np.array([1, 0, 0, 9, 9, 0], "f4"), (1, 3, 1, 1))
        nodes = [h.make_node("ReduceSum", ["track"], ["sum"], keepdims=0), h.make_node("Mul", ["sum", "zero"], ["nothing"]), h.make_node("Add", ["one", "nothing"], ["maps"])]
        graph = h.make_graph(nodes, "g", [h.make_tensor_value_info("track", 1, [1, 121, 2])], [h.make_tensor_value_info("maps", 1, [1, 3, 1, 6])],
                             [onnx.numpy_helper.from_array(one, "one"), onnx.numpy_helper.from_array(np.array(0, "f4"), "zero")])
        onnx.save(h.make_model(graph, opset_imports=[h.make_opsetid("", 18)], ir_version=8), str(base))
    layer = ships.layer()
    with torch.no_grad():
        layer.coming += 0.5
        layer.wider += 0.2
    ships.to_file(layer, base, tmp_path / "out.onnx")
    want, got = ships.put_on(layer, ships.maps_of(base, q), q), ships.maps_of(tmp_path / "out.onnx", q)
    used = want[..., 0] > 0
    assert got[used] == pytest.approx(want[used], abs=0.02)
