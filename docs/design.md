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

Three words first. **Less sea** means that the area which a ship has to search until the object is found is smaller. **The line** is the row of files that got in, in the order in which they were locked.
**The pool** is the miners' part of what the subnet pays out. The chain sets it to 41% for a new subnet. Another 41% goes to validators and the people who stake with them, and 18% to the owner.

### The rule in force

1. **Order.** A lock counts from the next midnight UTC on. The order is the order on the chain: block, then place inside the block.
2. **Score.** Every night each file gets [one number](#the-score), the mean over all questions. A difference of 0.69 is half the sea.
3. **Getting in.** As soon as a file has given a valid answer on five nights since its lock, it is measured on all of these nights, the newest thirty when there are more, and again after every new night.
   It gets in when it needs
   - at least 2% less sea than each of our own free files,
   - as much less than each miner's file on the line as that file brings itself, but never more than 2%,
   - 0.2% less than each file that is still waiting before it.

   A miner's file that has answered on fewer than half of these nights is left out of the comparison.
4. **Dropping out.** Who is on the line stays there. A file that waits is out after five nights in a row without a valid answer, or when its miner has locked three newer ones.
5. **Pay.** Every day the whole line is measured again on the same nights: the latest 14 at most, and all of them after the newest lock on the line.
   The step of a file is how much better it is than the best file before it. A quarter less sea earns the whole pool, and the pay halves with every 30 days for which this very progress has been paid already.
6. **The rest is burned.** What nobody has earned is sent to the owner's key, where the chain burns it. The owner's own 18% is burned too on the testnet: no progress, no pay, also for the owner. What the owner takes on
   the main network has to be decided and written here before the move.

```
step = best loss before it - its own loss
pay  = step / ln(4/3) × 0.5 ^ (days for which this very progress has been paid already / 30)
```

| The step: less sea by | 2% | 5% | 10% | 15% | 20% | 25% |
|---|--:|--:|--:|--:|--:|--:|
| Pay on the first day, part of the pool | 7% | 18% | 37% | 56% | 78% | 100% |
| All in all, in days of the whole pool | 3 | 8 | 16 | 25 | 34 | 44 |

What a step is worth in TAO: [miner guide](miner.md#5-what-you-earn). All of it is [one file of code](../src/lastping/line.py), pure arithmetic without network or disk. Nearly every line of the rule is there because
[an attack of our own](evidence.md#attacks-that-got-through) got through without it. The numbers in brackets below name the attacks.

### Why it is like this

**Why the next midnight?** Everybody can compute the same order from the chain, whenever they look. And nobody can lock something at three in the morning that changes the payment of six o'clock (4).

**Why all nights since the lock, and not the latest five?** Those are new ones every night. A file that is a little too small would only have to be locked early and to wait for five lucky nights. Then it would stand in front of everybody
who came after it, and take a part of their pay (9). Over all nights, luck wears off. But a file that is only just too small [gets in all the same](evidence.md#what-somebody-else-found), sooner or later.

**Why not more than thirty?** A file could answer badly on purpose on its first nights. It would never get in, and for years it would stand in front of everybody who comes later and is no better (10). Now it can do that until its 35th night at
most, and until its 55th if it answers only every other night.

**Why does a file on the line ask only for what it brings itself?** So that no file is a wall. A copy that slipped in while its original was silent holds up nobody who brings more (8). A part of this is still open: a step that is too small gets in while the best file of the same miner is silent or weak (7), or because it is just below 2% and waits (9). Then it counts, and an honest 3% file behind it [may never get in](evidence.md#what-somebody-else-found). Whoever
was silent on most nights asks for nothing at all, or it would hold up others without working.

**Why 0.2% less than the files that wait?** So that no copy gets in before its original. A copy that was locked a day later has a day less behind it, and if that day was a bad one, it has its 2% sooner (2). A better file is no copy, so it
passes, and a file that waits stops only those who are no better than it (5, 6). A small hole is still open here: when the original has no valid answer on two of its first five nights, somebody else's slightly improved copy
can get in before it (12).

**Why three files, and why eight days?** A file needs about eight days until its five nights are known. So whoever locks more often than every third day throws out their own files before they can get in.
A newer lock never touches a race that is already decided.

**What does a silent night cost?** It does not count in the race, because even a good file can be too slow once on a busy machine. So a file that waits loses one day by it, and no more. A file on the line adds nothing on such a night: it counts
there like the best file before it. So it loses one night of pay, and if another miner stands behind it on the line, that one gets it.

### A place on the line is a patent, not a pension

*Can somebody who did good work once live on it for ever without working?* No. The pay for a step halves with every 30 days of pay. If it is
paid day after day, an eighth is left after three months, and less than a thousandth after a year. To go on earning, a miner has to bring the next step.

*Then why does the file stay on the line at all?* Because it is what the next file is measured against. If old files left, their step could be sold a
second time.

*Can the same step be sold twice in another way?* It could, until 24 December. Then we attacked our own rule with a chain of twins. A miner has one good
file and locks it anew every three days, as a slightly different file. Each twin can tell from the places of the buoys how old it is, and goes bad on
purpose after its fifth night, just when the next one gets in. Under our first rule the pay of every new twin began in full: over a year such a chain would have
taken [91.5 days of the whole pool for one step that is worth 14](evidence.md#attacks-that-got-through). Now the clock no longer belongs to the file, but to the stretch of progress. Think of a road
with a meter beside every metre. The meter runs on each day on which a file on the line holds that metre, and nobody can set it back. Whoever brings the line back
to an old place finds the meters where they had stopped. The same chain of twins now gets 13.5 days, no more than the honest file. If the miner of a file has left the subnet,
the share of that day is burned, and the meter runs all the same. The file stays on the line, and whoever joins again with the same key is paid from then on.

*And if somebody leads for a week and then falls back?* Then the meters have run for a week and stand still. Whoever comes to the same place later and stays there is paid
nearly in full. Our second rule got this wrong for a few hours: its clock ran on while nobody was there, so a short lead could spoil the pay of the next good file.

*And if somebody is paid and then throws the file out?* That was the hole in our third rule. A lock at three in the morning was seen only on the next day, after the payment of six o'clock. Then it
threw the older file of that miner out of a race that it had already won. The payment was forgotten, and the meters with it. Now what is decided stays decided: nothing that happens later can change it.

From this follows a promise that can be checked with a pencil: **all miners together never receive more for progress than its size.** The size is the furthest that the line has ever been ahead of our own
free files. If that was a quarter less sea, all payments to everybody, for all time, add up to 44 days of the pool at most. (With one exception, for the time in which [no night gets
finished](#when-something-breaks).)

*Does the maker of a step lose it when somebody overtakes?* No. The next file is paid for what it adds, and the older step goes on being paid
until that has faded. Its pay gets smaller only while [the pool is full](#when-the-pool-is-full).

*How much is left to win?* We do not know the limit, but we have measured the next steps at home. The networks of our first button needed 17.5% less sea than our best free file. With the nights of all seasons, longer training and a better shape of
the answer it is 28% ([how we measured this](evidence.md#four-ways-to-learn)). Twice the training on top brought about half a point. So every further step costs more work than the one before, and somewhere the sea itself sets the limit, because nobody can foresee every eddy.
Finding out where is what the miners are paid for.

*And if nobody brings a step for months?* Then the pay of the old steps fades, and nearly all of the miners' part is burned. The nights go on, because they cost about a dollar a
month, and the map stays as good as it was. We would rather burn the pay than hand it out for standing still. But a competition in which nothing moves is of no use for long. So this is what we plan: if no new file
has got onto the line for 60 nights, we announce the next question, at least two weeks before it begins: longer maps, or a [private exam](business.md#monetization) for a new kind of object.
It gets a line of its own, with unused meters. That is not built yet.

*And if the sea changes?* A step is measured every day anew. One that no longer saves any sea earns nothing on that day. This has a price that we know: if
all files grow old together, because the sea or the maps have changed, then whoever only brings the old quality back gets what is left on the meters, and that can be little.
The owner would then have to put a new free file on the line, openly, with a date. Such a file has to count only for those who lock after it, or it would take away the steps of the miners who are there already.
That is not built yet either. Until it is, nobody can do it quietly: `lastping verify` calls a record wrong that holds any other file of ours than the published ones.

*What about a file that just misses the 2%?* It should earn nothing, and it is public. Just below 2% it [often gets in all the same if it waits](evidence.md#what-somebody-else-found). That is a gap, and we want to close it in version 2. Somebody else can add the missing bit and get in with the whole step. So the exam
at home says it plainly: below 2%, do not lock.

### When the pool is full

A step of a quarter earns the whole pool on its first day. So several fresh steps can together be worth more than the pool has. Then every share is divided by the same number, until the steps have faded enough. Nobody is thrown out, but
what is cut is not paid later.

What does it cost? We played sixty days of our live race with the files that were in it on 1 January 2027 and their scores of six real nights (by hand). The pool was full for ten days. On the day when the last of the files gets in, all others
fall by about a fifth. Over the first 30 days that costs them 3 to 6% of their pay, over all sixty 2 to 4%. Whoever brings a large step at once loses too: with 31% less sea a file would be worth 130% of the pool on its first day and gets 100%, which costs it 3% of all that it will ever earn.
So it can pay a little to cut a step larger than a quarter in two.

The two numbers, a quarter and 30 days, were chosen on 23 December, before anybody from outside had handed in a file. Much better files have come since. We leave the numbers as they are
while the race runs, and look at them again for version 2 of [the rules](#how-a-rule-changes).

### What follows for an honest miner

- **Everybody starts from the best file.** Files are public after the lock. Building on a champion is allowed and wanted: the step
  that is added belongs to whoever adds it, the steps below stay with their makers.
- **No progress, no pay for miners.** Nobody is paid for being present. (Validators are: their part is set by the chain.)
- **What nobody earns today stays open for tomorrow.** At the end of our [rehearsal](evidence.md#the-rehearsal) half of the pool had not been earned by
  anybody. As long as all steps together earn less than the whole pool, whoever brings the next one is paid from the part that would otherwise be burned. When they would earn more than the pool, all are
  cut by the same factor, and then a newcomer does take something from the others ([how much](#when-the-pool-is-full)).

## What a cheat would try

| Attempt | What stops it | Tried |
|---|---|---|
| Copy the champion | The step is zero | Rehearsal: +0.0%, unpaid. Also on a private chain |
| Lock a file early that is a little too small, and wait until it is lucky | All nights since the lock count, thirty at most. That helps against a file well below 2%, and **not against one just below it** | [table](evidence.md#attacks-that-got-through): a file with 1.4% gets in 4 times in 40, one with 1.9% in [more than nine of ten](evidence.md#what-somebody-else-found). Until the evening of 24 December it was 40 |
| Copy a file that is about to get in, and hope that it misses a night | Whoever comes later has to be better than every file that waits before it | [table](evidence.md#attacks-that-got-through): 0. Before 24 December the copy would have been paid |
| Keep a weak file waiting, so that a better one of somebody else does not get past it | A file that waits stops only those who are no better | [table](evidence.md#attacks-that-got-through): the better one gets its whole pay |
| Answer badly on purpose on the first nights, never get in, and stand in front of all who come later | At most the newest thirty nights count | [table](evidence.md#attacks-that-got-through): it gets in itself on its 35th night. For some hours on 24 December nobody would have got past it for years |
| Fill the subnet until a miner whose file waits is pushed out, and lock an exact copy | Every file is asked for its first ten nights, whether its miner is still there or not | [table](evidence.md#attacks-that-got-through): 0. Until the evening of 24 December the copy would have got the whole pay |
| Improve somebody's file by a little, and get in before it when it misses two of its first nights | **Nothing yet.** The original gets in all the same, and is paid for its own part | [table](evidence.md#attacks-that-got-through): the copy earns 1.4 days of the pool in 90 days, the original 3.1 instead of 3.4 |
| Let the best file miss five nights, and bring a weak one onto the line meanwhile, as a wall against better ones | A file on the line asks for no more than it brings itself | [table](evidence.md#attacks-that-got-through): 0. Before 24 December the cheat would have got the pay of an honest file |
| Bring twenty copies onto the line that answer on one night of five each, so that a newcomer has to beat twenty lucky nights | A file asks for as much as it brings itself, and for nothing if it was silent on most nights | [table](evidence.md#attacks-that-got-through): an honest file gets in after 5 nights instead of 11 |
| Change every number by 1%, so that it looks like a new file | The step is zero | Rehearsal: +0.3%, unpaid |
| Train the published recipe again and hope | 2% over all nights since the lock, five at least | Rehearsal: +0.0%, unpaid. In the [luck race](evidence.md#luck) none of 23 got in |
| Join several published files into one | 2% is asked, and on top of the best file joining gives about 1% | Rehearsal: -0.9%, unpaid |
| Lock many files of one idea that is too small, and hope that one is lucky | **Not fully stopped.** It is paid for its size and no more | [Luck](evidence.md#luck): of sixty files that are 1.2% better one gets in in half of the tries, and all together earn 0.9 days of the pool |
| Be too slow on purpose on nights that look bad | **Not stopped**, as long as it is fewer than five nights in a row | [Luck](evidence.md#luck): a file with 1.6% gets in in 56 tries of 100 instead of 37 |
| Draw smaller areas than the file believes | The score | Rehearsal: +1.9%, unpaid |
| Copy somebody's lock and be first | The lock holds `sha256(hotkey : sha256(file))`. It is worthless under any other hotkey | [tests/test_locks.py](../tests/test_locks.py) |
| Many accounts of one person | Sixty more copies of the best file change no payment at all. If everybody were paid for how good the file is, they would take 97% | [table](evidence.md#which-rule-stops-what) |
| Cut one step into slices, or hold it back | The slices add up to the same sum. Whoever waits earns later or loses the step to somebody else | [tests/test_line.py](../tests/test_line.py) |
| Sell the same step again: a file that goes bad on purpose, and a twin that takes over | Every bit of the way has a meter that is never set back | [table](evidence.md#attacks-that-got-through): 13.5 days of the pool in a year, the honest file gets 13.7. Under our first rule it was 91.5 |
| Get paid, then throw out your own file at once, so that the payment is forgotten | A newer lock counts from the next midnight on, and what is decided stays decided | [Sixteen accounts in turn](evidence.md#attacks-that-got-through): 13.7 days of the pool in a year, as much as one honest file. Under our third rule it was 113 |
| Bet on broken GPS that never moves | Frozen buoys are not asked about, a position identical to the last one is no truth, and nothing under 1 km counts | tests |
| Hide something harmful in the file | It runs as an unprivileged process that cannot open a single file or connection, with a limit on time and memory. Only standard ONNX operators are accepted | tests |
| Fill the record with junk | A file has 3 MB at most, a miner has three files in the race, and files that are out leave the folder after 16 days | tests |
| Show the file to one validator only, so that honest validators pay differently | The others take it from the record of the first one. The seal on the chain says whether it is the right file | [tests/test_validator.py](../tests/test_validator.py) |
| Look up the answer | The truth lies in the future when files are locked and when they answer | |
| Own a buoy and steer it | See below | |
| A validator that lies to the others | Validators who agree with nobody are not heard | [Four validators](evidence.md#four-validators-one-copies-one-lies): trust in its vote 0.00 |
| A validator that copies the votes of others | Nothing stops it, and it is free. But the page shows for every validator [whose answers stand behind its vote](#on-the-chain), and a copied seal is worth nothing | the same table: the chain trusts the copier like the original. [tests/test_voters.py](../tests/test_voters.py) |
| A validator that favours a friend, or cheats a rival | What it writes can be compared with something that it does not control, see below | [66 lies](../tests/test_lies.py), all noticed. On 24 December [61 of them had got through](evidence.md#a-validator-that-lies) |

**The trick with a buoy of your own.** Somebody could put a buoy to sea, tow it to a place that only their own file knows, and win on that question. What stands
against it is the limit per question. A night has about 3,400 known places. Two towed buoys are six of them, and even if their file hits all six and everybody else misses
them completely, the files are at most 6 apart on each: 1% of sea, half of what an exam asks for. Without the limit it would have been up to 2.8%. Four towed buoys would be
enough, four boats that have to stay out there every day for as long as the pay is to last. And the record shows what every file answered for each buoy, so such a file stands
out: all of its gain comes from the same few questions.

**The validator is the one who could cheat best**, because it asks, scores and pays. So what it does can be checked against something that it does not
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
| run another file than the one that was locked | the file must have the hash that stands in its lock |
| take away a file that would prove it wrong | every file that was asked has to stay in the record, and may leave it only 16 days after it is out |
| not ask a file at all, or say that its miner has left, or go on asking one that has left | everybody whose lock was there in time has to be asked, for ten nights in any case, and later as long as the miner is there. The chain knows who was registered on that morning |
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
  another, it is called wrong. From 1% on it is named. We gave seven nights of the rehearsal a map that was off by as much as the one of 24 December, and by one and a half times as much: no file moved by more than 0.8% against another. In the
  morning, before the map is replaced, it is compared to the last digit.
- A file takes *between two and four times* as long as our strong formula, or it is too slow only on another kind of machine.
- A file gives *other answers on another kind of machine*, because processors round differently. The record says which kind it was. On the same kind the difference is a lie.
- Another name has paid miners before, or gives its weights beside this record to somebody else, or a payment was sent without a line in the record.

HYCOM's currents can be looked up only for some days. It deletes its forecasts after about nine and keeps the first hour of each for years.

Two things help against all this. A second validator fetches everything itself. And the miner can look into the public record on the same morning and see whether the file has arrived. So this gap closes only
when somebody else validates too and publishes their record. Since 2 January one from outside votes, but its record is not public yet.

**What it does not compare:** the lists and the maps of buoys that are silent or [adrift](#buoys-adrift), and the map of winds and currents that the page uses for a visitor's own track, and the table of who votes, which anybody can ask the chain for with the number of its block. Nobody is paid for these.

[A job on GitHub](../.github/workflows/check.yml) is set up to do this check every morning, on a machine that is not ours. Our browser button does the part without the chain.

### Gaps that we know

Most of them are small. The first two are not, for the miner whom they hit. `saatci-1` showed us [how large they are](evidence.md#what-somebody-else-found).

- Whoever owns the best file can let it miss three nights, or, for a step just below 2%, be a little weaker on a single one. Meanwhile a file of theirs gets in whose step is real but smaller than 2%, and it stays. They are paid for a step that is too small, and the next miner gets less, or has to bring more ([attack 7](evidence.md#attacks-that-got-through)).
- A file whose step is only just below 2% gets in by waiting. It is paid for a step that is too small, and an honest 3% file behind it loses more than half of its pay.
- A slightly improved copy can get in before its original, when that one misses two of its first nights or is only just good enough ([attack 12](evidence.md#attacks-that-got-through)).
- A crowd of files, or a file that chooses its nights, can bring in a step that is real but smaller than 2% ([luck](evidence.md#luck)).
- An earlier lock counts first, also when that file gets in later or gets better later. Then it takes over a part of a step for which somebody else was paid until then. A file that hides its strength loses by it as well, but less than whoever built on it (by hand).
- The season can move the pay of a small step, up and down ([what you earn](miner.md#5-what-you-earn)).
- When many steps are fresh at the same time, the pool is full and all are cut by the same factor. For the same reason a step larger than a quarter would gain a little by being cut in two ([measured](#when-the-pool-is-full)).

The rules are pure arithmetic in one file without network or disk: [src/lastping/line.py](../src/lastping/line.py).

## How a rule changes

Every night and every payment in the record names the version of the rules under which it was made. This is version 1. A night or a payment that names no version is older than
this field, and it was made with version 1 too.

- A new version is announced at least two weeks before its first night, together with the reason.
- What was paid before stays paid.
- The old rules stay in the program, so that every old payment can still be worked out again.

`lastping verify`, `lastping compare` and the button on the page stop when a record names a version that they do not know. They say so, and they call nothing right or wrong. That is
never a good result, so nobody can hide behind a version that does not exist.

## Why a subnet

- **The commodity is scarce and clear.** An honest map of where something is now. It either holds the object or it does not.
- **Hard to make, easy to check.** Better maps come from data, physics and patience. Checking a night takes half a minute, even inside a
  browser.
- **The truth comes from outside.** No validator has an opinion about a buoy. Two validators that downloaded for themselves paid
  [the same to within 0.03% of the pool](evidence.md#a-second-validator-with-its-own-downloads).
- **It cannot be finished.** Every night brings new weather, new water and new questions, at no cost. A single contest ends, as
  the one that inspired this did.
- **Why not just a list of the best, as in a contest?** DARPA had one. It needed a sponsor, paid once and was over. A subnet pays for every step as long as it runs, and it pays strangers for
  checking the scores.
- **What is new about the pay rule?** Files that are locked on the chain, and a newer one that has to be better by a margin, are not our idea. [Subnet 9](https://github.com/macrocosm-os/pretraining/blob/main/docs/validator.md) compared
  language models in this way. In its public code [about 96% of the weight](https://github.com/macrocosm-os/pretraining/blob/main/constants/__init__.py) goes to the file that wins the most comparisons, so whoever is overtaken gets next to
  nothing, and the winner is paid on while nothing moves. Here a file is paid for its own step only. The file before it goes on being paid until that has faded, less only while [the pool is full](#when-the-pool-is-full). The same step is never paid twice, and what nobody has earned is burned.
  [Both rules over one year](evidence.md#which-rule-stops-what)
- **What remains is useful.** The champion is a file of about one megabyte. Anybody can download it and run it on a phone,
  without asking us.

## On the chain

| What | How |
|---|---|
| Lock of a file | `SetChannelCommitment`, channel 1: `lastping1:<seal>:<https address of the file>` |
| Words of a miner to everybody | `SetChannelCommitment`, channel 2: `lastping1:say:<text>`, signed by the miner's coldkey. No validator reads it, and no lock is touched. [The page](https://lastping.org/feedback) reads it from a public node |
| Fingerprint of a night | `Commitments.set_commitment`: `lastping1:<night>:<seal>`, signed by the validator's hotkey before the first truth |
| Payment | `SetWeights`, five times a day |
| Entry | `BurnedRegister` |

Bittensor puts the votes of all validators together by itself (Yuma consensus). A vote counts by the stake behind it, and a weight that less than half of the stake supports is cut down. Everything else follows the chain's defaults, except three settings. New miners are protected for 65,535 blocks, about nine days,
because an exam takes eight. The owner's part is burned. And weights are set openly, without commit-reveal.

**Why not hide the weights from copiers?** Commit-reveal hides them for about an hour, and that helps where the right answer changes from hour to hour.
Ours changes a little once a day. In the [rehearsal](evidence.md#the-rehearsal) about 1% of the pool moved from one day to the next, 1.8% at most, except on the three days on which a new champion got in. So a vote of yesterday
is nearly as good as one of today, and hiding it for an hour would only make checking harder. Copying also saves next to nothing here: the honest work of a night is half a minute of computing on a server for about a dollar a month.

What remains is a danger. If everybody copies one validator, nobody checks it. So a validator can prove that it did the work itself. Before the truth is
known it writes a fingerprint of the night's questions and answers to the chain, tied to its own hotkey as the lock of a miner is. Somebody else's fingerprint is
worthless under another key. And whoever waits for a published record, to make a fingerprint out of that, comes later than the record, and both times are public.

```bash
python tools/private_chain.py --show 775 --network test        # stake, trust and fingerprint of every validator
```

The nightly job writes the same into the record (`validators` in `index.json`, with the number of the block after which it was read), and the page shows it under the champions. A validator that keeps a record of its own is named with the address of that record in `labels.json`, then its seal is compared with that one.

The chain does not punish a copier by itself. It repeats the truth, so its vote is not wrong, only lazy. Whoever stakes can see it here and go elsewhere.

## Buoys adrift

The exam asks about buoys that never stopped. The same job also looks every night at the anchored weather and tsunami buoys that tore loose and still report, draws a map for each one that moves, and compares it
later with the place where the buoy really was. Nobody is paid for this, and trouble here never stops the exam. The maps stand in the record as ellipses (`nights/<night>/adrift.json`), which only our page can draw. So that the owner of
such a buoy can use them on their own desk, the job also writes two kinds of files. They follow from the record alone, and `lastping verify` works them out again.

- `watch/<code>.geojson` is one fixed address per buoy that always holds its newest map, in a form that many map programs open: the last report, the middle of the map after 24, 48 and 72 hours, and the areas
  that hold 50% and 90% of the chance. Land is not cut out of them. When the buoy leaves the list, moves no more or has sent nothing for three days, its last map stays there and says so.
- `watch/feed.xml` is a feed (Atom). It tells of every new map, and a day later how far off the map was.

The addresses in them are those of our record. A second validator goes on from a copy of it, so these files lie in its record too, and there they still send their readers to ours.

In the same pass the job makes `status.svg`, a small picture for the top of a README: since when the exam runs, how many nights were asked and finished, and whether one is missing.
`lastping verify` works it out again as well.

## When something breaks

- **A public source is late.** The steps that need it wait for the next start of the job, and the rest goes on. A question can wait until 24 hours after its midnight. Later its fingerprint would
  come after the first truth, so that night does not count. (As long as nobody is paid yet, it can wait for eight days.)
- **NOAA's list stops for weeks.** Then no night gets finished, and nobody can bring anything new. The last payment goes on as it was, and its days are counted on the meters as soon as the next night is finished.
  So for a gap of thirty days a file gets thirty days of its pay, and not the twenty-two that would be left with fading.
- **A public source is there, but not complete.** That is worse, because nothing fails. On our second live night, 24 December, at 06:01 UTC, NOAA's list still ended an hour before midnight, and the job
  took it. We noticed because [a second system ran the same night](evidence.md#a-second-validator-with-its-own-downloads). Now a night waits until the hour after midnight is nearly as full as the hour before.
- **A public source has a hole that nobody ever fills.** On 15 January 2026 NOAA's list has reports of only 68 and 66 buoys in the last two hours before midnight, and of more than 1,100 in the hours around them.
  A night that waits for the rest would wait for ever. So from 18:00 UTC on it is asked with what is there, if one side of midnight has at least 500 buoys.
- **The currents have a hole.** The night of 30 December 2026 needed the current of 28 December, 12:00 UTC, and HYCOM had it neither in that run nor in its archive. The night could not be asked, so it does not count,
  and every file that was waiting lost one day. The archive of 2026 has one more hole like that, in March. We wrote no substitute in a hurry: a rule that decides about pay should not change on the day on which it is needed.
- **A report is corrected later.** We built the same question twice, 34 minutes apart. NOAA had changed the positions of 2 of 1,173 buoys
  in between. So a question is frozen once, and the reports it was made from stay in the record.
- **A file crashes or takes too long.** While it is in the race, that night does not count for it, and after five such nights in a row it is out. Once it is a champion, it adds nothing on that
  night, and loses one night of pay. The first version of this rule threw a file out for one slow night. In our own rehearsal it hit a file on a
  night when the machine was busy, so we changed it and ran the rehearsal again.
- **What is too long?** More than four times as long as our strong formula needs for the same questions, measured on the same machine in the same night: about five seconds on a
  small server. A file that fails gets two more tries, each time with the formula running right before it. Until 24 December the limit was a fixed number of seconds, and
  nobody could tell from outside whether a file had really been too slow.
- **The job is killed.** Every step looks at what is already in the record and does only what is missing. Files are never half
  written. The server publishes each night and its scores before it signs anything for the chain. So if it is gone a moment later, the next machine finds the same night, and can explain every fingerprint and every payment.
- **The address of a file does not answer for a moment.** The job tries four times within a quarter of a minute, and once more on the pass that asks the first night of that file. If the server says that there is no such file, it does not
  insist, and only that later pass tries again.
- **The server sleeps.** Weights stay valid for about 16 hours. The job runs every six. When no night has been asked for two days, [the public check](../.github/workflows/check.yml) of that morning fails, and everybody can see it.
- **The server is gone for good.** Its keys come from one secret that nobody has ever seen, so they are gone too. The record is not: a new server gets keys of its own, is registered again, and goes on with the next night.
- **A buoy never reports again.** Its question is dropped for everybody, with the reason in the record.
- **Too few buoys are heard again.** With fewer than 500 known places after 24, 48 or 72 hours a night does not count.
- **The fingerprint does not reach the chain in time.** Then nobody could tell later whether the answers are older than the truth. The night does not count.

## Costs

We measured a full night with five files, started from an empty folder: three and a half minutes, most of it waiting for 100 MB of downloads,
25 seconds of one processor core and 360 MB of memory. Each further file adds one to two seconds. There is no graphics card anywhere:
the files of the rehearsal were trained on four ordinary cores within minutes.

On the main network a validator needs stake as well: the chain ignores one whose stake weighs less than 1,000 (read on 25 December 2026). On the testnet any amount is enough.

The data is free and public: buoys from NOAA OSMC, winds from NOAA GFS, satellite currents from NOAA AOML, ocean currents from HYCOM.

**If many miners come.** Computing is not the limit. 256 miners with three files each, all of them as slow as the rules allow, keep one core
busy for a good hour a night. If all of them were too slow on purpose, the job would try each one three times and need about four hours. It has eighteen, until
the first truth is known. Storage is the limit.

**What grows is the record**, by 15 to 20 MB a night. More than half of it are copies of the maps of ocean currents and winds, which their owners delete or replace after
some days, and a map of the world's winds and currents for the page. After 16 days they leave the folder and stay in its history. With twenty files in the race 6 to 7 MB of a night remain, nearly half of it the answers of the files (measured on 1 January 2027).
The free host of the page holds 1 GB, and the folder has 650 MB now: 373 MB of training nights for the miners, 98 MB of rehearsal, and the live race. So there is room for about six more weeks. Until 1 January this text said five months, and that was wrong.
First the training nights move to plain file storage, which costs cents a month and brings about eight weeks more. We do that after the contest, so that no address changes while the judges look. Then old nights follow, and the record keeps
their fingerprints. Somebody who wants to do harm could get there sooner: a useless file of 3 MB stays for 16 days as well, so 21 accounts that lock one every day fill the free host in that time. Each account has to be
paid for, and the price rises with every new one. If it happens, the files move first.

## What we know to be weak

- **Buoys are not boats.** Nothing here proves that the maps hold for a boat, a raft or a person. For [ten drifting ships](evidence.md#ships-that-could-not-steer) the map was nearer than simple guesses after a day, but its area was much too small until a file had learned from other ships. A network that had learned only from
  buoys on a sea anchor still worked on free-floating ones, with [30% less sea than the plain formula](evidence.md#four-doubts). That is
  a hint, no more.
- **Trackers that report rarely.** The buoys of the exam report every hour. For a tracker that reports every six or twelve hours the map is
  [8 to 14% larger](evidence.md#a-tracker-that-reports-rarely), and the exam does not reward a miner for doing better there.
- **Our maps ignore the coast.** They may colour a piece of land, and the exam does not correct that. The page leaves the land out. The
  input says where the land is (`current_ok`), so a miner can do better and be paid for it.
- **The first champions are ours.** Nobody else knows the task yet. On the testnet we enter files of our own, labelled as ours everywhere, so that
  the whole way from a lock to a payment can be seen. The five files that we gave away before the start stand on the line unpaid. Our later entries can be paid like anybody's, on the testnet only. On mainnet the
  owner enters nothing.
- **Heavy things.** On [five weather buoys that really tore loose](evidence.md#weather-buoys-that-tore-loose) our strongest formula was as good as the networks, and for two of them a simple guess
  was as good or better. The exam asks about small buoys, so that is what the files learn. What could help is a [private exam](business.md#monetization) on a customer's own kind of object, with many old tracks: five were too few to learn from.
- **The validators that decide are ours.** Since 2 January one from outside votes too. It belongs to `saatci-1`, who also mines here. Since 25 December three of ours vote on the testnet, each with its own key and its own record. The second and the third began with a copy of the first record. From the night of 25 December on each of
  them downloads everything itself, and on that night all three came to the same answers. That shows that separate machines agree, but not that anybody else does, and the record of the one from outside is not public yet. And the first one decides alone: the chain lends the votes of its root validators to the validator of a subnet's owner, so
  it holds more than nine of ten votes. That changes only when others validate with more stake than that. The code and the sources are public, and [it can start today](validator.md#run-it-beside-us).
- **Three days.** The map ends after 72 hours. Longer times are the first extension.
