"""Does the map hold when a buoy really goes silent?

In the nightly exam the buoys go on reporting. This tool looks for the real thing in the public list of past nights: buoys that sent
nothing for a whole day. It does with them what the live service does every night (src/lastping/watch.py): a map from the last ping on,
and a look at the first place where the buoy was heard again within three days.

    python tools/silences.py --files strong five-networks --cache cache

With --write the maps and marks are kept in the record for the page, each night with the file that led the line on that night.
"""

import argparse
import datetime as dt
import functools

import numpy as np

from lastping import watch
from lastping.config import RECORD_URL, WIND_HOURS
from lastping.record import open_record
from lastping.sources import Reports, Sources, midnight
from lastping.view import world


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--files", nargs="+", default=["strong", "five-networks"], help="names of files on the line")
    a.add_argument("--cache", default="cache", help="folder for the public reports and maps")
    a.add_argument("--first", type=dt.date.fromisoformat, default=dt.date(2026, 11, 25))
    a.add_argument("--last", type=dt.date.fromisoformat, default=dt.date(2026, 12, 21))
    a.add_argument("--offline", action="store_true", help="use only what is in the cache already")
    a.add_argument("--write", action="store_true", help="keep the maps in the record, which must be a folder")
    a = a.parse_args()
    record, sources = open_record(a.record), Sources(a.cache, offline=a.offline)
    sources.reports = functools.cache(sources.reports)                                  # each day is read once
    line = record.read("index.json")["line"]
    entries = [next(e for e in line if k in (e["key"], e["hotkey"])) for k in a.files]
    world_of = functools.lru_cache(8)(lambda n: watch.World(world(n, sources, WIND_HOURS, max_age=3)))
    leaders = [(dt.date.min, [e for e in line if e["base"]][-1])] + [(dt.date.fromisoformat(e["days"][-1]) + dt.timedelta(days=3), e)
                                                                     for e in line if e["status"] == "champion"]
    silent, heard = 0, {e["key"]: [] for e in entries}
    for k in range((a.last - a.first).days + 1):
        night = a.first + dt.timedelta(days=k)
        worlds = lambda t: [world_of(n) for n in sorted({night, *[night - dt.timedelta(days=d) for d in (1, 2)
                                                                  if midnight(night - dt.timedelta(days=d)).timestamp() <= t][:1]})]
        after = Reports.join([sources.reports(night + dt.timedelta(days=d)) for d in (1, 2)])
        for e in entries:
            rows = watch.draw_silent(night, sources.track_reports(night, days=7), worlds, record.file(e["sha256"]), e["key"])
            back = [watch.heard_again(r, after) for r in rows]
            heard[e["key"]] += [b for b in back if b and b["inside"] is not None]
        if a.write:
            leader = [e for day, e in leaders if day <= night][-1]
            rows = watch.draw_silent(night, sources.track_reports(night, days=7), worlds, record.file(leader["sha256"]), leader["key"])
            record.write(f"nights/{night}/silent.json", [r | {"heard": watch.heard_again(r, after)} for r in rows])
        silent += len(rows)
        print(f"{night}: {len(rows)} went silent, {sum(b is not None for b in back)} of them were heard again", flush=True)
    one = heard[entries[0]["key"]]
    print(f"\n{silent} times a buoy went silent for a day or longer. In {len(one)} of these cases it was heard again within three days, after "
          f"{np.median([b['after'] for b in one]):.0f} hours and {np.median([np.hypot(*b['xy']) for b in one]):.0f} km from the last ping (median).\n")
    print("| | inside the 90% area | typical miss | typical area until found |\n|---|--:|--:|--:|")
    for e in entries:
        b = heard[e["key"]]
        print(f"| {e['label'].get('name', e['key'])} | {sum(x['inside'] for x in b)} of {len(b)} | {np.median([x['miss'] for x in b]):.1f} km | "
              f"{np.median([x['swept'] for x in b]):,.0f} km² |")


    if a.write:
        record.write("index.json", record.read("index.json") | {"silent": watch.summary(record)})


if __name__ == "__main__":
    main()
