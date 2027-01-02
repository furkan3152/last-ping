# For the judges

**When something drifting at sea goes silent, Last Ping draws where to look. Miners compete for the best map, and every night the sea itself says who was right.**

Track 1, Build a Subnet, of the kind that the contest page calls "Real-world intelligence and predictions". All numbers as of 2 January 2027.

| The five deliverables | Where |
|---|---|
| Project overview and track | this page |
| Repository and working prototype | [README](README.md), the [live page](https://lastping.org/) ([the same pages at GitHub](https://furkan3152.github.io/last-ping/), if your network does not open new addresses), and the [miner](https://lastping.org/mine) that starts with one button |
| Demo video | [film](https://lastping.org/video), 2 minutes 58 |
| Testnet deployment | subnet **775**, with [our first weights](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732872) and the [fingerprint of all answers of a night](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732869) in a public explorer |
| Short pitch | [eleven slides](docs/pitch.pdf), made in December, before anybody from outside had joined, and [who needs it and who would pay](docs/business.md) |

Please do not take our word for it. If something does not match what you find, that is a mistake of ours: open an issue, and we correct it.

## In one minute

A weather buoy tears loose, or the buoy on a fishing raft stops answering, and somebody has to sail out and get it. Where is it now? **Miners** hand in one model file each, trained in a browser tab or with an idea of their own. **Validators** ask every file about more than 1,100 real buoys a night, as if each had
just gone silent, and seal the answers on the chain. One to three days later NOAA's public list says where the buoys were. A file is **paid** only for sea that no file before it has saved. What nobody has earned is burned.

![One night: lock, ask, answer, score, pay, and who does each step](docs/media/one-night.png)

## What has happened live

| On subnet 775 | Until 2 January 2027 |
|---|---|
| Nights | asked every night since 23 December, but for 30 December, when an ocean map was missing at its source. Seven are finished and scored |
| Miners from outside | seven have locked a file. All seven are being asked. The founder invited four of them. Two brought files of their own |
| Validators | four. Three are ours, and on the first six nights [they agree](docs/evidence.md#a-second-validator-with-its-own-downloads). The fourth votes since 2 January. By their own word it belongs to `saatci-1`, who also mines here and found the two holes below: one person in three roles, out of a group of developers that the founder is in |
| Payments | none yet. A file needs five finished nights first. [Our forecast](docs/evidence.md#who-should-be-paid-and-when), written before the first one: 3 January two files of our own team, 6 January the first miner from outside |
| Words of miners, signed on the chain | [four, and the page shows the newest of each member](https://lastping.org/feedback). One is our own test. The others, from two miners outside, named faults, and we [repaired most of them](docs/evidence.md#what-the-first-miners-said). The newest one shows [two holes in the pay rule](docs/break-it.md#what-came), still open |
| Customers | none |

## Your six criteria

### Market relevance and commercial potential, 15%

**Whoever has lost something at sea has to send a ship, and has to guess where to steer.** That is our reading, no customer has confirmed it.

- In 2025 the tuna fleets of the eastern Pacific reported 8,136 lost signals of raft buoys. On 23 December seven US weather and tsunami buoys were adrift.
- After a day our free file leaves [115 km² to search](docs/evidence.md#against-opendrift), and OpenDrift, the free drift program of the Norwegian weather service, 673, or 287 when its user corrects it with the track.
- The US Coast Guard ordered drifting GPS buoys for its searches for [7.95 million dollars](docs/business.md) under one contract. That is money for buoys, not for forecasts, and it has not asked us. But where such a buoy goes is the question of our exam.
- The same question is in the budgets of [the US, Britain, the EU and Australia](docs/business.md#who-pays-for-the-answer-today), mostly for rescue. We count none of it. In an experiment beside the race, a file for buoys that had also learned from 96 drifting ships was 15 km off after a day for [ten others](docs/evidence.md#ships-that-could-not-steer), and their old speed 22 km. After three days it was no better than a guess.

*Missing:* a customer. What we could sell first is small: our first ten would bring 50,000 dollars a year, and one raft in ten, in three oceans, 210,000 to 260,000. Rescue itself needs tests with boats and people.

### Incentive mechanism design, 30%

**A file is paid only for sea that no file before it has saved.**

- Say the best file so far needs 100 km² and yours needs 90, over five nights or more. On your first day you get 37% of everything that miners can earn, after 30 days of pay half of that, and so on. Once a file is in, the chain pays it about every 72 minutes. [The rule](docs/design.md#the-line-of-champions), and [its code](src/lastping/line.py), about 260 lines with comments.
- Whoever is overtaken goes on being paid for their own step. A copy saves nothing and gets nothing, and a file well below 2% gets in only by luck or through the gaps below: with 1% in one or two races of 100, with 1.5% in about one of five. [What is new about it](docs/design.md#why-a-subnet)
- We attacked it ourselves, and twelve attacks got through before anybody was paid. [What became of them](#how-it-could-be-cheated)

*Missing:* seven gaps are open, and [all are listed](docs/design.md#gaps-that-we-know). The largest: whoever owns the best file can [let it be silent for three nights](docs/evidence.md#attacks-that-got-through) and bring in a step that is too small. Nobody from outside had attacked the rule until 2 January. Then `saatci-1`, one of our miners, [found two holes](docs/break-it.md#what-came): for a step just below 2% one slightly weak night does the same as the silence, and a file just below 2% gets in by waiting and can cost an honest one more than half of its pay. Both are right, both are open, and we do not change the rule during the race. When many steps are fresh at once [the pool is full and all are cut](docs/design.md#when-the-pool-is-full). [We ask everybody to try](docs/break-it.md).

### Suitability for Bittensor, 10%

**Hard to make, easy to check, and the truth comes from outside.** No validator needs an opinion, and the questions are new every night. DARPA ran a contest like this in 2021. It needed a sponsor, paid once and was over. A subnet pays for every further step as long as it runs ([more](docs/design.md#why-a-subnet)).

What the files of miners from outside need so far, beside our own best entry. Measured on [the six finished nights](docs/evidence.md#the-first-file-of-somebody-elses-own), against the best free file that everybody starts from:

| The file | Less sea |
|---|--:|
| our own best entry | 5.6% |
| first button, four miners | 15.2% |
| the button, slow way, one miner | 26.2% |
| a miner's own file | 27.9% |
| another miner's own file | 31.3% |

*Missing:* the result. These nights were public before the last two files were locked, so the race has to confirm them, from 9 January on. And test coins don't show whether money would attract more.

### Technical execution, 25%

**Everything up to the first payment runs, and one command recomputes a night.**

- Questions, answers, fingerprints, weights and the public record run on subnet 775. The same code decides in the nightly job, in the check and in our attacks. [Check it yourself](README.md#check-it-yourself)
- A miner needs only a browser: [the tab](https://lastping.org/mine) trains the networks, examines them as the validators do and signs for the chain.
- We told our check 66 lies of a validator, and it [notices every one](docs/evidence.md#a-validator-that-lies): 58 it calls wrong, eight it names as what nobody can prove.

*Missing:* a paid file, until 3 January at the earliest. And a validator from outside that weighs something. The first one that is not ours [votes since 2 January](docs/evidence.md#a-second-validator-with-its-own-downloads), but our first one holds more than nine of ten votes and decides alone. [The guide](docs/validator.md#run-it-beside-us)

### Scalability and economic sustainability, 10%

**Questions and truths are free and never run out.**

- A validator's server costs [about a dollar a month](docs/design.md#costs). A miner needs an ordinary computer for an hour or a night, and no server.
- 256 miners with three slow files each would keep one processor core busy for an hour a night.
- [What a miner would earn at which income](docs/business.md#if-the-file-is-free-why-would-the-token-be-worth-anything), in one table.

*Missing:* income. It takes about 450,000 dollars a year to hold the price of the cheapest subnet, nine times what our first ten customers would bring. And storage: the free host of the record is full [in about six weeks](docs/design.md#costs), then the training data moves.

### Go-to-market strategy, 10%

**First somebody who lost something, then those who sell trackers.**

- The first letter to an owner is a map of their own lost buoy, for free. Then come makers of trackers and recovery teams, who can [test the map on their own tracks](docs/your-trackers.md) before talking to us. [Who decides, and what we count as a yes](docs/business.md#customers-and-what-they-have-to-decide)
- For miners, one button and no installation. Miners have asked for dark colours, explanations, [a guide for own ideas](https://lastping.org/build) and a fairer test of their own files. [All are live](docs/evidence.md#what-the-first-miners-said).
- [Prices](docs/business.md#monetization), [channels](docs/business.md#channels), and [what has to be true before the main network](docs/business.md#roadmap).

*Missing:* no letter has been sent, and nobody has confirmed a price.

## In five minutes

| Minute | Do this | You should see |
|--:|---|---|
| 1 | [Guess where a lost buoy went](https://lastping.org/#guess) | your guess, our map and where the buoy really was. Then its last ping, where nobody can say who is right. That is why the contest asks about buoys that still send |
| 2 | Press the dark button on [Check us](https://lastping.org/check) | your own browser runs the published files over a whole night and gets the published scores |
| 3 | Press "Ask the chain" beside it | our vote and our fingerprint, read from a public node and compared with the record. Then hold the vote against [our forecast of who should be paid](docs/evidence.md#who-should-be-paid-and-when) |
| 4 | [Try to cheat](https://lastping.org/champions#cheat): pick a trick, for example sixty accounts with a copy | what it earns under our rules, and what it would earn if every good file were paid. Your browser works it out from the published scores |
| 5 | [What we have measured](README.md#what-we-have-measured) | on the left the sea that is left to search, on the right who would be paid under three rules |

With an hour more, [try to break the pay rule](docs/break-it.md), or mine: [press the button](https://lastping.org/mine) and leave the tab open. Your computer trains networks, and a map shows how their search area shrinks around a real buoy. Test coins are needed
only to hand the file in.

## How it could be cheated

On 24 December, before anybody was paid, twelve attacks of our own got through. Nine are closed, two are closed only in part, and one is still open. [All twelve](docs/evidence.md#attacks-that-got-through), and [two more that somebody else found](docs/evidence.md#what-somebody-else-found) on 2 January. Both are open.

| Somebody could | What stops it | How we know |
|---|---|---|
| copy the best file, once or for sixty accounts (a Sybil attack) | a copy adds no step | in a replay of 29 past nights, 26 of them finished, five cheats got 0, and sixty more accounts with a copy got 0 too. If every good file were paid, the five would have got 28.8%, and all together 97.3% |
| sell the same step again and again | every bit of the way has a meter that is never set back | one 9% step, locked again every three days as a slightly different file, earns 13.5 days of the miners' whole pay in a year. One honest file with that step earns 13.7. Under our first rule the trick earned 91.5 |
| wait for five lucky nights | all nights since the lock count | a file whose step is too small (1.4%) gets in in 4 tries of 40. Before, it was 40 of 40. **With 1.9% it still gets in** in more than nine of ten |
| improve somebody's file a little, and get in first when that one misses two nights | **nothing yet** | the original still gets in, and loses a tenth of its pay |
| let the best file miss three nights, or be half a percent weaker on one, and bring in a step below 2% meanwhile | **only in part:** the small file no longer stops those who come later | the cheat earns 17.6 instead of 14.9 days of the pool, and an honest file after it 0.0 instead of 4.3 |
| validate and lie, for example to pay a friend (collusion) | whatever the validator writes can be compared with public data | [66 lies](docs/evidence.md#a-validator-that-lies): 58 are called wrong, eight are named as what nobody can prove afterwards |
| validate and copy the votes of others (weight copying) | nothing, and it saves about a dollar a month | the page shows [whose sealed answers stand behind each vote](docs/design.md#on-the-chain) |

## What has run where

| Where | What |
|---|---|
| **On subnet 775,** since 24 December | the exam with real buoys, files of seven miners from outside, [four honest files of ours](docs/evidence.md#our-own-entries) and [five cheats that we built](examples/cheats), which should earn nothing. Everything of ours carries our label |
| **In a replay of 29 past nights,** without a chain | the comparison with OpenDrift, the five cheats, the second validator. All files are ours |
| **On a private Bittensor chain,** on our computer | [four validators and eight miners](docs/evidence.md#four-validators-one-copies-one-lies). The one that lied had a trust of 0.00 and moved nothing |
| **Nowhere yet** | customers, private exams, tests with rafts, small boats or people, maps for more than three days |

## Check it

Nothing here needs a key or signs anything. The first check is the [three lines](README.md#check-it-yourself) of the README.

| We say | You type | You should see | Time |
|---|---|---|--:|
| Every score and share can be recomputed, and every answer of a public file | `lastping verify 2026-12-09 --record https://furkan3152.github.io/last-ping-record/rehearsal` | many lines with `ok`, then `everything matches` | ½&nbsp;min |
| We did not make up the questions | `lastping verify 1 --rebuild` ([one more line](docs/validator.md#you-do-not-believe-us-check) before it) | the newest night compared with NOAA's own list, buoy by buoy. If NOAA has replaced a map since, it says so | 3 to 5&nbsp;min |
| The chain says the same as the record | `lastping verify 1 --chain` ([the same line](docs/validator.md#you-do-not-believe-us-check) before it, not on Windows) | every lock of the record, and the fingerprint and the payments of the newest night, compared. With `all` instead of `1` every night, half a minute more for each | 1&nbsp;min |
| Cheats earn nothing | `python tools/cheats.py` * | what every cheat gets, under our rules and under others | 3&nbsp;min |
| A validator that lies is noticed | `pytest tests/test_lies.py` * | `71 passed`: the 66 lies, some of them told in two ways, and one honest record. With `-vv` every lie is named | 6&nbsp;min |

\* First `git clone https://github.com/furkan3152/last-ping && cd last-ping && pip install -e ".[data,dev]"`. [All other numbers](docs/evidence.md#repeat-it), from the comparison with OpenDrift to a second validator, take longer.

All files of the replay are public, so every answer can be worked out again.

## Where to look in the code

1. [config.py](src/lastping/config.py): every number of the rules.
2. [line.py](src/lastping/line.py): who gets in, and who is paid what. [Its tests](tests/test_line.py) say in their names what must not happen.
3. [sandbox.py](src/lastping/sandbox.py): where a stranger's file runs and can open nothing.
4. [validator.py](src/lastping/validator.py): one night, step by step. Start at `run_once`.
5. [test_lies.py](tests/test_lies.py): the lies that a validator could tell.
6. [site/js/mine](site/js/mine): the one-button miner. Start at [work.js](site/js/mine/work.js), it says what happens when.
