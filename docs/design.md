# Design

One sentence: **every night the sea asks over a thousand questions, locked model files answer them, and a file is paid for the
part of the search area that it removes and nobody removed before.**

All numbers in this text live in [src/lastping/config.py](../src/lastping/config.py).

## The question

At 00:00 UTC every buoy that is drifting somewhere on Earth is treated as if it had just gone silent. A model is told:

- where it was, hour by hour, for the last five days
- the wind at its place for those five days, and the wind forecast for the next three
- the ocean current around it, measured and forecast, and the current seen by satellite
- its latitude and longitude

It is not told which buoy it is, or the date. Everything it is told was public before midnight.

The question is frozen at 06:00 UTC. Six rules decide which buoys are asked about, and they are applied before anybody knows the
answer:

| Rule | Why |
|---|---|
| last report within 2 hours before midnight | the start point must be fresh |
| at least 24 hours of track | without a track there is nothing to learn from |
| moved at least 3 km in 48 hours | leaves out stranded and moored buoys |
| not at the very same position for 6 hours | leaves out broken GPS |
| not faster than 260 km in the last day | leaves out buoys that are still on a ship |
| two codes that stay within 2 km for 48 hours count once | one object, one question |

That leaves 1,140 to 1,180 questions a night. With fewer than 500 the night is skipped.

**Every miner gets the same questions, and gets all of them.** Some buoys are simply harder than others. We split the buoys of a night
into two random halves and scored one and the same file on both: the halves differ by 5.5% on a typical night, and still by 2.6% over five
nights (`tools/evidence.py`). That is more than the 2% a new file has to win by. With separate questions, luck would decide. With the same questions it cancels
out. Nothing leaks by this, because the answer lies in the future for everybody.

## The answer

A map each for 24, 48 and 72 hours after midnight. Each map is made of up to five soft ellipses, each with a weight, a centre, two
sizes and an angle. That is enough for a crooked or split search area, small enough to publish, and quick to draw on a phone.

## The score

The loss of one answer is `-ln(probability per km² at the true place)`. The score of a night is the mean over all buoys and all
three times.

- **It rewards honesty.** A map that sounds more certain or less certain than it is loses. There is no trick with a better
  expected score than drawing what the model really believes.
- **It has a plain meaning.** `exp(difference)` between two files is how much more or less sea has to be searched. A loss that is
  lower by 0.69 means half the area.
- **One question cannot decide a night.** An ellipse smaller than 1 km counts as 1 km, and 1% of every map is spread over every place a drifting
  object can reach. On top of that no answer counts as more than 3 better or worse than the answer of our strong formula, which is 20 times
  less or more sea. For honest files that limit hardly exists: it touches fewer than 0.2% of their answers.

## The line of champions

**Getting in: a race without an end.** A miner locks a file. From the next midnight on it answers every night. As soon as it needs at
least 2% less sea than the best of *all* files before it, measured over the latest five nights in a row, it is on the line. Until then it
stays in the race and is compared again every night. The order is the order on the chain: block, then place inside the block. What stands on
the chain at the last block before midnight UTC counts for the coming night, so every validator sees the same locks, whenever it looks. A miner can
have three files in the race, the newest three, and add one a day.

A night without a valid answer starts the row again, because even a good file can be too slow once on a busy machine. Five such nights
in a row, and the file is out.

**Getting paid.** Every day all champions are measured again on the same nights, at most the latest 14, all of them after the newest
champion's lock. The step of a file is how much better it is than the best file before it. A quarter less sea earns the whole pool:

```
step = best loss before it - its own loss
pay  = step / ln(4/3) × 0.5 ^ (days since this stretch of progress was first paid / 30)
```

| The step: less sea by | 2% | 5% | 10% | 15% | 20% | 25% |
|---|--:|--:|--:|--:|--:|--:|
| Pay on the first day, part of the pool | 7% | 18% | 37% | 56% | 78% | 100% |
| All in all, in days of the whole pool | 3 | 8 | 16 | 25 | 34 | 44 |

What nobody has earned is sent to the owner's key, where the chain burns it.

