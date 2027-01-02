import dataclasses
import datetime as dt
import json
import math
import pathlib

import numpy as np
import pytest

from lastping import line
from lastping.line import Entry, decide, pay

DAYS = [dt.date(2027, 1, 1) + dt.timedelta(days=k) for k in range(40)]
FULL = math.log(4 / 3)          # a quarter less sea earns the whole pool


@pytest.fixture(autouse=True)
def without_fading(request, monkeypatch):
    """Most tests look at the size of a step. Only those marked `fading` look at what time does to its pay."""
    if "fading" not in request.keywords:
        monkeypatch.setattr(line, "HALF_LIFE_DAYS", math.inf)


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
    return v, pay([e for e in entries if e.here], v, scores, days)


def test_five_good_nights_after_the_lock_open_the_line():
    s = flat(starter=8.0, a=7.9)
    v, _ = run([START, entry("a", 2)], s, today=6)
    assert v["a"].status == "waiting" and list(v["a"].days) == DAYS[3:7] and v["a"].ratio is None
    v, _ = run([START, entry("a", 2)], s, today=7)
    assert v["a"].status == "champion" and list(v["a"].days) == DAYS[3:8]
    v, _ = run([START, Entry("a", "a", at(3), 0, 0)], s, today=8)           # locked at midnight is too late for that night
    assert list(v["a"].days) == DAYS[4:9]
    valid = [d for d in DAYS[:11] if d not in DAYS[4:6]]                    # nights that were skipped do not count
    assert list(decide([START, entry("a", 2)], s, valid)["a"].days) == [DAYS[3], *DAYS[6:10]]


def test_a_real_step_is_paid_and_the_rest_is_burned():
    v, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.1))
    assert v["a"].status == "champion"
    assert p == {"a": pytest.approx(0.1 / FULL)}


def test_a_quarter_less_sea_earns_everything():
    _, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - FULL))
    assert p["a"] == pytest.approx(1.0)


def test_less_than_two_percent_does_not_get_in():
    v, p = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.0200), today=25)
    assert v["a"].status == "waiting" and v["a"].against == "starter" and v["a"].ratio == pytest.approx(math.exp(-0.02)) and p == {}
    v, _ = run([START, entry("a")], flat(starter=8.0, a=8.0 - 0.0203))
    assert v["a"].status == "champion"


def test_all_nights_since_the_lock_count():
    s = {d: {"starter": 8.0, "a": 7.99 if i < 10 else 7.95} for i, d in enumerate(DAYS)}
    v, _ = run([START, entry("a")], s, today=12)
    assert v["a"].status == "waiting" and list(v["a"].days) == DAYS[:13] and v["a"].ratio == pytest.approx(math.exp(-0.25 / 13))
    v, _ = run([START, entry("a")], s)
    assert v["a"].status == "champion" and list(v["a"].days) == DAYS[:14]                # ten nights with 1% and four with 5% are 2.1%


def test_a_file_that_is_too_small_does_not_get_in_by_waiting_for_five_lucky_nights():
    """The ninth attack. It would stand in front of `honest`, which was locked later and got in long before, and take a part of its pay."""
    s = {d: {"starter": 8.0, "small": 7.986 if not 15 <= i < 20 else 7.97, "honest": 7.96} for i, d in enumerate(DAYS)}
    race = [START, entry("small", 0), entry("honest", 4)]
    v, p = run(race, s)
    assert v["honest"].status == "champion" and v["small"].status == "waiting" and p == {"honest": pytest.approx(0.04 / FULL)}


def test_waiting_brings_no_luck_well_below_the_limit():
    """1.4% better, and that changes by 1% from night to night. Sixty nights help it no more than ten."""
    r, long, inside = np.random.default_rng(4), [DAYS[0] + dt.timedelta(days=k) for k in range(60)], {10: 0, 60: 0}
    for _ in range(300):
        lead = 0.0141 + r.normal(0, 0.0103, 60)
        for n in inside:
            v = decide([START, entry("a")], {d: {"starter": 8.0, "a": 8.0 - x} for d, x in zip(long[:n], lead)}, long[:n])
            inside[n] += v["a"].status == "champion"
    assert inside[10] < 60 and inside[60] <= inside[10] + 12


