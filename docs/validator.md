# Validator guide

A validator asks, runs the files, looks up the truth, scores and pays. All of that is one job that is started five times a day.

## You do not believe us? Check

No wallet, no account, no graphics card. One night takes about half a minute.

```bash
python3 -m venv lp && . lp/bin/activate   # Windows: py -m venv lp, then lp\Scripts\activate
pip install https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip

lastping verify 2026-12-09 --record https://furkan3152.github.io/last-ping-record/rehearsal      # one night of the rehearsal
lastping verify 1                                                                                # the newest live night
lastping verify 30                                                                               # the newest 30
```

If everything is in order, it says `everything matches`. Change one digit in your copy of a night, and it says where. If something can only be taken from the validator's word, it says `everything that can be proven matches`, and names each such case below.

It begins with **the whole record**: is every night there since the start, and does each payment belong to a finished night? Do the payments stand in the order in which they were sent? Does the page show the same numbers as the record?

Then, for every night, it recomputes from the public record:

1. the hash of the question
2. whether everybody who was in the race was asked, with the file whose hash stands in the lock
3. the answers of every file, by running it again. If the record says that a file was too slow or broken, that is tried as well: too slow means slower than our strong
   formula by a fixed factor, so your computer can judge it too. Only between two and four times it cannot be sure, and says so. A file that is missing in the record is reported
4. the fingerprint of the question and all answers
5. the scores
6. the payments that were sent on that day: what each file had earned, from every night that was finished by then, and the weights that follow from it
7. the maps, tracks and places that the page shows of this night

That shows that the record fits itself. Two more checks show that it fits the world:

```bash
pip install "lastping[data,chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"

lastping verify 5 --rebuild              # the newest five nights against NOAA and HYCOM, about 100 MB of downloads a night
lastping verify all --chain              # all nights against the Bittensor chain
```

| With | What is compared |
|---|---|
| `--rebuild` | The question is built again from the reports and the maps. The reports are fetched again from NOAA, and every buoy is compared, in both directions: was one invented, left out or moved? The same for the places after 24, 48 and 72 hours. Then the whole night is asked once more with the public data of today, to see whether every file keeps its lead. The winds are always downloaded again, and the maps of the currents are compared with the ones that HYCOM and NOAA publish. |
| `--chain` | Every lock of the record, whatever nights you ask for, and every lock that stood on the chain at the midnights of these nights. Who was registered on that morning. The fingerprint, as it stood there before anybody could know the truth. The weights, as the chain held them after the very block of the payment, and that no others were sent before, between or afterwards. |

Old nights can be compared too: NOAA has an archive of these reports that goes back for years. It corrects a few positions later on. The command
says how many buoys are others now, and lets up to 3% of them pass, as long as they move no file by 1% against another, half of what it takes to get in. From half a percent on it names the file.

**The maps of the currents can be compared for some days only.** HYCOM deletes its forecasts after about nine days and keeps only the first hour of each. NOAA replaces each satellite map once a day, around midday UTC, for about five days. On
24 December the first new version differed by 24% from the one that our night had been asked with, and the maps of two neighbouring days differ by a third. So only on the same morning the copy has to be NOAA's to the last digit. Later the command
says how much the new map differs, and asks the night again with it. If that moves a file on the line by 3% against another, it is called wrong. From 1% on it is named.

