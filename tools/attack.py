"""Try to break the pay rule: you write down an attack, and the rule of the live subnet pays it, day after day.

    python tools/attack.py examples/attack.json

What the file has to say, and when an attack has won: docs/break-it.md
"""

import argparse
import datetime as dt
import json
import math
import pathlib

from lastping import line
from lastping.config import EXAM_DAYS, HORIZONS

START, OURS, LOSS = dt.date(2027, 1, 1), "our free file", 8.0
MORE, HURT, LONGEST, MOST = 0.05, 0.10, 200, 30


def read(path):
    """The attack, checked. A mistake in it is said in words."""
    try:
        told = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        nights, files = told["nights"], [{**f} for f in told["files"]]
        names = [f["name"] for f in files]
        for f in files:
            f["less"] = f["less"] if isinstance(f["less"], list) else [f["less"]]
            f["cheat"] = f.get("cheat", False)
            if type(f["name"]) is not str or type(f["cheat"]) is not bool:
                raise ValueError('"name" has to be a text, and "cheat" true or false, without quotation marks')
            if type(f["day"]) is not int or not 0 <= f["day"] < nights:
                raise ValueError(f'"day" of {f["name"]} has to be a whole number from 0 to {nights - 1}')
            if not f["less"] or any(x is not None and not -20 <= x < 1 for x in f["less"]):
                raise ValueError(f'"less" of {f["name"]} has to be a number below 1 such as 0.05, null, or a list of them')
            f["by"] = str(f["by"])
    except KeyError as e:
        raise ValueError(f"{e} is missing in {path}") from None
    except (TypeError, AttributeError) as e:
        raise ValueError(f"{path} does not have the form that docs/break-it.md shows: {e}") from None
    if type(nights) is not int or not 1 <= nights <= LONGEST or not 1 <= len(files) <= MOST:
        raise ValueError(f"1 to {LONGEST} nights and 1 to {MOST} files are possible")
    if len(set(names)) < len(names) or OURS in names:
        raise ValueError(f'every file needs a name of its own, and "{OURS}" is taken')
    return nights, files


def lead(file, night):
    """How much less sea the file needs on this night of the race, or None without an answer."""
    k = night - file["day"]
    return file["less"][min(k, len(file["less"]) - 1)]


def played_honestly(nights, files):
    """What everybody gets in the same race when the cheat plays fair. Each of its files is on every night as good as on its own best five nights in a row, and answers
    always. And it is locked only if it is better than all that the cheat has locked before, and gets in: no copies, no twins, nothing that only stands in the way."""
    fair, reached = [], 0.0
    for f in sorted(files, key=lambda f: f["day"]):
        if f["cheat"]:
            less = [x for n in range(f["day"], nights) if (x := lead(f, n)) is not None]
            level = max((math.fsum(less[k:k + EXAM_DAYS]) / len(less[k:k + EXAM_DAYS]) for k in range(max(1, len(less) - EXAM_DAYS + 1))), default=0.0) if less else 0.0
            if level <= reached + 1e-12:
                continue
            reached, f = level, {**f, "less": [level]}
        fair.append(f)
    while True:
        paid, inside = earned(nights, fair)
        useless = [f for f in fair if f["cheat"] and f["name"] not in inside]
        if not useless:
            return paid
        fair = [f for f in fair if f is not useless[-1]]


def earned(nights, files):
    """Days of the whole pool for every file. As in the nightly job, a lock counts from the next midnight on, and every finished night is paid."""
    days = [START + dt.timedelta(days=k) for k in range(nights)]
    noon = lambda k: line.midnight(START).timestamp() + 86400 * k - 43200
    entries = [line.Entry(OURS, OURS, 0, -1, 0, True), *(line.Entry(f["name"], f["by"], noon(f["day"]), f["day"] + 1, i) for i, f in enumerate(files))]
    scores = {d: {OURS: LOSS, **{f["name"]: LOSS + math.log(1 - x) for f in files if f["day"] <= n and (x := lead(f, n)) is not None}} for n, d in enumerate(days)}
    total, nights_in = {f["name"]: 0.0 for f in files}, {}
    for n in range(1, nights + 1):
        now = line.midnight(days[n - 1]).timestamp() + HORIZONS[-1] * 3600
        there, seen = [e for e in entries if e.locked_at < now], {d: scores[d] for d in days[:n]}
        verdicts = line.decide(there, seen, days[:n])
        for key, share in line.pay(there, verdicts, seen, days[:n]).items():
            total[key] += share
        for key, v in verdicts.items():
            if v.status == "champion":
                nights_in.setdefault(key, n)
    return total, nights_in


def judge(nights, files):
    """What everybody gets, what they would get if the cheat had played fair, and what the attack has won."""
    paid, inside = earned(nights, files)
    if not any(f["cheat"] for f in files):
        return paid, inside, None, None, []
    fair = {f["name"]: 0.0 for f in files} | played_honestly(nights, files)
    cheats = {f["name"] for f in files if f["cheat"]}
    got, worth = (math.fsum(v for k, v in table.items() if k in cheats) for table in (paid, fair))
    won = [f"your files get {got:.2f} days, and played honestly {worth:.2f}"] if got > worth * (1 + MORE) + 0.01 else []
    won += [f"{k} gets {paid[k]:.2f} days, and {fair[k]:.2f} if you play honestly" for k in paid if k not in cheats and paid[k] < fair[k] * (1 - HURT) - 0.01]
    return paid, inside, fair, (got, worth), won


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("attack", help="a file such as examples/attack.json")
    try:
        nights, files = read(a.parse_args().attack)
    except (OSError, ValueError) as e:
        raise SystemExit(f"error: {e}") from None
    paid, inside, fair, sums, won = judge(nights, files)
    wide = max(len(f["name"]) for f in files)
    print(f"{nights} nights. What each file earns, in days of everything that all miners together can get on one day:\n")
    for f in files:
        name = f["name"]
        when = f"on the line after night {inside[name]}" if name in inside else "never on the line"
        beside = f", {fair[name]:.2f} if you play honestly" if fair is not None and not f["cheat"] else ""
        print(f"  {name:<{wide}}  {'cheat ' if f['cheat'] else 'honest'}  {paid[name]:6.2f}  {when}{beside}")
    if sums is None:
        print('\nNo file here is marked with "cheat": true, so there is nothing to judge.')
        return
    print(f"\nAll your files together: {sums[0]:.2f}. Played honestly they would get {sums[1]:.2f}.")
    print("\nYOU HAVE WON: " + ". ".join(won) + ".\nPlease tell us: https://github.com/furkan3152/last-ping/issues" if won
          else f"\nNot broken. It takes {MORE:.0%} more than played honestly, or {HURT:.0%} less for somebody else.")


if __name__ == "__main__":
    main()