def test_a_file_that_is_bad_on_purpose_at_first_is_no_wall_for_ever():
    """The tenth attack. `wall` spoils its first five nights, so that it cannot get in, and from then on it is as good as the honest file behind it."""
    s = {d: {"starter": 8.0, "wall": 11.0 if i < 5 else 7.96, "honest": 7.96, "better": 7.93} for i, d in enumerate(DAYS)}
    race = [START, entry("wall"), entry("honest", 4), entry("better", 9)]
    v = [run(race, s, today=k)[0] for k in (33, 34)]
    assert [x["wall"].status for x in v] == ["waiting", "champion"] and list(v[1]["wall"].days) == DAYS[5:35]        # its newest thirty nights
    assert {x["honest"].status for x in v} == {"waiting"} and v[0]["honest"].against == v[1]["honest"].against == "wall"
    assert v[0]["better"].status == "champion" and list(v[0]["better"].days) == DAYS[10:15]                          # it stops nobody who is better


def test_who_is_on_the_line_stays_there():
    s = {d: {"starter": 8.0, "a": 7.9 if i < 5 else 8.3} for i, d in enumerate(DAYS)}
    v, p = run([START, entry("a")], s)
    assert v["a"].status == "champion" and list(v["a"].days) == DAYS[:5] and p == {}


def test_the_copy_of_a_near_miss_never_gets_in():
    """The original has had a bad night before the copy was locked. The copy has not, so it would have the 2% first."""
    s = {d: {"starter": 8.0, **dict.fromkeys(("a", "copy", "better"), 8.0 if i == 1 else 7.977)} for i, d in enumerate(DAYS)}
    s = {d: {**x, "better": x["better"] - 0.003} for d, x in s.items()}
    v, _ = run([START, entry("a", 0), entry("copy", 1), entry("better", 1, index=1)], s, today=6)
    assert v["a"].status == v["copy"].status == "waiting" and v["copy"].against == "a" and v["copy"].asks == pytest.approx(0.002)
    assert v["better"].status == "champion" and v["better"].against == "starter"          # it holds up its copies, and nobody who is better
    v, p = run([START, entry("a", 0), entry("copy", 1)], s, today=25)
    assert v["a"].status == "champion" and v["copy"].status == "waiting" and list(p) == ["a"]


@pytest.mark.parametrize("missed", [7, 9, 12])
def test_a_night_that_the_champion_missed_opens_no_door_for_its_copy(missed):
    s = {d: {"starter": 8.0 + 0.05 * (i % 3), "a": 7.8 + 0.05 * (i % 3), "copy": 7.8 + 0.05 * (i % 3), "better": 7.7} for i, d in enumerate(DAYS)}
    del s[DAYS[missed]]["a"]
    v, p = run([START, entry("a", 0), entry("copy", 3)], s, today=25)
    assert v["a"].status == "champion" and v["copy"].status == "waiting" and list(p) == ["a"]
    v, _ = run([START, entry("a", 0), entry("copy", 3), entry("better", 4)], s)
    assert v["better"].status == "champion" and v["better"].against == "a"


@pytest.mark.parametrize("missed", [[3], [5], [1, 4], [3, 8]])
def test_a_night_that_the_original_missed_in_the_race_does_not_let_its_copy_overtake(missed):
    """The copy, locked a minute later, has its five nights first. It has to wait all the same."""
    s = {d: {"starter": 8.0 + 0.05 * (i % 3), "a": 7.9 + 0.05 * (i % 3), "copy": 7.899 + 0.05 * (i % 3)} for i, d in enumerate(DAYS)}
    for k in missed:
        del s[DAYS[k]]["a"]
    race = [START, entry("a", 0), entry("copy", 0, index=1)]
    for today in range(5, 30):
        v, p = run(race, s, today)
        assert v["copy"].status == "waiting" and "copy" not in p
    assert v["a"].status == "champion" and list(p) == ["a"]


def test_no_copy_ever_overtakes_an_original_that_misses_up_to_every_third_night():
    """The lead of a file changes from night to night, and it may have missed just the good ones."""
    r, got_in = np.random.default_rng(5), 0
    for _ in range(400):
        lead, s, missed = 0.0205 + r.normal(0, 0.012, 40), {}, set()
        for i in range(40):
            if r.random() < 0.4 and not missed & {i - 1, i - 2}:
                missed.add(i)
        for i, d in enumerate(DAYS):
            s[d] = {"starter": 8.0, "copy": 8.0 - lead[i], **({} if i in missed else {"a": 8.0 - lead[i]})}
        race = [START, entry("a", 0), entry("copy", int(r.integers(0, 4)), index=1)]
        for today in range(5, 40):
            v = decide(race, s, DAYS[:today + 1])
            assert v["copy"].status != "champion"
        got_in += v["a"].status == "champion"
    assert got_in > 200


