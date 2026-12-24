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

It is not told which buoy it is, or the date. Everything it is told was measured or forecast before midnight.

The question is frozen from 06:00 UTC on, as soon as NOAA's list covers the whole night. Six rules decide which buoys are asked about, and they are applied before anybody knows the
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

- **It rewards honesty.** A map that sounds more certain or less certain than it is loses. On average nothing scores better than drawing what the
  model really believes. The one exception is the limit below, and it touches almost no answer.
- **It has a plain meaning.** `exp(difference)` between two files is how much more or less sea has to be searched. A loss that is
  lower by 0.69 means half the area.
- **One question cannot decide a night.** An ellipse smaller than 1 km counts as 1 km, and 1% of every map is spread over every place a drifting
  object can reach. On top of that no answer counts as more than 3 better or worse than the answer of our strong formula, which is 20 times
  less or more sea. For honest files that limit hardly exists: it touches fewer than 0.2% of their answers.

## The line of champions

**Getting in: a race without an end.** A miner locks a file. From the next midnight on it answers every night. As soon as it needs at
least 2% less sea than the best file before it on the line, measured over the latest five nights in a row, it is on the line too. Until then it
stays in the race and is compared again every night. The order is the order on the chain: block, then place inside the block. What stands on
the chain at the last block before midnight UTC counts for the coming night, so every validator sees the same locks, whenever it looks.