**What only the validator knows.** That a file was not at its address in time, for example, or that a source did not answer and a night was never asked.
The command names every such case below its result. [What it compares and what not](design.md#what-a-cheat-would-try), and [against which lies it was tried](../tests/test_lies.py).

A job on GitHub does both checks [once a day](https://github.com/furkan3152/last-ping/actions/workflows/check.yml), on a machine that is not ours. It is planned for 08:10 UTC, but GitHub can start it hours later. If NOAA has replaced its map by then, the night is compared with the new one,
and the command says how much that one differs. You can also press [one button on the page](https://lastping.org/check), and your own browser recomputes a night without installing anything.

Differences are printed line by line. If you find one, please open an issue: it is the most useful thing you can do for us.

### Compare two validators

Every validator keeps its own record. Two of them can be put side by side:

```bash
lastping compare https://furkan3152.github.io/last-ping-record ./record
```

It prints for every night how many buoys both have asked about, how many places both know, how far the score of any file differs, and at the end what each file
would be paid by one and by the other. [We tried it](evidence.md#a-second-validator-with-its-own-downloads).

## Run it beside us

A small Linux machine is enough: one processor core, 2 GB of memory, 10 GB of disk. Three of the four validators that vote today are ours, so every one from outside is worth a lot to us. We don't pay for it, and nobody gives us a key.

It needs Python 3.11 or newer and git. Nobody has to be root.

**First a wallet, on your own computer.** It prints secret words. Write them down and show them to nobody, us included. Do you mine here already? Then take a new wallet all the same, so that the two stay apart.

```bash
python3 -m venv lp && . lp/bin/activate            # Debian and Ubuntu may ask for: sudo apt install python3-venv
pip install "lastping[data,chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"      # brings btcli along
btcli wallet create -w validator -H default
btcli wallet balance -w validator -n test                                          # shows the address of the coldkey, it begins with 5
```

**Then test coins.** Paste that address into [the faucet](https://taoswap.org/testnet-faucet). It is free, and the coins are worth nothing. The place in the subnet and the stake below need less than one test TAO. Then, still on your own computer:

```bash
lastping join --wallet validator
btcli stake add --netuid 775 --amount-tao 0.02 -w validator -n test                # without stake there is no permit, and without a permit no vote
```

**Then the server.** Copy one file there and nothing else, `~/.bittensor/wallets/validator/hotkeys/default`, to the same place. The coldkey and the secret words stay at home.

```bash
python3 -m venv lp && . lp/bin/activate
pip install "lastping[data,chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"
git clone --depth 1 https://github.com/furkan3152/last-ping-record record          # right before the first run, about 1.2 GB
lastping run --record ./record --wallet validator                                  # one pass, to see that it works
```

**Then let it run by itself.** `crontab -e`, and add this line. It goes on when you log out and when the machine restarts. The hours are UTC, so look with `date` whether your server's clock is too.

```
35 1,7,9,13,19 * * * cd $HOME && lp/bin/lastping run --record record --wallet validator >> lastping.log 2>&1
```

**When does your vote count?** The place comes at once, the permit with the next epoch, at most 72 minutes later, and the chain takes the first weights about 20 minutes after you have joined. So the first vote goes out with one of the next passes, on the same day. `python tools/private_chain.py --show 775 --network test` lists who votes, and [our page](https://lastping.org/champions) shows your row
after our next pass.

**How much does it weigh?** Little. The chain counts votes by stake. Ours stood at 96.5%, 1.7% and 1.7% on 1 January 2027, so the first one decides alone, and a small stake beside it moves no payment. What a validator from outside changes is something else: the first record of the nights that is not ours, made with its own downloads.
`lastping compare` then shows everybody whether we have told the truth.

Do not leave out the line with `git clone`. A new validator needs the locks and the nights of the past, so it takes the public record along and goes on from there. From then on your job downloads everything for itself.

`join` and `stake add` are signed by your coldkey, the passes by the hotkey. Leave out the wallet and add `--no-chain` to watch without paying anybody.

**Show it to others.** Put the results into a public repository of your own. These files are enough to compare, and there is no key among them:

```bash
mkdir -p mine && cp -r record/*.json record/nights mine/                           # then push the folder "mine" to your GitHub
lastping compare https://furkan3152.github.io/last-ping-record ./record
```

A night is finished three days after it was asked, so the first one of your own shows up in the comparison then. If yours differs from ours, we publish that as well.

Do you want to publish every pass before it is signed? Then let the job run twice: first with `--unsigned`, which asks, answers and scores but signs nothing, and once more without it after you have published. So nothing stands on the chain that nobody can look
up, even if your machine dies in between. Our [server job](../deploy) does it this way.

For a server there is a ready image in [deploy](../deploy). It makes its own keys and costs about a dollar a month.

### What the job does

Each start is one pass over everything that is still missing:

| Step | When | What is written |
|---|---|---|
| locks | from the first block after midnight UTC | `entries.json`, a copy of every locked file in `files/` |
| ask | from 06:00 UTC, once NOAA's list covers the night | `nights/<date>/package.npz` |
| answer | right after | `nights/<date>/maps/`, `night.json` with the fingerprint, the fingerprint on the chain |
| learn | 30, 54 and 78 hours after midnight | `truth-24.npz`, `truth-48.npz`, `truth-72.npz` |
| score | after the last truth | `scores.json` |
| pay | every start | weights on the chain, `line.json`, `payments.jsonl` |
| serve | once a night | maps for buoys that really went silent (`silent.json`) and for weather buoys that are adrift (`adrift.json`, and in `watch/` for other map software, with a feed). `status.svg`, a small picture of how the nights stand, is made at every start. Nobody is paid for these, and trouble here never stops the exam |

It can be stopped at any moment and started again at any time. Nothing is done twice, nothing is left half written.

### What you should know

- Start it at least every six hours, and once more at about nine in the morning UTC. The line for `crontab` above does that. Weights lapse after 5,000 blocks, about 16 hours. And NOAA's list grows in steps: on 26 December it did not cover the night at 07:21 UTC and did at 07:51. When it does not, the job waits for its next start. The start before that, at 06:50, is there to copy the miners' files.
- The chain takes no weights from a new validator at first. It has to be registered for 100 blocks, about 20 minutes, and it needs a permit. The chain gives one only to a key with stake, once in 360 blocks, 72 minutes. If your first pass comes earlier, the chain calls it a bad request. The job writes that into the record and ends with 1. The next pass pays.
- HYCOM deletes its forecasts after about nine days, and NOAA replaces its satellite maps. The job keeps a small copy of what it used in `raw/`, for 16 days, so that others can check it. Leave it there.
- A night has to be asked within 24 hours of its midnight, or its fingerprint comes after the first truth and the night does not count.
- Files of strangers run in a separate process that gives up root, may not open any file or connection, and is stopped when it takes four times as long as our strong formula
  or needs more than 1 GB. They have 3 MB at most. This works on Linux. Do not run a validator on another system.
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
