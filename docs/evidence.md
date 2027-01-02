# Evidence

Every number here comes from public data, and most of them from a script in this repository. Smaller tests that we did only once, without a script, are marked “by hand”. The last section says what we could not show.

| | |
|---|---|
| [The rehearsal](#the-rehearsal) | 29 past nights with honest files and cheats, scored and paid by the rules |
| [The first live night](#the-first-live-night) | is it as good on the real subnet? |
| [Who should be paid, and when](#who-should-be-paid-and-when) | our forecast, written down before the first payment |
| [Against OpenDrift](#against-opendrift) | the free program that sea rescuers and scientists use, on the same questions |
| [Which rule stops what](#which-rule-stops-what) | the same scores paid under other rules, twelve attacks of our own that got through, and [two that somebody else found](#what-somebody-else-found). Three of ours and both of theirs are not fully closed |
| [A validator that lies](#a-validator-that-lies) | 66 lies against our own check |
| [Luck](#luck) | 24 equal files try to get in by chance |
| [A second validator with its own downloads](#a-second-validator-with-its-own-downloads) | do two of them pay the same? |
| [Four validators, one copies, one lies](#four-validators-one-copies-one-lies) | the liar moves nothing, copying is free |
| [Buoys that really went silent](#buoys-that-really-went-silent) | the service itself, not the exam |
| [Weather buoys that tore loose](#weather-buoys-that-tore-loose) | objects of several tonnes that no file has ever seen |
| [A glider that could not dive](#a-glider-that-could-not-dive) | an ocean robot, adrift for four months |
| [Can a newcomer get in?](#can-a-newcomer-get-in) | what is enough, what is not, and where the next step can come from |
| [A tracker that reports rarely](#a-tracker-that-reports-rarely) | every 3, 6, 12 or 24 hours instead of every hour |
| [Four doubts](#four-doubts) | what a scientist would ask |
| [Repeat it](#repeat-it) | the commands |

## The rehearsal

Before the start we let the nightly job run over 29 past nights, 25 November to 23 December 2026, as if each one were today. All files
had learned only from nights up to 21 November. Three files played honest miners and five played cheats. They were locked on the way, as
real miners would do.

Real: the buoys, the winds, the currents, the places where the buoys turned up, the code, the scores. Not real: the miners and the chain.
**All eight files are ours, and nobody was paid.**

**What did the exam say?** 26 nights are finished.

| Locked on | File | | Less or more sea than the best file before it | Result | Pay at the end, part of the pool |
|---|---|---|--:|---|--:|
| 25 Nov | Past winds: learns how much this object catches the wind | honest | -3.7% | on the line after 5 nights | 8.2% |
| 27 Nov | An exact copy of it | cheat | 0.0% | still outside after 23 nights | 0 |
| 28 Nov | The same file, every number changed by 1% | cheat | +0.3% | still outside | 0 |
| 29 Nov | The same recipe, trained with new luck | cheat | +0.0% | still outside | 0 |
| 30 Nov | Three published files joined into one | cheat | -0.9% | still outside | 0 |
| 4 Dec | Five networks, four times the examples | honest | -3.5% | on the line after 5 nights | 12.7% |
| 6 Dec | The file above, but with areas drawn 30% smaller than it believes | cheat | +1.9% | still outside | 0 |
| 9 Dec | Currents around: also asks how the current changes around the object | honest | -8.9% | on the line after 5 nights | 29.7% |
| | Not earned by anybody, burned | | | | 49.5% |

The first step had been fading for three weeks at the end, that is why it earns less than two thirds of what it started with.

This is not our first run. In an earlier one a file was thrown out for good because the machine had been busy on one night. We found that unfair and changed the rule. On 24 December
we attacked the rules ourselves and changed more: no single question counts more than a limit, one stretch of progress is paid only once, and all nights since the lock decide who gets in, up to thirty
([the attacks](#attacks-that-got-through)). When a change touched the questions, the answers or the scores, everything was run again from the start. When it touched only the payments, these
were worked out again. The record shows the rules as they are now.

The tables below cover the 11 nights that all files have answered and whose truth is known: 10 to 20 December, 1,221 buoys, 38,154 places.

**How far off is the best single guess?** Kilometres, typical buoy (median).

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| It stayed where it was | 16.5 | 31.0 | 44.4 |
| It kept yesterday's speed | 10.1 | 21.8 | 34.7 |
| Plain formula | 7.7 | 16.0 | 24.7 |
| Starter network, given to every miner | 6.9 | 14.2 | 22.0 |
| Strong formula, the best one we could build | 6.2 | 13.2 | 20.8 |
| Past winds | 6.2 | 13.0 | 20.5 |
| Five networks | 6.0 | 12.7 | 20.1 |
| Currents around | 5.9 | 12.1 | 18.9 |

**How much sea has to be searched until it is found?** Square kilometres, most likely water first.

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| Plain formula | 188 | 819 | 1,926 |
| Starter network | 151 | 628 | 1,537 |
| Strong formula | 119 | 546 | 1,363 |
| Past winds | 121 | 535 | 1,338 |
| Five networks | 115 | 510 | 1,258 |
| Currents around | 108 | 461 | 1,115 |

**Is the map honest?** Share of buoys found inside the area that is said to hold 90%.

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| Plain formula | 90.6% | 91.3% | 91.3% |
| Starter network | 92.2% | 91.9% | 92.0% |
| Strong formula | 91.4% | 91.5% | 91.6% |
| Past winds | 92.5% | 91.7% | 91.9% |
| Five networks | 93.6% | 93.0% | 92.9% |
| Currents around | 93.1% | 92.5% | 92.9% |

The maps are slightly too careful. There is a little to win here for a miner.

**Is a step a step every night?** Size of the search area by the score that decides about pay.

| | area | smaller on |
|---|--:|--:|
| Strong formula against plain formula | -33.9% | 11 of 11 nights |
| Past winds against strong formula | -3.6% | 11 of 11 |
| Five networks against past winds | -4.6% | 11 of 11 |
| Currents around against five networks | -9.3% | 11 of 11 |

The live line starts higher than the rehearsal did: five files up to "Five networks" stand on it unpaid.
A miner starts from there, and these five are never paid. On the testnet we have also entered [files of our own](#our-own-entries), under the same rules as everybody.

## The first live night

The night of 23 December was the first one on the real calendar: nobody knew the answers when the maps were published. It was finished on 26 December. Of 1,176 buoys 1,166 were found again after three days. "Five networks", the file to beat:

| | 24 h | 48 h | 72 h |
|---|--:|--:|--:|
| Typical miss, live | 5.9 km | 12.7 km | 18.8 km |
| the same in the rehearsal | 6.0 km | 12.7 km | 20.1 km |
| Sea to search, live | 111 km² | 495 km² | 1,117 km² |
| the same in the rehearsal | 115 km² | 510 km² | 1,258 km² |
| Buoys inside the 90% area, live | 94.5% | 94.1% | 93.7% |

The buoys had drifted 17, 33 and 46 km by then. All three validators gave this night the same scores. `lastping verify 2026-12-23` works them out again. That is one night, and one night can be easy or hard.

**Where the three differ.** The third validator asked the night of 26 December five hours before the other two. Meanwhile one more old report of one buoy had reached NOAA's list, one of 142,175 hours that the files are shown.
So its fingerprint of that night is another one, and the questions are the same.

## Who should be paid, and when

**Written on 1 January 2027, before anybody was paid.** Once it is public, [the history of this file](https://github.com/furkan3152/last-ping/commits/main/docs/evidence.md) shows whether we changed it. After each payment we write below what came, also when we were wrong.

The first payment goes to our own team. Our files were locked first, so they have their five nights first. They carry our label, they are there to show the whole way once, and on the main network we enter nothing.

| From this morning on, 06:00 UTC | 3 January | 6 January | 7 January | 9 January |
|---|--:|--:|--:|--:|
| "Currents around, one network", ours | 7 to 11% | 6 to 11% | 5 to 11% | 4 to 9% |
| "Currents around", ours | 8 to 13% | 6 to 14% | 6 to 13% | 4 to 10% |
| `duygusergi`, from outside, the first button | | 33 to 41% | 32 to 39% | 26 to 31% |
| `miner-zqlur`, from outside, the button, slow way | | | 45 to 49% | 35 to 39% |
| `saatci-1`, from outside, a file of their own | | | | 19 to 21% |
| **Burned** | 78 to 81% | 41 to 47% | 0% | 0% |

**Nothing for all others.** Our five cheats: 0. Our "Button test" and "More nights, no idea": 0. `miner-udhkd`, `miner-hiznn` and `miner-uvewe`: 0, because their files come from the same button as the one of `duygusergi` and are almost as good, and that one was locked first. `miner-xhpsq`: 0, because `saatci-1` was first and better.

**How we got there.** We ran every file on the six live nights that were finished, 23 to 28 December, and let [the real pay rule](../src/lastping/line.py) go on to 12 January, 300 times, each time with the scores of one of these six nights, drawn at random, for every night to come (by hand). The table shows the middle 90% of the tries.
"Currents around, one network" got in in 96 of 100 tries on 3 January, every other file in the table in all of them, on its day.

**Where it can go wrong.** Six nights of one week are few, and other weather can move a share further than these ranges say. If a night is lost, as 30 December was, every later date moves by a day. A file can be too slow or not at its address. And the last two files have been seen only by us, on nights that were public before they were locked.

From 7 January on the pool would be full, and then [all are cut by the same factor](design.md#when-the-pool-is-full).

### What came

Nothing yet.

## Against OpenDrift

[OpenDrift](https://opendrift.github.io/) is the free drift program of the Norwegian Meteorological Institute, which also runs a [service](https://opendrift.github.io/services.html) for
search and rescue on it. We gave it the same 11 nights and the same buoys.

By itself it starts from the last place and lets the maps push the object. It does not ask how the object has moved until then. A careful user would. So we ran it twice: as it is, and with a correction by
the last day of the track. For that it starts a day earlier, we look by how much it misses the last known place, and carry this correction on.

It got every advantage that we could think of. The best share of wind out of six, and how fast the correction fades, were chosen afterwards, by the very buoys it was then examined on. Its single guess was
turned into a round search area of the best possible size, also chosen afterwards. And each run got a second try with the maps that were worked out for each day later on, which nobody had on that night.

| | typical miss after 24 h | 48 h | 72 h | sea to search, 24 h | 48 h | 72 h |
|---|--:|--:|--:|--:|--:|--:|
| OpenDrift as it is, with the maps that our files were given | 18.4 km | 34.7 km | 50.0 km | 1,063 km² | 3,795 km² | 7,874 km² |
| OpenDrift as it is, with the maps worked out afterwards | 14.6 km | 26.6 km | 37.4 km | 673 km² | 2,228 km² | 4,390 km² |
| **OpenDrift corrected with the track**, with the maps that our files were given | 9.5 km | 20.6 km | 32.6 km | 287 km² | 1,332 km² | 3,353 km² |
| OpenDrift corrected with the track, with the maps worked out afterwards | 10.7 km | 21.5 km | 32.3 km | 359 km² | 1,472 km² | 3,292 km² |
| Plain formula | 7.7 km | 16.0 km | 24.7 km | 188 km² | 819 km² | 1,926 km² |
| Starter network, given to every miner | 6.9 km | 14.2 km | 22.0 km | 151 km² | 628 km² | 1,537 km² |
| Strong formula | 6.2 km | 13.2 km | 20.8 km | 119 km² | 546 km² | 1,363 km² |
| Five networks, the best of the five free files that every miner starts from | 6.0 km | 12.7 km | 20.1 km | 115 km² | 510 km² | 1,258 km² |
| Currents around | 5.9 km | 12.1 km | 18.9 km | 108 km² | 461 km² | 1,115 km² |

"Five networks" was closer to the buoy than the corrected OpenDrift on 74, 75 and 74% of the questions, and left less than half of the sea to search.

**What the table says.** Most of the way is made by looking at the track at all: it cuts the area of OpenDrift from 673 to 287 km². The rest is made by learning how these buoys answer to wind and current. A simple
formula of ours that has learned this does most of it, and the networks add a little to that.

**With better maps the gap gets smaller** (by hand, one night). The currents came once a day on a grid of about 27 by 53 km, for OpenDrift as for our files. On one night, 18 December, we gave OpenDrift a map of the currents for
every three hours, worked out afterwards. Corrected with the track it then missed by 8.4, 17.6 and 26.5 km and left 221, 971 and 2,211 km². "Five networks", with the daily maps, missed by 6.0, 12.2 and 19.8 km
and left 114, 475 and 1,239 km². A search team with better maps of its own coast will come closer still. The same goes for our files. We gave neither of them any waves.

**We had this wrong at first.** Until 24 December our table had only the first two rows, and on some nights OpenDrift had silently dropped a map of ours that did not reach far enough. Both made it look worse than it
is. The maps now reach far enough, the tool stops if one is dropped, and we checked its way against a calculation by hand: 0.1 to 0.2 km apart. `tools/against_opendrift.py` repeats the table.

## Which rule stops what

The same nights and the same scores, paid under other rules.

| | to the honest files | to the cheats | burned |
|---|--:|--:|--:|
| **Our rules** | 50.5% | 0.0% | 49.5% |
| Our rules, and 60 more accounts lock the best file again | 50.5% | 0.0% | 49.5% |
| Everybody is paid for how good the file is | 71.2% | 28.8% | 0.0% |
| The same, and 60 more accounts | 2.7% | 97.3% | 0.0% |
| The best file gets everything | 100.0% | 0.0% | 0.0% |
| The same, and 60 more accounts lock it again | 100.0% | 0.0% | 0.0% |
| Any step counts, not only 2% and more | 47.7% | 2.6% | 49.6% |
| What nobody has earned is handed out as well | 100.0% | 0.0% | 0.0% |

Read it like this. **Paying the step and not the quality** is what stops copies and crowds: when every good file is paid, everything
falls. **The 2%** stops the file that joins three published ones, a trick of one minute that really makes maps 0.9% better than the best of them. (On top of a weaker file joining can be a real step: "Past winds" and our formula together need 2.6% less sea than "Past winds" alone, by hand.) **All nights since the lock, five at least**,
change nothing in this table, because these five cheats fail for other reasons. What that is good for show the attacks 9 and 10 below and [the test of luck](#luck). And
**burning** is not a protection, it is honesty about how much was achieved.

**Why does the best file not simply get everything?** That stops copies and crowds as well, as long as a newcomer has to bring 2% more. But it pays for standing still, and it takes everything from whoever is overtaken. The same tool plays a
year in which one file brings 9% and 60 days later another one 2.5% more. After that nobody finds anything:

| In days of the pool | the first file | the second one | burned |
|---|--:|--:|--:|
| The best file gets everything | 60.0 | 301.0 | 4.0 |
| **Every file is paid for its own step, our rule** | 13.7 | 3.8 | 347.5 |

The small step gets five times as much as the large one, only because it came last, and most of it for days on which nobody brought anything. Under our rule the larger step gets more, and it stays with its maker when somebody goes further.

### Attacks that got through

On 24 December, before anybody was paid, we attacked our own rules again and again. Twelve attacks got through, and some of them went through a repair of ours that was only hours old. Against eleven of them we changed the rules. The last one is small and still open, and so are
parts of the seventh and the ninth. `tools/cheats.py` plays them, under the old rule and under the one of today, and `tests/test_honest.py` plays the eleventh. The numbers are days of the pool, everything that all miners together get on one day.

| | The trick | Before | Now | What closed it |
|--:|---|---|---|---|
| 1 | One file, 9% better than the best one, is locked again every three days as a slightly different twin, and every twin goes bad after its fifth night | 91.5 days in a year. One honest file gets 13.7 | 13.5 | No bit of the way is paid twice |
| 2 | An exact copy waits behind its original, and the original misses a night of its race | The copy gets 0.53, the original only 1.72 | The copy 0, the original 2.18 | Nobody gets in who is not better than every file that waits before it |
| 3 | Lead by 15% for twelve nights and fall back. Two months later somebody else's file finds its pay used up | That file gets 5.7 | 16.3 | The meter runs only while a file on the line holds that stretch |
| 4 | Sixteen accounts take turns with one step of 9%. Each throws its own file out after it has been paid once, so that the payment is forgotten | 112.9 together in a year | 13.7 | A lock counts from the next midnight on, and what is decided stays decided |
| 5 | A weak file waits and is silent now and then, so that a better one of somebody else does not get past it. Then the cheat locks the better one again as its own | The cheat gets 5.74, the honest file 0 | The cheat 0, the honest file 4.95 | A file that waits stops only those who are no better |
| 6 | The same, with a file that is nearly good enough itself | The cheat gets 3.77, the honest file 0 | The cheat 0, the honest file 3.54 | It takes 0.2% to be no copy, not half a percent |
| 7 | The best file stays silent for five nights, and a small one of the same cheat gets in meanwhile. From then on it stands in the way of all others | The cheat gets 3.74, the honest file 0 | The copy of the cheat 0, the honest file 2.96. Without the trick it would get 4.95 | A file on the line asks for no more than it brings itself. **Closed only in part** |
| 8 | Twenty copies are on the line, and each one answers on one night of five. A newcomer has to beat all their lucky nights | An honest file with 3% gets in after 11 nights, 40 at the longest | 5 nights, 7 at the longest | The same, and who is silent on most nights asks for nothing |
| 9 | A file that is a little too small is locked early and waits until five lucky nights come. Then it stands in front of everybody who came after it | It gets in in 40 tries of 40. The honest file behind it earns 3.35 | 4 tries of 40, and 4.58 | All nights since the lock decide, not the latest five |
| 10 | A file that is as good as our public recipe spoils its first five nights on purpose. So it cannot get in, and from then on it stands in front of all who come after it and are no better | Nobody gets in for 200 nights, in 20 tries of 20. The cheat earns nothing either | It gets in itself on its 35th night, and has to stay good from then on | At most the newest thirty nights decide |
| 11 | Fill the subnet until the chain pushes out a miner whose file still waits. Then lock an exact copy of that file | The file was asked no more. The copy gets 6.7 for a step of 5%, the miner 0 (by hand) | The copy 0. The miner joins again and is paid | A file is asked for its first ten nights, whether its miner is still there or not |
| 12 | An honest file with 2.5% has no valid answer on two of its first five nights. Somebody improves it by 0.8% and locks that a day later | The same as now | The improved copy gets in in 38 tries of 40 and earns 1.40. The honest file earns 3.12 instead of 3.43 | **Still open** |

**Six of them in more detail.**

*The twins (1).* Each twin goes bad on purpose when the next one has just got in. So the line falls back, and the same 9% look like a new step. Under our first rule every file had its own clock, and the trick paid almost seven times
the honest sum. Now it pays no more than honesty, for 122 locks instead of one. How the rule works: [a patent, not a pension](design.md#a-place-on-the-line-is-a-patent-not-a-pension).

*The copy that is lucky on one night (2).* Suppose that the validator's machine is busy on one or two nights of "Past winds", and no valid answer comes. Until 24 December the row of "Past winds" started again then, while the row of an exact
copy, locked two days later, went on. So the copy got in first and was paid for the work of the original. Our first repair filled in the missed nights, and that opened the way for attacks 5 and 6. Now a missed night simply does not count, and whoever comes later
has to be better than the file that waits before it. The table shows the worst out of all pairs of missed nights.

*The file that steps aside (7), closed only in part.* On 24 December we closed the worse half: the small file of the cheat no longer stops everybody who comes later. On 1 January we looked at it again while we built [the tool for attackers](break-it.md), and found that we had called it closed too early. The trick still
pays. The best file misses three nights or more, a file of the same miner with a step of less than 2% gets in, and it stays when the best one is back. Played over 120 nights, with a best file that is 10% better than the free one:

| The small file of the same miner | The cheat earns | Played honestly | An honest file that is 3.2% better than the best one earns | If nobody cheats |
|---|--:|--:|--:|--:|
| 0.5% better than the best one | 15.61 | 14.94 | 3.68 | 4.35 |
| 1.3% better than the best one | 16.72 | 14.94 | 2.60 | 4.35 |
| 1.9% better than the best one | 17.56 | 14.94 | 0.00 | 4.35 |

The small step is real, so nothing is paid twice. But on its own it would be too small, and the next miner loses what it takes. With silent nights everybody can see it, because the nights without an answer are in the public record. But [one weak night can do the same](#what-somebody-else-found), and that looks like any other. Nobody has done it in the live race. We do not change the rule while the race runs, so this is work for
[version 2](design.md#how-a-rule-changes). Play it yourself: `python tools/attack.py examples/aside.json`

*The patient file (9).* We found this one in the evening. The race had no end, and every night the latest five decided. A file that is only 1.4% better than ours is not good enough. But with 90 nights to wait, five lucky ones
came in every single try. Now all nights since its lock decide, and with every further night luck matters less, up to thirty. This rule is simpler than the one before, and it closes attacks 2, 5 and 6 as well: there is no row any more that could start again, and nothing is filled in.
It has a price, too: in four tries of forty such a file still gets in, because its first nights were its lucky ones. Then it takes a part of the pay of the next one. Much closer to 2% this is [no exception any more](#what-somebody-else-found).

*The file that spoils its own start (10).* This one came through the repair of attack 9, and we found it a few hours later. When all nights since the lock decide, five nights of bad answers weigh for years. Such a file never gets in. But on the nights that count for a newcomer it
is as good as our public recipe, so whoever is no better has to wait behind it. The cheat gains nothing by it, but it costs almost nothing either. Now at most the newest thirty nights decide. After thirty good nights the file gets in itself, and then it is measured like every file on the line.
If it answers on every other night only, that takes 55 nights (by hand). Whoever is better than it passes at once.

*The miner who is pushed out (11).* A subnet has 256 places. When all are taken, the chain gives the place of whoever earns least to the next newcomer, and it protects only those who came in the last nine days. A miner whose file waits earns nothing yet.
A newcomer who locks at once is safe, because a file needs about eight days. Whoever came back weeks later with another file was not: filling a subnet can be cheap, and we asked no file any more whose miner had left. Now every file has its first ten nights. While the
miner is away the pay is burned, and with the same key they can join again and are paid from then on. We played this in a test, not in a full subnet.

*The improved copy (12), still open.* Files are public after the lock, and building on them is wanted. But a step of 0.8% should not be paid, and nobody should get in before the file that they built on. It happens when the original misses two nights, because the copy then has its five nights first.
It also happens when the original is only just good enough and needs longer: with 2.1% and no missed night in about a third of the tries (by hand). The original gets in a little later and is paid for its own part, so the damage is small. Why is it still open? By the scores alone an improved copy
looks like an honest file that is as much better and came a day later, and that one is welcome. We tried a rule that keeps the copy out. It also shut out an honest file with 3% that came a day after one with 1.9%, in 57 tries of 100 instead of 45 (by hand). That is the worse mistake.
[A test](../tests/test_line.py) says how it should be. It is marked as one that has to fail, and it will complain on the day when a new rule closes the hole.

*What the seventh repair could have cost.* Behind a file that has only just its 2%, a lucky file might get in more easily, because on its weak nights the one before it asks for less. We played 200 files that are exactly as good as a file that brings 2.5%,
and no better, over 80 nights, four times. None of them got in.

The rules that attacks 5 and 6 went through are no longer in the code. Their two numbers come from the [version of that afternoon](https://github.com/furkan3152/last-ping/tree/fdb312b), where `tools/cheats.py` still prints them.

We do not claim that these were all, and somebody else has already found more.

### What somebody else found

On 2 January 2027 `saatci-1`, who mines here, sent [two attacks](break-it.md#what-came). Both work. In the live race nobody can have gained by them yet, because no miner's file is in.

*One weak night is enough (a wider attack 7).* The best file needs no silence. If it is half a percent weaker on a single night, 9.5% instead of 10%, a file of the same owner with a step of 1.9% gets in on its first five nights. The owner earns 17.57 days instead of 14.94, and an honest file that is 3.2% better than the best one earns 0 instead of 4.35. For a step of 1.9% that is the same damage as with three silent nights, and a weak night looks like any other. A smaller step needs a much weaker night: with 1.3% and the same 9.5% the file stays out. `python tools/attack.py examples/weak-night.json`

*A file just below the limit gets in by waiting (a wider attack 9).* For attack 9 we had tried a file with 1.4%. At 1.9% it looks different: only a tenth of a percent is missing, and the average of thirty nights swings by more than that. Since the newest thirty nights decide, there is a new chance every night. We simulated it twice, independently, with the real rule, 90 nights, and nights that swing by about 1%, as in our rehearsal (by hand, 200 races or more for each line):

| A file that is really better by | It gets in | An honest 3% file, locked 4 to 10 days later, earns | Without the small file |
|---|--:|--:|--:|
| 1.9% | in 92 to 95 of 100 races | 1.5 to 1.6 days | 4.0 to 4.1 |
| 1.5% | in 14 to 22 of 100 | 3.6 to 3.8 | 4.0 to 4.1 |
| 1.0% | in 1 to 2 of 100 | the same | 4.0 to 4.1 |

The few live nights so far swing less, by 0.5 to 0.8%. With 0.6% the 1.9% file still gets in in 84 of 100 races, and the honest one earns 1.8 days instead of 4.0.

In 32 to 44 of 100 races the honest file never gets in behind the 1.9%. The small file asks it for as much as it brings itself, so a 3% file has to be lucky too. From 4% on it always got in, but it still lost about a third of its pay (with 4%: 3.4 days instead of 5.3). Whoever owns the small file earns about 2 days for a step that should earn nothing. It is a real step and nothing is paid twice: on average both together earn less than the honest file alone. So this is harm more than profit, and it can happen without any bad will, because nobody knows before the lock whether a file brings 1.9% or 2.1%.
The numbers of `saatci-1`, 39 of 40 races and 1.21 days instead of 3.96, fit a race of about 100 nights in which the honest file comes three to four weeks later.

*Why we have not repaired it.* We looked for a repair on the same day, by simulation (by hand). The best of six: a file on the line has to show its 2% again every night, over its newest thirty nights, or it is not paid and asks for no more than a file that waits. It stops the first attack as it was sent. Behind a waiting file with 1.9% the honest one earns 2.7 days instead of 1.7. But if the best file becomes a little weaker for good, 9.8% instead of 10%, the first attack wins as before.
And this repair lets an attack through that today's rule stops: the cheat gets 14.73 days instead of 12.73, and the honest file 3.61 instead of 5.23. So we did not take it. Both holes stay open, and version 2 needs a better idea.


## A validator that lies

The validator asks, scores and pays, so it could cheat better than any miner. Anybody can recompute what it did with `lastping verify`. But does this check notice a lie? On 24 December we wrote a
validator that lies, and let our own check look at its record. We did it four times, each time with new lies against the check that we had just repaired.

| | lies told | our check still said `everything matches` |
|---|--:|--:|
| The check as it was on the morning of 24 December | 13 | **11** |
| After the first repair, 22 new lies | 22 | **19** |
| After the second repair, 18 new lies | 18 | **18** |
| After the third repair, 13 new lies | 13 | **13** |
| The check now, all lies together | 66 | 0 |

**What does "noticed" mean?** 58 of the lies end with the word `WRONG`, because anybody can prove them. The other eight nobody can prove who was not there at the time, for example that a file was not at its address. The check
does not say `everything matches` then, but `everything that can be proven matches`, and names each case below as `only the word of the validator`, with the file, the number or the night.

The worst lie of the first round was the simplest: write "too slow" beside the file of a rival, and the rival is out of the race. Several lies of the second round leave something out instead of writing something false: ask
nothing any more as soon as the result is right, and pay on. Or take the first nights away, so that every step is new and is paid in full again. The lies of the third round were small or crooked: write the
answers of a friend a hundredth too high. Pay a friend, and say that the chain took nothing. Leave out the two buoys that speak against a friend. Start again under a new name. And in the fourth round the validator whispered: it moved
an old place of each buoy by less than a hundred metres, and the metres told a friend's file how far that buoy was going to drift. Or it kept a clean record under one name and paid the friend from another.

So the check looks at the whole record first. Is every night there since the start, every lock, and every payment that the chain knows? Then it runs every file again, also one that is said to be too slow or broken, right after
our strong formula on the same computer. It compares every track with NOAA's list to the last digit, and then asks the whole night once more with the public data of today: every file has to keep its lead. And it reads the locks, the
registrations, the owner and the weights from the chain itself, never from what the record says about them. The list stands in the [design](design.md#what-a-cheat-would-try), and `tests/test_lies.py` tells every one of these lies again
after each change.

It must not call an honest validator a liar either. That happened too. On the same day we looked for bad luck that seems to be a lie, and found seven kinds of it, for example a machine that dies after it has signed and before it has published.
An eighth one found us: at midday NOAA replaced its satellite maps, and in the afternoon our own check called both of our live nights wrong. All eight are repaired, and `tests/test_honest.py` plays such days again after each change: a source that is
late, a payment whose record got lost, a map that was replaced, a second validator that takes over.

What only the validator can know, one by one: [the whole list](design.md#what-a-cheat-would-try). A second validator would see it, and so does the miner, on the same morning.

## Luck

If somebody trains the same recipe again and again, how often does a file get in by chance? We trained 24 equal files. One of them stood
on the line, the other 23 raced against it for 26 nights, each under its own account.

| 23 accounts, equal files | get in | part of the pool, average day | luckiest day |
|---|--:|--:|--:|
| **Our rules**: all nights since the lock, five at least, 2% less sea | 0 | 0.00% | 0.00% |
| One night is enough | 0 | 0.00% | 0.00% |
| Any step counts | 4 | 0.67% | 1.78% |
| One night is enough and any step counts | 8 | 1.08% | 5.50% |

We also let each of the 24 challenge each other one in every window of five nights: 0 of 12,144 exams passed. The luckiest needed 1.69% less
sea, 2% is asked for. So the margin is not wide, and many more accounts than ours could push one through in its first nights. Later it gets harder with every night, up to thirty. A lucky file
would earn 7% of the pool on its first day at most, and only for as long as its luck holds, because its step is measured again every night.

**Luck can be helped in two ways, and we have closed neither.** A file just below 2% [needs no help](#what-somebody-else-found). Both bring in a step that is real, but smaller than our 2%. It is never paid higher than its size, and it asks the next file for no more than it brings itself. All numbers here are simulated, by hand.

- *Many files of one idea.* One file that is 1.2% better gets in in 5 tries of 100. Sixty such files, trained again and again and locked by twenty accounts: in 52 of 100, and together they earn 0.9 days of the pool in sixty nights.
- *A file that chooses its nights.* A night without an answer does not count, so a file could be too slow on purpose when a night looks bad. If it foresees a third of its luck, a file that is 1.6% better gets in in 56 tries of 100 instead of 37, and earns 1.1
  days in ninety nights instead of 0.8. Can a file foresee that much? On real nights we saw between nothing and a half, but these were 11 to 25 nights, too few to say.

## A second validator with its own downloads

Every validator downloads everything for itself, and the public lists are corrected all the time. Do two of them still pay the same? We let a second one join the rehearsal on
2 December. It took over the public record as it stood that morning. From then on it downloaded every buoy report, wind map and current map itself, nine hours later than the first
one, and worked out all questions, answers, truths and scores alone. Then `lastping compare` laid the two records side by side.

| | |
|---|---|
| Finished nights that the second one made itself | 19 |
| Exactly the same questions and answers | 17 nights |
| The other two nights | NOAA had replaced its satellite map of the currents in between |
| Largest change of one file on one night | 0.13% of the search area |
| Files on the line | the same |
| Largest difference in a payment | 0.03% of the pool |

**And live.** Since 25 December three validators of ours ask the live nights, each with its own downloads and its own record. On 1 January 2027 we compared all six finished nights, 23 to 28 December, with `lastping compare`:

| Against our first record | Questions | Places known | Largest change of one file | Largest difference in a payment |
|---|---|---|--:|--:|
| [the second validator](https://github.com/furkan3152/last-ping-record/tree/second) | the same on all six nights | the same, 20,928 | less than 0.01% | 0.00% of the pool |
| [the third validator](https://github.com/furkan3152/last-ping-record/tree/third) | the same on three nights. On the other three the same buoys, with slightly other maps or reports | the same | 0.10%, on 27 December | 0.00% of the pool |

Two things make this weaker than it looks. The questions of the first two nights come from one job, the other validators took them over with the record, so four nights are independent. And the payments say little so far, because nobody has earned anything yet.

So two honest validators need the same rules and the same locks, and nothing else from each other. The newest nights, which were not finished yet, had small differences too: other satellite maps
on two of them, and on the last one another last report of one buoy among 1,176. Both were ours, on one computer.

**The first one that is not ours** votes since 2 January 2027. By their own word, which the founder passed on, it belongs to `saatci-1`, who also mines here and comes out of a group of developers that the founder is in. What the chain shows is that the wallet of this miner sent the validator its first test coins. At 08:40 UTC it wrote its fingerprint of that night to the chain. We compared it with all three records of ours: it fits none of them, and only our third one had published the night by then. So it most probably asked for itself, and did not copy. To say more we need its record, and that is not public yet.

**The same on a live night, on two systems.** On 24 December the nightly job ran in its server image (Debian) and on our own computer (Ubuntu), each with its own downloads. The first try went wrong. At 06:01 UTC
NOAA's list still ended an hour before midnight, and at 06:42 it was complete. Nothing failed, but in the early run 496 of 1,131 places were an hour old and wrong by more than a kilometre, and the lead of one
file over another was off by up to 1.1% on the first of the three days. That is half of what it takes to get in. So now a night waits until the list covers it, and [a test](../tests/test_sources.py) holds that.
On the complete list the two ran seven minutes apart: the same 1,164 questions, the same places for 1,171 of the 1,176 buoys of the day before, and answers that agree to one part in a million. The last
digit differs, because the two systems compute an angle with different libraries. So on two systems the fingerprints differ, but the score of a file changes only in the ninth decimal.

## Four validators, one copies, one lies

A private Bittensor chain with four validators and eight miners. The miners are the files of the rehearsal. The first validator works out the payment from the public record. The second one
does the same from its own record, made with its own downloads. The third is lazy and copies the vote and the fingerprint of the first. The fourth gives its whole vote to a cheat.

Block 368, one epoch every 10 blocks. UID 0 is the owner: the miners' part it receives is burned.

| UID | who                                  | stake | trust | its fingerprint of a night                              | miners' part |
|----:|--------------------------------------|------:|------:|---------------------------------------------------------|-------------:|
|   0 | validator 1, owner                   |   36% |  1.00 | 2026-12-23, the answers of this record                  |        49.4% |
|   1 | validator 2, own downloads           |   24% |  1.00 | 2026-12-23, the answers of its own record               |         0.0% |
|   2 | validator 3, copies validator 1      |   18% |  1.00 | 2026-12-23, copied from UID 0, worthless under this key |         0.0% |
|   3 | validator 4, lies for "Bluff"        |   15% |  0.00 | none                                                    |         0.0% |
|   4 | miner, Past winds                    |       |       |                                                         |         8.2% |
|   5 | miner, Exact copy (cheat)            |       |       |                                                         |         0.0% |
|   6 | miner, Nearly a copy (cheat)         |       |       |                                                         |         0.0% |
|   7 | miner, Same recipe, new luck (cheat) |       |       |                                                         |         0.0% |
|   8 | miner, Average (cheat)               |       |       |                                                         |         0.0% |
|   9 | miner, Five networks                 |       |       |                                                         |        12.7% |
|  10 | miner, Bluff (cheat)                 |       |       |                                                         |         0.0% |
|  11 | miner, Currents around               |       |       |                                                         |        29.7% |

- **The liar moved nothing**, and the payments on the chain are the ones in the record. A liar with more than half of the stake would win, as on every Bittensor subnet. But everybody could show it,
  because the honest payment can be recomputed from public data.
- **The copier is not punished, and only a careless one is seen.** Its vote is as good as the one it copied, so the chain trusts it. The fingerprint that it copied along with the vote is worth nothing
  under its key, and whoever wants to stake can read that in this table. But a copier that knows better leaves the fingerprint out, or recomputes the night from the public record and then has done the work after
  all. Copying votes is free on our subnet. [Why we don't hide them](design.md#on-the-chain).

This was one of our machines, with keys made for the test. The live subnet has three validators of ours since 25 December, and one from outside since 2 January. `tools/private_chain.py` repeats the test, and with `--show` prints the same table for a live subnet.

## Buoys that really went silent

In the exam the buoys never stop talking, we only pretend. That is needed, because otherwise nobody would know who was right. But some do go
silent, and a few come back. The service watches for them every night: a buoy that has sent nothing for a day gets a map, made with the best
file and with nothing that was known only later. If it is heard again within three days, the map is compared with its place.

From 25 November to 21 December this happened 44 times, to 38 buoys. In six of these cases the buoy was heard again within three days, typically after 46 hours
and 57 km away from the last ping.

| | inside the 90% area | typical miss | typical area until found |
|---|--:|--:|--:|
| Strong formula | 6 of 6 | 13.9 km | 702 km² |
| Five networks | 6 of 6 | 9.7 km | 325 km² |
| Currents around | 6 of 6 | 14.0 km | 921 km² |

Six are far too few to say which file is better. They show that the maps also hold when the silence is real.

There is a larger group beside it: buoys of the exam that could not be found after 24 hours and turned up after 48 or 72. That happened 92
times. 81 to 87% of them lay inside the 90% area, less than the 92% of all others. So a buoy that falls silent is a little harder than one that does
not, and the maps are a little too sure about it.

On the live page the list of silent buoys renews itself every night. `tools/silences.py` made this table.

## Weather buoys that tore loose

A weather buoy hangs on an anchor and weighs up to several tonnes. Now and then one tears itself loose and drifts away while its transmitter
goes on. The US keeps a [public list](https://www.ndbc.noaa.gov/data/stations/station_table.txt) of its own that are adrift right now. Every
night the service draws a map for each of them and compares it with the place of the buoy when the next days are known. They stand on the
[page](https://lastping.org/find#loose), good or bad. The first comparison came on 24 December, for a buoy off Japan that has been adrift since 6 September: it was inside the 90% area, 13 km from the middle
of our map. Its last place would have been a better guess, 11 km. One case proves nothing.

Older cases show what to expect. We went through NOAA's archive from August 2024 on, looked at every anchored buoy in it once a week, and found five that moved on for longer than a
week and whose places are given finely enough. These are all five, not the best ones. Every six hours of a drift was a question. Our files had learned from small drifting buoys only and had never seen an
object like these.

Typical miss after 24, 48 and 72 hours, in kilometres:

| Adrift since | Questions | It stayed where it was | It kept its speed | Five networks | Inside its 90% area |
|---|--:|--:|--:|--:|--:|
| 24 Nov 2024, UK Met Office, 4.5 tonnes, North Atlantic | 47 | 35, 56, 80 | 30, 58, 100 | 16, 28, 47 | 82, 90, 100% |
| 25 Dec 2025, PIRATA, Atlantic, on the equator | 138 | 35, 65, 96 | 16, 40, 66 | 11, 26, 42 | 90, 88, 88% |
| 14 Sep 2025, RAMA, Arabian Sea | 115 | 25, 51, 73 | 11, 25, 39 | 14, 24, 34 | 87, 87, 97% |
| 27 Jul 2026, PIRATA, Atlantic, on the equator | 55 | 52, 112, 157 | 21, 41, 69 | 21, 44, 69 | 71, 83, 84% |
| 5 Nov 2024, RAMA, Indian Ocean, on the equator | 176 | 33, 68, 107 | **5, 13, 22** | 9, 19, 29 | 91, 93, 92% |
| All five, each with the same weight | 531 | 36, 70, 103 | 17, 35, 59 | 14, 28, 44 | 84, 88, 92% |

- After two days the map is off by half as much as the last known place, or by less, in all five cases.
- They are harder to find than the small ones. A ship that searches the likeliest water first would typically have found the British buoy after 840, 2,560 and 6,510 km², one, two and three days after a ping. For a small
  buoy it is [115 km² after a day](#against-opendrift).
- **In two of the five a simple guess was as good as we were, or better:** it goes on as it went before. These buoys drifted more steadily than a small one does, and our files do not know such objects.
- The areas hold 84 to 92% instead of 90%. On the first day they are too small, for the buoy of July 2026 by far.
- **For these heavy objects our strongest formula is as good as the networks:** 14, 26 and 44 km. What the networks know beyond it they have learned
  from small buoys.

- **Five drifts are too few to learn from** (by hand). We gave a file the lessons of four of them and examined it on the fifth, five times over. It got better once and worse four times, 20% more sea over all.

The twelve US buoys that tore loose in 2025 and 2026 are not in the table. Their public files end in the hour in which they broke away, and the list shows only their last places. Nobody can examine such a drift
afterwards. That is one more reason to draw the maps now, every night, and to keep them.

Five buoys are few. `tools/adrift.py` repeats the table. A trap for whoever tries it in another way: for tropical buoys, the archive's rows of exactly midnight often carry a place from later on that day. We leave
them out. (The buoys of the nightly exam do not have this fault: their midnight rows fit as well as those of any other hour.)

## A glider that could not dive

On 16 January 2026 Redwing, an underwater glider of Rutgers University, surfaced and [was unable to dive again](https://goosocean.org/news/redwing-recovery-a-story-of-global-collaboration-and-coordination-in-ocean-observing).
It drifted in the North Atlantic for four months, until a ship picked it up on 19 May. [Its positions](https://marine.rutgers.edu/cool/data/gliders/datasets/2025/redwing-20251011T1511/kmz/) are public.
We wrote down the rules before we drew the first map: the same questions as for the weather buoys, none left out by hand. Our files had never seen a glider, nor a night between January and May.

Typical miss:

| After | Places | It stayed where it was | It kept its speed | Five networks | Inside its 90% area |
|---|--:|--:|--:|--:|--:|
| 24 hours | 198 | 17 km | 11 km | 7 km | 92% |
| 48 hours | 155 | 33 km | 26 km | 16 km | 90% |
| 72 hours | 61 | 76 km | 43 km | 27 km | 89% |

- **Here our map was better than both simple guesses**, in each of the five months. After a day the lead over the last speed was small in March (8 km against 9) and large in April (7 against 14). `tools/adrift.py` prints
  every month. For small buoys that report [every 12 hours](#a-tracker-that-reports-rarely), as it did, the typical miss is 7, 14 and 21 km.
- Neighbouring questions look at the same days, so they prove less than their number. We drew whole weeks instead, 10,000 times (by hand): in nine of ten draws our miss after two days was 29 to 50% smaller than that of the
  last speed.
- After 72 hours there are few places, and none from March: there it called every 12.2 hours, and six of these are longer than the 73 hours that our rule allows. With half an hour more there are 150 places. Our map missed them
  by 23 km, the last speed by 41 and the last place by 44 (by hand).
- What the five networks know beyond our small starter network hardly helped here: that one missed by 8, 16 and 26 km, and its areas held too. Our strongest formula missed by 8, 18 and 30 km, and its areas were too small:
  inside 81, 79 and 70%.
- Five questions fell out, because the archive has no currents for two days in March. And of NOAA's satellite maps only the last version is kept, corrected in the days after. Without any satellite map we missed by 8, 16 and
  29 km, with 90, 88 and 85% inside (by hand).

This is one glider, one ocean, one winter and spring. A glider moves by diving, so this one could only drift. One that still moves is another case.

## Ships that could not steer

A buoy is a small thing that floats low. Does what our files learned from it hold for something much larger, that stands in the wind? Ships tell it themselves: one that cannot steer reports "not under command", and goes on sending its place.
The US publishes [these reports](https://coast.noaa.gov/htdata/CMSP/AISDataHandler/2024/index.html). The rules were fixed before we compared any results: two days or more under that status, at most 4 knots, 15 m or longer, at least 5 km in the
first day, and open water on all sides in the ocean model. Each ship counts once.

**The exam** is the autumn of 2024, from 10 August to 31 December: ten ships, 131 to 333 m long. We looked at them three times. First we asked the file for buoys as it is: its middle was good, its area much too small.
Then we tried a rule for the wind, learned for each ship from the other nine: 15 km off after a day, but 65 km after three, worse than without it. Ten ships were too few to learn from. So we
went through the days from April 2021 to December 2023 and from 1 July to 9 August 2024 as well, and found **96 other ships**. They teach what a ship adds: how far the wind pushes a hull, and how wide the area must be. That is 15 numbers on top of a file for buoys.
Which file and which numbers, we chose on the 96 ships alone, and wrote it down before the new file, [examples/ship.onnx](../examples/ship.onnx), was asked about the ten ships. It was asked once. That the wind and a wider area might help, we knew from the first two looks.

How far off, as the mean of the ships' own typical misses, and how often the ship was inside the 90% area:

| After | Ships | Questions | It stayed where it was | It kept its speed | File for buoys | Ship file | In the area, file for buoys | In the area, ship file |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 24 hours | 10 | 90 | 34.5 km | 22.1 km | 16.5 km | **15.3 km** | 59% | **96%** |
| 48 hours | 4 | 41 | 60.1 km | 53.1 km | 44.2 km | 42.6 km | 49% | 79% |
| 72 hours | 3 | 22 | 50.7 km | 53.4 km | 49.9 km | 54.2 km | 68% | 81% |

The file for buoys is `five-networks.onnx`. The ship file stands on another one, `more-nights.onnx`. Without the ship part that one was 16.2, 44.7 and 52.0 km off for the ten ships, with 58%, 45% and 59% inside.

The same for the 96 ships. Each was answered by a version that had learned from other ships only:

| After | Ships | Questions | It stayed where it was | It kept its speed | File for buoys | Ship file | In the area, file for buoys | In the area, ship file |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 24 hours | 96 | 555 | 44.1 km | 27.9 km | 23.7 km | **21.8 km** | 58% | **90%** |
| 48 hours | 38 | 220 | 72.6 km | 48.1 km | 42.5 km | 39.7 km | 72% | 90% |
| 72 hours | 17 | 101 | 90.4 km | 55.6 km | 50.9 km | 51.2 km | 76% | 91% |

- **What was learned from buoys carries over.** The file for buoys had never seen a ship, and after a day it was nearer than both simple guesses, for the ten and for the 96.
- **After one day the area is now about as large as it should be.** It should hold the ship nine times in ten. It did so in 96% for the ten ships and in 90% for the 96, and the area of the file for buoys in six of ten. It had to grow by 1.8 times in each direction.
- **The wind helps a little.** For the first day the ship file moves the map by 2.7% of the coming wind, less 1.0% of the wind of the last day, whose push is in the old track already. Its middle was nearer for 65 of the 96 ships after a day, on average by
  1.9 km (95% range 0.5 to 3.2). Of the ten ships it was nearer for six, and that alone proves nothing.
- **It does not make the search much shorter.** Until the ship was found, a search had to cover about as much sea as before: 5% less for the 96 ships after a day, and that may be luck. By the measure of our race the ship file is 41% better
  than the file for buoys on the 96 ships after a day (95% range 22 to 55%), because that measure punishes an area that is too sure of itself. On the ten it is 37%, and ten ships are too few to rule out luck.
- **After three days it is no better**, and for the ten ships it was 4 km worse. There are only three of them, and 17 of the others.
- We tried more than 50 combinations of a file and a rule on the 96 ships and took the best, so the second table flatters it a little. Nothing was chosen by the first one.
- One input is better than it was on the night: of NOAA's satellite maps only the last version is kept, corrected in the days after. Without any satellite map the 96 ships lose nothing (21.4 km after a day, the file for buoys 23.8). For the ten
  the ship file was then 17.1 km off and the file for buoys 16.4, so their gain of one kilometre may be luck. The area still held, in 99%.
- More than half of the questions in the exam come from one tanker that drifted off Puerto Rico again and again. That is why every ship counts once. Two ships of the autumn were adrift in the years before too, and they are not among the 96.
- We do not know why a ship reported this status. Some may have drifted on purpose while they waited, and some may have used an engine in between. All of them are near the coasts of the US. Six of the 144 daily files of the autumn were
  damaged and are missing wholly or in part, and those of January to June 2024 could not be downloaded.

Nobody is paid for this. The race stays with buoys, because every night a thousand of them show who was right, and drifting ships are rare. But the task, the form of the file and the measure are the same. So whoever has a better idea can try it in seconds, without
a download, because [all questions with their winds, currents and answers](data/ship-questions.npz) are in this repository:

```bash
python tools/ships.py --practice --file mine.onnx                                   # the 96 ships, as often as you like
python tools/ships.py --file examples/ship.onnx                                     # the ten ships of the exam, once, at the end
python tools/ships.py --learn mine.onnx --file examples/more-nights.onnx            # learn from the 96 others, and then the exam
```

Found in the public reports with `tools/ship_drifts.py`, about 350 GB of downloads. The tracks are in [ships-2021-2024.csv](data/ships-2021-2024.csv) and [ships-2024.csv](data/ships-2024.csv).

## Can a newcomer get in?

The best of the five free files that every miner starts from stands on the line unpaid. Whoever wants to be paid has to need 2% less sea than that file. Is there room, and for
whom? We played a newcomer who has only what the [miner guide](miner.md) offers: the public training sets, the kit, one small class for an idea of their own,
four processor cores and no graphics card. No file learned from later nights than the file to beat, 21 November is the last one. They were
examined on the last 14 finished nights. That makes ten different exams of five nights.

| What the newcomer does | Training | Search area against the file to beat | Exams passed |
|---|--:|--:|--:|
| nothing of its own, `lastping train my.onnx --kind wind --until exam` | 42 s | +4.6% | 0 of 10 |
| a small idea: where on Earth it is, [examples/where.py](../examples/where.py) | 45 s | +4.1% | 0 of 10 |
| a second small idea | 53 s | +3.0% | 0 of 10 |
| both small ideas | 58 s | +2.5% | 0 of 10 |
| both small ideas, five networks | 154 s | -1.0% | 0 of 10 |
| more to learn from: the autumn of last year too (`--autumn`), five networks | under 6 min | -0.5% | 0 of 10 |
| a larger network (`--size 384`) | under 6 min | +4.7% | 0 of 10 |
| **a larger network and `--autumn`**, no idea at all | 107 s | **-3.8%** | 10 of 10 |
| **a good idea**: how the current changes around the object | 48 s | **-2.7%** | 7 of 10 |
| the good idea, five networks | 163 s | **-6.1%** | 10 of 10 |
| the good idea, a larger network and `--autumn` | under 3 min | **-11.6%** | 10 of 10 |

Small changes are not enough, and that is how it should be. One good idea is. So is a larger network that also gets enough to learn from, and that takes one command:

```bash
lastping train my.onnx --kind wind --size 384 --autumn --until exam     # two minutes on four idle cores, and a download of 114 MB
lastping exam my.onnx                                                   # "5 were enough in 10 of 10 tries"
```

(`--until exam` means 21 November as long as the exam at home uses the rehearsal nights. From 30 December on, when five live nights are finished, it uses those, the date moves along, and the
numbers will not be exactly these.)

- **What have we entered ourselves?** On 24 December we left all these steps open and entered only the smallest form of the good idea, one small network. A day later [our button](#the-first-button) made a much larger step easy for
  everybody. So we entered the best file of our rehearsal too, and the file from the command above. They carry our label, and [this is what we expect of them](#our-own-entries).
- We had the good idea ourselves and tried it on these very nights. A stranger has to find an idea of their own, or start from ours: [examples/around.py](../examples/around.py). Behind our files the command above no longer gets in.
  Until 28 December this one did, when better files came from the button. At home it needed 2.6% less sea than the best of ours, in ten exams of ten: `lastping train my.onnx --kind wind --size 384 --autumn --idea around.py --until exam`

Our first version of this table was too friendly: the newcomer had learned from two more weeks than the file to beat. Since then
`lastping exam` warns when a comparison is unfair in this way.

### And after that?

Our best file from the rehearsal, "Currents around", has been in the live race since 25 December. Is there a step behind it, or is the race over? At first it looked over: all three ideas together came
only 1.2% further. So we tried what costs nothing: more nights to learn from, and larger networks. Same good idea, same exams.

| File | Has learned from | Search area against "Currents around" | Exams passed |
|---|---|--:|--:|
| Currents around: five networks, two layers of 128 | 39 nights, four start hours each | | |
| the same, with all three ideas | the same | -1.2% | 0 of 10 |
| the same as the first | the same, and the 92 nights of last autumn | +0.1% | 0 of 10 |
| one network, two layers of 384 | 39 nights, four start hours each | +1.8% | 0 of 10 |
| **one network, two layers of 384** | the published set and `--autumn` | **-2.6%** | **10 of 10** |
| **three of these** | the same | **-4.7%** | **10 of 10** |

The small networks had nothing left to learn from another autumn, and the large one learns a few nights by heart. Together they are the next step. Three of them are 2.1% better than one, which would have been the step
after that in eight exams of ten. All of this is a few minutes of training on four cores. And it was one autumn: the public sources [go back to 14 August 2024](miner.md#2-make-it-better).

**We have not entered these.** What five larger networks bring stands [further down](#the-first-button).

**What else helps, and what does not.** On 25 December we changed one thing at a time in that command and examined the files at home against the file to beat, as in the first table. Where there are two
numbers we trained twice, from two random starts. So a difference of less than one point says little:

| What we changed | Search area | Second start |
|---|--:|--:|
| nothing: one network with the good idea, `--size 384` and `--autumn` | -11.6% | -10.9% |
| the wind of the next three days in steps of six hours, not as one arrow a day | -12.7% | -13.1% |
| what the wind does to the top layer of the sea: it pushes, the turning of the earth bends the push into circles, friction ends it | -12.6% | -12.4% |
| both of these wind ideas | -13.7% | -13.6% |
| three networks instead of one | -13.5% | |
| the same three, with their weights stored in 16 bits instead of 32. The file shrinks from 3.1 to 1.7 MB | -13.5% | |
| five networks, stored in the same way, 2.7 MB | -13.9% | |
| **both wind ideas and three networks together**, with `--size 350` so that the file fits into 3 MB. In after five nights in ten exams of ten | **-15.6%** | |
| only every second night to learn from, as many steps of training | -4.7% | |
| the places of the last day hour by hour, as they are | -11.7% | |
| the way carried through the map of the currents, step by step | -11.5% | |
| how near the coast is, and on which side | -11.4% | |
| a map of two areas out of one network | -11.4% | |
| `--size 512` | -10.7% | |
| the whole map of the currents as it is | -9.0% | |

The last six did not help us. The strongest hint is the line with half of the nights: it needs 8% more sea. So we tried [many more nights](#the-first-button) on the same day.

One hint of ours turned out to be worth less than we thought. Nobody keeps old forecasts of the currents, so none of our files has learned from them, and a live night has them. We gave one network
the currents of afterwards instead, a perfect forecast (by hand). It needed 2.1% less sea. A real forecast is worse, so that alone will get nobody in.

### The first button

On 25 December we put what had worked into [one button](https://lastping.org/mine): the good idea, both wind ideas and five networks with two layers of 384, stored in 16 bits. The program learns in a browser or in a console
from the 162 nights of the two training sets and of last autumn. Meanwhile it pulled the weights towards zero and left out one number in twenty ([the recipe](https://github.com/furkan3152/last-ping/blob/47598a5/site/js/mine/plan.js)). First five networks practised without the nights after 21 November,
and the exam at home gives them their marks. Then the same five learn once more, from all nights, and go into the file.

| Five networks | Have learned from | The 14 nights of the exam at home | First look at live nights |
|---|--:|--:|--:|
| our first full run, 24 minutes with two threads: the five that practised | 131 nights | **-17.5%** | |
| the file that came out of it | 162 nights | | **-15.0%** |
| a second run from other random starts (by hand) | 131 nights | -17.4% | -14.1% |
| the same with 264 older nights, from October 2024 on and none from April to August (by hand) | 395 nights | -20.5% | -17.9% |
| the same nights, each network trained three times as long, about five minutes on one core (by hand) | 395 nights | **-21.8%** | **-19.5%** |

All numbers are search area against the file to beat, "Five networks". At home every row was in after five nights in ten exams of ten. The file itself has seen the nights of that exam, so there it has no number.

The last column is a first look, by hand, on 25 December: the 3,505 places that were known by then, one day later for the nights of 23 and 24 December and two days later for the first of them. None of these networks has learned from them. It is less than at home,
and we expected that, because we had chosen the recipe on the nights of that exam. On 27 December we looked again at the file of the second row, with all 6,990 places of the first three nights: **-15.2%**. Three nights still prove little. We have not entered any of the files in this table.

### Four ways to learn

On 28 December the button got better, and since then the miner chooses how the networks learn. Four files had come from the first button by then, all much alike, so we looked for more. We changed one thing at a time and examined single networks on 15 nights
of November and December and on the 14 nights of the exam at home. We began with the recipe of the first button, but with 395 nights and three times the training. One such network had -19.7%, on the average of the two and of three random starts. Most changes were tried from one random start only,
so a difference of half a point can be luck:

| Kept | Points less sea |
|---|--:|
| the network knows where on the earth the buoy is | 1.9 |
| it knows the season | 1.2 |
| pairs of cells are multiplied with each other, so that one number can switch another | 0.9 |
| no shortened copies of the tracks among the lessons | 0.8 |
| the search area may lean, where it had stood upright before | 0.8 |
| it leaves out one number in fifty while it learns, and no longer one in twenty | 0.5 |
| **all six together** | **4.9** |

| Not kept | Points more sea |
|---|--:|
| without the maps of the currents around | 15.7 |
| without the wind | 1.3 |
| twice the pull towards zero | 1.2 |

What else we tried: networks of 608 were no better than longer training, and take longer too. Five networks trained as one team gained less than half a point. A team mixed from two ways was as good as a team from one of them. More nights helped again, by about one point:
we made them for all of 2025 and 2026 and back to August 2024, 854 nights in all.

| Five networks | They learn from | Each looks at | Exam at home | Live nights |
|---|---|--:|--:|--:|
| the first button | 131 nights of autumn | 4 million questions | -17.4% | about -15% |
| Quick | autumn and winter | 4 million | **-26.1%** | -23.3% |
| The whole year | all seasons | 12 million | **-28.0%** | -25.4% |
| Physics first: a straight formula answers, and the networks learn what it gets wrong | all seasons | 12 million | **-28.2%** | -25.0% |
| Slow and thorough | all seasons | 24 million | **-28.6%** | -25.9% |

All numbers are search area against the file to beat, "Five networks", and all networks here have practised only on nights up to 21 November. The last column holds the 5,848 places of 23 to 27 December that were known on 28 December, mostly one day after the last ping. We made these five teams by hand,
while the newest nights were still coming in, so the longer ways had about five sixths of the nights that the button has now. While we worked we saw the marks in both columns, so they flatter us a little. The live race will tell.

**The same recipe on the command line.** Since 29 December `lastping train my.onnx --kind button` makes the file of Quick too, for people who want to add an idea of their own. We trained it on the nights from September to March, up to 21 November, and examined it on the
14 practice nights (`lastping exam my.onnx --practice`):

| Five networks from the command line | Random start 0 | Random start 5 |
|---|--:|--:|
| the recipe of the button | -26.3% | -26.2% |
| with [examples/push.py](../examples/push.py), the push of the wind | -26.6% | -26.8% |

With only the 131 nights of the published training set, autumn 2025 included, the same recipe had -19.0%, so it downloads the other nights by itself. The push of the wind helped both times, by 0.4% and 0.8% less sea. That is too little to pass anybody.

What this means for a miner: a longer way needs 2 to 3% less sea than Quick, and 2% are asked. That is close and not sure. Among the three longer ways the differences are smaller than that, so the first of them that comes is most likely the only one that is paid. We offer all three so that people can try, not because we know that it helps:
the best five out of ten networks from two ways had -28.3%, so mixing brought almost nothing. And what we could not test: no exam has asked these networks about spring or summer.

### Our own entries

Four honest files of our own team are in the live race, besides [the cheats](../examples/cheats). They are there so that the whole way from a lock to a payment can be seen. All carry our label, and on the main network we enter nothing.

| File | What it is | Locked on 25 December | At home | The first three live nights |
|---|---|--:|--:|--:|
| [Currents around, one network](../examples/around.onnx) | our good idea in its smallest form | 04:19 UTC | -2.7% | -1.8% |
| Button test | the first try of the button, ten small networks trained for minutes | 12:11 UTC | -3.0% | -2.2% |
| [Currents around](../examples/currents-around.onnx) | the best file of our rehearsal: the same idea, five networks | 21:39 UTC | -9.3% | **-4.7%** |
| [More nights, no idea](../examples/more-nights.onnx) | one larger network that has also learned from last autumn | 21:41 UTC | -3.8% | -3.5% |

Again search area against "Five networks", and in the last column the 6,990 places of 23 to 25 December that were known on 27 December (by hand). These nights do not count for the files, theirs begin on 26 December. The number at home is that of the exam on the last 14 nights of the rehearsal, for "Currents around" that of its last eleven nights. "More nights, no idea" was entered after
it had learned from all nights, so at home we examined its twin that knows nothing after 21 November.

**What we expected when we entered them:** a file has to bring 2% over five nights. So the third one gets in on 3 January. (It would have been 2 January, but the night of 30 December could not be asked: the current of 28 December, 12:00 UTC, was [missing at its source](design.md#when-something-breaks) all day.) The first two are close to the limit, and luck may decide. The fourth stays outside behind the third, because a step is paid once. With six nights instead of three we [expect the first one to get in too](#who-should-be-paid-and-when).
On the first two nights the command from [the guide](miner.md#1-train-and-examine) had -6.5%, from either random start, and both wind ideas with three networks had -12.4%. Until the first files from the button came on 28 December, each of them would have found a step.

## A tracker that reports rarely

The buoys of the exam report every hour. Many trackers report every few hours to save power and money. So we threw away most of the reports and
asked "Five networks" again.

| one report every | typical miss after 24 h | 48 h | 72 h | area by the whole score | inside its 90% area, 24 h | 48 h | 72 h |
|---|--:|--:|--:|--:|--:|--:|--:|
| hour | 6.0 km | 12.7 km | 20.1 km | | 94% | 93% | 93% |
| 3 hours | 6.2 km | 12.9 km | 20.2 km | +4% | 93% | 93% | 93% |
| 6 hours | 6.5 km | 13.2 km | 20.5 km | +8% | 94% | 93% | 93% |
| 12 hours | 6.6 km | 13.6 km | 21.0 km | +14% | 94% | 93% | 93% |
| 24 hours | 7.0 km | 14.0 km | 21.6 km | +26% | 90% | 91% | 92% |

The maps grow, but they stay honest. That is no accident: our networks learned from thinned copies of the tracks as well. The exam does not ask
for this, so another miner's file may not have learned it. For trackers slower than every three hours the page and the command line therefore take
the best of the networks that did.

## Four doubts

**1. Does it only know these buoys by heart?** No. A network that had learned from one half of the buoys was examined on the other half. It
needed 33% less sea than the plain formula trained in the same way. Knowing the buoys brings another 5%.

**2. Does it work on a kind of object it has never seen?** Partly. A network that had learned only from buoys hanging on a sea anchor was
examined on buoys that float freely. It needed 30% less sea than the plain formula. A network that had also learned from 913 more
buoys, 394 of them surely free, needed 25% less again. So a file made for a kind of object can be worth a lot, if there are enough old tracks. For heavy [weather buoys](#weather-buoys-that-tore-loose) we had four, and it got worse four times out of five.
How many it takes, a [private exam](business.md#monetization) would have to show.

**3. Does it really learn how this object follows the wind?** Yes. The network with past winds needs 15% less sea than the starter
network, which sees none. When every buoy was given the past winds of another buoy from the same night, the advantage was gone (+1.0%).

**4. Does a file grow old?** Not within weeks. A network that had learned from 21 nights from 14 October on was as good in mid December as one
that had learned from the 21 nights before 22 November (+0.6%). More examples help: with 39 nights it is 4% better.

And one from research. [Rabault, Dagestad and Hope](https://arxiv.org/abs/2608.21875), whose paper grew out of the DARPA challenge,
tested models on a year of drifting buoys. A simple formula did as well as a neural network. That is a fair warning, so we built the
strongest formula we could, with 8,710 inputs. It needs 12% less sea than our starter network. The network with past winds is only 4% better
than that formula. Five networks are 8% better, "Currents around" is 17% better, each on every night.

How much worse a drift program does that never looks at the track: [against OpenDrift](#against-opendrift).

## Same answer on another computer

`lastping verify` runs the published files again on your machine. The [page](https://lastping.org/check) does the same inside
your browser: one night, over a thousand questions, all public files, in about half a minute on a laptop.

The chain part, from opening the subnet to a copy that earns nothing, runs as a test on a private chain:
[tests/test_chain_local.py](../tests/test_chain_local.py).

## Repeat it

```bash
git clone https://github.com/furkan3152/last-ping && cd last-ping
git clone https://github.com/furkan3152/last-ping-record ../record
pip install -e ".[train,data,server,dev]"                                           # on Windows without server, the Bittensor library does not run there

python tools/cheats.py                                                            # what a cheat would get, three minutes
python tools/evidence.py --rare five-networks                                     # the tables, five minutes
pip install opendrift && python tools/against_opendrift.py                        # half an hour, mostly downloads
lastping verify all --record ../record/rehearsal                                  # answers, scores and shares of all nights, eleven minutes
pytest tests/test_lies.py tests/test_honest.py                                    # a validator that lies, and one that has bad luck, ten minutes
python tools/luck.py --data ../record/training/2026-*.npz                         # luck, over an hour on four cores
python tools/checks.py --data ../record/training/2026-*.npz --anchor ../record/training/anchor.csv     # the doubts, ten minutes
python tools/adrift.py --files five-networks=src/lastping/files/five-networks.onnx     # buoys that tore loose, an hour, mostly downloads
python tools/adrift.py --files five-networks=src/lastping/files/five-networks.onnx --only redwing-20251011T1511     # the glider, ten minutes, mostly downloads
python tools/worth.py                                                             # what a step would be worth
python tools/rehearsal.py --cache ../cache --out ../second --joins ../record/rehearsal      # a second validator with its own downloads, an hour
lastping compare ../record/rehearsal ../second/record                                       # do the two pay the same?
docker run --rm -d -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
python tools/private_chain.py --second ../second/record                                     # four validators, one copies, one lies
```

All files of the rehearsal are in its record. The last one, "Currents around", came there on 25 December, when we entered it in the live race.

## What we could not show

- Nothing about small boats, rafts or people, and little about ships, heavy buoys and robots: [ten ships](#ships-that-could-not-steer), for which the areas of our files for buoys were much too small, five buoys, and in two of them a simple guess was as good or better, and one glider.
- Little about spring and summer. All nights that our published files have learned from, and all nights of the exams, lie between 1 October and 27 December. The three longer ways of [the button](#four-ways-to-learn) have learned from every season, but no exam has asked them about a night in spring or summer yet. The glider drifted from January to May, and one of the weather buoys in July and August.
- Little about closed seas. In the Mediterranean there are only about twenty buoys.
- We chose our ideas while looking at some of the same nights. The real proof is the live exam, where files are locked before the
  night exists.
- Buoy reports for the rehearsal were read weeks later. A live night misses the few that come in late, or are corrected afterwards. And a live night sees the first version of NOAA's satellite map, which is replaced five times
  in the days after. We gave eight nights of the rehearsal a map that was off by as much as the first one of 24 December. The search areas of our files changed by -0.2% to +0.7%, and with one and a half times that error by up to +1.2%.
  Against each other the files moved by [0.8% at most](design.md#what-a-cheat-would-try), measured on seven nights.
- Only seven miners from outside have handed in a file so far: `duygusergi`, `miner-udhkd`, `miner-hiznn` and `miner-uvewe`, all invited by the founder, on 28 December, and `miner-zqlur`, who came uninvited on 29 December. These five are files that the button makes, without an idea of their own. The sixth, `saatci-1`, came on 1 January out of a group of developers that the founder is in, with [a file of their own](#the-first-file-of-somebody-elses-own). The seventh, `miner-xhpsq`, came the same day, minutes after the founder's first post about Last Ping on X, and the founder does not know them. Whether the post brought them we cannot say: half an hour is short for a file of one's own, so they may have started before. Their file is their own as well. [What they said](#what-the-first-miners-said) changed the pages. All cheats in the live race are our own. Of the attacks on the pay rule twelve are ours, and [two came from `saatci-1`](#what-somebody-else-found).

## The first file of somebody else's own

On 1 January 2027 at 08:56 UTC `saatci-1` locked a file that our button did not make. At 14:56 UTC `miner-xhpsq` locked another one. We ran all files of the miners from outside on the six live nights that were finished by then, 23 to 28 December (by hand, search area against "Five networks"):

| File | All six nights | Best and worst night |
|---|--:|--:|
| `saatci-1`, a file of their own | **-31.3%** | -32.3% and -30.1% |
| `miner-xhpsq`, a file of their own | -27.9% | -29.6% and -26.7% |
| `miner-zqlur`, the button, slow way | -26.2% | -26.9% and -25.5% |
| `duygusergi`, `miner-udhkd`, `miner-hiznn`, `miner-uvewe`, the first button | -15.2% each | -17.1% and -13.7% |
| "Currents around", our best entry | -5.6% | -6.9% and -4.7% |

Against `miner-zqlur` the file of `saatci-1` needed 6.9% less sea, and it was ahead on each of the six nights. The rules ask for 2%. The file of `miner-xhpsq` needed 2.4% less than `miner-zqlur` and was ahead on each night too, but it needed 4.8% more than `saatci-1`, who locked first. If it stays like this, `miner-xhpsq` does not get in.

**This is no result yet.** These nights were public before the two files were locked. Their notes say that they have learned from nights up to 22 December only, and nobody can check that. The race can: the first night of both is 2 January, and they can get in from 9 January on.

## What the first miners said

The first four miners from outside used the one-button page on 28 December 2026, invited by the founder. The fifth came uninvited the day after, chose the slow way of learning and wrote to the founder. The founder passed on what they said, so this is no survey.

| What they said | Who | What we changed |
|---|---|---|
| The bright pages hurt the eyes | one of four | Every page has dark colours. They follow the computer, and a button in the head of the page switches them |
| It is not clear what the pictures mean, what a buoy is and what one has to set | two of four | The page now says what there is to choose, and explains every sign of its pictures. The two sentences below the chart are simpler |
| A guide would help, to try ways of one's own | the fifth | [A guide for developers](https://lastping.org/build), the recipe of the button as one command, and a place on the page to hand in a file of one's own |

Since 1 January 2027 nobody has to take our word for such things. A miner signs its words itself and writes them to the chain, and [the page reads them from there](https://lastping.org/feedback), in the browser of the visitor and from a public node. We cannot change them or leave one out. The chain takes such words only from the wallet that owns a place in the subnet: on the test network we tried it, without sending, with a key without a place and with the place of somebody else, and it refused both. The first message there is our own test and says so. The second came from `saatci-1` on the same day and named a fault:

| What it said | What we changed |
|---|---|
| A sound file failed in `lastping exam`, because ONNX Runtime spoils it while it opens it. The version is not named, and neither are the notes in a file | We made such files ourselves and saw the same. They now open at the validators, in `lastping exam` and on the page, and [the guide](miner.md#what-the-file-must-look-like) names the versions, the fault and the notes. [A test](../tests/test_runner.py) keeps it so |
| Keep the same 14 practice nights for all | They stay |

On 2 January `saatci-1` wrote again, about [two holes in the pay rule](#what-somebody-else-found). The page shows the newest words of each member, so their first message now stands in its block only.

The third came on the evening of 1 January from `miner-xhpsq`, a miner whom the founder does not know and who brought a file of their own. It was written by the AI assistant that had built this file for its owner, and says so itself. Nothing had blocked them, the guides were clear and a computer without a graphics card was enough. It named three things:

| What it said | What we changed |
|---|---|
| A file that has learned from all nights cannot be examined on the practice nights, so the page believed the mark in its notes. The newest live nights would be safer | The page now asks such a file about the newest finished nights of the live race, as `lastping exam` does, and goes by them when the notes promise something else. This never touched any pay, because only the race decides about that |
| Four times the time of the strong formula is allowed, but `lastping exam` warns from twice on. Which one counts? | Four times is the only limit. The exam and the guides now say that twice is advice |
| The page still said "no file chosen" after a file had been chosen | It keeps the name |

What the signature does not prove is who somebody is.
