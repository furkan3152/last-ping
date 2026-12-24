# Validator guide

A validator asks, runs the files, looks up the truth, scores and pays. All of that is one job that is started four times a day.

## You do not believe us? Check

No wallet, no account, no graphics card. The first line needs a minute, the second about twenty seconds.

```bash
pip install git+https://github.com/furkan3152/last-ping

lastping verify 2026-12-10 --record https://furkan3152.github.io/last-ping-record/rehearsal      # one night of the rehearsal
lastping verify 30                                                                               # the newest 30 live nights
```

If everything is in order, the last line says `everything matches`. Change one digit in your copy of a night, and it says where.

For every night this recomputes, from the public record:

1. the hash of the question
2. the answers of every published file, by running it again. If the record says that a file was too slow or broken, that is tried as well
3. the fingerprint of the question and all answers
4. the scores
5. what each file had earned, and the weights that follow from it

That shows that the record fits itself. Two more checks show that it fits the world:

```bash
pip install "lastping[data,chain] @ git+https://github.com/furkan3152/last-ping"

lastping verify 5 --rebuild              # the newest five nights against NOAA and the public maps, about 100 MB of downloads a night
lastping verify all --chain              # all nights against the Bittensor chain
```

| With | What is compared |
|---|---|
| `--rebuild` | The question is built again from the reports and the maps. The reports themselves are fetched again from NOAA, and every buoy is compared, in both directions: none invented, none left out, none moved. The same for the places after 24, 48 and 72 hours, and what a difference would do to the lead of each file. |
| `--chain` | Every lock that stood on the chain at that midnight, with its time. The fingerprint, as it stood there before anybody could know the truth. The weights, as the chain held them after the very block of the payment. |

NOAA lists the reports of the last 30 days, so `--rebuild` compares nights that are not older than three weeks. A few positions are corrected by NOAA later on. The command
names every buoy that has moved and judges only by the effect on the scores.

GitHub does both checks for us [once a day](https://github.com/furkan3152/last-ping/actions/workflows/check.yml), on a machine that is not ours. You can also press
[one button on the page](https://furkan3152.github.io/last-ping/#check), and your own browser recomputes a night without installing anything.

Differences are printed line by line. If you find one, please open an issue: it is the most useful thing you can do for us.

### Compare two validators

Every validator keeps its own record. Two of them can be put side by side:

```bash
lastping compare https://furkan3152.github.io/last-ping-record ./record
```

It prints for every night how many buoys both have asked about, how many places both know, how far the score of any file differs, and at the end what each file
would be paid by one and by the other. [We tried it](evidence.md#a-second-validator-with-its-own-downloads).

## Run it beside us

A small Linux machine is enough: one processor core, 2 GB of memory, 10 GB of disk.

```bash
pip install "lastping[data,chain] @ git+https://github.com/furkan3152/last-ping"
lastping join --wallet validator
lastping run --record ./record --wallet validator --every 6
```

A new validator needs the locks and the nights of the past. So take the public record along when you start, and go on from there:

```bash
git clone --depth 1 https://github.com/furkan3152/last-ping-record record
```

From then on your job downloads everything for itself. `join` is signed by your coldkey. Do that step on your own computer and copy only the hotkey to the server. Leave out the wallet and add
`--no-chain` to watch without paying anybody.

For a server there is a ready image in [deploy](../deploy). It makes its own keys and costs about a dollar a month.

### What the job does

Each start is one pass over everything that is still missing:

| Step | When | What is written |
|---|---|---|
| locks | from the first block after midnight UTC | `entries.json`, a copy of every locked file in `files/` |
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
  seconds of processor time or at 1 GB. They have 3 MB at most. This works on Linux. Do not run a validator on another system.
- A second validator that starts later needs the locks of the past, that is why it begins with a copy of the public record. A lock
  disappears from the chain when its owner writes a new one, the record keeps them all.
- A miner may show its file to one validator and not to the other. Then your job takes the file from our public record, or from any other that you name with `--beside`. You
  need not trust that record: the seal on the chain says whether it is the right file.
- The locks are read as they stood at the last block before midnight UTC, so all validators see the same ones. That asks the chain about the past. The public testnet
  server remembers everything. An ordinary node of the main network remembers about 50 minutes, so there the job needs an archive node: `--network` takes its address.
- Two honest validators pay nearly the same, also when each one downloads for itself: [0.03% of the pool apart at most](evidence.md#a-second-validator-with-its-own-downloads) in our
  test. `lastping compare ANOTHER_RECORD MY_RECORD` shows it night by night. One that lies is not heard as long as the honest ones hold more stake.
  [We tried it with four](evidence.md#four-validators-one-copies-one-lies), and `python tools/private_chain.py` repeats that on your own computer.
- Every validator writes the fingerprint of the night to the chain, sealed to its own hotkey. A night whose fingerprint did not get there before the first truth does not count.

## Keys

The nightly job signs with the validator's hotkey only. No coldkey belongs on that machine. The owner's coldkey is needed once, to open
the subnet with [tools/open_subnet.py](../tools/open_subnet.py).
