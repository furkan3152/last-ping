"""The cheats of the rehearsal are real files, and the pay table switches off exactly one rule."""

import datetime as dt
import pathlib
import sys

import numpy as np
import pytest
from test_runner import package, simple

from lastping.line import Entry
from lastping.runner import predict

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
import cheats  # noqa: E402


def test_the_cheat_files_do_what_they_say(tmp_path):
    a, b = simple(tmp_path / "a.onnx", (1, 12, 0, 24, 20, 0.5)), simple(tmp_path / "b.onnx", (1, -4, 2, 10, 10, 0))
    one, two = (predict(f, package()).maps[:, :, 0] for f in (a, b))
    cheats.average([a, b], tmp_path / "average.onnx")
    both = predict(tmp_path / "average.onnx", package()).maps
    half = np.array([0.5, 1, 1, 1, 1, 1], "f4")
    assert np.allclose(both[:, :, 0], one * half) and np.allclose(both[:, :, 1], two * half) and not both[:, :, 2:].any()
    cheats.bluff(a, tmp_path / "bluff.onnx")
    small = predict(tmp_path / "bluff.onnx", package()).maps[:, :, 0]
    assert np.allclose(small[..., 3] * small[..., 4], 0.7 * 24 * 20) and np.allclose(small[..., [0, 1, 2, 5]], one[..., [0, 1, 2, 5]])


def test_the_pay_table_switches_off_one_rule():
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(20)]
    start = dt.datetime(2026, 12, 31, 12, tzinfo=dt.timezone.utc).timestamp()
    entries = [Entry("s", "s", start, 0, 0, True), Entry("good", "good", start, 1, 0), Entry("copy", "exact-copy", start + 12, 2, 0),
               Entry("weak", "weak", start + 24, 3, 0)]
    scores = {d: {"s": 8.0, "good": 7.8, "copy": 7.8, "weak": 7.79} for d in days}
    pay = lambda **rules: cheats.shares(entries, scores, days, **rules)
    assert set(pay()) == {"good"}
    assert set(pay(margin=0.0)) == {"good", "weak"}
    with_copies, more = cheats.crowd(entries, scores, "good", 3)
    assert set(cheats.shares(with_copies, more, days)) == {"good"}
    assert set(cheats.shares(with_copies, more, days, margin=-1, steps=False)) == {"good", "copy", "weak", "crowd-0", "crowd-1", "crowd-2"}
    assert cheats.line.MARGIN == 0.02


def test_nobody_can_erase_the_meter_of_a_step():
    """A paid file that its own miner threw out seemed never to have been there, and the next account sold the same step at the full price."""
    honest = cheats.pool_days(*cheats.twins(60, 0), cheats.line.pay)
    assert cheats.pool_days(*cheats.ring(60), cheats.line.pay) <= honest
    with cheats.other_rules(LAST_TRUTH=cheats.line.KNOWN_AFTER):
        assert cheats.pool_days(*cheats.ring(60), cheats.line.pay) > 1.5 * honest             # the hole in our third rule
    assert cheats.line.LAST_TRUTH == 72 * 3600


def test_a_weak_file_that_waits_stops_nobody_who_is_better():
    """A cheat keeps a file waiting that is silent now and then."""
    game = cheats.guard(60)
    earned = lambda: [cheats.pool_days(*game, cheats.line.pay, k) for k in ("guard", "honest", "taken")]
    guard, honest, taken = earned()
    assert guard == taken == 0 and honest > 2.5
    with cheats.other_rules(TWIN=cheats.line.MARGIN):
        assert earned()[1] == 0                                                             # the hole in our repair


def test_a_file_that_is_nearly_good_enough_stops_only_its_own_copies():
    """It has 1.9% and is silent on two nights of five. The honest file is 0.4% better, so it is no copy."""
    earned = lambda silent: cheats.pool_days(*cheats.guard(60, silent, (0.019, 0.023, 0.0245)), cheats.line.pay, "honest")
    assert earned((0, 2)) == earned(()) > 1.8
    with cheats.other_rules(TWIN=0.005):
        assert earned((0, 2)) == 0                                                          # the hole in our fifth rule


def test_the_best_file_gains_nothing_by_stepping_aside():
    """While it was silent, a weak file of the same miner got onto the line, and from there it stopped everybody who was not 2% better still."""
    earned = lambda *game: [cheats.pool_days(*cheats.aside(80, *game), cheats.line.pay, k) for k in ("honest", "taken")]
    honest, taken = earned()
    assert taken == 0 and honest > 0.55 * earned(False)[0]                                  # 1.3% of the 3.2% belong to the other file
    with cheats.other_rules(_asks=cheats.full_price):
        assert earned()[0] == 0 and earned()[1] > 1


