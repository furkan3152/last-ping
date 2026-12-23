import datetime as dt
import math

import numpy as np
import pytest

from lastping.line import Entry, decide, exam_days, pay

DAYS = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(40)]
LN2 = math.log(2)


def at(day, hour=0.0):
    """Unix time of `hour` hours after the midnight that starts day number `day`."""
    return dt.datetime.combine(DAYS[0], dt.time(), dt.timezone.utc).timestamp() + (day * 24 + hour) * 3600


def entry(name, day=-1, hotkey=None, block=None, index=0, base=False):
    """Locked one hour before the midnight of day `day` + 1."""
    return Entry(name, hotkey or name, at(day, 23), block if block is not None else day * 7200, index, base)


START = entry("starter", -100, base=True)
FORMULA = entry("formula", -100, index=1, base=True)


def flat(**s):
    """Scores that are the same every day."""
    return {d: dict(s) for d in DAYS}


def run(entries, scores, today=39):
    days = DAYS[:today + 1]
    v = decide(entries, scores, days)
    return v, pay(entries, v, scores, days)


def test_exam_is_the_first_five_valid_days_after_the_lock():
    e = entry("a", 2)
    assert exam_days(e, DAYS) == DAYS[3:8]
    assert exam_days(e, [d for d in DAYS if d not in DAYS[4:6]]) == [DAYS[3], *DAYS[6:10]]
    assert exam_days(entry("b", 37), DAYS) == DAYS[38:40]
    same_second = Entry("c", "c", at(3), 0, 0)
    assert exam_days(same_second, DAYS)[0] == DAYS[4]          # locked at midnight is too late for that night


def test_a_real_step_is_paid_and_the_rest_is_burned():
    v, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.1))
    assert v["a"].status == "champion"
    assert p == {"a": pytest.approx(0.1 / LN2)}


def test_half_the_area_earns_everything():
    _, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - LN2))
    assert p["a"] == pytest.approx(1.0)


def test_less_than_two_percent_fails():
    v, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.0200))
    assert v["a"].status == "failed" and p == {}
    v, _ = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.0203))
    assert v["a"].status == "champion"


def test_waits_until_five_days_are_known():
    v, p = run([START, entry("a", 0)], flat(starter=8.0, a=7.0), today=4)
    assert v["a"].status == "waiting" and len(v["a"].days) == 4 and p == {}


def test_a_miner_has_one_file_in_the_exam_at_a_time():
    good = flat(starter=8.0, a=7.0, b=6.8, other=6.0)
    v, _ = run([START, entry("a", 0, "me"), entry("b", 4, "me")], good)
    assert v["a"].status == "failed" and "newer file" in v["a"].note and v["b"].status == "champion"
    v, _ = run([START, entry("a", 0, "me"), entry("b", 4, "me")], good, today=3)
    assert v["a"].status == "failed" and v["b"].status == "waiting"        # known at once, not only when the exam would be over
    v, _ = run([START, entry("a", 0, "me"), entry("b", 5, "me")], good)
    assert v["a"].status == v["b"].status == "champion"                    # the fifth night of a had begun
    v, _ = run([START, entry("a", 0, "me"), entry("other", 1, "you")], good)
    assert v["a"].status == "champion"


def test_a_copy_earns_nothing_and_takes_nothing():
    v, p = run([START, entry("a"), entry("copy", 3)], flat(starter=8.0, a=7.8, copy=7.8))
    assert v["copy"].status == "failed"
    assert p == {"a": pytest.approx(0.2 / LN2)}


def test_our_own_published_formula_earns_nothing():
    v, p = run([START, FORMULA, entry("a")], flat(starter=8.0, formula=7.9, a=7.9))
    assert v["a"].status == "failed" and p == {}
    _, p = run([START, FORMULA, entry("a")], flat(starter=8.0, formula=7.9, a=7.8))
    assert p == {"a": pytest.approx(0.1 / LN2)}


def test_splitting_a_step_pays_the_same_in_total():
    s = flat(starter=8.0, half=7.85, full=7.7)
    _, whole = run([START, entry("full")], s)
    _, split = run([START, entry("half"), entry("full", 5)], s)
    assert sum(split.values()) == pytest.approx(sum(whole.values()))


def test_breaking_your_own_old_file_earns_nothing_extra():
    s = {d: {"starter": 8.0, "old": 7.6 if i < 12 else 8.3, "new": 7.6} for i, d in enumerate(DAYS)}
    _, before = run([START, entry("old")], s, today=11)
    v, after = run([START, entry("old"), entry("new", 12)], s)
    assert v["new"].status == "champion"
    assert sum(after.values()) <= sum(before.values()) + 1e-12


def test_a_step_that_no_longer_holds_is_not_paid():
    s = {d: {"starter": 8.0, "a": 7.6 if i < 10 else 8.1} for i, d in enumerate(DAYS)}
    assert run([START, entry("a")], s, today=9)[1]["a"] > 0.5
    assert run([START, entry("a")], s)[1] == {}


def test_earlier_block_goes_first_then_earlier_place_in_the_block():
    a, b = entry("a", 0, block=50, index=9), entry("b", 0, block=50, index=2)
    _, p = run([START, a, b], flat(starter=8.0, a=7.8, b=7.8))
    assert p == {"b": pytest.approx(0.2 / LN2)}


def test_all_are_measured_on_the_days_after_the_newest_lock():
    s = {d: {"starter": 8.0, "a": 7.8 if i <= 20 else 7.9, "b": 7.7} for i, d in enumerate(DAYS)}
    v, p = run([START, entry("a"), entry("b", 20)], s, today=25)
    assert p["a"] == pytest.approx(0.1 / LN2) and p["b"] == pytest.approx(0.2 / LN2)


def test_the_window_is_at_most_fourteen_days():
    s = {d: {"starter": 8.0, "a": 7.5 if i < 26 else 7.9} for i, d in enumerate(DAYS)}
    assert run([START, entry("a")], s)[1]["a"] == pytest.approx(0.1 / LN2)


def test_more_than_everything_is_scaled_down():
    s = flat(starter=9.0, a=8.2, b=7.4)
    _, p = run([START, entry("a"), entry("b", 5)], s)
    assert sum(p.values()) == pytest.approx(1.0) and p["a"] == pytest.approx(0.5)


def test_a_night_without_an_answer_fails_the_exam():
    s = flat(starter=8.0, a=7.5)
    del s[DAYS[2]]["a"]
    v, p = run([START, entry("a")], s)
    assert v["a"].status == "failed" and "answer" in v["a"].note and p == {}


def test_a_champion_that_breaks_one_night_gets_the_starters_answer():
    s = flat(starter=8.0, a=7.8)
    del s[DAYS[30]]["a"]
    v, p = run([START, entry("a")], s)
    assert v["a"].status == "champion"
    assert p == {"a": pytest.approx(0.2 / LN2 * 13 / 14)}


def test_nobody_better_burns_everything():
    assert run([START], flat(starter=8.0))[1] == {}
    assert run([START, entry("a")], {}, today=-1)[1] == {}


def test_buying_many_tickets_does_not_help():
    r = np.random.default_rng(1)
    names = [f"t{k}" for k in range(300)]
    s = {d: {"starter": 8.0, **{n: 8.0 + r.normal(0, 0.012) for n in names}} for d in DAYS}
    v, _ = run([START, *[entry(n) for n in names]], s)
    assert sum(x.status == "champion" for x in v.values()) == 0
