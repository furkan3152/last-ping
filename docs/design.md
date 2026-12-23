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

## The answer

A map for 24, 48 and 72 hours after midnight. Each map is made of up to five soft ellipses, each with a weight, a centre, two
sizes and an angle. That is enough for a crooked or split search area, small enough to publish, and quick to draw on a phone.

## The score

The loss of one answer is `-ln(probability per km² at the true place)`. The score of a night is the mean over all buoys and all
three times.

- **It rewards honesty.** A map that sounds more certain or less certain than it is loses. There is no trick with a better
  expected score than drawing what the model really believes.
- **It has a plain meaning.** `exp(difference)` between two files is how much more or less sea has to be searched. A loss that is
  lower by 0.69 means half the area.
- **It cannot be shot at.** An ellipse smaller than 1 km counts as 1 km. And 1% of every map is spread over every place a drifting
  object can reach, so no single strange buoy can ruin or make a night.

## The line of champions

**Getting in.** A miner locks a file. Its exam is the next five valid nights. It joins the line if it needs at least 2% less sea than
the best of *all* files before it on the same nights. Otherwise it fails, and a new attempt needs a new lock. The order in the
line is the order on the chain: block, then place inside the block. A miner has one file in the exam at a time: a new lock takes the
place of the older one.

**Getting paid.** Every day all champions are measured again on the same nights, at most the latest 14, all of them after the newest
champion's lock. The pay of a file is the step between it and the best file before it:

```
pay = (best loss before it - its own loss) / ln 2
```

So a file that halves the search area earns the whole pool, and one that shrinks it by 10% earns about 15%. What nobody has earned
is sent to the owner's key, where the chain burns it.

**An example with real numbers.** In our [rehearsal](evidence.md) the first champion passed its exam with 10.9% less sea than the best
published formula. Measured on the last fourteen nights it would have earned 15.9% of the pool. The second passed with 2.8% less than the
first and would have earned 4.8%. The other 79.3% would have been burned.

What follows from these two rules:

- **Everybody starts from the best file.** Files are public after the lock. Building on a champion is allowed and wanted: the step
  that is added belongs to whoever adds it, the steps below stay with their makers.
- **A step pays as long as it is still worth something.** If the sea changes and a file stops helping, its pay fades by itself.
- **No progress, no spending.** The subnet never pays for being present.

## What a cheat would try

| Attempt | What happens |
|---|---|
| Copy the champion | Zero step, zero pay. Tested in the rehearsal and on a private chain |
| Copy somebody's lock and be first | The lock holds `sha256(hotkey : sha256(file))`. It is worthless under any other hotkey |
| Many accounts, hoping for luck | We trained the same recipe with 8 different random numbers and let every file challenge every other one: 0 of 1,344 exams passed. The luckiest file was 1.6% smaller, 2% is needed. Had they all been let in, luck would have earned them 0.16% of the pool on average, because every champion is measured again every day |
| Cut one improvement into slices, or hold it back | The steps add up to the same sum. Whoever waits earns later or loses the step to somebody else |
| Damage the own old file and repair it for a new reward | The new file is compared with the best of all earlier files, the undamaged one included. An earlier version of our rule let steps expire, and this trick then paid up to four times the honest sum. That is why steps do not expire |
| Bet on broken GPS that never moves | Frozen buoys are not asked about, a position identical to the last one is no truth, and nothing under 1 km counts |
| Hide something harmful in the file | It runs as an unprivileged process that cannot open a single file or connection, with 5 seconds and 1 GB. Only standard ONNX operators are accepted |
| Look up the answer | The truth lies in the future when files are locked and when they answer |
| Own a buoy and know where it will be | One perfectly known buoy makes the area of a night at most 0.5% smaller, so it takes four of them on every exam night. Buoys belong to weather services and institutes, their numbers are public, and the record shows what every file answered for each of them |
| The validator cheats | Question, answers, truth, scores and payments are public, and the fingerprint of all answers is on the chain before the truth exists. `lastping verify` recomputes them |