@pytest.mark.parametrize("silent", [lambda k: k % 5 == 0, lambda k: k % 5 < 2])
def test_a_champion_that_is_silent_on_its_weak_nights_does_not_raise_the_bar(silent):
    """Each file is compared with it on the nights that both have answered, and on no others."""
    weak = lambda k: 0.04 if silent(k) else 0.0
    s = {d: {"starter": 8.0, "a": 7.8 + (weak(k) if k > 8 else 0), "better": 7.8 - 0.021 + (weak(k) if k > 8 else 0)} for k, d in enumerate(DAYS)}
    for k in range(9, 40):
        if silent(k):
            del s[DAYS[k]]["a"]
    v, _ = run([START, entry("a", 0), entry("better", 12)], s, today=18)
    assert v["a"].status == "champion" and v["better"].status == "champion" and v["better"].against == "a"
    assert v["better"].ratio == pytest.approx(math.exp(-0.021))


def test_a_file_on_the_line_asks_for_as_much_as_it_brings_itself():
    """`weak` got in while `a` was silent. It brings 1.2%, so it cannot ask for 2%, or nobody below 3.2% would get past it."""
    s = {d: {"starter": 8.0, "a": 7.9, "weak": 7.888, "short": 7.8772, "good": 7.8755} for d in DAYS}
    for d in DAYS[10:15]:
        del s[d]["a"]
    v, _ = run([START, entry("a", 0), entry("weak", 9), entry("short", 20)], s)
    assert v["weak"].status == "champion" and v["weak"].against == "starter"
    assert v["short"].status == "waiting" and v["short"].against == "weak" and v["short"].asks == pytest.approx(0.012, abs=1e-4)
    v, _ = run([START, entry("a", 0), entry("weak", 9), entry("good", 20)], s)
    assert v["good"].status == "champion" and v["good"].against == "weak" and v["good"].ratio == pytest.approx(math.exp(-0.0125))
    v, _ = run([START, entry("a", 0), entry("good", 20), entry("better", 30)], {d: {**x, "better": 7.856} for d, x in s.items()})
    assert v["better"].status == "waiting" and v["better"].asks == pytest.approx(0.02)                # and never for more than 2%


@pytest.mark.parametrize("nights, inside", [(1, False), (2, False), (3, True), (5, True)])
def test_a_file_on_the_line_that_misses_most_nights_holds_up_nobody(nights, inside):
    """Not even its own copy. Otherwise twenty files that each answer now and then would ask for 2% on the worst night and not over five."""
    s = flat(starter=8.0, a=7.8, copy=7.8)
    for k in range(10, 40):
        if k % 5 < nights:
            del s[DAYS[k]]["a"]
    v, p = run([START, entry("a", 0), entry("copy", 10)], s)
    assert (v["copy"].status == "champion") == inside == (p.get("copy", 0) > 0)              # paid for the nights that its original missed


def test_only_a_file_that_would_be_in_keeps_its_place_and_only_with_answers_on_most_nights():
    def got_in(a, b, missed):
        s = {d: {"starter": 8.0, "a": a, "b": b} for d in DAYS}
        for k in range(1, 40):
            if missed(k):
                del s[DAYS[k]]["a"]
        return run([START, entry("a", 0), entry("b", 0, index=1)], s)[0]["b"].status == "champion"

    now_and_then, mostly = (lambda k: k % 4 == 0), (lambda k: k % 5 > 1)
    assert not got_in(7.90, 7.90, now_and_then)
    assert got_in(7.90, 7.87, now_and_then)                     # 3% better than the one that keeps its place
    assert got_in(7.99, 7.97, now_and_then)                     # that one would not be in anyway, so it is in nobody's way
    assert got_in(7.90, 7.90, mostly)


def test_the_three_newest_files_of_a_miner_are_in_the_race():
    s = flat(starter=8.0, **{k: 7.99 for k in "abcd"}, other=7.99)
    mine = [entry(k, i, "me") for i, k in enumerate("abcd")]
    v, _ = run([START, *mine[:3], entry("other", 5, "you")], s, today=20)
    assert [v[k].status for k in "abc"] == ["waiting"] * 3
    v, _ = run([START, *mine, entry("other", 5, "you")], s, today=20)
    assert [v[k].status for k in "abcd"] == ["failed", "waiting", "waiting", "waiting"] and "newer" in v["a"].note
    v, _ = run([START, *mine], s, today=2)
    assert v["a"].status == "failed" and v["a"].days == ()                             # known at once
    v, _ = run([START, *mine[:3], entry("d", 12, "me")], s, today=20)
    assert v["a"].status == "failed" and list(v["a"].days) == DAYS[1:10]              # the nights it was in the race


