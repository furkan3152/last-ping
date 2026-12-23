# Evidence

Every number here comes from a script in this repository and from public data. The last section says what we could not show.

## The rehearsal

Before the start we let the nightly job run over 29 past nights, 25 November to 23 December 2026, as if each one were today. All files
had learned only from nights up to 21 November. Four of them were locked on the way, as real miners would do.

Real: the buoys, the winds, the currents, the places where the buoys turned up, the code, the scores. Not real: the chain. Nobody was
paid. All files are ours.

The tables cover the 16 nights that every file has answered and whose truth is known: 5 to 20 December, 1,229 buoys, 55,309 places.

**How far off is the best single guess?** Kilometres, typical buoy (median).

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| It stayed where it was | 16.4 | 30.7 | 43.6 |
| It kept yesterday's speed | 9.9 | 21.3 | 33.8 |
| Plain formula | 7.7 | 15.8 | 24.3 |
| Starter network | 6.8 | 14.1 | 21.8 |
| Strong formula | 6.3 | 13.4 | 20.6 |
| Past winds (first champion) | 6.1 | 12.9 | 20.3 |
| Five networks (second champion) | 6.0 | 12.7 | 20.0 |

**How much sea has to be searched until it is found?** Square kilometres, most likely water first.

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| Plain formula | 184 | 794 | 1,859 |
| Starter network | 146 | 625 | 1,502 |
| Strong formula | 124 | 561 | 1,351 |
| Past winds | 119 | 520 | 1,296 |
| Five networks | 114 | 508 | 1,260 |

**Is the map honest?** Share of buoys found inside the area that is said to hold 90%.

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| Plain formula | 91.3% | 91.7% | 91.7% |
| Starter network | 92.1% | 92.3% | 92.3% |
| Strong formula | 91.0% | 91.3% | 91.5% |
| Past winds | 92.4% | 92.2% | 92.3% |
| Five networks | 93.6% | 93.3% | 93.4% |

The maps are slightly too careful. There is a little to win here for a miner.

**Is a step a step every night?** Size of the search area by the score that decides about pay.

| | area | smaller on |
|---|--:|--:|
| Starter network against plain formula | -24.4% | 16 of 16 nights |
| Strong formula against starter network | -5.0% | 16 of 16 |
| Past winds against strong formula | -10.8% | 16 of 16 |
| Five networks against past winds | -3.1% | 16 of 16 |

**What would have been paid?** Exams and shares as the rules gave them.

| Locked on | File | Exam against the best before it | Result | Share at the end |
|---|---|--:|---|--:|
| 25 Nov | Past winds | -10.9% | champion | 15.9% |
| 27 Nov | An exact copy of it | 0.0% | failed | 0 |
| 29 Nov | The same recipe, trained with other random numbers | +0.1% | failed | 0 |
| 4 Dec | Five networks, four times the examples | -2.8% | champion | 4.8% |
| | Burned | | | 79.3% |

## Luck

If somebody trains the same recipe again and again, how often does a file pass by chance? We trained eight, let each challenge each in
every window of five nights, and counted: **0 of 1,344 exams passed.** The luckiest file was 1.62% smaller, 2% is needed. Had all of
them been let in, luck would have earned them 0.16% of the pool on average and 1.0% at best.

## Four doubts

**1. Does it only know these buoys by heart?** No. A network that had learned from one half of the buoys was examined on the other half. It
needed 32% less sea than the plain formula trained in the same way. Knowing the buoys brings another 5%.

**2. Does it work on a kind of object it has never seen?** Partly. A network that had learned only from buoys hanging on a sea anchor was
examined on buoys that float freely. It needed 28% less sea than the plain formula. A network that had also learned from free buoys needed
27% less again. So a file made for a kind of object is worth a lot, and this is the reason for the
[private exam](business.md#what-is-free-and-what-is-paid).

**3. Does it really learn how this object follows the wind?** Yes. The network with past winds needs 15.5% less sea than the starter
network, which sees none. When every buoy was given the past winds of another buoy from the same night, the advantage was gone (+0.5%).

**4. Does a file grow old?** Not within weeks. A network that had learned from 21 nights from 14 October on was as good in mid December as one
that had learned from the 21 nights before 22 November (+0.1%). More examples help: with 39 nights it is 4.3% better.

And one from research. [Rabault, Dagestad and Hope](https://arxiv.org/abs/2608.21875), whose paper grew out of the DARPA challenge,
tested models on a year of drifting buoys. A simple formula did as well as a neural network. That is a fair warning, so we built the
strongest formula we could, with 1,368 inputs. It beats our starter network. But given the same past winds, a network needs 11% less sea
than the formula, on every night.

For comparison with a common drift calculator: a formula that knows only the maps of current and wind, with the best possible
settings for these buoys, misses by 11.6, 21.6 and 31.1 km. It had to do without current forecasts, because nobody keeps old ones. So had
all other files in the rehearsal.

## Same answer on another computer

`lastping verify` runs the published files again on your machine. The page runs the best published file inside the browser, on lighter maps. On the
night we compared, the centre of its search area was off by 3% of the area's width for the typical buoy.

The chain part, from opening the subnet to a copy that earns nothing, runs as a test on a private chain:
[tests/test_chain_local.py](../tests/test_chain_local.py).

## Repeat it

```bash
git clone https://github.com/furkan3152/last-ping && cd last-ping
git clone https://github.com/furkan3152/last-ping-record ../record
pip install -e ".[train]"

lastping verify all --record ../record/rehearsal                                  # answers, scores and shares
python tools/evidence.py --record ../record/rehearsal                             # the tables, one minute
python tools/luck.py --data ../record/training/*.npz                              # luck, about ten minutes
python tools/checks.py --data ../record/training/*.npz --anchor ../record/training/anchor.csv     # the doubts, about ten minutes
```

`tools/rehearsal.py` made the rehearsal. The three files that we made for the contest are not public yet: until their successors are locked
on the live subnet, anybody could lock them first. Their hashes and answers are in the record.

## What we could not show

- Nothing about boats, rafts or people.
- Nothing about spring and summer. All nights lie between 14 October and 23 December.
- Little about closed seas. In the Mediterranean there are only about two dozen buoys.
- We chose our ideas while looking at some of the same nights. The real proof is the live exam, where files are locked before the
  night exists.
- Buoy reports for the rehearsal were read weeks later. A live night misses the few that come in late, or are corrected afterwards.
