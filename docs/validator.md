# Validator guide

A validator asks, runs the files, looks up the truth, scores and pays. All of that is one job that is started four times a day.

## You do not believe us? Check

No wallet, no account.

```bash
pip install git+https://github.com/furkan3152/last-ping

lastping verify 2026-12-10 --record https://furkan3152.github.io/last-ping-record/rehearsal
lastping verify all                                                      # all live nights
```

For every night this recomputes, from the public record:

1. the hash of the question
2. the answers of every published file, by running it again
3. the fingerprint of all answers, which is on the chain since before the truth was known
4. the scores
5. the payment that followed

With `--rebuild` it also builds the question again from the buoy reports and the public maps, and compares it bit by bit. That needs
`pip install "lastping[data] @ git+https://github.com/furkan3152/last-ping"` and downloads about 100 MB a night.

Differences are printed line by line. If you find one, please open an issue: it is the most useful thing you can do for us.

## Run it beside us

A small Linux machine is enough: one processor core, 2 GB of memory, 10 GB of disk.

```bash
pip install "lastping[data,chain] @ git+https://github.com/furkan3152/last-ping"
lastping join --wallet validator
lastping run --record ./record --wallet validator --every 6
```

Leave out the wallet and add `--no-chain` to watch without paying anybody.

For a server there is a ready set of files in [deploy](../deploy).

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

It can be stopped at any moment and started again at any time. Nothing is done twice, nothing is left half written.

### What you should know

- Start it at least every 12 hours. Weights lapse after 5,000 blocks, about 16 hours.
- HYCOM deletes its forecasts after about nine days. The job keeps a small copy of what it used in `raw/`.
- Files of strangers run in a separate process that gives up root, may not open any file or connection, and is stopped after 5
  seconds or at 1 GB. This works on Linux. Do not run a validator on another system.
- A second validator that starts later needs the locks of the past. Copy the public record first and continue from there. A lock
  disappears from the chain when its owner writes a new one, the record keeps them all.

## Keys

The job needs the hotkey of the validator only. The owner's coldkey is needed once, to open the subnet with
[tools/open_subnet.py](../tools/open_subnet.py), and does not belong on the server.