The rules are pure arithmetic in one file without network or disk: [src/lastping/line.py](../src/lastping/line.py). Every row above
that concerns pay has a test in [tests/test_line.py](../tests/test_line.py).

## Why a subnet

- **The commodity is scarce and clear.** An honest map of where something is now. It either holds the object or it does not.
- **Hard to make, easy to check.** Better maps come from data, physics and patience. Checking a night takes about a minute on a
  laptop.
- **The truth comes from outside.** No validator has an opinion about a buoy. Two validators with the same reports get the same
  scores.
- **It cannot be finished.** Every night brings new weather, new water and new questions, at no cost. A single contest ends, as
  the one that inspired this did.
- **What remains is useful.** The champion is a file of about one megabyte. Anybody can download it and run it on a phone,
  without asking us.

## On the chain

| What | How |
|---|---|
| Lock of a file | `SetChannelCommitment`, channel 1: `lastping1:<seal>:<https address of the file>` |
| Fingerprint of a night | `Commitments.set_commitment`, signed by the validator's hotkey before the first truth. `lastping verify --chain` looks up when |
| Payment | `SetWeights`, four times a day |
| Entry | `BurnedRegister` |

Everything else follows the chain's defaults, except two settings. New miners are protected for 65,535 blocks, about nine days,
because an exam takes eight. And weights are set openly: anybody can work them out from the public record within minutes, so
hiding them for an hour would protect nothing.

A validator that only copies weights saves twenty seconds of computing a night. We do not try to hide the weights from it. The
protection is that every single weight can be recomputed by anybody.

## When something breaks

- **A public source is late.** The steps that need it wait for the next start of the job, up to eight days. The rest goes on.
- **A report is corrected later.** We built the same question twice, 34 minutes apart. NOAA had changed the positions of 2 of 1,173 buoys
  in between. So a question is frozen once, and the reports it was made from stay in the record.
- **A file crashes or takes too long.** In its exam that is a fail. Once it is a champion, it is given the starter's answer for that
  night.
- **The job is killed.** Every step looks at what is already in the record and does only what is missing. Files are never half
  written.
- **The server sleeps.** Weights stay valid for about 16 hours. The job runs every six.
- **A buoy never reports again.** Its question is dropped for everybody, with the reason in the record.

## Costs

We measured a full night, started from an empty folder: 20 seconds of one processor core, 170 MB of memory, 110 MB of downloads,
three minutes on the clock. Each further file adds one to two seconds. There is no graphics card anywhere: the files of the
rehearsal were trained on four ordinary cores within minutes.

The data is free and public: buoys from NOAA OSMC, wind from NOAA GFS, satellite currents from NOAA AOML, ocean currents from HYCOM.

**If many miners come.** A file that has failed is not asked again, and a miner has one file in the exam at a time. So 256 miners, all
with the slowest file that the rules allow, keep one core busy for less than an hour a night.

**What grows is the record**, by 12 MB a night plus the locked files. Three quarters of it are copies of the ocean currents, which their
owner deletes after nine days, and a map of the world's winds and currents for the page. After 16 days both leave the folder and stay
in its history, so the page never outgrows its host. A public git repository carries that history for about a year. Then old nights
move to plain file storage.

## What we know to be weak

- **Buoys are not boats.** Nothing here proves that the maps hold for a boat, a raft or a person. A network that had learned only from
  buoys on a sea anchor still worked on free-floating ones, with [28% less sea than the plain formula](evidence.md#four-doubts). That is
  a hint, no more.
- **Our maps ignore the coast.** They may colour a piece of land, and the exam does not correct that. The page leaves the land out. The
  input says where the land is (`current_ok`), so a miner can do better and be paid for it.
- **A step can be small.** Past the first champion we needed five networks together for 2.8%. Bigger steps need more seasons of data
  and better ideas. That is the job of the miners.
- **The first champions are ours.** Nobody else knows the task yet. They are labelled as ours everywhere.
- **One validator.** A second one can start from the public code and the public sources today, but none does so far.
- **Three days.** The map ends after 72 hours. Longer times are the first extension.
