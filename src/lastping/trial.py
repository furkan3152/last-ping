"""The exam on your own trackers: `lastping trial`.

Our numbers are about small drifting buoys. Whoever has lost something else wants to know how good the maps are for that. So each tracker in a
table is cut off at every midnight whose winds and currents the record still keeps (KEEP_DAYS in config.py), as if it had gone silent. The best
file draws a map from what was known then, and the later lines of the same table say how far off it was. The tracks stay on this computer.
"""

import collections

import numpy as np

from .adrift import known
from .config import HORIZONS, MAX_KM_PER_DAY
from .package import pick
from .sources import Reports, midnight
from .watch import HOUR, REFUSED, World, draw, file_for, nights_with_maps, one_case

NEAR_H = 3                      # a line of the table counts for a horizon if it is not farther away than this
FEW = 5                         # from so many cases on there is a typical one, as in site/js/words.js


def trial(record, trackers, file=None):
    """One row for each tracker, night and horizon of which the table knows the answer, and how often a tracker was left out and why."""
    rows, left = [], collections.Counter()
    each = [Reports(*(v[trackers.code == code] for v in (trackers.code, trackers.time, trackers.lat, trackers.lon))) for code in np.unique(trackers.code)]
    for night in nights_with_maps(record):
        asked = collections.defaultdict(list)                                   # one group for each file, a tracker that seldom reports gets another one
        for r in each:
            before = r.time[r.time <= midnight(night).timestamp()]
            if not len(before) or before[-1] < midnight(night).timestamp() - 24 * HOUR or r.time[-1] < before[-1] + (HORIZONS[0] - NEAR_H) * HOUR:
                continue                                                         # it was silent anyway, or the table does not know the answer
            c = one_case(r.code[0], r, before[-1])
            if c is None:
                left[next(iter(pick(r, before[-1]).dropped))] += 1
            else:
                asked[file or record.file(file_for(record, r.time)["sha256"])].append((c, r))
        if not asked:
            continue
        world = World(record.body(f"nights/{night}/world.bin"))                  # of this night only: what came later nobody knew then
        for path, group in asked.items():
            for (c, r), maps in zip(group, draw(path, [c for c, _ in group], lambda t: [world])):
                row = {"last": c["time"], "lat": c["lat"], "lon": c["lon"], "maps": maps, "track": [[-int(h), *c["track"][h]] for h in np.flatnonzero(c["ok"])]}
                for h in HORIZONS:
                    m = known(row, r, h, NEAR_H)
                    if m and m["stayed"] <= MAX_KM_PER_DAY * m["after"] / 24:    # else it was taken on board in the meantime
                        rows.append({"id": c["code"], "night": str(night), "hours": h, **m})
    return rows, left


def told(rows, left, trackers, since):
    """The result in a few lines."""
    if not rows:
        yield "Nothing could be asked." if left else f"No line of the table is a day later than a night whose winds and currents the record keeps. It keeps them since {since}."
    else:
        asked = len({r["id"] for r in rows})
        yield (f"{f'{asked} of ' * (asked < trackers)}{trackers} tracker{'s' * (trackers > 1)}, cut off at midnight on {len({r['night'] for r in rows})} of the last nights, as if silent from then on.\n"
               "The later lines of your own table say where each one really was.\n\n"
               "after   cases   its last place   its old speed   our map   inside our 90% area")
        for h in HORIZONS:
            m = [r for r in rows if r["hours"] == h]
            if m:
                stayed, kept, miss = (f"{np.median([r[k] for r in m]):.1f} km" for k in ("stayed", "kept", "miss"))
                yield f"{h:>3} h {len(m):>8} {stayed:>16} {kept:>15} {miss:>9} {sum(r['inside'] for r in m):>13} of {len(m)}"
        yield "\n" + ("These are typical values, half of the cases were better." if len(rows) >= FEW else "So few cases prove nothing.") + \
            " The files have learned from small drifting buoys only."
    for why, n in left.items():
        yield f"Left out {n} time{'s' * (n > 1)}, because {REFUSED[why]}."
