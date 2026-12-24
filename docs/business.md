# Who needs this, and who would pay

This is a plan. We have not spoken to a customer yet, and no price below has been tested. A number with a link comes from the source behind
the link. A number without one is our own estimate, and the text says so.

## The problem

Something drifts at sea. From its last report on, the area in which it can be grows every hour. A ship that goes to get it needs a day or two,
costs thousands of dollars a day, and has to steer for a place where the thing is not yet.

**Right now.** The US National Data Buoy Center publishes [a list of its stations](https://www.ndbc.noaa.gov/data/stations/station_table.txt)
with a note on each anchored weather or tsunami buoy that has torn loose. On 23 December 2026 seven of them were adrift with their transmitters
still working, three since that very month. One had broken loose off Florida in July 2025 and was in the middle of the Atlantic, 3,479 km
away. The list gives the places of the last hours. It says nothing about tomorrow. [Our page](https://furkan3152.github.io/last-ping/#silent)
does, every night, and lets the buoys mark it.

**When it goes silent.** In November 2024 a storm tore a weather buoy of the British Met Office off its anchor, 4.5 tonnes, seven metres tall.
"Luckily, at this point, the buoy was still trackable", [writes the Met Office](https://www.metoffice.gov.uk/blog/2025/about-a-buoy-how-three-storms-and-a-missing-marine-buoy-sparked-a-technical-transformation).
But "just as recovery efforts were being planned", the next storm came, "the buoy capsized, and all communications were lost". It washed ashore in
Ireland seven weeks later. That is far longer than our maps reach. But in the twelve days before, while a ship could still have gone, the middle of our
map was typically [16 km away from it a day later. Its last place was 35 km away](evidence.md#weather-buoys-that-tore-loose).

## Customers

| Who | What they lose | What we know about how often and how much |
|---|---|---|
| **Weather services and ocean institutes** | weather, wave and tsunami buoys | The US list names at least seven that tore loose in 2025 and five in 2026. Getting one back took from six weeks to over a year. NOAA put the average damage by vandalism at [$100,000 per event](https://vos.noaa.gov/MWL/apr_10/vandalism.shtml), with "ship time" and "the cost of searching for adrift buoys" in it |
| **Tuna fleets, and the teams that clean up after them** | floating rafts, each with a satellite buoy | In the eastern Pacific [84.2% of 100,474 buoys](https://www.iattc.org/GetAttachment/7c692d4f-5aa7-4fda-b286-fbe104945866/FAD_10_02_FAD_dynamics-EN.pdf) were still in the water at their last report, over 20,000 a year. A new buoy costs [800 to 1,000 dollars](https://iotc.org/sites/default/files/documents/2026/05/IOTC-2026-WGFAD08-06-FAD_stranding.pdf) |
| **Teams with ocean robots** | gliders and floats | [Ten gliders were lost](https://nora.nerc.ac.uk/id/eprint/504497/) in 205 missions. The authors call the loss of communication their main concern |
| Later: search and rescue | boats and people | Not our first customer. Our maps are not tested on them |

For the fleets a rule has just changed. Since January 2026 a purse seine vessel in the Indian Ocean may have 250 active buoys, and before a raft is
reported lost its owner must ["attempt to locate and retrieve"](https://iotc.org/sites/default/files/documents/compliance/cmm/iotc_cmm_2402.pdf) it as
soon as possible.

## What they use today

| | Uses the object's own track | Says how sure it is | Shows how good it was |
|---|---|---|---|
| Last speed and heading, carried on by hand. [Field teams of NOAA](https://sael-swfsc.github.io/adrift-field-methods/content/Field-Tracking.html) do it that way | yes | no | no |
| Drift calculators: [SAROPS](https://www.metsci.com/wp-content/uploads/2019/08/Search-and-Rescue-Optimal-Planning-System.pdf) of the US Coast Guard, [Leeway](https://arxiv.org/pdf/1111.1102), the free [OpenDrift](https://opendrift.github.io/) | not by themselves, they start from the last place and a table of object types | yes | in studies |
| Forecasts in the software of buoy makers, for example [Zunibal](https://zunibal.com/en/the-artificial-intelligence-solutions-that-will-revolutionize-the-fishing-sector/) and [Marine Instruments](https://www.marineinstruments.es/products/oceanographic-solution-for-efficient-and-sustainable-fishing/) | we could not find out | we could not find out | we found no published number |
| **Last Ping** | yes | yes | every night, in public, for every object |

That makers already forecast live buoys is good news and bad news. It proves that somebody wants the forecast. And it means that we are not
alone. What none of their pages mentions is how good the forecast is, or what happens after the buoy has gone silent.

That people pay for drift forecasts also shows the maker of OpenDrift: the Norwegian Meteorological Institute runs a
[service](https://opendrift.github.io/services.html) with it for oil spills, search and rescue and drifting ships, for governments and companies only.

**The free standard, on the same questions.** We ran OpenDrift on more than a thousand small drifting buoys a night, with the best settings. After a day it misses by
[15 km, and a ship would have to search 673 km²](evidence.md#against-opendrift). A careful user who corrects it with the last day of the track gets down to 9.5 km and 287 km². The best file that we give away misses by 6 km and
leaves 115 km². So most of the way comes from looking at the track, which every owner of a tracker has, and the rest from having learned how such things drift. A team with better maps of its own coast, and somebody
who has the time to do all this by hand on the day of the loss, will come closer to us than the table says.

## How big is it, honestly

**Small at first.** For the rafts we did the sum in two ways. If one in ten of the 23,000 active buoys in
[two](https://iotc.org/sites/default/files/documents/2025/06/IOTC-2025-WGFAD07-05_-_Data_overview_0.pdf)
[oceans](https://www.iattc.org/GetAttachment/32c3df36-e15e-4378-9ace-73f0e6f799e4/FAD-10-01_Floating-object-fishery-indicators-a-2025-report-EN.pdf)
paid 5 dollars a month, that would be 140,000 dollars a year. If one in twenty of the buoys that go silent in the eastern Pacific were looked for, at
50 dollars a case, it would be 53,000. The two are not to be added. Weather buoys are few, about ten a year that we know of, but each one is
worth a ship.

**It does not need to be big to live.** The server costs about a dollar a month, because the questions and the answers are free and no graphics card is
involved. And miners are paid only for progress: what nobody has earned is burned.

**What can make it bigger is the live fleet.** A tuna vessel has to choose which of its rafts to visit, while all of them move. A study planned such
trips by computer, with real data of a fishing company. Compared with the trips really made it found
[a potential saving of around 57% of the fuel and 33% of the time at sea](https://ideas.repec.org/a/eee/ejores/v312y2024i2p718-732.html).
Whoever plans like that has to know where each raft will be, for hundreds of rafts at once. That is the map we make.

**The exam fits more than drifting things.** A question that the world answers by itself exists for everything that moves and reports its place. The next one we would ask: **a ship
has switched off its transmitter. Where is it now?** The trick is the same. Treat every ship as if it had just gone dark, and hours later the ships themselves give the answer.

- *There is a need.* Fishing vessels alone hid [up to 6% of their activity](https://repository.library.noaa.gov/view/noaa/63172) in this way from 2017 to 2019, more than 4.9 million hours.
- *There is money.* Knowing where ships are is an industry. In 2024 one company's ship tracking was sold for
  [about 241 million dollars](https://maritime-executive.com/article/kpler-acquires-spire-maritime-to-enhance-maritime-data-and-analytics), and another company for
  [216 million pounds](https://www.ajbell.co.uk/news/articles/windward-agrees-ps216-million-takeover-fund-group-ftv-viii).
- *The truth is free.* [Finland](https://www.digitraffic.fi/en/marine-traffic/) publishes the places of ships live and with an open licence. When we looked, on 24 December 2026 at 03:25 UTC,
  580 ships had reported within the hour, and 143 of them were under way. [Norway](https://www.kystverket.no/en/sea-transport-and-ports/ais/access-to-ais-data/) does it too.

Nothing of this is built. A ship has a will and a drifting thing has none, so our files know nothing about ships, and the miners would start at zero. That is the kind of work a subnet is
for. But first the buoys.

## Monetization

| | For whom | Price |
|---|---|---|
| The model file, the page, the command line | everybody, rescue and science included | free, for good |
| **Watch.** Trackers are connected once. When one breaks loose or goes silent, the map arrives by itself and is renewed every few hours | weather services, fleets, recovery teams, robot operators | idea: 5 dollars per tracker and month, or 50 dollars per case |
| **Private exam.** A customer brings old tracks of its own objects. The subnet asks them as extra questions, and miners compete for this kind of object | makers of trackers, buoys, robots and rafts | idea: a yearly fee per kind of object |

Why pay for something open? Nobody pays for the file. They pay for not having to run it at three in the morning, and for a file that knows their own kind
of object. That is worth a lot: a file that had also learned from the same kind of buoy needed [25% less sea](evidence.md#four-doubts) than one that had
not. And our test with [weather buoys that tore loose](evidence.md#weather-buoys-that-tore-loose) shows where a file made for small drifters is not good enough yet.

A vessel that collects rafts costs [about 1.6 million dollars for 200 to 250 days at sea](https://iotc.org/sites/default/files/documents/2026/05/IOTC-2026-WGFAD08-06-FAD_stranding.pdf),
around 300 dollars an hour. A map for 50 dollars pays for itself if it saves ten minutes.

## Channels

**To the people who lose things:**

1. **Their own buoy, on the day it is lost.** Everything we need to know about our first customers is public: which of their buoys is adrift, and since
   when. The plan is to write to them with the map of that very buoy, and three days later with its mark. No sales talk needed. No letter has been sent yet.
2. **Recovery teams.** [FAD Watch](https://iotc.org/sites/default/files/documents/2025/08/IOTC-2025-WPEB21AS-32_-_FADWatch_project_paper_rev2.pdf)
   in the Seychelles writes that without the buoy's position a recovery depends on being in the "right time, right place". They get a
   free trial on their own old cases: would the map have led the boat to it?
3. **Makers of trackers.** A "where will it be" button in software that customers have open all day reaches many users at once. Our record is the only
   thing we have to show them, and they can check it.

**To the miners:**

1. [A notebook](first-file.ipynb) in the browser. The first file is trained and examined in under two minutes on two ordinary processor cores, plus the installation.
2. The people who liked the DARPA challenge of 2021: 32 teams, and all who read about it. The same game, every night, for ever.
3. Groups that work on ocean drift. The record is an open yardstick for their own methods, with or without a wallet.

## If the file is free, why would the token be worth anything?

Because the file is not what is for sale. What is scarce is **a place in the exam**. Whoever wants a file for an own kind of object, a raft with a deep net or a robot half under water, needs miners who compete over
exactly that, every night, marked by the truth. Only the subnet can give that order, and it gives it with its token.

So the plan is this. A customer pays in dollars. Half of every payment buys the subnet's token on the open market, from one public address, and these tokens are burned. The other half pays for the work around it. Each customer is
then a buyer of the token, and everybody can see it. The rule will be written here in its final form before the first customer pays.

What a miner's step would be worth at the prices of today's subnets: [miner guide](miner.md#what-is-it-worth). On the testnet all coins are worthless.

## Next to other subnets

Weather subnets forecast the air at fixed points of a grid. Last Ping follows one object, and the object itself tells who was right.
We have not found another subnet or contest entry about the sea. Weather subnets could become suppliers: better wind makes better maps, and a
miner is free to use any public source while training.

## Roadmap

1. **Contest.** The nightly exam, in public. *First night: 23 December 2026.*
2. **First letters** to the owners of buoys that are adrift, with the maps of their own buoys and how good they were.
3. **Three months of record**, a second validator that is not ours ([the guide](validator.md#run-it-beside-us) is ready), and longer maps: five, seven and ten days. Lost things are often looked for after
   more than three days.
4. **The first private exam**: tracks of weather buoys that tore loose, or of rafts. One recovery team tries the map on its own old cases.
5. **Mainnet**, when three things are true: somebody else validates, somebody else has become champion, and one team outside uses the map.
   The best file known on that day becomes the starting point, so that nobody is paid for old progress.
6. **Watch**, with the first maker of trackers.
7. **The second exam: ships that go dark.** Not before the first one has a customer.

## What would prove us wrong

- Owners say that three days, or even ten, are too short for them.
- The maps do not hold for things with a long line or a deep net. They drift with deeper water than most buoys. A private exam would show it within a week.
- Those who lose things would rather lose them than pay for a ship, however good the map is.

We would rather learn this from ten talks than from a year of work.
