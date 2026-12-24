# Last Ping

**When something drifting at sea goes silent, Last Ping draws where to look. It is a Bittensor subnet, number 775 on the testnet: miners compete for the best map, and every night the sea itself says who was right.**

![A real buoy: its last five days, a guess, the model's search area and the place where it really was](docs/media/guess.gif)

- **Live page:** https://furkan3152.github.io/last-ping/ (guess where a buoy went, see where the weather and tsunami buoys that are adrift tonight will be tomorrow, or load a track of your own)
- **Public record:** https://github.com/furkan3152/last-ping-record (every question, answer, truth, score and payment)
- **Film, under three minutes:** https://furkan3152.github.io/last-ping/video.html
- **Slides:** [docs/pitch.pdf](docs/pitch.pdf)

Built for Track 1 of the 2026 Bittensor Global Hackathon.

## Who needs this

A storm tears a weather buoy off its anchor. A fishing raft drifts on with a satellite buoy that has stopped answering. Somebody has to sail out and get it, and needs a day or two to be
there. Where should the ship steer?

The US Coast Guard committed [17.5 million dollars](https://www.usaspending.gov/award/CONT_IDV_70Z04421D21000200_7008) in five years to its own program for this question. That one is for rescue, and ours is not tested
on boats or people. We start with things. In 2025 the tuna fleets of the eastern Pacific reported
[8,136 lost signals](https://www.iattc.org/GetAttachment/32c3df36-e15e-4378-9ace-73f0e6f799e4/FAD-10-01_Floating-object-fishery-indicators-a-2025-report-EN.pdf) of buoys on rafts, and 1,984 that came back. And on 23 December 2026 the US
National Data Buoy Center listed seven of its anchored buoys as adrift, with their transmitters still working. The list says where they were in the last hours. Last Ping draws every night where those that still move will be
in one, two and three days, and then lets the buoys mark the map. **[Look at them](https://furkan3152.github.io/last-ping/#silent).**

## Try it

**In half a minute, without installing anything:** open the [live page](https://furkan3152.github.io/last-ping/) and guess where a real buoy went.

**In about a minute, on your own computer:** check one night of our exam yourself.

```bash
python3 -m venv lp && . lp/bin/activate          # on Windows: py -m venv lp, then lp\Scripts\activate
pip install https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip
lastping verify 2026-12-09 --record https://furkan3152.github.io/last-ping-record/rehearsal
```

This downloads one night, lets all ten files of that night answer it again on your computer, and compares every answer, every score
and what each file would have earned with the record. The last line should say `everything matches`. Python 3.11 or newer, no account, no key, no
graphics card.

## The story

In 2021 DARPA, the research agency of the US Department of Defense, showed 32 teams the last 20 days of 90 drifting buoys and
asked where they would be ten days later. [A team of one won](https://www.darpa.mil/news/2021/turbulence-challenge-winners),
ahead of a water research institute and a university centre. Then the challenge ended.

The sea did not. More than a thousand buoys report their place all the time, so the same kind of question can be asked every
night, with fresh answers that nobody can know in advance. Last Ping does that, and never stops. What stays behind is one open
model file that anybody can download and use when something of theirs goes silent.

## How it works

1. **Lock.** A miner writes the fingerprint of a model file to the chain. After that the file cannot change.
2. **Ask.** At midnight UTC more than a thousand drifting buoys become questions: this was its last ping, where will it be? The model gets the
   last five days of its track and the public maps of wind and current.
3. **Answer.** Every locked file draws a probability map for 24, 48 and 72 hours later. The fingerprint of all answers goes to
   the chain before anybody can know the truth.
4. **Score.** The buoys never really stopped. Where they turn up says how much sea each file would have needed.
5. **Pay.** A file is paid for its step: how much less sea it needs than the best file before it. It takes 2% to get in, over all its
   nights (five at least, the newest thirty at most), and an exact copy cannot get in before its original. A quarter less earns everything there is. The pay for a step halves with every 30 days of pay, and no stretch of progress is ever paid
   twice. What nobody has earned is burned.

There is no server to keep online and no graphics card to rent. A miner is a file. While that file is in the race, a copy of it earns nothing.

Three words that come back in all our texts. **Less sea**: the area a ship has to search until the object is found is smaller. **The line**: the files that got
in, in the order in which they were locked. **The pool**: the miners' part of what the subnet pays out, 41% of it.

## What we have measured

Before the start we ran the nightly job over 29 past nights as if each one were today, with files that had learned only from
older nights. These are the 11 nights that all files have answered, 1,221 buoys and 38,154 checked places:

| | miss after 24 h | sea to search, 24 h | 48 h | 72 h | part of the pool at the end |
|---|--:|--:|--:|--:|--:|
| It stayed where it was | 16.5 km | | | | |
| [OpenDrift](https://opendrift.github.io/), the free drift program, as it is | 14.6 km | 673 km² | 2,228 km² | 4,390 km² | |
| It kept yesterday's speed | 10.1 km | | | | |
| OpenDrift, corrected by its user with the last day of the track | 9.5 km | 287 km² | 1,332 km² | 3,353 km² | |
| Plain formula | 7.7 km | 188 km² | 819 km² | 1,926 km² | unpaid |
| Starter network, given to every miner | 6.9 km | 151 km² | 628 km² | 1,537 km² | unpaid |
| Strongest formula we could build | 6.2 km | 119 km² | 546 km² | 1,363 km² | unpaid |
| Past winds: learns how much this object catches the wind | 6.2 km | 121 km² | 535 km² | 1,338 km² | 8.2% |
| Five networks, four times the examples | 6.0 km | 115 km² | 510 km² | 1,258 km² | 12.7% |
| Currents around: also asks how the current changes nearby | 5.9 km | 108 km² | 461 km² | 1,115 km² | 29.7% |
| Five cheats, from an exact copy to an average of published files | | | | | 0 |

The other 49.5% would have been burned. The kilometres stand for the typical buoy. The score that decides about pay counts every buoy and all three maps, and by that each of the three paid files beat the one before it
on every single night. All files are ours, and this was a replay without a chain. OpenDrift got its best settings, and in each row the set of maps that did better after one day. It does not ask how a thing moved yesterday,
and that says more than the maps do: with it, OpenDrift needs 57% less sea after one day, 40% less after two and 24% less after three. The best file that we give away needs less than half of what is then left, on all three days.
With maps for every three hours, which we tried on one night, OpenDrift comes closer: our file then needed 49 to 56% of its area.
How all this was done, and how to repeat it: [docs/evidence.md](docs/evidence.md).

## For the judges

| Criterion | In one sentence | Look at |
|---|---|---|
| Incentive mechanism | Pays once for each stretch of search area that nobody removed before, and less from month to month. In our tests exact copies earned nothing, and sixty more accounts with the best file changed no payment. Twelve attacks of our own did get through on 24 December, before anybody was paid. We show them all, what we changed, and what is still open. | [design](docs/design.md), [which rule stops what](docs/evidence.md#which-rule-stops-what), [the attacks](docs/evidence.md#attacks-that-got-through), [luck](docs/evidence.md#luck) |
| Technical implementation | A nightly job that can be stopped and started at any moment, model files in a process that can open nothing, and one command that recomputes the record and compares locks, fingerprints and weights with the chain. We told it all 66 lies of a validator that we could think of. It calls 58 of them wrong, and names the other eight as what nobody can prove afterwards. | [validator.py](src/lastping/validator.py), [check.py](src/lastping/check.py), [runner.py](src/lastping/runner.py), [a validator that lies](docs/evidence.md#a-validator-that-lies), [tests](tests) |
| Market | Coastguards pay for programs that answer the same question. Those are rescue tools, and ours is not tested on boats or people. We start with weather buoys and tuna rafts. That is a small market, and we say how small. Ships that go dark would be a big one, but that is only a plan. | [business](docs/business.md#how-big-is-it-honestly), [weather buoys that tore loose](docs/evidence.md#weather-buoys-that-tore-loose) |
| Fit with Bittensor | One scarce thing, an honest map, made by open competition. The [organisers](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) ask for subnets that "score forecasts accurately against delayed ground truth". Ours comes one to three days later from NOAA's public list, so a validator that invents one can be caught by anybody. | [why a subnet](docs/design.md#why-a-subnet) |
| Scale and staying power | The questions renew themselves for free, a night costs less than half a minute of one processor core, and if progress stops, so does the pay of the miners. | [costs](docs/design.md#costs) |
| Go to market | The plan: whoever has lost a buoy gets a map of that very buoy as our first letter. None has been sent yet. | [business](docs/business.md#channels) |

### Check it yourself

The first two rows work with what you have installed above. All others need more. This brings everything: `git clone https://github.com/furkan3152/last-ping && cd last-ping && pip install -e ".[train,data,chain,dev]"`.
On Windows leave out `chain`, because the Bittensor library has no Windows version.

| We say | You do | You should see |
|---|---|---|
| Every answer, score and share can be recomputed | the three lines above | `everything matches` |
| It works without installing anything | press [the button on the page](https://furkan3152.github.io/last-ping/#check) | your browser runs the published files over a night with more than a thousand questions, in about a minute |
| We did not make up the questions | `lastping verify 1 --rebuild` ([how](docs/validator.md#you-do-not-believe-us-check)) | every buoy of the newest night compared with NOAA's own list, and the maps with the ones that NOAA and HYCOM publish |
| Cheats earn nothing | `python tools/cheats.py` | 0.0% to the cheats under our rules, and what they would get under others |
| Two validators that download for themselves pay the same | [two commands, an hour](docs/evidence.md#repeat-it) | the same questions, truths and scores. In our own test no payment was more than 0.03% of the pool apart. Until our file "Currents around" is public, on 19 January 2027 at the latest, yours will differ, because it is missing there ([why](docs/evidence.md#repeat-it)) |
| A validator that lies is noticed | `pytest tests/test_lies.py` | 66 lies, each one noticed |
| One liar among four validators moves nothing | `python tools/private_chain.py` ([needs Docker](docs/evidence.md#repeat-it)) | trust 0.00 for the liar |
| We compared with the free program of today | `pip install opendrift`, then `python tools/against_opendrift.py` | OpenDrift with its best settings, with and without the track, and our files, on the same questions |
| A newcomer can win | `lastping train my.onnx --kind wind --size 384 --autumn --until exam`, then `lastping exam my.onnx` | after a few minutes of training on four cores a file of your own that beats the best one we give away. On 24 December: 3.8% less sea, ten exams of ten |

## What people use today

| | Uses the object's own track | Says how sure it is | Shows every day how good it was |
|---|---|---|---|
| Last speed and heading, carried on by hand | yes | no | no |
| Drift calculators, for example SAROPS and Themis of the coastguards, and the free OpenDrift | not by themselves, they start from the last place and a table of object types | yes | no |
| Forecasts in the software of buoy makers | we could not find out | we could not find out | no |
| **Last Ping** | yes | yes | yes, in public |

Sources, customers, prices and what could prove us wrong: [docs/business.md](docs/business.md).

## Take part

On the testnet nobody earns money. What you get there is a public proof that anybody can recompute, on real buoys, and practice before the main network opens.

- **Beat the best file:** [docs/miner.md](docs/miner.md). Three commands to a trained and examined file, on a laptop. Small changes are not enough to
  get in. What is, we tried ourselves, and left it open: [we played the newcomer](docs/evidence.md#can-a-newcomer-get-in).
- **Check us, or validate beside us:** [docs/validator.md](docs/validator.md).
- **Find something of yours:** open the [page](https://furkan3152.github.io/last-ping/#silent) and drop a CSV or GPX file, or type
  `lastping find track.csv`. The model runs on your side and the track stays with you.

## What is not there yet

- Nobody has been paid yet. The subnet is number 775 on the Bittensor testnet, where coins are worth nothing. It opened on 24 December 2026,
  and a file has to pass five nights first. The nightly exam began on 23 December 2026.
- No miner from outside yet, and one validator, ours. The record is made so that anybody can check it or run a second one.
- No customer yet. [docs/business.md](docs/business.md) is a plan.
- Tested on drifting buoys, on [five large weather buoys](docs/evidence.md#weather-buoys-that-tore-loose) and on [one underwater
  glider](docs/evidence.md#a-glider-that-could-not-dive). Boats and people drift differently, and there is no proof here that it works for them. This is a
  research tool, not a rescue order.

## Disclosure

Everything in this repository was written for this hackathon, the first commit is from 23 December 2026. No older project of ours is in it.
We use other people's work in two ways. Public data: buoys from NOAA OSMC and the US National Data Buoy Center, winds from NOAA GFS, satellite currents
from NOAA AOML, ocean currents from HYCOM ESPC-D-V02, coastlines from Natural Earth. Open libraries: NumPy, PyTorch, ONNX Runtime, the Bittensor SDK, and on the page D3 and
TopoJSON ([licences](site/vendor/LICENSES.txt)).

## What is where

```
src/lastping/        the rules, the nightly job, the chain, the command line
src/lastping/kit/    what a miner needs: training set, features, network, export
src/lastping/files/  the five unpaid files every miner starts from
examples/            an idea of your own for the network, in one small class
site/                the page, plain JavaScript without a build step
tests/  tools/       tests, and the scripts behind every number above
docs/                design, evidence, miner, validator, business, slides
deploy/              how the nightly job runs on a small server
```

Code: MIT licence.
