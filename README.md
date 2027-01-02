# Last Ping

**When something drifting at sea goes silent, Last Ping draws where to look. It is a Bittensor subnet, number 775 on the testnet: miners compete for the best map, and every night the sea itself says who was right.**

[![How the nights stand: since when the exam runs, how many nights were asked and finished, and whether one is missing](https://furkan3152.github.io/last-ping-record/status.svg)](https://github.com/furkan3152/last-ping-record)

![A photograph of the sea from space with the track of a real buoy: a guess where it will be a day later, our search area, and the place where it really was](docs/media/guess.gif)

- **Live page:** https://lastping.org (the true story of a buoy that fell silent, and a [guess where it went](https://lastping.org/#guess) in half a minute, or [try to cheat](https://lastping.org/champions#cheat)). The address is new. If your network does not open it, the same pages stand at https://furkan3152.github.io/last-ping/
- **Mine with one button:** https://lastping.org/mine (your computer learns in a browser tab, there is nothing to install)
- **Film, under three minutes:** https://lastping.org/video, and [eleven slides](docs/pitch.pdf), both made in December, before anybody from outside had joined
- **Public record:** https://github.com/furkan3152/last-ping-record (every question, answer, truth, score and payment)
- **For the judges:** [JUDGES.md](JUDGES.md), your six criteria one by one, and how to check what we say

**Where it stands on 2 January 2027.** Live on testnet subnet 775 since 23 December, with more than 1,100 real buoys a night, and [seven nights are finished](docs/evidence.md#the-first-live-night). On the first one the typical buoy was 5.9 km from the middle of its map, a day after its last ping.
Seven miners from outside have locked a file, and [two of them brought files of their own](docs/evidence.md#the-first-file-of-somebody-elses-own), the best so far. One of them, `saatci-1`, out of a group of developers that the founder is in, also runs the first validator that is not ours, and [found two holes in our pay rule](docs/break-it.md#what-came). What miners think they [sign and write to the chain](https://lastping.org/feedback).

**Not there yet.** There is no customer. Three of the four validators are ours, and ours decide. Nobody has been paid: the first pay can come on 3 January, most probably to two files of our own team, and on 6 January to a miner from outside. [Our forecast, written down before](docs/evidence.md#who-should-be-paid-and-when), and [what has run where](JUDGES.md#what-has-run-where)

![The page of the miner after two minutes. On the map a real buoy that the networks have never seen: in blue where they would search, dashed the area of our best free file, and a ring where the buoy really was](docs/media/miner.png)

*The miner in a browser tab, two minutes after the button was pressed. One buoy, and one on which it went well.*

## Who needs this

A storm tears a weather buoy off its anchor. A fishing raft drifts on with a satellite buoy that has stopped answering. Somebody has to sail out and get it, and needs a day or two to be there. Where should the ship steer?

- **Weather services.** On 23 December 2026 the US National Data Buoy Center [listed](https://www.ndbc.noaa.gov/data/stations/station_table.txt) seven of its anchored buoys as adrift, with their transmitters still working. The list says where
  they were. Every night Last Ping draws where those that still move will be in one, two and three days. **[Look at them](https://lastping.org/find#loose)**, or open
  the newest map of one buoy in your own map software: each one that still moves has [an address](https://furkan3152.github.io/last-ping-record/watch/42057.geojson) that never changes.
- **Tuna fleets.** In 2025 the fleets of the eastern Pacific reported
  [8,136 lost signals](https://www.iattc.org/GetAttachment/32c3df36-e15e-4378-9ace-73f0e6f799e4/FAD-10-01_Floating-object-fishery-indicators-a-2025-report-EN.pdf) of buoys on their rafts, and 1,984 that came back.
- **Rescue** is where the money is proven: the US Coast Guard committed [17.5 million dollars](https://www.usaspending.gov/award/CONT_IDV_70Z04421D21000200_7008) in five years to its own drift program, and ordered [7.95 million dollars](docs/business.md) of drifting GPS buoys for its searches. We are not there, and it has not asked us. Last Ping has been
  tested on drifting buoys, on [five large weather buoys](docs/evidence.md#weather-buoys-that-tore-loose) and on [one underwater glider](docs/evidence.md#a-glider-that-could-not-dive), and in an experiment on [ten ships that could not steer](docs/evidence.md#ships-that-could-not-steer), not on small boats or people. It is a research tool, not a rescue order.

Our price ideas are 5 dollars a month for each connected tracker and 5,000 dollars a year for an agency. Nobody has agreed to one yet, and the near market is small. [Who would pay, and how much](docs/business.md)

## The story

In 2021 DARPA, the research agency of the US Department of Defense, showed 32 teams the last 20 days of 90 drifting buoys and asked where they would be ten days later.
[A team of one won](https://www.darpa.mil/news/2021/turbulence-challenge-winners), ahead of a water research institute and a university centre. Then the challenge ended.

The sea did not. Last Ping asks a question like it every night, about more than a thousand buoys. What stays behind is one open model file that anybody can use when something of theirs goes silent.

## How it works

![One night. The day before, the miner trains one file at home and locks it on the chain, and from then on it cannot change. At 00:00 UTC the validator asks about more than 1,000 real buoys as if each had just gone silent. From 06:00 it runs every file, each one draws where to look, and all answers are sealed on the chain. One, two and three days later the sea says who was right, because the buoys never really stopped and NOAA lists where they are. Every six hours the validator votes on who is paid: a file is paid for sea that nobody saved before, and a copy gets nothing](docs/media/one-night.png)

- **The miner** trains one model file at home, with [one button](https://lastping.org/mine) or with an idea of its own, writes its fingerprint to the chain and puts it online. No server to keep running, no graphics card. A miner is a file.
- **The validator** runs every file on the same buoys, in a process that can open nothing. It scores the maps, sets the weights and publishes everything it did. One command recomputes it.
- **The truth** comes from NOAA's public list. No validator has an opinion about where a buoy is.
- **Why a subnet, and not a contest?** A contest needs a sponsor, pays once and ends. A subnet pays for every further step as long as it runs, and it pays others to check the scores. The work fits: a better map is hard to make,
  checking a night takes half a minute, and the sea asks new questions every night for free. [More](docs/design.md#why-a-subnet)

A map is scored by the probability that it gave to the place where the buoy turned up (a logarithmic score). Whoever is too sure loses, and so does whoever is too vague.

**Only progress is paid.** Say the best file so far needs 100 km² of sea and yours needs 90, over all nights since your lock, five at least. On your first day you then get 37% of everything that miners can earn on that
day, after 30 days of pay half of that, after 60 a quarter, and so on. The five nights are an entry exam, no pay day: once a file is in, the chain pays it about every 72 minutes, day after day. When all steps together would earn more than there is, all are cut by the same factor. An exact copy adds nothing and gets nothing. A file well below 2% gets in only by luck ([how often](docs/evidence.md#luck)). One just below 2% gets in almost always if it waits, and that is one of [the gaps that are still open](docs/design.md#gaps-that-we-know). What nobody has
earned is burned. [The exact rule](docs/design.md#the-line-of-champions)

## What we have measured

![Left: the sea to search 24 hours after the last ping, for a typical buoy. OpenDrift, a free drift program, 673 square kilometres. OpenDrift corrected by hand with the track, 287. Our free file, 115. Right: who is paid under three rules, with the same nights and scores. Under our rules honest files get 50.5 percent, cheats nothing, and 49.5 percent is burned. If every good file were paid, cheats would get 28.8 percent. With 60 more accounts that hold a copy, cheats would get 97.3 percent](docs/media/results.png)

Before the start we ran the nightly job over 29 past nights as if each one were today, with files that had learned only from older nights. All files were ours, and this was a replay without a chain. [All numbers](docs/evidence.md)

- **Less sea to search.** On 1,221 buoys [OpenDrift](https://opendrift.github.io/), the free drift program of the Norwegian weather service, left 673 km² to search after a day, and 287 km² when its user corrects it with the last day of the track. The best of the five free files that every miner starts from: 115 km².
  [How we compared](docs/evidence.md#against-opendrift)
- **Copies earn nothing.** Three honest files brought a step each and together got 50.5% of what miners could earn on the last day. The rest was burned. Five cheats got 0, and sixty more accounts changed nothing. [Try it yourself](https://lastping.org/champions#cheat), or read [which rule stops what](docs/evidence.md#which-rule-stops-what)
- **We attacked our own rules.** Twelve attacks got through on 24 December, before anybody was paid. Nine are closed, two only in part, one is still open, and [all twelve are written down](docs/evidence.md#attacks-that-got-through). On 2 January [somebody else found two more](docs/break-it.md#what-came), and both are open. Now it is your turn: [try to break the rule](docs/break-it.md).
- **A validator that lies is noticed.** We told our check all 66 lies that we could think of. It calls 58 of them wrong, and names the other eight as what nobody can prove afterwards. [The lies](docs/evidence.md#a-validator-that-lies)

## Check it yourself

In about a minute, with Python 3.11 or newer. No account, no key, no graphics card:

```bash
python3 -m venv lp && . lp/bin/activate   # Windows: py -m venv lp, then lp\Scripts\activate
pip install https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip
lastping verify 2026-12-09 --record https://furkan3152.github.io/last-ping-record/rehearsal
```

This downloads one night, lets all ten files of that night answer it again on your computer, and compares every answer, every score and what each file would have earned with the record. The last line should say `everything matches`.

Without installing anything: [press a button](https://lastping.org/check), and your browser recomputes a night, or asks a public node of Bittensor what our validator wrote there. [More checks](JUDGES.md#check-it), from NOAA's list to the chain.

A machine of GitHub does all of it once a day, for the live nights: [![The last daily check](https://github.com/furkan3152/last-ping/actions/workflows/check.yml/badge.svg)](https://github.com/furkan3152/last-ping/actions/workflows/check.yml)

## Take part

- **Press the button:** [this page](https://lastping.org/mine) trains five networks on your computer, examines them and hands them in as one file. You only add free test coins. You choose how they learn, quick or in one of three longer ways. In the exam at home such teams, made by hand, needed 26 to 29% less sea than the best free file
  that every miner starts from, and on the [first live nights](docs/evidence.md#four-ways-to-learn) 23 to 26% less. Files that have learned the same way are much alike, so of those only the first is paid, and behind the longer ways it takes a better idea.
- **Beat it with an idea of your own:** [the guide for developers](https://lastping.org/build). One command makes the same kind of file as the button, your idea is one small class on top, and the page examines the file and hands it in. More in [docs/miner.md](docs/miner.md), and [what we have tried already](docs/evidence.md#can-a-newcomer-get-in).
- **Check us, or validate beside us:** [docs/validator.md](docs/validator.md).
- **Find something of yours:** open the [page](https://lastping.org/find) and drop a CSV or GPX file, or type `lastping find track.csv`. The model runs on your side, and the track stays with you.
  If your tracker still reports, [test us with it](docs/your-trackers.md): the last days of its track are hidden, and it says itself how far off the map was.
- **Found a hole in the rules?** Please open an issue. It is the most useful thing you can do for us. [More ways to help](CONTRIBUTING.md)

## Disclosure

Built by Furkan Akdoğan for Track 1 of the 2026 Bittensor Global Hackathon. Everything in this repository was written for it, the first commit is from 23 December 2026. No older project of ours is in it.
We use other people's work in two ways. Public data: buoys from NOAA OSMC and the US National Data Buoy Center, winds from NOAA GFS, satellite currents
from NOAA AOML, ocean currents from HYCOM ESPC-D-V02, coastlines from Natural Earth and OpenStreetMap contributors. The photographs from space on the page come from the NASA Worldview application
(https://worldview.earthdata.nasa.gov), part of the NASA Earth Science Data and Information System (ESDIS). None of these institutions has a part in Last Ping or endorses it. Open libraries: NumPy, PyTorch, ONNX Runtime, the Bittensor SDK, and on the page D3, TopoJSON, the cryptography of noble and scure, and
polkadot-api ([licences](site/vendor/LICENSES.txt)).

## What is where

```
src/lastping/        the rules, the nightly job, the chain, the command line
src/lastping/kit/    what a miner needs: training set, features, network, export
src/lastping/files/  the five unpaid files every miner starts from
examples/            ideas for the network in one small class, the files of our own team, and the cheats that we enter
site/                the pages, plain JavaScript without a build step
mine/                the one-button miner for a console, and its training step in C
box/                 a small web program that keeps the miners' files for the validators
tests/  tools/       tests, and the scripts behind the numbers
docs/                design, evidence, miner, validator, trackers, business, notebook, slides
deploy/              how the nightly job and the website run on a server
```

Code: MIT licence.