def test_a_newer_file_does_not_undo_what_was_already_decided():
    s = {d: {"starter": 8.0, "a": 7.8, "b": 8.0, "c": 8.0, "d": 8.0} for d in DAYS}
    late = [entry(k, 10, "me", index=i) for i, k in enumerate("bcd")]
    v, _ = run([START, entry("a", 0, "me"), *late], s)
    assert v["a"].status == "champion"                          # five nights were known (78 hours after the fifth) before the lock
    early = [entry(k, 7, "me", index=i) for i, k in enumerate("bcd")]
    v, _ = run([START, entry("a", 0, "me"), *early], s)
    assert v["a"].status == "failed"                            # locked while the fifth night was still open


def test_a_lock_counts_from_the_next_midnight_on_also_against_the_older_files_of_its_miner():
    """The scores of a night are known at six in the morning, the locks of that day only at the next midnight. Whoever locked in the hours
    between took a file off the line that had just been paid, and could sell its step again under another name."""
    s = {d: {"starter": 8.0, "a": 7.8, "b": 8.0, "c": 8.0, "d": 8.0} for d in DAYS}
    good, junk = entry("a", 0, "me"), [entry("b", 1, "me"), entry("c", 2, "me")]
    at_six = DAYS[:6]                                                       # the fifth night of `a` is number 5, and on day 8 it is complete
    for hour, status in ((-0.1, "failed"), (0, "champion"), (3, "champion"), (5.9, "champion"), (7, "champion")):
        third = Entry("d", "me", at(8, hour), 8 * 7200, 0)
        assert decide([START, good, *junk, third], s, at_six)["a"].status == status, hour


def test_a_lock_without_a_file_counts_as_one_of_the_newest_three():
    """Otherwise a miner could push the own champion out later, by bringing the file to an old lock."""
    s = flat(starter=8.0, a=7.8)
    mine = [entry("a", 0, "me"), *[dataclasses.replace(entry(k, 1, "me", index=i), here=False) for i, k in enumerate("bcd")]]
    v, p = run([START, *mine], s)
    assert v["a"].status == "failed" and set(v) == {"starter", "a"} and p == {}


@pytest.mark.fading
def test_nothing_that_comes_later_changes_what_was_decided_or_paid():
    """Day by day with what a validator can see on that morning, and once more at the end, when everything is known."""
    r = np.random.default_rng(8)
    for race in range(60):
        miners, level = [f"m{k}" for k in range(4)], {}
        entries = [START]
        for k in range(40):
            when = float(r.choice([r.uniform(-24, 24 * 30), 24 * r.integers(0, 30) + r.uniform(0, 6)]))
            entries.append(Entry(f"f{k:02d}", str(r.choice(miners)), at(0, when), int(when * 300) + 9000, 0, here=bool(r.random() < 0.9)))
            level[f"f{k:02d}"] = r.uniform(-0.02, 0.12)
        s = {d: {"starter": 8.0, **{k: 8.0 - x + r.normal(0, 0.004) for k, x in level.items() if r.random() < 0.95}} for d in DAYS}
        for today in range(3, 40):
            seen, nights = [e for e in entries if e.locked_at < at(today)], DAYS[:today - 2]
            then, later = [decide(x, s, nights) for x in (seen, entries)]
            on = lambda v: {k for k, x in v.items() if x.status == "champion"}
            assert on(then) == on(later), (race, today)
            assert pay([e for e in seen if e.here], then, s, nights) == pay([e for e in entries if e.here], later, s, nights)


def test_a_copy_earns_nothing_and_takes_nothing():
    v, p = run([START, entry("a"), entry("copy", 3)], flat(starter=8.0, a=7.8, copy=7.8), today=25)
    assert v["copy"].status == "waiting" and v["copy"].ratio == 1 and v["copy"].against == "a"
    assert p == {"a": pytest.approx(0.2 / FULL)}


def test_our_own_published_formula_earns_nothing():
    v, p = run([START, FORMULA, entry("a")], flat(starter=8.0, formula=7.9, a=7.9), today=25)
    assert v["a"].status == "waiting" and p == {}
    _, p = run([START, FORMULA, entry("a")], flat(starter=8.0, formula=7.9, a=7.8))
    assert p == {"a": pytest.approx(0.1 / FULL)}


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


