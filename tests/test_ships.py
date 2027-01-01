"""The ship rule of tools/ships.py: four numbers, learned from the other ships alone."""
import importlib
import pathlib
import sys

import numpy as np
import pytest

TRUE = np.array([0.5, 0.4, 0.03, -0.01])


@pytest.fixture
def ships(monkeypatch):
    monkeypatch.syspath_prepend(str(pathlib.Path(__file__).parents[1] / "tools"))
    yield importlib.import_module("ships")
    sys.modules.pop("ships", None)
    sys.modules.pop("adrift", None)


def drift(ships, ship, n, seed, k=TRUE):
    rng, out = np.random.default_rng(seed), []
    for i in range(n):
        x = {"ship": ship, "time": i, "hours": 24, "speed": (rng.normal(size=2) * 20).tolist(), "ours": (rng.normal(size=2) * 20).tolist(),
             "change": (rng.normal(size=2) * 400).tolist(), "map": [[1.0, 0.0, 0.0, 10.0, 10.0, 0.0]] + [[0.0, 0.0, 0.0, 10.0, 10.0, 0.0]] * 4}
        out.append({**x, "at": (ships.terms(x) @ k * 24).tolist()})
    return out


def test_the_four_numbers_are_found_again(ships):
    assert ships.learn(drift(ships, "a", 5, 1) + drift(ships, "b", 9, 2)) == pytest.approx(TRUE)


def test_a_wind_that_turns_left_pushes_left(ships):
    x = {"speed": [0, 0], "ours": [0, 0], "change": [240.0, 0.0], "hours": 24}       # more wind towards the east
    assert ships.terms(x) @ [0, 0, 0.03, 0.01] * 24 == pytest.approx([7.2, 2.4])


def test_no_ship_helps_to_answer_its_own_questions(ships):
    """Ship c drifts by another law. Its own rows would teach the rule that law, so its miss must be large, and the others lose by it."""
    odd = np.array([-1.0, 2.0, 0.1, 0.1])
    rows = ships.answer(drift(ships, "a", 6, 1) + drift(ships, "b", 6, 2) + drift(ships, "c", 6, 3, odd))
    c = [x for x in rows if x["ship"] == "c"]
    k = ships.learn([x for x in rows if x["ship"] != "c"])
    assert k == pytest.approx(TRUE)
    for x in c:
        assert x["miss"]["ship rule"] == pytest.approx(float(np.hypot(*(ships.terms(x) @ (TRUE - odd) * 24))))


def test_every_ship_counts_once(ships):
    rows = [{"ship": s, "hours": 24, "inside": True, "miss": dict.fromkeys(ships.RULES, m)} for s, m in [("a", 10.0)] * 9 + [("b", 30.0)]]
    assert "| 24 h | 2 | 10 | 20.0 km |" in ships.table(rows)
