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
    """A cheat keeps a file waiting that is silent now and then. It stopped an honest file, and the cheat locked that one again."""
    game = cheats.guard(60)
    earned = lambda: [cheats.pool_days(*game, cheats.line.pay, k) for k in ("guard", "honest", "taken")]
    guard, honest, taken = earned()
    assert guard == taken == 0 and honest > 2.5
    with cheats.other_rules(TWIN=1):
        guard, honest, taken = earned()
        assert guard == honest == 0 and taken > 2.5                                         # the hole in our repair


def test_twins_that_take_turns_sell_a_step_only_once():
    once, again = cheats.twins(90, 0), cheats.twins(90, 3)
    honest = cheats.pool_days(*once, cheats.line.pay)
    assert honest == pytest.approx(cheats.pool_days(*once, cheats.own_clocks))
    assert cheats.pool_days(*again, cheats.own_clocks) > 1.8 * honest         # the hole in our first rule
    assert cheats.pool_days(*again, cheats.line.pay) <= honest
