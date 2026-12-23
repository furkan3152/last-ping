# Miner guide

A miner is one file. You train it, examine it at home, put it on the web and write its fingerprint to the chain. Then you can
switch your computer off.

## 1. Train and examine

Works on Windows, macOS and Linux with Python 3.11 or newer. No graphics card.

```bash
pip install "lastping[train] @ git+https://github.com/furkan3152/last-ping"

lastping train my.onnx --until 2026-12-05     # downloads the published training set (56 MB) once, then learns for a minute
lastping exam my.onnx                         # the last 14 finished nights, scored exactly as the subnet does it
```

On Linux add `--extra-index-url https://download.pytorch.org/whl/cpu` to the first line. Otherwise pip also downloads several gigabytes of
graphics card software that nobody needs here.

`--until` keeps the last nights out of the training, so that the exam is fair. `lastping exam` prints your score, the score of the best
file so far, the difference in search area, and how many five-night exams you would have passed.

This trains the starter network that every miner is given. It will not pass: it has to beat the best file so far by 2%.

## 2. Make it better

`--kind` offers what we have tried ourselves:

| Kind | What it is | Against the one above |
|---|---|--:|
| `plain` | formula: track, current and wind, weighted | |
| `starter` | small network on a few hand-made features | 24% less sea |
| `strong` | formula with 1,368 inputs | 5% less |
| `wind` | network that also sees how this very object followed the wind on past days | 11% less |

Averaging five `wind` networks and training on more start hours gave another 3%.

You are free to do something entirely different. Only the file counts. Ideas we have not tried, or not far enough:

- more seasons. Our training set covers ten weeks. `lastping dataset` builds one from the public sources for any nights that they still hold
- reading the whole track with a network instead of features made by hand
- treating buoys with and without a sea anchor differently. Their tracks give them away
- tides and the daily turn of the wind near the coast

When live nights are finished they become training material: `lastping dataset 2026-12-24 2027-01-05 new.npz --from-record https://furkan3152.github.io/last-ping-record`

## 3. What the file must look like

One ONNX file. `lastping exam` checks all of this.

| Rule | Limit |
|---|---|
| size | 10 MB, everything inside the file |
| operators | standard ONNX only |
| time | 5 seconds of one processor core for all questions of a night |
| memory | 1 GB |
| output | one, called `maps`, shape `[1, 3, k, 6]` with `k` up to 5 |

It is asked one question at a time and may use any of these inputs, all `float32`:

| Input | Shape | Meaning |
|---|---|---|
| `track` | 1, 121, 2 | km east and north of the last position, hour by hour back in time. Row 0 is the last report |
| `track_ok` | 1, 121 | 1 where that hour is known |
| `wind` | 1, 33, 2 | wind at 10 m, m/s east and north, every 6 hours from -120 to +72 |
| `current` | 1, 4, 5, 5, 2 | HYCOM surface current, m/s, at -36, +12, +36 and +60 hours, on a grid 40 km apart around the last position. Rows go north, columns go east |
| `current_ok` | 1, 4, 5, 5 | 0 over land |
| `satellite`, `satellite_ok` | 1, 5, 5, 2 and 1, 5, 5 | current seen by satellite two days earlier, same grid |
| `place` | 1, 3 | latitude, longitude, age of the last report in hours |

Each row of `maps[0, h]` is one ellipse for 24, 48 or 72 hours: weight, km east, km north, size 1, size 2, angle of axis 1 from east
towards north. Weights are positive and sum to 1. The shape is a Student t with 4 degrees of freedom, so it has soft, wide edges.

## 4. Enter

This part needs Linux, macOS or [WSL 2](https://learn.microsoft.com/windows/wsl/install), because the Bittensor library has no
Windows version.

```bash
pip install "lastping[chain] @ git+https://github.com/furkan3152/last-ping"
btcli wallet create -w miner -H default           # write the words down, they are the only way back
btcli wallet balance -w miner -n test             # shows your address. Joining costs a small amount of test TAO

lastping join --wallet miner
lastping lock my.onnx --url https://example.org/my.onnx --wallet miner
```

The address must serve this very file over https until the first night has been asked. A file in a public GitHub repository will
do: use the "raw" address. `lastping lock` downloads it first and refuses if a single byte differs.

You have no test TAO? Ask in the [Bittensor Discord](https://discord.gg/bittensor), or open an issue here.

## 5. Wait eight days

| Day | What happens |
|---|---|
| 0 | you lock |
| 1 to 5 | your file answers five nights |
| 8 | the last buoys of your exam report, the verdict falls |
| from then on | if you passed you are measured and paid every day |

`lastping status` shows the line. The same is on the [page](https://furkan3152.github.io/last-ping/#champions).

## What you earn

The pool is the miners' share of the subnet's emission. You earn the part `ln(area before you / your area) / ln 2` of it:

| You need less sea by | 2% | 5% | 10% | 20% | 50% |
|---|--:|--:|--:|--:|--:|
| Part of the pool | 2.9% | 7.4% | 15.2% | 32.2% | 100% |

You keep it while your step still holds, no matter who comes after you. If you do not pass you earn nothing and may lock again.
You have one file in the exam at a time: a new lock takes the place of a file of yours that is still in its exam.

On the testnet the coins have no value. You would do it to be on the line, or for the fun of beating the sea.

## House rules

- One person, one honest account. A second one brings no advantage.
- The file becomes public when you lock it. The record keeps a copy, and anybody may build on it.
- The owner's own entries carry a label. They follow the same rules, and the chain burns whatever the owner's key would earn.