The pool is 41% of what the subnet pays out, as the chain sets it for a new subnet. Another 41% goes to validators and the people who stake
with them. The owner's 18% is burned on the testnet: no progress, no pay, also for the owner. What the owner takes on mainnet has to be
decided and written here before the move. What a step is worth in TAO: [miner guide](miner.md#5-what-you-earn).

### A place on the line is a patent, not a pension

*Can somebody who did good work once live on it for ever without working?* No. The pay for a step halves every 30 days. After three
months an eighth is left, after a year less than a thousandth. To go on earning, a miner has to bring the next step.

*Then why does the file stay on the line at all?* Because it is what the next file is measured against. If old files left, their step could be sold a
second time.

*Can the same step be sold twice in another way?* It could, until 24 December. Then we attacked our own rule with a chain of twins. A miner has one good
file and locks it anew every three days, as a slightly different file. Each twin can tell from the places of the buoys how old it is, and goes bad on
purpose after its fifth night, just when the next one gets in. Under our first rule every new twin started a fresh clock: over a year such a chain would have
taken [91 days of the whole pool for one step that is worth 14](evidence.md#which-rule-stops-what). Now not the file has a clock, but the stretch. Think of the
high water mark on a pier: the record knows how far the line has ever been paid, and since which night. Whoever brings the line back to an old mark
finds the old clock still running. The same chain of twins now gets 12 days, less than the honest file.

From this follows a promise that can be checked with a pencil: **all miners together never receive more for progress than its size.** If the best file ever paid needs a
quarter less sea than ours, all payments to everybody, for all time, add up to 44 days of the pool at most.

*Does the maker of a step lose it when somebody overtakes?* No. The next file is paid for what it adds, and the older step keeps its own pay
until that has faded.

*And if the sea changes?* A step is measured every day anew. One that no longer saves any sea earns nothing on that day. This has a price that we know: if
all files grow old together, because the sea or the maps have changed, then whoever only brings the old quality back finds old clocks and earns little.
The owner would then have to put a new starting point on the line, openly, with a date.

*What about a file that just misses the 2%?* It earns nothing, and it is public. Somebody else can add the missing bit and get in with the whole step. So the exam
at home says it plainly: below 2%, do not lock.

### What follows for an honest miner

- **Everybody starts from the best file.** Files are public after the lock. Building on a champion is allowed and wanted: the step
  that is added belongs to whoever adds it, the steps below stay with their makers.
- **No progress, no pay for miners.** Nobody is paid for being present. (Validators are: their part is set by the chain.)
- **What is burned today is the prize of tomorrow.** At the end of our [rehearsal](evidence.md#the-rehearsal) half of the pool had not been earned by
  anybody. Whoever brings the next step gets it from there, not from the others.

## What a cheat would try

| Attempt | What stops it | Tried |
|---|---|---|
| Copy the champion | The step is zero | Rehearsal: +0.0%, unpaid. Also on a private chain |
| Change every number by 1%, so that it looks like a new file | The step is zero | Rehearsal: +0.3%, unpaid |
| Train the published recipe again and hope | 2% over five nights | Rehearsal: +0.3%, unpaid. In the [luck race](evidence.md#luck) none of 23 got in |
| Join several published files into one | 2% is asked, and joining gives 1.4% | Rehearsal: -1.4%, unpaid |
| Draw smaller areas than the file believes | The score | Rehearsal: +2.1%, unpaid |
| Copy somebody's lock and be first | The lock holds `sha256(hotkey : sha256(file))`. It is worthless under any other hotkey | [tests/test_locks.py](../tests/test_locks.py) |
| Many accounts of one person | Sixty more copies of the best file change no payment at all. Under the usual rule, "pay everybody for how good the file is", they would take 97% | [table](evidence.md#which-rule-stops-what) |
| Cut one step into slices, or hold it back | The slices add up to the same sum. Whoever waits earns later or loses the step to somebody else | [tests/test_line.py](../tests/test_line.py) |
| Sell the same step again: a file that goes bad on purpose, and a twin that takes over | Every stretch of progress has one clock, which never starts again | [table](evidence.md#which-rule-stops-what): 12 days of the pool in a year, the honest file gets 14. Under our first rule it was 91 |
| Bet on broken GPS that never moves | Frozen buoys are not asked about, a position identical to the last one is no truth, and nothing under 1 km counts | tests |
| Hide something harmful in the file | It runs as an unprivileged process that cannot open a single file or connection, with 5 seconds and 1 GB. Only standard ONNX operators are accepted | tests |
| Fill the record with junk | A file has 3 MB at most, a miner has three files in the race, and files that are out leave the folder after 16 days | tests |
| Show the file to one validator only, so that honest validators pay differently | The others take it from the record of the first one. The seal on the chain says whether it is the right file | [tests/test_validator.py](../tests/test_validator.py) |
| Look up the answer | The truth lies in the future when files are locked and when they answer | |
| Own a buoy and steer it | See below | |
| A validator that lies to the others | Validators who agree with nobody are not heard | [Four validators](evidence.md#four-validators-one-copies-one-lies): trust in its vote 0.00 |
| A validator that copies the votes of others | [See below](#on-the-chain) | the same table: its fingerprint is worthless |
| A validator that favours a friend | Everything it writes can be compared with something it does not control, see below | [tests/test_check.py](../tests/test_check.py) |

**The trick with an own buoy.** Somebody could put a buoy to sea, tow it to a place that only the own file knows, and win on that question. What stands
against it is the limit per question. A night has about 3,400 known places. Two towed buoys are six of them, and even if the own file hits all six and everybody else misses
them completely, the files are at most 6 apart on each: 1% of sea, half of what an exam asks for. Without the limit it would have been up to 2.8%. Four towed buoys would be
enough, four boats that have to stay out there every day for as long as the pay is to last. And the record shows what every file answered for each buoy, so such a file stands
out: all of its gain comes from the same few questions.

**The validator is the one who could cheat best**, because it asks, marks and pays. So everything it does can be checked against something that it does not
control. This list is what `lastping verify --rebuild --chain` compares:

| A validator could | It is noticed because |
|---|---|
| change an answer or a score afterwards | the fingerprint of all answers stands on the chain before anybody knows the truth, in a block with a time |
| invent, move or leave out a buoy | every buoy of the night is fetched again from NOAA's list, in both directions |
| write down a wrong place, a little is enough to help a friend | the places are compared one by one, and what the differences do to every file's lead is worked out |
| say that a file was too slow or broken | the file is run again and timed against the others |
| leave out a lock, or date it back | the locks of that midnight are read from the chain again |
| write one payment into the record and send another | the weights are read from the chain, as they stood after that very block |
| throw away a night that went badly | a night counts or not by fixed rules, and one that was thrown away left its fingerprint on the chain |

GitHub does this check [once a day](../.github/workflows/check.yml), on a machine that is not ours. Our browser button does the part without the chain.

**Where the rules have a gap that we know.** Only a step larger than a quarter would gain by being cut in two, because no day pays more than the
whole pool. We would be glad to have that problem.

The rules are pure arithmetic in one file without network or disk: [src/lastping/line.py](../src/lastping/line.py).

## Why a subnet

- **The commodity is scarce and clear.** An honest map of where something is now. It either holds the object or it does not.
- **Hard to make, easy to check.** Better maps come from data, physics and patience. Checking a night takes half a minute, even inside a
  browser.
- **The truth comes from outside.** No validator has an opinion about a buoy. Two validators that downloaded for themselves paid
  [the same to within 0.03% of the pool](evidence.md#a-second-validator-with-its-own-downloads).
- **It cannot be finished.** Every night brings new weather, new water and new questions, at no cost. A single contest ends, as
  the one that inspired this did.
- **What remains is useful.** The champion is a file of about one megabyte. Anybody can download it and run it on a phone,
  without asking us.

## On the chain

| What | How |
|---|---|
| Lock of a file | `SetChannelCommitment`, channel 1: `lastping1:<seal>:<https address of the file>` |
| Fingerprint of a night | `Commitments.set_commitment`: `lastping1:<night>:<seal>`, signed by the validator's hotkey before the first truth |
| Payment | `SetWeights`, four times a day |
| Entry | `BurnedRegister` |

Everything else follows the chain's defaults, except three settings. New miners are protected for 65,535 blocks, about nine days,
because an exam takes eight. The owner's part is burned. And weights are set openly, without commit-reveal.

**Why not hide the weights from copiers?** Commit-reveal hides them for about an hour, and that helps where the right answer changes from hour to hour.
Ours changes a little once a day, so an old vote is nearly as good as a new one, and hiding would only make checking harder. Copying also saves next to
nothing here: the honest work of a night is half a minute of computing on a server for about a dollar a month.

What remains is a danger. If everybody copies one validator, nobody checks it. So a validator can prove that it did the work itself. Before the truth is
known it writes a fingerprint of the night's questions and answers to the chain, sealed to its own hotkey as a miner seals a file. Somebody else's fingerprint is
worthless under another key. And whoever waits for a published record, to make a fingerprint out of that, comes later than the record, and both times are public.

```bash
python tools/private_chain.py --show NETUID --network test        # stake, trust and fingerprint of every validator
```

The chain does not punish a copier by itself. It repeats the truth, so its vote is not wrong, only lazy. Whoever stakes can see it here and go elsewhere.

## When something breaks

- **A public source is late.** The steps that need it wait for the next start of the job, up to eight days. The rest goes on.
- **A report is corrected later.** We built the same question twice, 34 minutes apart. NOAA had changed the positions of 2 of 1,173 buoys
  in between. So a question is frozen once, and the reports it was made from stay in the record.
- **A file crashes or takes too long.** While it is in the race, its row starts again. Once it is a champion, it is given the starter's
  answer for that night. The first version of this rule threw a file out for one slow night. In our own rehearsal it hit a file on a
  night when the machine was busy, so we changed it and ran the rehearsal again.
- **The job is killed.** Every step looks at what is already in the record and does only what is missing. Files are never half
  written.
- **The server sleeps.** Weights stay valid for about 16 hours. The job runs every six.
- **A buoy never reports again.** Its question is dropped for everybody, with the reason in the record.
- **Too few buoys are heard again.** With fewer than 500 known places after 24, 48 or 72 hours a night does not count.
- **The fingerprint does not reach the chain in time.** Then nobody could tell later whether the answers are older than the truth. The night does not count.

## Costs

We measured a full night with five files, started from an empty folder: three and a half minutes, most of it waiting for 100 MB of downloads,
25 seconds of one processor core and 360 MB of memory. Each further file adds one to two seconds. There is no graphics card anywhere:
the files of the rehearsal were trained on four ordinary cores within minutes.

The data is free and public: buoys from NOAA OSMC, winds from NOAA GFS, satellite currents from NOAA AOML, ocean currents from HYCOM.

**If many miners come.** Computing is not the limit. 256 miners with three files each, all of them as slow as the rules allow, keep one core
busy for 64 minutes a night. Storage is.

**What grows is the record**, by 12 MB a night. Three quarters of it are copies of the ocean currents, which their owner deletes after nine
days, and a map of the world's winds and currents for the page. After 16 days both leave the folder and stay in its history. What remains of a
night is 2.4 MB, and 60 to 280 kB for the answers of each file. The free host of the page holds 1 GB. With ten files in the race that is enough for
about half a year, with forty for about three months. Then old nights move to plain file storage, which costs cents a month, and the record keeps
their fingerprints.

## What we know to be weak

- **Buoys are not boats.** Nothing here proves that the maps hold for a boat, a raft or a person. A network that had learned only from
  buoys on a sea anchor still worked on free-floating ones, with [30% less sea than the plain formula](evidence.md#four-doubts). That is
  a hint, no more.
- **Trackers that report rarely.** The buoys of the exam report every hour. For a tracker that reports every six or twelve hours the map is
  [8 to 14% larger](evidence.md#a-tracker-that-reports-rarely), and the exam does not reward a miner for doing better there.
- **Our maps ignore the coast.** They may colour a piece of land, and the exam does not correct that. The page leaves the land out. The
  input says where the land is (`current_ok`), so a miner can do better and be paid for it.
- **The first champions are ours.** Nobody else knows the task yet. On the testnet we enter files of our own, labelled as ours everywhere, so that
  the whole way from a lock to a payment can be seen. The files that anybody can make with our own kit stand on the line unpaid. On mainnet the
  owner enters nothing.
- **One validator.** A second one can start from the public code and the public sources today, and [we have tried it](evidence.md#a-second-validator-with-its-own-downloads).
  But nobody except us does it so far.
- **Three days.** The map ends after 72 hours. Longer times are the first extension.
