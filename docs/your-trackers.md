# Test it on your own trackers

Our numbers come from small drifting buoys. Do the maps hold for what you have at sea? A tracker that still reports can say it: hide the end of its track, draw
the map from the rest, and look where it really was. It costs nothing, you do not have to ask us, and no track leaves your computer.

## One tracker, in the browser

Open [the page](https://furkan3152.github.io/last-ping/#silent), drop its track as a CSV or GPX file, and press "Test it". The page hides the last day of the
track, the last two and the last three, and after a few seconds it shows how far off each map was.

## A whole fleet, one command

With Python 3.11 or newer:

```bash
python3 -m venv lp && . lp/bin/activate          # on Windows: py -m venv lp, then lp\Scripts\activate
pip install https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip
lastping trial fleet.csv
```

The table has the columns id, time (UTC), latitude and longitude. Each tracker is cut off at every midnight whose winds and currents our public record still has:
the last 16, and none before 23 December 2026. This is the answer for 60 buoys that we drew by lot from NOAA's public list on 25 December 2026:

```
after   cases   its last place   its old speed   our map   inside our 90% area
 24 h      116          15.7 km         10.9 km    5.8 km           112 of 116
 48 h       58          30.4 km         27.9 km   13.6 km            54 of 58
```

The three columns in the middle say how far away the tracker really was from the place of its last report, from a guess with its old speed, and from the middle of
our map. They are typical values: half of the cases were better.

## Old cases, since August 2024

```bash
git clone https://github.com/furkan3152/last-ping && cd last-ping && pip install -e ".[data]"
python tools/adrift.py --tracks old.csv --files five-networks=src/lastping/files/five-networks.onnx
```

This fetches the winds and currents of that time from public archives. A track of one week took a minute. With the same script we have tested the map on [five
weather buoys that tore loose](evidence.md#weather-buoys-that-tore-loose) and on [an underwater glider](evidence.md#a-glider-that-could-not-dive).

## What it can tell you

One track proves little, twenty say something. The model files have learned from small drifting buoys only, and a thing with a long line or a deep net drifts with
deeper water. If the map is bad for yours, we would like to know: [open an issue](https://github.com/furkan3152/last-ping/issues).