def test_part_time_copies_of_the_best_file_do_not_raise_the_bar():
    """Each of them counted on the nights that it had answered, so twenty of them asked for 2% on the worst night and not over five."""
    def nights():
        games = [cheats.part_time(120, seed=seed) for seed in range(10)]
        assert all(sum(v.status == "champion" for k, v in cheats.line.decide(*game).items() if k != "honest") == 21 for game in games)
        return [cheats.waited(*game) for game in games]
    assert sum(n == 5 for n in nights()) >= 8                                               # five nights are the least
    with cheats.other_rules(_asks=cheats.full_price, PRESENT=0):
        assert sum(n == 5 for n in nights()) <= 5


def test_a_file_that_is_too_small_gains_nothing_by_waiting():
    """The latest five nights come round again every night. A file with 1.4% got in on a lucky one, in front of the honest file that had come before."""
    games = [cheats.sleeper(60, seed) for seed in range(12)]
    inside = lambda: sum(cheats.line.decide(*game)["small"].status == "champion" for game in games)
    honest = lambda: sum(cheats.pool_days(*game, cheats.line.pay, "honest") for game in games)
    now, earned = inside(), honest()
    with cheats.other_rules(_race=cheats.latest_five):
        assert now <= 2 and inside() >= 9 and honest() < 0.85 * earned                      # the hole in our eighth rule


def test_a_file_that_spoils_its_first_nights_does_not_stand_in_the_way_for_ever():
    """It is as good as our public recipe and cannot get in, because all its nights count. Those behind it that are no better waited for years."""
    games = [cheats.wall(90, seed) for seed in range(4)]
    first = lambda: {cheats.waited(*game, "first") for game in games}
    assert first() == {35}                                                                  # five bad nights and thirty good ones
    with cheats.other_rules(RACE_NIGHTS=10 ** 6):
        assert first() == {cheats.math.inf} == {cheats.waited(*game, "second") for game in games}          # the hole in our ninth rule


def test_an_improved_copy_earns_more_than_it_should_when_the_original_misses_nights():
    """Still open, and docs/evidence.md says so. If this fails because it earns nothing any more, take the sentence out."""
    games = [cheats.improved(60, seed) for seed in range(6)]
    copy, original = (sum(cheats.pool_days(*game, cheats.line.pay, k) for game in games) / 6 for k in ("second", "first"))
    assert 0.5 < copy < 2.5 < 0.95 * original + 0.5


def test_luck_behind_a_small_step_earns_little():
    """A file that brings 2.5% asks the next one for 2%, and on its bad nights for less. That is the price for a bar that no silent file can raise."""
    for seed in 0, 2:
        inside, together, first = cheats.won_by_luck(*cheats.lucky(60, 0.025, files=100, seed=seed))
        assert inside <= 5 and together < 0.2 * first


def test_twins_that_take_turns_sell_a_step_only_once():
    once, again = cheats.twins(90, 0), cheats.twins(90, 3)
    honest = cheats.pool_days(*once, cheats.line.pay)
    assert honest == pytest.approx(cheats.pool_days(*once, cheats.own_clocks))
    assert cheats.pool_days(*again, cheats.own_clocks) > 1.8 * honest         # the hole in our first rule
    assert cheats.pool_days(*again, cheats.line.pay) <= honest


def test_a_crown_pays_for_standing_still_and_takes_everything_from_whoever_is_overtaken():
    """The best file gets everything. That stops copies as well, so what is our rule good for?"""
    still, game = cheats.twins(90, 0), cheats.overtaken(120, 60)
    waiting = cheats.pool_days(*still, lambda *a: {} if cheats.crown(*a) else {"nobody": 1.0})
    assert cheats.pool_days(*still, cheats.crown) == 90 - waiting and waiting < 10                   # every day of a year in which nobody finds anything
    first, second = (cheats.pool_days(*game, cheats.crown, k) for k in ("first", "second"))
    assert first + second == 120 - waiting and second > 50
    assert cheats.pool_days(*game, cheats.crown, "first") == pytest.approx(cheats.pool_days(*cheats.overtaken(120, 200), cheats.crown, "first") - second)
    ours = [cheats.pool_days(*game, cheats.line.pay, k) for k in ("first", "second")]
    assert ours[0] == pytest.approx(cheats.pool_days(*cheats.overtaken(120, 200), cheats.line.pay, "first"))            # nothing is taken away from it
    assert ours[1] < ours[0]                                                  # the smaller step earns less
