# For the judges

**When something drifting at sea goes silent, Last Ping draws where to look. Miners compete for the best map, and every night the sea itself says who was right.**

Track 1, Build a Subnet. State of 25 December 2026.

| The five deliverables | Where |
|---|---|
| Project overview and track | this page |
| Repository and working prototype | [README](README.md), the [live page](https://furkan3152.github.io/last-ping/) that shows every night, and the [miner](https://furkan3152.github.io/last-ping/mine.html) that starts with one button |
| Demo video | [film](https://furkan3152.github.io/last-ping/video.html), 2 minutes 57 |
| Testnet deployment | subnet **775**, with [our first weights](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732872) and the [fingerprint of all answers of a night](https://polkadot.js.org/apps/?rpc=wss%3A%2F%2Ftest.finney.opentensor.ai%3A443#/explorer/query/8732869) in a public explorer |
| Short pitch | [ten slides](docs/pitch.pdf), and [who needs it and who would pay](docs/business.md) |

Please do not take our word for it. If something does not match what you find, that is a mistake of ours: open an issue, and we correct it.

## In one minute

A weather buoy tears loose, or the buoy on a fishing raft stops answering, and somebody has to sail out and get it. Where is it now? **Miners** hand in one model file each, trained in a browser tab or with an idea of their own. **Validators** ask every file about more than 1,100 real buoys a night, as if each had
just gone silent, and seal the answers on the chain. One to three days later NOAA's public list says where the buoys were. A file is **paid** only for sea that no file before it has saved. What nobody has earned is burned.

![One night: lock, ask, answer, score, pay, and who does each step](docs/media/one-night.png)

## Your six criteria

| | What is there | What is missing |
|---|---|---|
| **Market relevance and commercial potential,** 15% | In 2025 the tuna fleets of the eastern Pacific reported 8,136 lost signals of raft buoys. On 23 December seven US weather and tsunami buoys were adrift. After a day our free file leaves [115 km² to search](docs/evidence.md#against-opendrift), and OpenDrift, the free standard, 673, or 287 when its user corrects it with the track. [Who needs it](docs/business.md) | A customer. The near market is small: 140,000 dollars a year if one raft in ten paid 5 dollars a month. Rescue, where the money is proven, needs tests with boats and people |
| **Incentive mechanism design,** 30% | A file is paid for its step, not for its quality: at least 2% less sea than the best file before it, over five nights or more. No stretch is ever paid twice, and its pay halves with every 30 days of pay. [The rule](docs/design.md#the-line-of-champions), [what is new about it](docs/design.md#why-a-subnet), and [its code](src/lastping/line.py), about 260 lines with comments | Two small holes are open, and [we know four more limits](docs/design.md#what-a-cheat-would-try). Nobody from outside has attacked it yet |
| **Suitability for Bittensor,** 10% | Hard to make, easy to check, and the truth comes from outside, so no validator needs an opinion. The questions are new every night, so nobody can learn them by heart. In the replay two validators of ours with their own downloads [would have paid the same](docs/evidence.md#a-second-validator-with-its-own-downloads), to within 0.03% of the pool | Strangers who push the file further. Taking part is easy: [one button](https://furkan3152.github.io/last-ping/mine.html) trains, examines, signs and hands in a file, and in the exam at home its networks needed [17.5% less sea](docs/evidence.md#the-button) than our best free file. But so far only we have pressed it |
| **Technical execution,** 25% | Questions, answers, fingerprints, weights and the public record run on subnet 775, with three validators. The same code decides in the nightly job, in the check and in our attacks. [One command](README.md#check-it-yourself) recomputes a night. A miner needs only a browser: the tab trains the networks, examines them as the validators do and signs for the chain | Live scores: the first night is finished on 26 December, and the first file can be paid on 2 January 2027. All three validators are ours |
| **Scalability and economic sustainability,** 10% | Questions and truths are free and never run out. A validator costs [about a dollar a month](docs/design.md#costs), a miner needs an ordinary computer for half an hour and no server. 256 miners with three slow files each would keep one processor core busy for an hour a night | Income. By [our own sum](docs/business.md#if-the-file-is-free-why-would-the-token-be-worth-anything) the first customers cannot carry the token. A bigger question might, ships that have switched off their transmitters, but that is only a plan |
| **Go-to-market strategy,** 10% | The first letter to an owner is a map of their own lost buoy, for free. Then come recovery teams and makers of trackers. Whoever has trackers can [test the map on them](docs/your-trackers.md) alone, before talking to us. [Channels](docs/business.md#channels), [prices](docs/business.md#monetization) and [what has to be true before the main network](docs/business.md#roadmap) | No letter has been sent, and nobody has confirmed a price |

## In five minutes

| Minute | Do this | You should see |
|--:|---|---|
| 1 | [Guess where a real buoy went](https://furkan3152.github.io/last-ping/) | your guess, the map of the best file, and where the buoy was |
| 2 | Press [Recompute a night here](https://furkan3152.github.io/last-ping/#check) | your own browser runs the published files over a whole night and gets the published scores |
| 3 | Press "Ask the chain" beside it | our vote and our fingerprint, read from a public node and compared with the record |
| 4 | [Try to cheat](https://furkan3152.github.io/last-ping/#cheat): pick a trick, for example sixty accounts with a copy | what it earns under our rules, and what it would earn if every good file were paid. Your browser works it out from the published scores |
| 5 | [What we have measured](README.md#what-we-have-measured) | on the left the sea that is left to search, on the right who would be paid under three rules |

With half an hour more, mine: [press the button](https://furkan3152.github.io/last-ping/mine.html) and leave the tab open. Your computer trains networks, and a map shows how their search area shrinks around a real buoy. Test coins are needed
only to hand the file in.

## How it could be cheated

On 24 December, before anybody was paid, twelve attacks of our own got through. Against eleven we changed the rules. [All twelve](docs/evidence.md#attacks-that-got-through)

| Somebody could | What stops it | How we know |
|---|---|---|
| copy the best file, once or for sixty accounts | a copy adds no step | in a replay of 29 past nights, 26 of them finished, five cheats got 0, and sixty more accounts with a copy got 0 too. If every good file were paid, the five would have got 28.8%, and all together 97.3% |
| sell the same step again and again | every bit of the way has a meter that is never set back | one 9% step, locked again every three days as a slightly different file, earns 13.5 days of the miners' whole pay in a year. One honest file with that step earns 13.7. Under our first rule the trick earned 91.5 |
| wait for five lucky nights | all nights since the lock count | a file whose step is too small (1.4%) gets in in 4 tries of 40. Before, it was 40 of 40 |
| improve somebody's file a little, and get in first when that one misses two nights | **nothing yet** | the original still gets in, and loses a tenth of its pay |
| validate and lie | whatever the validator writes can be compared with public data | [66 lies](docs/evidence.md#a-validator-that-lies): 58 are called wrong, eight are named as what nobody can prove afterwards |
| validate and copy the votes of others | nothing, and it saves about a dollar a month | the page shows [whose sealed answers stand behind each vote](docs/design.md#on-the-chain) |

## What has run where

| Where | What |
|---|---|
| **On subnet 775,** since 24 December | the exam, and the fingerprints and weights of three validators. Each of them downloaded the night of 25 December for itself, and all three came to the same answers. Since that day our own files are in the race: [our entry](examples/around.py) and [cheats that we built](examples/cheats), one more each day, which should earn nothing. Everything carries our label. The one-button miner went the whole way there once, on 25 December: it took place 6, wrote its lock and handed in a file. That was our own test too. The miners' part is burned until a file has passed five nights |
| **In a replay of 29 past nights,** without a chain | the comparison with OpenDrift, the five cheats, the second validator. All files are ours |
| **On a private Bittensor chain,** on our computer | [four validators and eight miners](docs/evidence.md#four-validators-one-copies-one-lies). The one that lied had a trust of 0.00 and moved nothing |
| **Nowhere yet** | customers, private exams, other kinds of objects, maps for more than three days |

## Check it

Nothing here needs a key or signs anything. The first check is the [three lines](README.md#check-it-yourself) of the README.

| We say | You type | You should see | Time |
|---|---|---|--:|
| Every score and share can be recomputed, and every answer of a public file | `lastping verify 2026-12-09 --record https://furkan3152.github.io/last-ping-record/rehearsal` | many lines with `ok`, then `everything matches` | ½&nbsp;min |
| We did not make up the questions | `lastping verify 1 --rebuild` ([one more line](docs/validator.md#you-do-not-believe-us-check) before it) | the newest night compared with NOAA's own list, buoy by buoy. If NOAA has replaced a map since, it says so | 3 to 5&nbsp;min |
| The chain says the same as the record | `lastping verify all --chain` | every lock, fingerprint and payment compared | 1&nbsp;min |
| Cheats earn nothing | `python tools/cheats.py` * | what every cheat gets, under our rules and under others | 3&nbsp;min |
| A validator that lies is noticed | `pytest tests/test_lies.py` * | `71 passed`: the 66 lies, some of them told in two ways, and one honest record. With `-vv` every lie is named | 6&nbsp;min |

\* First `git clone https://github.com/furkan3152/last-ping && cd last-ping && pip install -e ".[data,dev]"`. [All other numbers](docs/evidence.md#repeat-it), from the comparison with OpenDrift to a second validator, take longer.

One file of the replay is not public yet: "Currents around", our best one, which would have earned 29.7 of the 50.5%. Whoever had it could enter it here without any work. So from 10 December on its answers can be scored again, but not worked out again.
We publish it as soon as somebody has matched it, and on 19 January 2027 at the latest.

## Where to look in the code

1. [config.py](src/lastping/config.py): every number of the rules.
2. [line.py](src/lastping/line.py): who gets in, and who is paid what. [Its tests](tests/test_line.py) say in their names what must not happen.
3. [sandbox.py](src/lastping/sandbox.py): where a stranger's file runs and can open nothing.
4. [validator.py](src/lastping/validator.py): one night, step by step. Start at `run_once`.
5. [test_lies.py](tests/test_lies.py): the lies that a validator could tell.
6. [site/js/mine](site/js/mine): the one-button miner. Start at [miner.js](site/js/mine/miner.js), it says what happens when.
