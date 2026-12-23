# Validator guide

A validator asks, runs the files, looks up the truth, scores and pays. All of that is one job that is started four times a day.

## You do not believe us? Check

No wallet, no account, no graphics card. The first line needs a minute, the second about twenty seconds.

```bash
pip install git+https://github.com/furkan3152/last-ping

lastping verify 2026-12-10 --record https://furkan3152.github.io/last-ping-record/rehearsal
lastping verify all                                                      # all live nights
```

If everything is in order, the last line says `everything matches`. Change one digit in your copy of a night, and it says where.

For every night this recomputes, from the public record:

1. the hash of the question
2. the answers of every published file, by running it again
3. the fingerprint of the question and all answers
4. the scores
5. the payment that followed

Two more checks, if you want to be sure that we did not cheat with the date or the question:

```bash
pip install "lastping[data,chain] @ git+https://github.com/furkan3152/last-ping"

lastping verify all --chain              # looks up the block in which each fingerprint was written: before anybody knew the truth?
lastping verify 2026-12-23 --rebuild     # makes the question again from the buoy reports and the public maps, 100 MB of downloads
```

`--rebuild` also fetches the buoy reports again from NOAA and compares every single buoy, so that we cannot have invented one. NOAA lists the last 30
days. Take a night that is not older than three weeks.

GitHub does the first check for us [once a day](https://github.com/furkan3152/last-ping/actions/workflows/check.yml), on a machine that is not ours. You can also press
[one button on the page](https://furkan3152.github.io/last-ping/#check), and your own browser recomputes a night.

Differences are printed line by line. If you find one, please open an issue: it is the most useful thing you can do for us.

## Run it beside us

A small Linux machine is enough: one processor core, 2 GB of memory, 10 GB of disk.

```bash
pip install "lastping[data,chain] @ git+https://github.com/furkan3152/last-ping"
lastping join --wallet validator
lastping run --record ./record --wallet validator --every 6
```

`join` is signed by your coldkey. Do that step on your own computer and copy only the hotkey to the server. Leave out the wallet and add
`--no-chain` to watch without paying anybody.

For a server there is a ready image in [deploy](../deploy). It makes its own keys and costs about a dollar a month.

### What the job does

Each start is one pass over everything that is still missing:

| Step | When | What is written |
|---|---|---|
| locks | every start | `entries.json`, a copy of every locked file in `files/` |
| ask | from 06:00 UTC | `nights/<date>/package.npz` |
| answer | right after | `nights/<date>/maps/`, `night.json` with the fingerprint, the fingerprint on the chain |
| learn | 30, 54 and 78 hours after midnight | `truth-24.npz`, `truth-48.npz`, `truth-72.npz` |
| score | after the last truth | `scores.json` |
| pay | every start | weights on the chain, `line.json`, `payments.jsonl` |
| serve | once a night | maps for buoys that really went silent (`silent.json`) and for weather buoys that are adrift (`adrift.json`). Nobody is paid for these, and trouble here never stops the exam |

It can be stopped at any moment and started again at any time. Nothing is done twice, nothing is left half written.

### What you should know

- Start it at least every 12 hours. Weights lapse after 5,000 blocks, about 16 hours.
- HYCOM deletes its forecasts after about nine days. The job keeps a small copy of what it used in `raw/`.
- Files of strangers run in a separate process that gives up root, may not open any file or connection, and is stopped after 5
  seconds or at 1 GB. This works on Linux. Do not run a validator on another system.
- A second validator that starts later needs the locks of the past. Copy the public record first and continue from there. A lock
  disappears from the chain when its owner writes a new one, the record keeps them all.
- Two honest validators send the same weights, because every number comes from public data. One that lies is outvoted and loses its trust:
  [we tried it with three](evidence.md#three-validators-one-of-them-lies). `python tools/private_chain.py --record record/rehearsal` repeats that on your own computer.

## Keys

The nightly job signs with the validator's hotkey only. No coldkey belongs on that machine. The owner's coldkey is needed once, to open
the subnet with [tools/open_subnet.py](../tools/open_subnet.py).