@pytest.mark.fading
def test_the_pay_for_a_step_halves_every_thirty_days_and_the_bar_stays():
    """Nobody lives on old work, and nobody can wait until it is cheap to copy."""
    s, twin = flat(starter=8.0, a=7.9, twin=7.9), entry("twin", 20)
    first, later = [run([START, entry("a"), twin], s, today=k)[1] for k in (4, 34)]
    assert first == {"a": pytest.approx(0.1 / FULL)} and later == {"a": pytest.approx(0.05 / FULL)}
    assert run([START, entry("a"), twin], s)[0]["twin"].status == "waiting"


@pytest.mark.fading
def test_a_fresh_step_is_paid_in_full_beside_an_old_one():
    _, p = run([START, entry("a"), entry("b", 29)], flat(starter=8.0, a=7.9, b=7.8), today=34)
    assert p == {"a": pytest.approx(0.05 / FULL), "b": pytest.approx(0.1 / FULL)}


@pytest.mark.fading
def test_a_file_that_turns_bad_and_its_repaired_twin_never_get_more_than_the_first_day():
    s = {d: {"starter": 8.0, "old": 7.9 if i < 12 else 8.3, "new": 7.9} for i, d in enumerate(DAYS)}
    _, first = run([START, entry("old")], s, today=4)
    for today in range(4, 40):
        assert sum(run([START, entry("old"), entry("new", 12)], s, today)[1].values()) <= sum(first.values()) + 1e-12


LONG = [DAYS[0] + dt.timedelta(days=k) for k in range(120)]


def total(entries, scores):
    """Days of the whole pool that all of them together have been paid in 120 days."""
    return sum(sum(pay(entries, decide(entries, scores, d), scores, d).values()) for d in (LONG[:k + 1] for k in range(len(LONG))))


@pytest.mark.fading
def test_twins_that_take_turns_cannot_sell_the_same_step_again():
    """Each twin is good while it is young and turns bad on purpose after its exam, so that the next one finds a low bar."""
    s = {d: {"starter": 8.0, "honest": 7.9} for d in LONG}
    twins = [entry(f"twin{k:03d}", k - 1) for k in range(0, 120, 3)]
    for t, e in enumerate(twins):
        for i, d in enumerate(LONG):
            if i >= 3 * t:
                s[d][e.key] = 7.9 if i < 3 * t + 5 else 8.0
    v = decide([START, *twins], s, LONG)
    assert sum(v[e.key].status == "champion" for e in twins) > 30                 # they do get in, one after the other
    assert total([START, *twins], s) <= total([START, entry("honest")], s) + 1e-9


@pytest.mark.fading
def test_who_brings_a_lost_step_back_gets_what_has_not_been_paid_yet():
    """Every bit of the way has a meter, which runs only on the nights when somebody is paid for that bit."""
    s = {d: {"starter": 8.0, "old": 7.9 if i < 12 else 8.0, "new": 7.9, "better": 7.85} for i, d in enumerate(DAYS)}
    lead = [0.1 * sum(k < 12 for k in range(max(0, i - 13), i + 1)) / min(14, i + 1) for i in range(40)]      # the mean of 14 nights sinks slowly
    bits = (np.arange(1000) + 0.5) / 10000
    paid = sum((np.array(lead[i]) >= bits).astype(int) for i in range(4, 25))                                 # from the fifth night of the old file
    v, p = run([START, entry("old"), entry("new", 20)], s, today=25)
    assert v["new"].status == "champion" and p == {"new": pytest.approx(0.1 / FULL * np.mean(0.5 ** (paid / 30)), rel=1e-3)}
    _, p = run([START, entry("old"), entry("new", 20)], s, today=34)                                          # nine nights later
    assert p == {"new": pytest.approx(0.1 / FULL * np.mean(0.5 ** ((paid + 9) / 30)), rel=1e-3)}
    v, p = run([START, entry("old"), entry("better", 20)], s, today=25)
    assert v["better"].status == "champion" and p == {"better": pytest.approx(0.1 / FULL * np.mean(0.5 ** (paid / 30)) + 0.05 / FULL, rel=1e-3)}


@pytest.mark.fading
def test_a_lead_that_did_not_last_does_not_use_up_the_pay_of_one_that_does():
    s = {d: {"starter": 8.0, "short": 7.84 if i < 12 else 8.0, "lasting": 7.84} for i, d in enumerate(LONG)}
    entries = [START, entry("short"), entry("lasting", 60)]
    days = LONG[:66]
    v = decide(entries, s, days)
    assert v["lasting"].status == "champion"
    assert 0.65 < pay(entries, v, s, days)["lasting"] / (0.16 / FULL) < 0.83                                  # it was paid for 8 to 21 nights, not for 61