**No file is a wall.** Our own files ask for the whole 2%. A miner's file on the line asks the next one for as much as it brings itself on the same five nights, and for 2% at most. So a copy that slipped in while its
original was silent holds up nobody who brings more, and neither does a lucky file. A file that answered on fewer than three of the five nights asks for nothing at all. Until 24 December every file on the
line asked for 2%, and [two attacks](evidence.md#attacks-that-got-through) made use of it.

**Three files at most.** A miner can have three files in the race, the newest three. A file needs about eight days until its five nights are known. So whoever
locks more often than every third day throws out their own files before they can get in. A newer lock counts from the next midnight on here too, and it never touches a race
that is already decided.

A night without a valid answer starts the row again, because even a good file can be too slow once on a busy machine. Five such nights
in a row, and the file is out.

**A missed night lets no copy past.** A file that has missed a night waits for five good ones in a row, and keeps its place while it waits. A file that was locked later has to beat it as well.
The two are compared on the nights that both have answered, and a missed night counts as if the waiting file had done as well there as the one that wants to pass. For an exact copy that is
the truth, so it does not pass its original. Whoever misses three nights of five holds no place, or it would do so without working. Until 24 December this rule was missing: an exact copy that did
answer on that night would have got in first, and would have been [paid for the work of the original](evidence.md#attacks-that-got-through).

The place has a limit, or a file that is not good enough could hold up a better one by staying silent now and then. If the waiting file has its 2% only thanks to the nights that were filled in,
it stops nobody who needs 0.2% less sea than it on the nights that both have answered. That one is no copy. For some hours on 24 December this limit was missing too, and then it was too wide:
[a weak file could stand guard against a better one](evidence.md#attacks-that-got-through).

**Getting paid.** Every day all champions are measured again on the same nights, at most the latest 14, all of them after the newest
champion's lock. The step of a file is how much better it is than the best file before it. A quarter less sea earns the whole pool:

```
step = best loss before it - its own loss
pay  = step / ln(4/3) × 0.5 ^ (days for which this very progress has been paid already / 30)
```

| The step: less sea by | 2% | 5% | 10% | 15% | 20% | 25% |
|---|--:|--:|--:|--:|--:|--:|
| Pay on the first day, part of the pool | 7% | 18% | 37% | 56% | 78% | 100% |
| All in all, in days of the whole pool | 3 | 8 | 16 | 25 | 34 | 44 |

What nobody has earned is sent to the owner's key, where the chain burns it.

On a night without a valid answer a file adds nothing: it counts there like the best file before it. So one silent night costs one night of pay, and if another miner stands behind it on the line, that one gets it.
Until 24 December such a night was filled in with the answer of our starter, which is far behind. That could take most of the pay of a small step away for two weeks.

The pool is 41% of what the subnet pays out, as the chain sets it for a new subnet. Another 41% goes to validators and the people who stake
with them. The owner's 18% is burned on the testnet: no progress, no pay, also for the owner. What the owner takes on mainnet has to be
decided and written here before the move. What a step is worth in TAO: [miner guide](miner.md#5-what-you-earn).

### A place on the line is a patent, not a pension

*Can somebody who did good work once live on it for ever without working?* No. The pay for a step halves with every 30 days of pay. If it is
paid day after day, an eighth is left after three months, and less than a thousandth after a year. To go on earning, a miner has to bring the next step.

*Then why does the file stay on the line at all?* Because it is what the next file is measured against. If old files left, their step could be sold a
second time.

*Can the same step be sold twice in another way?* It could, until 24 December. Then we attacked our own rule with a chain of twins. A miner has one good
file and locks it anew every three days, as a slightly different file. Each twin can tell from the places of the buoys how old it is, and goes bad on
purpose after its fifth night, just when the next one gets in. Under our first rule the pay of every new twin began in full: over a year such a chain would have
taken [91 days of the whole pool for one step that is worth 14](evidence.md#attacks-that-got-through). Now the clock no longer belongs to the file, but to the stretch of progress. Think of a road
with a meter beside every metre. The meter runs on each day on which a file on the line holds that metre, and nobody can set it back. Whoever brings the line back
to an old place finds the meters where they had stopped. The same chain of twins now gets 13.5 days, no more than the honest file. If the miner of a file has left the subnet,
the share of that day is burned, and the meter runs all the same.

*And if somebody leads for a week and then falls back?* Then the meters have run for a week and stand still. Whoever comes to the same place later and stays there is paid
nearly in full. Our second rule got this wrong for a few hours: its clock ran on while nobody was there, so a short lead could spoil the pay of the next good file.

*And if somebody is paid and then throws the file out?* That was the hole in our third rule. A lock at three in the morning was seen only on the next day, after the payment of six o'clock. Then it
threw the older file of that miner out of a race that it had already won. The payment was forgotten, and the meters with it. Now what is decided stays decided: nothing that happens later can change it.

From this follows a promise that can be checked with a pencil: **all miners together never receive more for progress than its size.** If the best file ever paid needs a
quarter less sea than ours, all payments to everybody, for all time, add up to 44 days of the pool at most.

*Does the maker of a step lose it when somebody overtakes?* No. The next file is paid for what it adds, and the older step keeps its own pay
until that has faded.

*And if nobody brings a step for months?* Then the pay of the old steps fades, and nearly all of the miners' part is burned. The nights go on, because they cost about a dollar a
month, and the map stays as good as it was. We would rather burn the pay than hand it out for standing still. But a competition in which nothing moves is of no use for long. Then the
question has to change, openly and with a date: longer maps, or a [private exam](business.md#monetization) for a new kind of object.

*And if the sea changes?* A step is measured every day anew. One that no longer saves any sea earns nothing on that day. This has a price that we know: if
all files grow old together, because the sea or the maps have changed, then whoever only brings the old quality back gets what is left on the meters, and that can be little.
The owner would then have to put a new starting point on the line, openly, with a date.

*What about a file that just misses the 2%?* It earns nothing, and it is public. Somebody else can add the missing bit and get in with the whole step. So the exam
at home says it plainly: below 2%, do not lock.

### What follows for an honest miner

- **Everybody starts from the best file.** Files are public after the lock. Building on a champion is allowed and wanted: the step
  that is added belongs to whoever adds it, the steps below stay with their makers.
- **No progress, no pay for miners.** Nobody is paid for being present. (Validators are: their part is set by the chain.)
- **What nobody earns today stays open for tomorrow.** At the end of our [rehearsal](evidence.md#the-rehearsal) half of the pool had not been earned by
  anybody. Whoever brings the next step is paid from the part that would otherwise be burned, not from the pay of the others.

## What a cheat would try

| Attempt | What stops it | Tried |
|---|---|---|
| Copy the champion | The step is zero | Rehearsal: +0.0%, unpaid. Also on a private chain |
| Copy a file that is about to get in, and hope that it misses a night | It keeps its place, so the step is zero again | [table](evidence.md#attacks-that-got-through): 0. Before 24 December the copy would have been paid |
| Keep a weak file waiting that stays silent now and then, so that a better one of somebody else does not get past it | A waiting file that has its 2% only thanks to the nights that were filled in stops nobody but its own copies | [two tables](evidence.md#attacks-that-got-through): 0. For some hours on 24 December a cheat got the whole pay of an honest file this way |
| Let the best file miss five nights, and bring a weak one onto the line meanwhile, as a wall against better ones | A file on the line asks for no more than it brings itself | [table](evidence.md#attacks-that-got-through): 0. Before 24 December the cheat would have got the pay of an honest file |
| Bring twenty copies onto the line that answer on one night of five each, so that a newcomer has to beat twenty lucky nights | Whoever answered on fewer than three of the five nights holds up nobody | [table](evidence.md#attacks-that-got-through): an honest file gets in after 5 nights instead of 7 |
| Change every number by 1%, so that it looks like a new file | The step is zero | Rehearsal: +0.3%, unpaid |
| Train the published recipe again and hope | 2% over five nights | Rehearsal: +0.3%, unpaid. In the [luck race](evidence.md#luck) none of 23 got in |
| Join several published files into one | 2% is asked, and joining gives 1.4% | Rehearsal: -1.4%, unpaid |
| Draw smaller areas than the file believes | The score | Rehearsal: +2.1%, unpaid |
| Copy somebody's lock and be first | The lock holds `sha256(hotkey : sha256(file))`. It is worthless under any other hotkey | [tests/test_locks.py](../tests/test_locks.py) |
| Many accounts of one person | Sixty more copies of the best file change no payment at all. Under the usual rule, "pay everybody for how good the file is", they would take 97% | [table](evidence.md#which-rule-stops-what) |
| Cut one step into slices, or hold it back | The slices add up to the same sum. Whoever waits earns later or loses the step to somebody else | [tests/test_line.py](../tests/test_line.py) |
| Sell the same step again: a file that goes bad on purpose, and a twin that takes over | Every bit of the way has a meter that is never set back | [table](evidence.md#attacks-that-got-through): 13.5 days of the pool in a year, the honest file gets 13.7. Under our first rule it was 91 |
| Get paid, then throw out your own file at once, so that the payment is forgotten | A newer lock counts from the next midnight on, and what is decided stays decided | [Sixteen accounts in turn](evidence.md#attacks-that-got-through): 13.7 days of the pool in a year, as much as one honest file. Under our third rule it was 113 |
| Bet on broken GPS that never moves | Frozen buoys are not asked about, a position identical to the last one is no truth, and nothing under 1 km counts | tests |
| Hide something harmful in the file | It runs as an unprivileged process that cannot open a single file or connection, with a limit on time and memory. Only standard ONNX operators are accepted | tests |
| Fill the record with junk | A file has 3 MB at most, a miner has three files in the race, and files that are out leave the folder after 16 days | tests |
| Show the file to one validator only, so that honest validators pay differently | The others take it from the record of the first one. The seal on the chain says whether it is the right file | [tests/test_validator.py](../tests/test_validator.py) |
| Look up the answer | The truth lies in the future when files are locked and when they answer | |
| Own a buoy and steer it | See below | |
| A validator that lies to the others | Validators who agree with nobody are not heard | [Four validators](evidence.md#four-validators-one-copies-one-lies): trust in its vote 0.00 |
| A validator that copies the votes of others | Nothing, it is free. [Why we live with it](#on-the-chain) | the same table: the chain trusts the copier like the original |
| A validator that favours a friend, or cheats a rival | What it writes can be compared with something that it does not control, see below | [66 lies](../tests/test_lies.py), all noticed. On 24 December [61 of them had got through](evidence.md#a-validator-that-lies) |

**The trick with a buoy of your own.** Somebody could put a buoy to sea, tow it to a place that only their own file knows, and win on that question. What stands
against it is the limit per question. A night has about 3,400 known places. Two towed buoys are six of them, and even if their file hits all six and everybody else misses
them completely, the files are at most 6 apart on each: 1% of sea, half of what an exam asks for. Without the limit it would have been up to 2.8%. Four towed buoys would be
enough, four boats that have to stay out there every day for as long as the pay is to last. And the record shows what every file answered for each buoy, so such a file stands
out: all of its gain comes from the same few questions.

**The validator is the one who could cheat best**, because it asks, marks and pays. So what it does can be checked against something that it does not
control. On 24 December we played a validator that lies, four times in a row, each time against the check that we had just repaired. Of 66 lies 61 got through at first. The simplest one was the worst: write "too slow" beside
the file of a rival. Now all 66 are noticed, and [a test](../tests/test_lies.py) tells every one of them again after every change: 58 are called `WRONG`, and eight are named as what nobody can prove afterwards. This is what
`lastping verify all --rebuild --chain` compares. With a number instead of `all` it looks at every lock and at the order of the whole record, but at the questions, answers and payments of so many of the newest nights only:

| A validator could | It is noticed because |
|---|---|
| change an answer or a score afterwards | the fingerprint of all answers stands on the chain before anybody knows the truth, in a block with a time |
| invent, move or leave out a buoy | every buoy of the night is fetched again from NOAA's list, in both directions |
| write down a wrong place, a little is enough to help a friend | the places are compared one by one, and what the differences do to every file's lead is worked out |
| ask with other winds or currents than the public ones, and tell a friend | the winds are always downloaded again. The currents are compared with HYCOM for as long as HYCOM keeps them. The satellite map is compared with NOAA's, on the same morning to the last digit, the place where it begins too |
| hide a message for a friend's file in the question, in the last digits of a place or in the hours at which a buoy was not heard | every track is compared with NOAA's list to the last digit, gaps included |
| leave out just the two buoys that speak against a friend | the whole night is asked again with the public data of today, and every file has to keep its lead |
| call a rival's file too slow or broken, or a friend's slow file fast enough | the file is run again, on your computer, right after our strong formula. What counts as slow is a number of times as long as that formula, so it doesn't matter whose computer is faster. Between two and four times the check cannot be sure, because computers differ, and says so below its result |
| run another file than the one that was locked | the file must have the hash that is sealed in its lock |
| take away a file that would prove it wrong | every file that was asked has to stay in the record, and may leave it only 16 days after it is out |
| not ask a file at all, or say that its miner has left, or go on asking one that has left | everybody whose lock was there in time has to be asked, and nobody else. The chain knows who was registered on that morning |
| leave out a lock, invent one or date it back | the locks of that midnight are read from the chain again, one by one, in both directions |
| write one payment into the record and send another | the weights are read from the chain, as they stood after that very block. What they had to be follows from the scores, and from the members and the owner that the chain names for that block |
| send other weights an hour later, or old ones once more, or say that the chain took nothing | the chain knows the block of the last weights, and it has to be the one in the record |
| throw away a night that went badly, or count one that has too few places | a night counts or not by fixed rules, a payment has to count every finished night, and a night that was thrown away left its fingerprint on the chain |
| ask nothing any more as soon as it likes the result, and pay on | every night since the start has to be in the record, for as long as the chain shows weights of this validator |
| leave out the first nights, so that every step is new and is paid in full again | the chain must hold no weights that are older than the first payment in the record |
| do the same under a new name, or let a second name write the record | the check names every other validator that had paid miners of this subnet before, and one that pays on without a line in the record |
| show something else on the page than there is in the record | the page's numbers, tracks and maps are worked out again |

**What remains the word of the validator.** Some things nobody can prove afterwards. `lastping verify` doesn't hide them but names every case below its result:

- A file was *not at its address in time*.
- A source did not answer, and a night was *never asked*.
- The places of a night came *too late to be counted* on a certain day.
- *A few buoys or places were not in NOAA's list yet, or NOAA has corrected them since.* That happens to honest validators too: on our second live night it was 5 buoys of 1,164. So up to 3% may be others. We tried what a liar
  could do with it: whoever knows where the buoys have gone and leaves out just the right ones moves the lead of a file by half a percent with 1% of the buoys, and by 1.4% with 3%. An exam asks for 2%. So the check asks the
  whole night again, with the public data as it is today. If that moves a file by 1% against another, it is called wrong. From half a percent on it is named.
- *NOAA has replaced the satellite map since.* It does so once a day for about five days, and the old map is then nowhere but in the record. On 24 December the first new one differed by 24% from the one that we had asked with, and the maps of two
  neighbouring days differ by a third. So a small change of our own would not show any more in the afternoon. The check asks the night again with the new map. If that moves a file on the line by 3% against
  another, it is called wrong. From 1% on it is named. We gave six nights of the rehearsal a map that was off by as much as the one of 24 December, and by one and a half times as much: no file moved by more than 0.8% against another. In the
  morning, before the map is replaced, it is compared to the last digit.
- A file takes *between two and four times* as long as our strong formula, or it is too slow only on another kind of machine.
- A file gives *other answers on another kind of machine*, because processors round differently. The record says which kind it was. On the same kind the difference is a lie.
- Another name has paid miners before, or gives its weights beside this record to somebody else, or a payment was sent without a line in the record.

HYCOM's currents can be looked up only for some days. It deletes its forecasts after about nine and keeps the first hour of each for years.

Two things help against all this. A second validator fetches everything itself. And the miner can look into the public record on the same morning and see whether the file has arrived. So this gap closes only on the
day on which somebody else validates too.

**What it does not compare:** the lists of buoys that are silent or adrift, and the map of winds and currents that the page uses for a visitor's own track. Nobody is paid for these.

[A job on GitHub](../.github/workflows/check.yml) is set up to do this check every morning, on a machine that is not ours. Our browser button does the part without the chain.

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
- **Why not just a list of the best, as in a contest?** DARPA had one. It needed a sponsor, paid once and was over. A subnet pays for every step as long as it runs, and it pays strangers for
  checking the marks.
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

- **A public source is late.** The steps that need it wait for the next start of the job, and the rest goes on. A question can wait until 24 hours after its midnight. Later its fingerprint would
  come after the first truth, so that night does not count. (As long as nobody is paid yet, it can wait for eight days.)
- **A public source is there, but not complete.** That is worse, because nothing fails. On our first live night, at 06:01 UTC, NOAA's list still ended an hour before midnight, and the job
  took it. We noticed because [a second system ran the same night](evidence.md#a-second-validator-with-its-own-downloads). Now a night waits until the hour after midnight is nearly as full as the hour before.
- **A public source has a hole that nobody ever fills.** On 15 January 2026 NOAA's list has reports of only 68 and 66 buoys in the last two hours before midnight, and of more than 1,100 in the hours around them.
  A night that waits for the rest would wait for ever. So from 18:00 UTC on it is asked with what is there, if one side of midnight has at least 500 buoys.
- **A report is corrected later.** We built the same question twice, 34 minutes apart. NOAA had changed the positions of 2 of 1,173 buoys
  in between. So a question is frozen once, and the reports it was made from stay in the record.
- **A file crashes or takes too long.** While it is in the race, its row starts again. Once it is a champion, it adds nothing on that
  night, and loses one night of pay. The first version of this rule threw a file out for one slow night. In our own rehearsal it hit a file on a
  night when the machine was busy, so we changed it and ran the rehearsal again.
- **What is too long?** More than four times as long as our strong formula needs for the same questions, measured on the same machine in the same night: about five seconds on a
  small server. A file that fails gets two more tries, each time with the formula running right before it. Until 24 December the limit was a fixed number of seconds, and
  nobody could tell from outside whether a file had really been too slow.
- **The job is killed.** Every step looks at what is already in the record and does only what is missing. Files are never half
  written. The server publishes each night and its scores before it signs anything for the chain. So if it is gone a moment later, the next machine finds the same night, and can explain every fingerprint and every payment.
- **The address of a file does not answer for a moment.** The job tries four times within a quarter of a minute, and once more on the pass that asks the first night of that file. If the server says that there is no such file, it does not
  insist, and only that later pass tries again.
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
busy for a good hour a night. If all of them were too slow on purpose, the job would try each one three times and need about four hours. It has eighteen, until
the first truth is known. Storage is the limit.

**What grows is the record**, by 15 MB a night. Three quarters of it are copies of the maps of ocean currents, which their owners delete or replace after
some days, and a map of the world's winds and currents for the page. After 16 days they leave the folder and stay in its history. What remains of a
night is 3 MB, and 60 to 280 kB for the answers of each file. The free host of the page holds 1 GB. With ten files in the race that is enough for
about five months, with forty for about three. Then old nights move to plain file storage, which costs cents a month, and the record keeps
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
- **Heavy things.** On [five weather buoys that really tore loose](evidence.md#weather-buoys-that-tore-loose) our strongest formula was as good as the networks, and for two of them a simple guess
  was as good or better. The exam asks about small buoys, so that is what the files learn. What helps is a [private exam](business.md#monetization) on a customer's own kind of object.
- **One validator.** A second one can start from the public code and the public sources today, and [we have tried it](evidence.md#a-second-validator-with-its-own-downloads).
  But nobody except us does it so far.
- **Three days.** The map ends after 72 hours. Longer times are the first extension.
