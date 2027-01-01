# For the judges

**When something drifting at sea goes silent, Last Ping draws where to look. Miners compete for the best map, and every night the sea itself says who was right.**

Track 1, Build a Subnet, of the kind that the contest page calls "Real-world intelligence and predictions". State of 28 December 2026.

| The five deliverables | Where |
|---|---|
| Project overview and track | this page |
| Repository and working prototype | [README](README.md), the [live page](https://lastping.org/) that shows every night ([the same pages at GitHub](https://furkan3152.github.io/last-ping/), if your network does not open new addresses), and the [miner](https://lastping.org/mine) that starts with one button |
| Demo video | [film](https://lastping.org/video), 2 minutes 58 |
| Testnet deployment | subnet **775**, with [our first weights](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732872) and the [fingerprint of all answers of a night](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732869) in a public explorer |
| Short pitch | [eleven slides](docs/pitch.pdf), and [who needs it and who would pay](docs/business.md) |

Please do not take our word for it. If something does not match what you find, that is a mistake of ours: open an issue, and we correct it.

## In one minute

A weather buoy tears loose, or the buoy on a fishing raft stops answering, and somebody has to sail out and get it. Where is it now? **Miners** hand in one model file each, trained in a browser tab or with an idea of their own. **Validators** ask every file about more than 1,100 real buoys a night, as if each had
just gone silent, and seal the answers on the chain. One to three days later NOAA's public list says where the buoys were. A file is **paid** only for sea that no file before it has saved. What nobody has earned is burned.

![One night: lock, ask, answer, score, pay, and who does each step](docs/media/one-night.png)

## Your six criteria

| | What is there | What is missing |
|---|---|---|
| **Market relevance and commercial potential,** 15% | In 2025 the tuna fleets of the eastern Pacific reported 8,136 lost signals of raft buoys. On 23 December seven US weather and tsunami buoys were adrift. After a day our free file leaves [115 km² to search](docs/evidence.md#against-opendrift), and OpenDrift, the free drift program of the Norwegian weather service, 673, or 287 when its user corrects it with the track. [Who needs it](docs/business.md) | A customer. The near market is small: 140,000 dollars a year if one raft in ten paid 5 dollars a month. Rescue, where the money is proven, needs tests with boats and people |
| **Incentive mechanism design,** 30% | A file is paid only for sea that no file before it has saved. Say the best file so far needs 100 km² and yours needs 90, over five nights or more. On your first day you get 37% of everything that miners can earn, after 30 days of pay half of that, and so on. The five nights are only the entry exam: after it the chain pays about every 72 minutes, and the validators vote anew several times a day. The file before you keeps the pay for its own step. A copy saves nothing and gets nothing. With less than 2% a file does not get in, except by rare luck. [The rule](docs/design.md#the-line-of-champions), [what is new about it](docs/design.md#why-a-subnet), and [its code](src/lastping/line.py), about 260 lines with comments | We know five small gaps, and [all are listed](docs/design.md#gaps-that-we-know). Nobody from outside has attacked it yet |
| **Suitability for Bittensor,** 10% | DARPA ran a contest like this in 2021. It needed a sponsor, paid once and was over. A subnet pays for every further step as long as it runs, and what stays is an open file that anybody can use ([more](docs/design.md#why-a-subnet)). The work is hard to make and easy to check, and the truth comes from outside, so no validator needs an opinion. The questions are new every night, so nobody can learn them by heart. In the replay two validators of ours with their own downloads [would have paid the same](docs/evidence.md#a-second-validator-with-its-own-downloads), to within 0.03% of the pool. Taking part is easy: [one button](https://lastping.org/mine) trains, examines, signs and hands in a file. In the exam at home the networks of the first button needed 17.5% less sea than the best free file that every miner starts from, and on the first three live nights its file needed 15.2% less. Since 28 December the miner chooses between [four ways to learn](docs/evidence.md#four-ways-to-learn), and such teams, made by hand, needed 26 to 29% less at home | Strangers who push the file further. The first four miners from outside pressed the button on 28 December, invited by the founder |
| **Technical execution,** 25% | Questions, answers, fingerprints, weights and the public record run on subnet 775, with three validators. The same code decides in the nightly job, in the check and in our attacks. [One command](README.md#check-it-yourself) recomputes a night. A miner needs only a browser: the tab trains the networks, examines them as the validators do and signs for the chain | A paid file: a file needs five finished nights after its lock. By 30 December our oldest entries had two, and the first file can be paid on 3 January 2027. All three validators are ours, and the first one holds more than nine of ten votes, so it decides alone |
| **Scalability and economic sustainability,** 10% | Questions and truths are free and never run out. A validator's server costs [about a dollar a month](docs/design.md#costs), a miner needs an ordinary computer for an hour or a night and no server. 256 miners with three slow files each would keep one processor core busy for an hour a night | Income. By [our own sum](docs/business.md#if-the-file-is-free-why-would-the-token-be-worth-anything) the first customers cannot carry the token. A bigger question might, ships that have switched off their transmitters, but that is only a plan. The first technical limit is storage, not computing: the free host of the record holds 1 GB, enough for [about three months with forty files](docs/design.md#costs) |
| **Go-to-market strategy,** 10% | The first letter to an owner is a map of their own lost buoy, for free. Then come recovery teams and makers of trackers. Whoever has trackers can [test the map on them](docs/your-trackers.md) alone, before talking to us. [Channels](docs/business.md#channels), [prices](docs/business.md#monetization) and [what has to be true before the main network](docs/business.md#roadmap). For miners, one button and no installation. The first four from outside came on 28 December, and three of them asked for changes: dark colours, and an explanation of what one sees. [Both were live the same day](docs/evidence.md#what-the-first-miners-said). A fifth came uninvited on 29 December and asked for [a guide for own ideas](https://lastping.org/build). A sixth came on 1 January with [a file of their own, the best so far](docs/evidence.md#the-first-file-of-somebody-elses-own) in our first look. A seventh, whom the founder does not know, brought another one the same day. Since then a miner signs its feedback on the chain, and [your browser reads it there](https://lastping.org/feedback), not from us | No letter has been sent, and nobody has confirmed a price. The founder invited the first four miners and passed on what the first five said |

## In five minutes

| Minute | Do this | You should see |
|--:|---|---|
| 1 | [Guess where a lost buoy went](https://lastping.org/#guess) | your guess, our map and where the buoy really was. Then its last ping, where nobody can say who is right. That is why the contest asks about buoys that still send |
| 2 | Press the dark button on [Check us](https://lastping.org/check) | your own browser runs the published files over a whole night and gets the published scores |
| 3 | Press "Ask the chain" beside it | our vote and our fingerprint, read from a public node and compared with the record |
| 4 | [Try to cheat](https://lastping.org/champions#cheat): pick a trick, for example sixty accounts with a copy | what it earns under our rules, and what it would earn if every good file were paid. Your browser works it out from the published scores |
| 5 | [What we have measured](README.md#what-we-have-measured) | on the left the sea that is left to search, on the right who would be paid under three rules |

With an hour more, mine: [press the button](https://lastping.org/mine) and leave the tab open. Your computer trains networks, and a map shows how their search area shrinks around a real buoy. Test coins are needed
only to hand the file in.

## How it could be cheated

On 24 December, before anybody was paid, twelve attacks of our own got through. Ten are closed, one is closed only in part, and one small one is still open. [All twelve](docs/evidence.md#attacks-that-got-through)

| Somebody could | What stops it | How we know |
|---|---|---|
| copy the best file, once or for sixty accounts (a Sybil attack) | a copy adds no step | in a replay of 29 past nights, 26 of them finished, five cheats got 0, and sixty more accounts with a copy got 0 too. If every good file were paid, the five would have got 28.8%, and all together 97.3% |
| sell the same step again and again | every bit of the way has a meter that is never set back | one 9% step, locked again every three days as a slightly different file, earns 13.5 days of the miners' whole pay in a year. One honest file with that step earns 13.7. Under our first rule the trick earned 91.5 |
| wait for five lucky nights | all nights since the lock count | a file whose step is too small (1.4%) gets in in 4 tries of 40. Before, it was 40 of 40 |
| improve somebody's file a little, and get in first when that one misses two nights | **nothing yet** | the original still gets in, and loses a tenth of its pay |
| validate and lie, for example to pay a friend (collusion) | whatever the validator writes can be compared with public data | [66 lies](docs/evidence.md#a-validator-that-lies): 58 are called wrong, eight are named as what nobody can prove afterwards |
| validate and copy the votes of others (weight copying) | nothing, and it saves about a dollar a month | the page shows [whose sealed answers stand behind each vote](docs/design.md#on-the-chain) |

## What has run where

| Where | What |
|---|---|
| **On subnet 775,** since 24 December | the exam, with the fingerprints and weights of one validator, and of three since 25 December. Each of them downloads every night for itself. All three gave [the first finished night](docs/evidence.md#the-first-live-night) the same scores. From the night of 26 December on files of our own team are in the race: [four honest ones](docs/evidence.md#our-own-entries), and [cheats that we built](examples/cheats), which should earn nothing. Everything carries our label. One of the four is a small test file from the one-button miner, which has gone the whole way there once, from training to the lock. The miners' part is burned until a file has passed five nights |
| **In a replay of 29 past nights,** without a chain | the comparison with OpenDrift, the five cheats, the second validator. All files are ours |
| **On a private Bittensor chain,** on our computer | [four validators and eight miners](docs/evidence.md#four-validators-one-copies-one-lies). The one that lied had a trust of 0.00 and moved nothing |
| **Nowhere yet** | customers, private exams, tests with rafts, boats or people, maps for more than three days |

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