@pytest.mark.fading
def test_a_payment_that_stands_for_three_days_runs_the_meter_for_three_days():
    s = flat(starter=8.0, a=7.9)
    all_, some = DAYS[:10], DAYS[:6] + DAYS[8:10]
    p = [pay([START, entry("a")], decide([START, entry("a")], s, d), s, d)["a"] for d in (all_, some)]
    assert p == [pytest.approx(0.1 / FULL * 0.5 ** (5 / 30))] * 2


@pytest.mark.fading
def test_nothing_is_gained_by_showing_only_a_part_of_a_step_in_the_exam():
    """The meter of a stretch starts when it is paid, not when an exam has shown it."""
    s = {d: {"starter": 8.0, "shy": 7.97 if i < 5 else 7.9 if i < 40 else 8.0, "twin": 7.97 if i < 45 else 7.9, "honest": 7.9}
         for i, d in enumerate(LONG)}
    assert total([START, entry("shy"), entry("twin", 39)], s) <= total([START, entry("honest")], s) + 1e-9


@pytest.mark.fading
def test_whatever_files_do_a_stretch_of_progress_is_paid_only_once():
    """The most that all miners together can ever get depends on how far the line has got, and on nothing else."""
    r = np.random.default_rng(3)
    for _ in range(12):
        names = [f"f{k}" for k in range(12)]
        level, day = r.uniform(0, 0.4, (len(names), 40)), r.integers(-1, 90, len(names))
        s = {d: {"starter": 8.0, **{n: 8.0 - level[k][i // 3] for k, n in enumerate(names)}} for i, d in enumerate(LONG)}
        entries = [START, *[entry(n, int(day[k])) for k, n in enumerate(names)]]
        far = max(lead for _, lead in line.covered(entries, decide(entries, s, LONG), s, LONG))
        assert total(entries, s) <= far / FULL / (1 - 0.5 ** (1 / 30)) + 1e-9


def test_whatever_files_do_nobody_gets_in_who_is_not_better_than_those_before():
    """Files of any quality, with luck, silent nights and copies. Whoever is on the line needed 2% less sea than our own file, and no more than anybody
    who had been locked earlier and had answered on half of those nights or more. If that one was still waiting, 0.2% less than it."""
    r, inside, close = np.random.default_rng(11), 0, 0
    for _ in range(150):
        n, luck = int(r.integers(2, 8)), r.uniform(0, 0.02)
        level, silent = r.uniform(0, 0.08, n), r.choice([0, 0.1, 0.3, 0.6], n)
        for k in range(1, n):
            if r.random() < 0.4:                                                                    # nearly a copy of an earlier one
                level[k] = level[r.integers(0, k)] + r.normal(0, 0.001)
        s = {d: {"starter": 8.0, **{f"f{k}": 8.0 - level[k] + r.normal(0, luck) for k in range(n) if r.random() >= silent[k]}} for d in DAYS}
        entries = [START, *[entry(f"f{k}", day, index=k) for k, day in enumerate(sorted(r.integers(-1, 25, n).tolist()))]]
        v = decide(entries, s, DAYS)
        for k, e in enumerate(entries[1:], 1):
            if v[e.key].status != "champion":
                continue
            nights, inside = v[e.key].days, inside + 1
            then = decide(entries, s, [d for d in DAYS if d <= nights[-1]])
            assert np.mean([s[d][e.key] - 8.0 for d in nights]) <= math.log(0.98) + 1e-12
            for x in entries[1:k]:
                both = [d for d in nights if x.key in s[d]]
                if then[x.key].status != "failed" and len(both) >= len(nights) / 2:
                    close += 1
                    assert np.mean([s[d][e.key] - s[d][x.key] for d in both]) <= (math.log(0.998) if then[x.key].status == "waiting" else 0) + 1e-12
    assert inside > 100 and close > 100


def test_a_step_that_no_longer_holds_is_not_paid():
    s = {d: {"starter": 8.0, "a": 7.6 if i < 10 else 8.1} for i, d in enumerate(DAYS)}
    assert run([START, entry("a")], s, today=9)[1]["a"] > 0.5
    assert run([START, entry("a")], s)[1] == {}


def test_earlier_block_goes_first_then_earlier_place_in_the_block():
    a, b = entry("a", 0, block=50, index=9), entry("b", 0, block=50, index=2)
    _, p = run([START, a, b], flat(starter=8.0, a=7.8, b=7.8))
    assert p == {"b": pytest.approx(0.2 / FULL)}


def test_all_are_measured_on_the_days_after_the_newest_lock():
    s = {d: {"starter": 8.0, "a": 7.8 if i <= 20 else 7.9, "b": 7.75} for i, d in enumerate(DAYS)}
    v, p = run([START, entry("a"), entry("b", 20)], s, today=25)
    assert p["a"] == pytest.approx(0.1 / FULL) and p["b"] == pytest.approx(0.15 / FULL)


def test_the_window_is_at_most_fourteen_days():
    s = {d: {"starter": 8.0, "a": 7.5 if i < 26 else 7.9} for i, d in enumerate(DAYS)}
    assert run([START, entry("a")], s)[1]["a"] == pytest.approx(0.1 / FULL)


def test_more_than_everything_is_scaled_down():
    s = flat(starter=9.0, a=8.2, b=7.4)
    _, p = run([START, entry("a"), entry("b", 5)], s)
    assert sum(p.values()) == pytest.approx(1.0) and p["a"] == pytest.approx(0.5)


def test_a_night_without_an_answer_does_not_count():
    """A busy machine can make a good file too slow for one night. That costs it a night, and no more."""
    s = flat(starter=8.0, a=7.5)
    del s[DAYS[2]]["a"]
    v, _ = run([START, entry("a")], s, today=2)
    assert v["a"].status == "waiting" and list(v["a"].days) == DAYS[:2] and v["a"].silent == DAYS[2]
    v, p = run([START, entry("a")], s, today=4)
    assert v["a"].status == "waiting" and list(v["a"].days) == [*DAYS[:2], *DAYS[3:5]] and v["a"].note == f"no valid answer on {DAYS[2]}" and p == {}
    v, p = run([START, entry("a")], s, today=5)
    assert v["a"].status == "champion" and list(v["a"].days) == [*DAYS[:2], *DAYS[3:6]] and v["a"].note == "" and p["a"] > 0


def test_nobody_gets_in_on_a_night_without_an_answer():
    """The file before it is out after five silent nights, so nothing holds up its copy any more. The line begins on a night that it has answered."""
    s = {d: {"starter": 8.0, "copy": 7.977, **({"a": 8.0 if i < 5 else 7.977} if i < 10 else {})} for i, d in enumerate(DAYS)}
    del s[DAYS[14]]["copy"]
    race = [START, entry("a"), entry("copy", 4)]
    assert [run(race, s, today=k)[0]["copy"].status for k in (13, 14, 15)] == ["waiting", "waiting", "champion"]


def test_five_nights_without_an_answer_and_a_file_is_out():
    s = flat(starter=8.0, a=7.5)
    for d in DAYS[2:7]:
        del s[d]["a"]
    v, p = run([START, entry("a")], s)
    assert v["a"].status == "failed" and list(v["a"].days) == DAYS[:2] and v["a"].silent == DAYS[6] and p == {}
    assert v["a"].note == f"no valid answer for 5 nights, the last on {DAYS[6]}"
    s[DAYS[6]]["a"] = 7.5
    assert run([START, entry("a")], s)[0]["a"].status == "champion"


def test_a_night_without_an_answer_costs_a_file_on_the_line_one_night_of_its_pay():
    """It adds nothing that night, so it counts like the best file before it, and not like our starter, which is far behind."""
    s = flat(starter=8.0, strong=7.8, a=7.77, b=7.74)
    race = [START, entry("strong", -50, index=1, base=True), entry("a"), entry("b", 3)]
    a, b = (run(race, s)[1][k] for k in "ab")
    del s[DAYS[30]]["a"]
    v, p = run(race, s)
    assert v["a"].status == "champion" and p == {"a": pytest.approx(a * 13 / 14), "b": pytest.approx(b + a / 14)}


@pytest.mark.parametrize("w", [0.013, 0.014, 0.017])
def test_a_file_that_could_never_get_in_blocks_nobody_by_staying_silent(w):
    """On the nights that `w` misses it is given what the newcomer did there. That must not lift it over the 2% that it does not have, or its miner
    could hold up a better file until his own next one has passed it."""
    s = {d: {"starter": 8.0, "c": 8 + math.log(1 - 0.032), "d": 8 + math.log(1 - 0.037), **({} if i % 5 in (0, 2) else {"w": 8 + math.log(1 - w)})}
         for i, d in enumerate(DAYS)}
    v, p = run([START, entry("w", 0), entry("c", 3), entry("d", 4)], s)
    assert v["c"].status == "champion" and v["d"].status != "champion" and list(p) == ["c"]


def test_a_copy_with_a_hair_changed_does_not_overtake_either():
    """The original is about as good as it has to be, and misses up to every third night."""
    r = np.random.default_rng(5)
    for _ in range(200):
        lead, missed = 0.0205 + r.normal(0, 0.012, len(DAYS)), set()
        for i in range(len(DAYS)):
            if r.random() < 0.4 and not missed & {i - 1, i - 2}:
                missed.add(i)
        s = {d: {"starter": 8.0, "copy": 8 - lead[i] - 1e-7, **({} if i in missed else {"a": 8 - lead[i]})} for i, d in enumerate(DAYS)}
        v = decide([START, entry("a", 0), entry("copy", int(r.integers(0, 4)), index=1)], s, DAYS)
        assert v["copy"].status != "champion" or v["a"].status == "champion" and v["a"].days[-1] <= v["copy"].days[-1]


@pytest.mark.xfail(strict=True, reason="attack 12 in docs/evidence.md, the one that is still open")
def test_a_slightly_improved_copy_does_not_get_in_before_its_original():
    """The original brings 2.5% and has no answer on two of its first five nights. A day after its lock somebody improves it by 0.8% and locks that."""
    s = flat(starter=8.0, original=8.0 - 0.0253, copy=8.0 - 0.0253 - 0.008)
    for k in 1, 3:
        del s[DAYS[k]]["original"]
    first_in = lambda name: next(k for k in range(40) if run([START, entry("original"), entry("copy", 0)], s, k)[0][name].status == "champion")
    assert first_in("original") <= first_in("copy")


def test_without_an_answer_of_our_own_files_nobody_gets_in():
    """The validator never judges such a night. If a strange record holds five of them, a file that still waits must not
    become the bar."""
    s = {d: {"b": 7.9, **({"a": 7.99} if d != DAYS[2] else {})} for d in DAYS}
    with pytest.raises(ValueError, match="none of our own files"):
        run([START, entry("a"), entry("b", index=1)], s, today=4)


def test_nobody_better_burns_everything():
    assert run([START], flat(starter=8.0))[1] == {}
    assert run([START, entry("a")], {}, today=-1)[1] == {}


def test_buying_many_tickets_does_not_help():
    """300 files that are no better than ours, each a bit luckier or less lucky every night."""
    r = np.random.default_rng(1)
    names = [f"t{k}" for k in range(300)]
    s = {d: {"starter": 8.0, **{n: 8.0 + r.normal(0, 0.012) for n in names}} for d in DAYS}
    v, p = run([START, *[entry(n) for n in names]], s)
    assert sum(x.status == "champion" for x in v.values()) <= 2 and sum(p.values()) < 0.02


@pytest.mark.fading
def test_the_invented_races_of_the_page():
    """site/js/line.js and site/js/pay.js repeat these rules in the browser. site/tests/pay.test.mjs asks them about the very same races."""
    races = json.loads((pathlib.Path(__file__).parents[1] / "site/tests/pay.json").read_text())
    for race in races:
        entries = [Entry(e["key"], e["hotkey"], e["locked_at"], round(e["locked_at"] / 12), k, e["base"], e["status"] != "void") for k, e in enumerate(race["line"])]
        scores = {dt.date.fromisoformat(d): {k: v[0] for k, v in s.items()} for d, s in race["scores"].items()}
        late = [dt.date.fromisoformat(n["night"]) for n in race["nights"] if n["valid"] and n["night"] not in race["scores"]]
        verdicts = decide(entries, scores, sorted(scores), late)
        assert [k for k in verdicts] == [e["key"] for e in race["line"] if e["status"] != "void"], race["what"]
        for e in race["line"]:
            if v := verdicts.get(e["key"]):
                assert (v.status, [str(d) for d in v.days], v.against) == (e["status"], e["days"], e["against"]), (race["what"], e["key"])
                assert (v.ratio, v.asks) == pytest.approx((e["ratio"], e["asks"]), abs=1e-12), (race["what"], e["key"])
        assert pay([e for e in entries if e.here], verdicts, scores, sorted(scores)) == pytest.approx(race["shares"], abs=1e-12), race["what"]
    assert sum(len(r["shares"]) for r in races) > 5 and {e["status"] for r in races for e in r["line"]} == {"base", "waiting", "champion", "failed", "void"}
