"""The invitation to break the pay rule: the tool pays by the real rule, and it does notice an attack that works."""

import json
import pathlib
import sys

import pytest

from lastping import line

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import attack  # noqa: E402
import cheats  # noqa: E402

TWINS = [{"name": f"twin {k}", "by": f"twin {k}", "cheat": True, "day": k, "less": [0.09] * 5 + [0.0]} for k in range(0, 90, 3)]


def test_the_example_is_the_one_of_the_guide_and_fails():
    nights, files = attack.read(ROOT / "examples/attack.json")
    paid, _, _, _, won = attack.judge(nights, files)
    assert won == [] and paid["copy 1"] == paid["copy 2"] == 0 < paid["honest"]
    guide = (ROOT / "docs/break-it.md").read_text(encoding="utf-8").split("```json\n")[1].split("```")[0]
    assert json.loads(guide) == json.loads((ROOT / "examples/attack.json").read_text(encoding="utf-8"))


def test_it_pays_what_our_own_attacks_are_paid():
    """The same race, written down in both tools."""
    entries, scores, days = cheats.overtaken(60, 20, leads=(0.09, 0.025))
    less = lambda lead: 1 - 2.718281828459045 ** -lead
    paid, _ = attack.earned(60, [{"name": "first", "by": "a", "day": 0, "less": [less(0.09)]}, {"name": "second", "by": "b", "day": 20, "less": [less(0.115)]}])
    assert paid == pytest.approx({k: cheats.pool_days(entries, scores, days, line.pay, k) for k in ("first", "second")})


def test_an_attack_that_works_is_noticed(monkeypatch):
    assert attack.judge(90, TWINS)[-1] == []
    monkeypatch.setattr(line, "pay", cheats.own_clocks)                      # our first rule, which this trick broke
    assert attack.judge(90, TWINS)[-1]


def waits_in_the_way(key, before, scores, nights):
    """The rule that attack 5 went through: a file that waits stops everybody who comes later."""
    return iter([line.Hurdle(k, 0.0, 1.0) for k, status in before if status == "waiting"])


def raced(**files):
    return [{"name": k, "by": k, "cheat": k != "honest", "day": day, "less": less} for k, (day, less) in files.items()]


def test_harm_to_somebody_else_is_noticed(monkeypatch):
    """Attack 5 of our own list. It fails under the rule of today and is noticed under the old one."""
    files = raced(guard=(0, [0.013, None, 0.013, None, 0.013] * 12), honest=(10, [0.032]), taken=(11, [0.037]))
    assert attack.judge(60, files)[-1] == []
    monkeypatch.setattr(line, "_still_waiting", waits_in_the_way)
    assert any("honest gets" in x for x in attack.judge(60, files)[-1])


def test_one_weak_night_does_what_silence_does():
    """Found by saatci-1, a miner from outside. docs/evidence.md says what the cheat and the honest file get."""
    nights, files = attack.read(ROOT / "examples/weak-night.json")
    paid, _, fair, (got, worth), won = attack.judge(nights, files)
    assert won and paid["honest"] == 0
    assert (round(got, 2), round(worth, 2), round(fair["honest"], 2)) == (17.57, 14.94, 4.35)


def test_what_is_open_of_attack_seven_is_as_large_as_we_say():
    """The owner of the best file lets it miss three nights. docs/evidence.md says what the cheat and the honest file get."""
    nights, files = attack.read(ROOT / "examples/aside.json")
    paid, _, fair, (got, worth), won = attack.judge(nights, files)
    assert len(won) == 2
    told = (ROOT / "docs/evidence.md").read_text(encoding="utf-8")
    assert f"| 1.9% better than the best one | {got:.2f} | {worth:.2f} | {paid['honest']:.2f} | {fair['honest']:.2f} |" in told
    best = files[0]["less"]
    files[0]["less"] = [0.10 if x is None and k < 16 else x for k, x in enumerate(best)]
    assert attack.judge(nights, files)[-1] == []                                            # two nights are not enough


@pytest.mark.parametrize("nights,files", [
    (60, raced(a=(0, [0.05]), b=(30, [0.20]))), (45, raced(a=(0, [0.0]), b=(30, [0.10]))), (60, raced(a=(0, [None]), b=(20, [0.20]))),
    (60, raced(a=(0, [0.05]), honest=(20, [0.10]), b=(30, [0.30])))])
def test_an_honest_miner_who_gets_better_has_not_won(nights, files):
    assert attack.judge(nights, files)[-1] == []


@pytest.mark.parametrize("files,words", [
    ([{"name": "a", "by": "x", "day": 0}], "is missing"),
    ([{"name": "a", "by": "x", "day": 99, "less": 0.1}], '"day" of a'),
    ([{"name": "a", "by": "x", "day": 0, "less": 5}], '"less" of a'),
    ([{"name": "a", "by": "x", "day": 0, "less": 0.1}] * 2, "a name of its own"),
    ([{"name": "a", "by": "x", "day": 0, "less": 0.1, "cheat": "false"}], "without quotation marks"),
    (["a"], "does not have the form")])
def test_a_mistake_is_said_in_words(tmp_path, files, words):
    (tmp_path / "a.json").write_text(json.dumps({"nights": 30, "files": files}))
    with pytest.raises(ValueError, match=words):
        attack.read(tmp_path / "a.json")
