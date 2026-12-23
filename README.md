# Last Ping

**When something drifting at sea goes silent, Last Ping draws where to look. It is a Bittensor subnet, and the sea itself marks it every night.**

![A real buoy: its last five days, a guess, the model's search area and the place where it really was](docs/media/guess.gif)

- **Live page:** https://furkan3152.github.io/last-ping/ (guess where a buoy went, or load a track of your own)
- **Public record:** https://github.com/furkan3152/last-ping-record (every question, answer, truth and payment)

Built for Track 1 of the 2026 Bittensor Global Hackathon.

## Try it in half a minute

```bash
pip install git+https://github.com/furkan3152/last-ping
lastping verify 2026-12-10 --record https://furkan3152.github.io/last-ping-record/rehearsal
```

This downloads one night, lets the published model files answer it again on your computer, and compares every answer,
score and payment with the record. Python 3.11 or newer, no account, no key, no graphics card.

## The story

In 2021 DARPA, the research agency of the US Department of Defense, showed 32 teams the last 20 days of 90 drifting buoys and
asked where they would be ten days later. [A team of one won](https://www.darpa.mil/news/2021/turbulence-challenge-winners),
ahead of a water research institute and a university centre. Then the challenge ended.

The sea did not. More than a thousand buoys report their place all the time, so the same kind of question can be asked every
night, with fresh answers that nobody can know in advance. Last Ping does that, and never stops. What stays behind is one open
model file that anybody can download and use when something of theirs goes silent.

## How it works

1. **Lock.** A miner writes the fingerprint of a model file to the chain. After that the file cannot change.
2. **Ask.** At midnight UTC every drifting buoy becomes a question: this was its last ping, where will it be? The model gets the
   last five days of its track and the public maps of wind and current.
3. **Answer.** Every locked file draws a probability map for 24, 48 and 72 hours later. The fingerprint of all answers goes to
   the chain before anybody can know the truth.
4. **Pay.** The buoys never really stopped. Where they turn up gives the score. A file earns only if it needs less sea than every
   file before it, and only as much as it still saves today. What nobody has earned is burned.

There is no server to keep online and no graphics card to rent. A miner is a file. A copy of it earns nothing.

## What we have measured

Before the start we ran the nightly job over 29 past nights as if each one were today, with files that had learned only from
older nights. 1,229 buoys, 55,309 checked places:

| | miss after 24 h | sea to search, 24 h | 48 h | 72 h | would have earned |
|---|--:|--:|--:|--:|--:|
| It stayed where it was | 16.4 km | | | | |
| Current and wind maps alone, best settings | 11.6 km | | | | |
| It kept yesterday's speed | 9.9 km | | | | |
| Plain formula | 7.7 km | 184 km² | 794 km² | 1,859 km² | unpaid |
| Starter network, given to every miner | 6.8 km | 146 km² | 625 km² | 1,502 km² | unpaid |
| Strongest formula we could build | 6.3 km | 124 km² | 561 km² | 1,351 km² | unpaid |
| First champion: learns how much this object catches the wind | 6.1 km | 119 km² | 520 km² | 1,296 km² | 15.9% |
| Second champion: more examples, five networks together | 6.0 km | 114 km² | 508 km² | 1,260 km² | 4.8% |
| An exact copy of the first champion | | | | | 0 |
| The same recipe with other random numbers | | | | | 0 |

The other 79.3% would have been burned. Each file beat the one above it on every single night. All files are ours, and this was a
replay without a chain. How it was done, and how to repeat it: [docs/evidence.md](docs/evidence.md).

## For the judges

| Criterion | In one sentence | Look at |
|---|---|---|
| Incentive mechanism | Pays for the part of the search area that a file removes and nobody removed before; copies, splits and lucky seeds get nothing. | [docs/design.md](docs/design.md), [tests/test_line.py](tests/test_line.py), `tools/luck.py` |
| Technical implementation | A nightly job that can be stopped and started at any moment, model files in a process that can open nothing, and one command that recomputes every payment. | [src/lastping/validator.py](src/lastping/validator.py), [src/lastping/runner.py](src/lastping/runner.py), [tests](tests) |
| Market | Rafts whose buoy is off, ocean robots that lost their link, search and rescue: people already pay for boats and aircraft that go looking. | [docs/business.md](docs/business.md) |
| Fit with Bittensor | One scarce thing, an honest map, made by open competition, with a truth no validator can invent. | [docs/design.md](docs/design.md#why-a-subnet) |
| Scale and staying power | The questions renew themselves for free, a night costs twenty seconds of one processor core, and if progress stops, so does the spending. | [docs/design.md](docs/design.md#costs) |
| Go to market | First the teams that recover lost rafts, then the makers of trackers: the map is free, watching around the clock is paid. | [docs/business.md](docs/business.md) |

## Take part

- **Beat the champion:** [docs/miner.md](docs/miner.md). Three commands to a trained and examined file, on a laptop.
- **Check us, or validate beside us:** [docs/validator.md](docs/validator.md).
- **Use the map:** open the [page](https://furkan3152.github.io/last-ping/#silent), drop a CSV or GPX file. The model runs in your
  browser and the track stays with you.

## What is not there yet

- The subnet is not open on the testnet yet, so nobody is paid so far. The nightly exam has been running since 23 December 2026
  without a chain. The number of the subnet will stand here.
- No customer yet. [docs/business.md](docs/business.md) is a plan.
- Tested on drifting buoys only. Boats and people drift differently, and there is no proof here that it works for them. This is a
  research tool, not a rescue order.
- One validator, ours. The record is made so that anybody can check it or run a second one.

## What is where

```
src/lastping/        the rules, the nightly job, the chain, the command line
src/lastping/kit/    what a miner needs: training set, features, network, export
src/lastping/files/  the three unpaid files every miner has to beat
site/                the page, plain JavaScript without a build step
tests/  tools/       tests, and the scripts behind every number above
docs/                design, evidence, miner, validator, business
deploy/              how the nightly job runs on a small server
```

Code: MIT licence. Buoys: NOAA OSMC. Winds: NOAA GFS. Satellite currents: NOAA AOML. Ocean currents: HYCOM ESPC-D-V02.
