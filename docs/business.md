# Who needs this, and who would pay

This is a plan. We have not spoken to a customer yet, and no price below has been tested.

## The problem

Something drifts at sea, its tracker goes silent, and from that moment on every hour makes the search bigger.

**Fishing.** Tuna fleets put floating rafts to sea and follow each one with a satellite buoy. In the western and central Pacific alone
[more than 30,000 are deployed every year](https://www.nature.com/articles/s41598-019-50364-0). Of 80,000 tracks in the Indian and
Atlantic oceans, [more than 40% drifted away from the fishing grounds in the end](https://www.nature.com/articles/s41893-022-00883-y), as lost
or abandoned gear. Once a raft has left their area, crews often switch its buoy off by remote control, so that it stops counting toward
the limit of active buoys. A paper for the Atlantic tuna commission calls this
[a key limitation](https://www.iccat.int/Documents/CVSP/CV082_2025/n_6/CV082060022.pdf), because it "prevents the identification
and recovery" of the raft. The raft drifts on towards reefs and beaches. The same paper lists five programmes, paid by fleets and nature
organisations, that go and get such rafts: in the Seychelles, on Palmyra and in the Galápagos. One of them began in 2024 to pick rafts up at
sea by following their live buoys. That works for as long as the buoy talks.

**Ocean robots.** For underwater gliders "the main failure concern is loss of communication". Without it recovery "becomes difficult and
often impossible", [say the people who run them](https://nora.nerc.ac.uk/id/eprint/504497/).

**Search and rescue.** Coast guards throw marker buoys to see how the water moves. The US Coast Guard signed a five-year agreement for
them in 2026, [worth about 10 million dollars](https://oceannews.com/news/science-technology/metocean-telematics-awarded-search-and-rescue-buoy-contract-with-us-coast-guard/).
Search time is expensive: an hour of its long-range aircraft was billed at
[15,741 dollars in 2015](https://nrt.org/sites/175/files/USCG_Standard_Reimbursible_Rates_2015.pdf). This is not our first market. Our
maps are not tested on boats or people.

## What people use today

Drift calculators such as SAROPS of the US Coast Guard or the free [OpenDrift](https://opendrift.github.io/). They take the current and
wind maps and [a table of measured values](https://opendrift.github.io/_modules/opendrift/models/leeway.html) that says how much each
kind of object is pushed by the wind. They need a trained person, and a class that fits the object.

Last Ping learns from the last days of the object's own track how this very object drifts, and says honestly how sure it is. On our buoys
the best possible settings of a calculator that knows only the maps miss by [11.6 km after 24 hours](evidence.md#four-doubts). Our best
file misses by 6.0 km. And its quality is not our word: it is measured in public every night.

## What is free and what is paid

| | For whom | Price |
|---|---|---|
| The model file, the page, the command line | everybody, rescue and science included | free, for good |
| **Watch.** Trackers are connected once. When one goes silent, the map arrives by itself and is renewed every few hours | fleets, recovery teams, robot operators, tracker makers | idea: 5 dollars per tracker and month |
| **Private exam.** The customer brings old tracks of its own devices. The subnet asks them as extra questions, and miners compete for this kind of object | makers of trackers, robots and rafts | idea: a yearly fee per kind of object |

Why anybody would pay for something open: they do not pay for the file. They pay for not having to run it at three in the morning, and
for a file that knows their own device. A file that has learned from the same kind of buoy needs 27% less sea than one that has not
([check 2](evidence.md#four-doubts)).

For scale: the satellite link of a tracker alone costs
[12 to 122 dollars a month](https://groundcontrol.com/products/iridium/short-burst-data-range/short-burst-data-sbd-tracking-tariffs/).
In the Atlantic a tuna vessel may run [300 active buoys](https://www.iccat.int/Documents/CVSP/CV082_2025/n_6/CV082060022.pdf). Four
vessels at 5 dollars per tracker would be 72,000 dollars a year. Running the whole subnet costs less than 1% of that, because the data is free
and no graphics card is involved.

## Who we would call first

1. **Recovery teams**: FAD Watch in the Seychelles, Oceanika, the Palmyra programme. They look for silent rafts already. They get a free trial on
   tracks from the past: would our map have led the boat to it?
2. **Makers of buoys**: Marine Instruments, Satlink, Zunibal, MetOcean, Sofar. A "where is it now" button in software that their
   customers have open all day is the shortest way to many users.
3. **Glider teams** at ocean institutes. They read papers and open code. The nightly public record is our reference.

What we would show them is always the same: their own lost device, on the page, in one minute.

## Next to other subnets

Weather subnets forecast the air at fixed points of a grid. Last Ping follows one object, and the object itself tells who was right.
We have not found another subnet or contest entry about the sea. Weather subnets could become suppliers: better wind makes better maps, and a
miner is free to use any public source while training.

## How the money reaches the miners

On the testnet it does not, the coins are worthless there. On mainnet the pay of miners is worth what buyers give for the subnet's token.
The plan is to spend half of the revenue on buying it. This will be written down as a rule before the first customer pays.

## Steps

1. **Contest.** The exam runs every night, in public. *Runs since 23 December 2026.*
2. **Three months of record**, a second validator that is not ours, and longer maps: five, seven and ten days. Silent rafts are often looked for
   after more than three days.
3. **One recovery team** tries the map on its own old cases.
4. **Mainnet**, when three things are true: somebody else validates, somebody else has become champion, and one team outside uses the map.
   The best file known on that day becomes the starting point, so that nobody is paid for old progress.
5. **Watch and private exams**, with the first tracker maker.

## What would prove us wrong

- Recovery teams say that three days, or even ten, are too short for them.
- The maps do not hold for rafts with deep nets. They drift with deeper water than most buoys. A private exam would show it within a week.
- Trackers go silent so rarely that nobody wants to pay for the case.

We would rather learn this from ten talks than from a year of work.
