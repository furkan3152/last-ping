# Miner guide

A miner is one file. You train it, examine it at home, write its fingerprint to the chain and put it on the web. Then you can switch
your computer off.

## The shortest way: one button

**[Open the page](https://lastping.org/mine) and press "Start mining".** Nothing to install, no account, no commands. An ordinary browser on Windows, a Mac or Linux will do, and no graphics card is needed.

1. **Your computer learns.** You choose how your networks learn: quick, or one of three longer ways. The first start loads 107 or 218 MB. With the quick way the file is ready after about half an hour on four cores, and a longer way takes one to four hours. Leave the tab open meanwhile, you can go on working. Meanwhile you can type the name that you
   want in the public table. A file that has been handed in keeps its name.
2. **You get test coins.** That is the one step that needs you: copy the address from the page, open the faucet, paste it, tick "Verify you are human" and press "Claim". You need no wallet for it, so leave "Connect Wallet" alone. The faucet gives
   2 test coins for free, once a day for each internet connection. As a rule 0.02 are enough, and up to 0.1 when many miners come in at the same time.
3. **The rest happens by itself.** The page takes a place in the subnet, writes the fingerprint of your file to the chain and hands the file in. [A small web program of ours](../box/README.md) keeps it for the validators, and cannot swap it. When it says "Handed in", you may close it. Your computer rests from then on.

Then press "Save the key as a file" once. The key is kept in your browser only. It is gone when you clear the data of the browser or close a private window, and Safari deletes it when you have not opened the page for seven days.
Another computer can work for the same miner: open the link from the page there. One is enough: when several are at it, the file that is ready first goes in. The link holds the key, so show it to nobody. On a rented machine without a screen one line does the same:

```bash
curl -fsSL https://lastping.org/mine.sh | sh
```

There the quick way is the usual one. For another add `-s -- --learn year` at the end, or `physics`, or `slow`.

**Who wins?** The first file that is clearly better than every file before it gets in, and the next one has to need 2% less sea than that. Files that have learned the same way are much alike, so of those only the first is paid. In our tests a file from a longer way needed
2 to 3% less sea than a quick one, so it is close, and the three longer ways ended almost level ([the numbers](evidence.md#four-ways-to-learn)). Whoever comes behind one of those needs an idea of their own, and that is what the rest of this page is about. [The guide for developers](https://lastping.org/build) tells the same in seven steps.

## Why join

- **It costs almost nothing.** No server, no graphics card, nothing to keep online. A laptop trains a file in a minute.
- **The pool is open.** As long as [the pool is not full](design.md#when-the-pool-is-full), you are not paid from what others earn. What nobody has earned is burned, on the first live night all of it. Your
  step is paid from there, as long as something is left. We expect the pool to be [full for some days from 7 January on](evidence.md#who-should-be-paid-and-when).
- **Good work pays from the first day, for months.** At the middle price of today's subnets a step of 10% would come to about 175 TAO in the end. That is a measure
  and not a promise: [what is it worth?](#what-is-it-worth)
- **You know where you stand before you enter.** The exam runs on your own computer, with the same code and the same nights.
- **There is room, and it is hard.** We played the newcomer ourselves. Small changes were not enough. One good idea was, after 48 seconds of
  training on four ordinary cores. That idea is public now, and [the step behind it](#1-train-and-examine) is one command. We leave it to you: [the numbers](evidence.md#can-a-newcomer-get-in).
- **Your step stays yours.** When somebody overtakes you, that miner is paid for what comes on top, and you go on being paid for your own part until
  it has faded. While all steps together would earn more than the pool has, all are [cut by the same factor](design.md#when-the-pool-is-full). One exception: a file that was locked before yours counts first, also when it gets in or gets better later.
- **No jury.** The sea says who was right, and everybody can compute your payment again. If a validator calls your file too slow, anybody can time it.
  Some things stay the validator's word, above all that your file was not at its address in time ([the whole list](design.md#what-a-cheat-would-try)). So look into the [public record](https://github.com/furkan3152/last-ping-record) on the first morning.

**What your own idea wins on the testnet counts later.** The coins of the testnet have no value. But when the subnet moves to the main network, your step moves along. On the day of the move our own files become free starting
points, and so does the best file that our button makes. What your file adds to those and to the files before it is paid there as if it had just got in, with unused meters. You only have to register there. So a file straight from the
button brings nothing along, and an idea of your own does. This is a promise: when we move is not decided yet, and nothing for it is built yet.

## 1. Train and examine

In the browser, without installing anything: [open the notebook in Colab](https://colab.research.google.com/github/furkan3152/last-ping/blob/main/docs/first-file.ipynb).

On your own computer, Windows, Linux or a Mac with an Apple chip, with Python 3.11 or newer:

```bash
python3 -m venv lp && . lp/bin/activate   # Windows: py -m venv lp, then lp\Scripts\activate
pip install "lastping[train] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"

# downloads the training set (55 MB) once, then learns for a minute
lastping train my.onnx --kind wind --until exam
# the last finished nights, 14 at most, scored exactly as the subnet does it
lastping exam my.onnx
```

On Linux add `--extra-index-url https://download.pytorch.org/whl/cpu` to the second line. Otherwise pip also downloads several gigabytes of
graphics card software that nobody needs here.

You do not need a graphics card. If you have one, `lastping train … --device cuda` uses it, and you can try more ideas in the same time. For that you
need [the PyTorch that fits your card](https://pytorch.org/get-started/locally). The one from the line for Linux above does not: remove it first with `pip uninstall torch`. We have no such card, so we could test this
way only without one: please tell us how it went.

`--until exam` keeps the newest nights out of the training: your file learns from no later night than the file you compare it with, so the comparison is fair. A date works too. `lastping exam` prints for every
night your score, the score of the file you have to beat, and the difference in search area. A file gets in when it needs 2% less sea over all its nights,
five at least. At the end you read how often five nights would have been enough, and it warns you if your file has learned from later nights than the other one.
The last lines name the files that were locked before yours and still wait. Each of them has to be beaten too, by 0.2% while it waits, and by up to 2% once it is on the line.

This first file will not get in. It is one of those that we give to everybody. The next one shows what an idea brings. It starts from ours, [examples/around.py](../examples/around.py), how the current changes around the object:

```bash
curl -O https://raw.githubusercontent.com/furkan3152/last-ping/main/examples/around.py       # in PowerShell: curl.exe
lastping train my.onnx --kind wind --size 384 --autumn --idea around.py --until exam         # a few minutes on four cores
```

At home it needed 11.6% less sea than the file to beat, and 2.6% less than the best file that [our own team](evidence.md#our-own-entries) has in the race before you. It passed ten exams of ten. The live nights are harder: in a first look at
two of them it was 6.5%, and again 2.6%. With the two wind ideas and three networks from the [next chapter](#2-make-it-better) it was 12.4% on the same live nights. 

**Until 28 December such a file could get in. Now it is practice.** Four files of the first button were handed in on that day, with about 15% less sea on the live nights, and the button of today makes files that need 23 to 26% less there ([the numbers](evidence.md#four-ways-to-learn)).
So for a file that is to be paid, start from the recipe of the button. It is one command, and [one file of code](../src/lastping/kit/button.py):

```bash
lastping train first.onnx --kind button --until exam                     # a quarter of an hour on four cores
lastping exam first.onnx --practice                                      # on the 14 nights that the page of the miner uses, always the same ones
```

It downloads 410 MB of past nights once, needs about 6 GB of memory, and trains five networks side by side. At home its file needed 26.3% less sea than the file to beat. Look at [the line](https://lastping.org/champions) before you begin.

## 2. Make it better

The kit makes everything that stands on the line unpaid:

| Command | What it is | Search area |
|---|---|--:|
| `--kind plain` | formula: the last movement, current and wind, weighted | |
| `--kind starter` | small network on a few features made by hand | 25% less than `plain` |
| `--kind strong` | formula with 8,710 inputs | 12% less than `starter` |
| `--kind wind` | network that also sees how this very object followed the wind on the days before | 4% less than `strong` |
| `--kind wind --networks 5`, with four times the examples | five of them, averaged | 5% less than `wind` |

The last one is the file to beat. `--kind button` is not in this table, because what it makes can be paid. For it we made examples for four start hours a day instead of one, straight from the public sources:
`lastping dataset FIRST LAST more.npz --hours 0,6,12,18`, with two dates. The sources go back to 14 August 2024. A night took us 100 seconds for one start hour, and it costs nothing. The command needs
`pip install "lastping[train,data] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"`. Then `lastping train … --more more.npz` learns from your nights as well.

### Try an idea of your own

You do not need to write a network. Say in one small class what it should know as well, and the kit does the rest:

```python
class Idea(torch.nn.Module):
    def forward(self, f, place, **x):                  # every input of the exam by its name
        ...
        return arrows, numbers                         # what the network should look at as well
```

```bash
curl -O https://raw.githubusercontent.com/furkan3152/last-ping/main/examples/where.py       # in PowerShell: curl.exe
lastping train my.onnx --kind wind --idea where.py --until exam
```

[examples/where.py](../examples/where.py) tells the network where on Earth it is. That saves half a percent of sea: too little to get in, but it
shows how the thing works in six lines.

The same class works with `--kind button`. Your idea then stands beside those of the button, which are the currents around the object, the push of the wind on the top layer, the place and the season. [examples/push.py](../examples/push.py) is made for it: the networks see the wind, and this adds the push of the wind, which grows with the square of its speed. It helped from both random starts that we tried, but only a little: -26.6% and -26.8%, against -26.3% and -26.2% without it. That is less than 1% less sea, and 2% are asked.

`forward` gets many questions at once. Every input has [its shape and its unit](#what-the-file-must-look-like). The arrows that you return point east and north, `[questions, any number, 2]`, and the plain numbers are
`[questions, any number]`. Choose the units freely, the kit scales every number itself. Only what differs by less than a millionth is left out as noise. Nothing inside `Idea` is trained: layers of its own would stay as they start.

These things the network sees already, so an idea has to add something else:

- the mean drift over the last 1, 2, 3, 4, 6, 8 and so on up to 120 hours
- the track carried into the future in 16 ways: straight on, in a curve, with the circles that come from the turning of the earth, with tides, and with the answer that the object gave to past winds
- the current at its place, from the model and from satellites, and with `around.py` the current around it
- the mean wind of the last three days and of the next three, day by day
- the latitude, and how much of the track is known

You are free to do something entirely different. Only the file counts. If you write your own training, start from [net.py](../src/lastping/kit/net.py) and [train.py](../src/lastping/kit/train.py).

### Where the next step may be

We changed one thing at a time in the command with `around.py` above and examined the files at home. That command itself has -11.6%, and -10.9% from another random start. So do not trust a difference of less than one point:

- **More networks.** `--networks 3` has -13.5%, and the file just fits into 3 MB. Together with an idea of your own add `--size 350`. With the weights stored in 16 bits instead of 32 the file scores the same and is almost half
  as large. Then five networks fit: -13.9%. `--kind button` stores them so.
- **The wind in more detail:** -13.7%. We added the wind in steps of six hours, and what such a wind does to the top layer of the sea: it pushes, the turning of the earth bends the push into circles, and friction ends it. Each
  of the two alone brought half of that. **Together with three networks of `--size 350`: -15.6%**. This is [examples/button.py](../examples/button.py), and the first button learned from the same inputs. The button of today knows the place on the earth and the season as well.
- **The training itself.** The first button had -17.5%, with five networks of 384 in 16 bits. What it did differently from the kit: it pulled the weights towards zero (0.3) and left out one number in twenty while it learned
  ([its recipe](https://github.com/furkan3152/last-ping/blob/47598a5/site/js/mine/plan.js), [its file format](../site/js/mine/file.js)). `--kind button` learns as the button of today does: the file that you have to beat may well come from it.
- **More nights.** For the first button this was the largest step. With every second night only, the same command falls to -4.7%. The first button's five networks practised on 131 nights. With 264 older ones as well, from
  October 2024 on and none from April to August, they went from -17.4% to -20.5%, and trained three times as long to **-21.8%**. Since 28 December the button learns from such nights too, and so does `--kind button`. With `--older` it takes all nights since 15 August 2024, another 260 MB, and learns three times as long. [All these nights](https://github.com/furkan3152/last-ping-record/tree/training) are there to download.
- **The forecast of the currents.** Every live night has it, for 12, 36 and 60 hours ahead. The training set does not, because nobody keeps old forecasts. There they are all zero, so nothing can be learned from them yet, and `--kind button` leaves them out. Do not expect too much of it alone: with a perfect forecast one network
  needed 2.1% less sea.
- **Not tried:** a network that reads the whole track instead of features made by hand, a small network that learns from many large ones, and four start hours a day for the large network with more than 39 nights.

What did not help us: the coast, two areas out of one network, the whole map of the currents, `--size 512`. [All numbers](evidence.md#and-after-that)

Live nights become training material as soon as they are finished:
`lastping dataset FIRST LAST new.npz --from-record https://furkan3152.github.io/last-ping-record`

Happy with the exam? Then train once more **without `--until`**, on all nights that you have. With `--kind button` this examines the recipe once more, trains again from all published nights, those of `--more` too, and writes the honest mark into the file. The unpaid files of the live line have learned from
everything up to 22 December too.

## 3. Enter

**The easy way:** choose your file under [“A file of your own”](https://lastping.org/mine#own) on the page of the miner. It examines the file and hands it in, without a wallet program and without a web address of your own. It works on Windows too. What follows is the way by hand.

The subnet is number 775 on the Bittensor testnet, where coins are worth nothing. `lastping join` knows the number.

This part needs Linux, macOS or [WSL 2](https://learn.microsoft.com/windows/wsl/install), because the Bittensor library has no
Windows version. A small rented Ubuntu server will do as well, for the training too: two processor cores and 4 GB of memory are enough, and the whole way took less than ten minutes there. Put nothing but a
testnet wallet on it, and delete the server when you have locked: the file is all that is needed from then on.

```bash
pip install "lastping[chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"
# prints two sets of words, for your money and for your place in the race. Write both down
btcli wallet create -w miner -H default
# shows your address
btcli wallet balance -w miner -n test
```

You have no test TAO? The [faucet](https://taoswap.org/testnet-faucet) gives some to any address. Joining the subnet costs a small
fraction of one.

```bash
lastping join --wallet miner

lastping lock my.onnx --url https://example.org/my.onnx --wallet miner       # nobody can see the file yet
# now put my.onnx at that address
lastping lock my.onnx --url https://example.org/my.onnx --check              # does the address serve this very file?
```

**Lock first, publish afterwards.** Whoever locks a file first owns it. If you put it on the web before, somebody could lock it before you.

The address must be https. The "raw" address of a file in a public GitHub repository will do: `https://raw.githubusercontent.com/YOU/REPOSITORY/main/my.onnx`. You know it before the file is there. GitHub can show a new file
five minutes late. The file has to be there before 06:00 UTC of the next day, otherwise the lock is void and you need a new one. It may go as soon as `lastping status` lists it: the public record keeps a copy.

**Below 2%, do not lock.** The file becomes public and should earn nothing (just below 2% it can still get in by waiting, [a gap that we know](design.md#gaps-that-we-know)), and somebody else can add the missing bit to it and take the whole step. `lastping exam` says so too.
And `lastping lock` refuses a file that breaks a rule or takes too long.

## 4. The race

| Day | What happens |
|---|---|
| 0 | you lock |
| 1 | your file answers its first night |
| 8 | five nights are finished. If your file needed at least 2% less sea than the best file before it, it is on the line and paid ([the exact rule](design.md#the-line-of-champions)) |
| later | not yet? It stays in the race. All nights since its lock count, the newest thirty when there are more, and with every new one luck matters less |

What stands on the chain at midnight UTC counts for the coming night. If you write two locks on one day, only the later one takes part, and its place in the line is that of the later block. Everybody who has locked in between then stands
before you.

**Do not lock too often.** Your newest three files stay in the race, and a file needs eight days until it is decided. So whoever locks every day or every second day throws out
each file before it can get in. One every three days is the fastest that works, and only for a file that misses no more than one night. `lastping lock` stops you before you make this mistake, and `--force` does it all the same.

A night on which your file gives no valid answer does not count, so it costs you one day. After five of those in a row the file is out. As long as your file answers on at least half of its nights, no exact copy can overtake it while it waits:
whoever comes later has to need at least 0.2% less sea than it, on the nights that both have answered. A better file can pass, and in one case
[a slightly improved copy](evidence.md#attacks-that-got-through) can, too.

**If others push you out of a full subnet,** your file is still asked for its first ten nights. Join again with the same key, and you are paid from then on.

Once your file is on the line it stays there. On a night without a valid answer it adds nothing, so that costs you one night of pay.

`lastping status` shows how everybody stands. The same is on the [page](https://lastping.org/champions).

## 5. What you earn

The pool is the miners' part of what the subnet pays out. A step is paid by its size, and its pay halves with every 30 days of pay:

| You need less sea by | 2% | 5% | 10% | 15% | 20% | 25% |
|---|--:|--:|--:|--:|--:|--:|
| Part of the pool on the first day | 7% | 18% | 37% | 56% | 78% | 100% |
| In the first 30 days, in days of the whole pool | 1.5 | 3.9 | 8 | 12 | 17 | 22 |
| All in all, in days of the whole pool | 3 | 8 | 16 | 25 | 34 | 44 |

It depends on what the file still saves, and on how long that part of the way has been paid before. It does not depend on how many others there are. If the pool is not enough for everybody, all are
cut by the same factor. Why the pay fades: [a place on the line is a patent, not a pension](design.md#a-place-on-the-line-is-a-patent-not-a-pension).

**The season can move it.** Your part of the way is measured from our own files, and in some months these may be easier to beat than in others. We let their distance swing by 2% within a year: a step of 2.5% then got 0.9 of the
table on average, a quarter of it in the worst tenth of the tries and 1.7 times as much in the best (simulated, by hand). Nobody has measured a whole year yet.

One stretch of progress is paid once. If the line has already been ten percent ahead for a while and has fallen back, whoever brings it there again gets what is left of that pay,
and it does not begin anew. `lastping status` says how far the line has ever been paid.

### What is it worth?

On the testnet nothing: its tokens cannot be sold. What you get there is a public proof that anybody can recompute, on real buoys and under your name, and practice before the main network opens.
On the main network you are paid in the subnet's own token, and buyers make its price. Nobody can know that price today, so here is a
measure: the same work at the prices of the 139 subnets that were getting emission on 24 December 2026. The miners of each one shared 2,952 tokens a day.

| You need less sea by | 2% | 5% | 10% | 15% | 20% | 25% |
|---|--:|--:|--:|--:|--:|--:|
| All in all, at the middle price of these subnets (0.0037 TAO) | 34 TAO | 85 | 175 | 271 | 372 | 479 |
| All in all, at the price where the cheapest quarter ends (0.0022 TAO) | 20 TAO | 51 | 105 | 162 | 223 | 287 |

One TAO [cost about 170 dollars](https://www.coingecko.com/en/coins/bittensor) that day. A new subnet can be worth less than all of these, and its market is thin: whoever sells much
at once gets less. `python tools/worth.py` reads the numbers again from the main network.

**What would such a price take?** If miners, validators and stakers sold all that they are paid, somebody would have to buy tokens for 1.4 million dollars a year to hold the middle price. One raft in ten in two oceans, a line in
[our plan](business.md#how-big-is-it-honestly), would be an income of 140,000 dollars a year, and half of it would buy tokens. That holds 0.0002 TAO, less than the cheapest subnet that day (0.0006), and a step of 10% would come to about 9 TAO all in all,
not to 175. Whatever is paid above that comes from people who buy the token because they expect more.

## What the file must look like

One ONNX file. `lastping exam` checks all of this.

| Rule | Limit |
|---|---|
| size | 3 MB, everything inside the file |
| operators | standard ONNX only. The validators run the file with `onnxruntime` 1.32.0 ([all versions](../deploy/versions.txt)), the page of the miner with `onnxruntime-web` 1.31.1 |
| time | four times as long as our strong formula needs for the same questions on the same machine, about 5 seconds on a small server. `lastping exam` measures both. This is the only limit. Below twice is advice, no rule: up to there nobody can call your file too slow without being noticed |
| memory | 1 GB |
| output | one, called `maps`, shape `[1, 3, k, 6]` with `k` up to 5 |

**If it does not open.** ONNX Runtime rewrites a file before it runs it, and one of these rewrites, `MatMulScaleFusion`, breaks some sound files: `Node input 'mul_11' is not a graph input`. It can happen where a product with a single number goes into several `MatMul`.
[A miner reported it on the chain](https://lastping.org/feedback) on 1 January 2027, and we found it in all five versions that we tried, from 1.20.1 to 1.32.0. Since then such a file gets a second try without that rewrite, in `lastping exam`, at the validators and on the page. If it does not open then either, the message names the version.

**Two notes in the file.** They stand in the metadata of the ONNX file, as text. No validator reads them and they change no pay.

| Note | Meaning |
|---|---|
| `learned_until` | the last night that the file has learned from, such as `2026-12-22`. `lastping exam` compares it with the nights of the exam and says when the exam was too easy |
| `practice` | your mark on the 14 practice nights, measured before the file learned from them too. `-0.2710` means 27.1% less sea. When the file has seen these nights, the page of the miner asks it about the newest finished nights of the live race, and goes by those if the two are more than five points apart |

`onnx.helper.set_model_props(model, {"learned_until": "2026-12-22", "practice": "-0.2710"})` writes them. The practice nights are the same 14 for everybody, on the page and with `lastping exam my.onnx --practice`, and they stay the same, so marks can be compared.

It is asked one question at a time and may use any of these inputs, all `float32`:

| Input | Shape | Meaning |
|---|---|---|
| `track` | 1, 121, 2 | km east and north of the last position, hour by hour back in time. Row 0 is the last report |
| `track_ok` | 1, 121 | 1 where that hour is known |
| `wind` | 1, 33, 2 | wind at 10 m, m/s east and north, every 6 hours from -120 to +72 |
| `current` | 1, 4, 5, 5, 2 | HYCOM surface current, m/s, at -36, +12, +36 and +60 hours, on a grid 40 km apart around the last position. Rows go north, columns go east |
| `current_ok` | 1, 4, 5, 5 | 0 over land, and where there is no forecast |
| `satellite`, `satellite_ok` | 1, 5, 5, 2 and 1, 5, 5 | current seen by satellite two days earlier, same grid |
| `place` | 1, 3 | latitude, longitude, age of the last report in hours |

Each row of `maps[0, h]` is one ellipse for 24, 48 or 72 hours: weight, km east, km north, size 1, size 2, angle of axis 1 from east
towards north in radians. Weights are positive and sum to 1. The shape is a Student t with 4 degrees of freedom, so it has soft, wide edges.

A training set is a NumPy file. `lastping.kit.dataset.Dataset.load("a.npz", "b.npz")` gives the inputs in these very units, `d.inputs["track"]`
and so on, and the truth as `d.xy`: kilometres east and north after 24, 48 and 72 hours, NaN where nobody knows.

## House rules

- One person, one honest account. More of them bring next to nothing: [sixty files of an idea that is too small](evidence.md#luck), locked by twenty accounts, earned less than one day of the pool together.
- The file becomes public. The record keeps a copy, and anybody may build on it. That includes you, on the files of all others.
- The owner's own entries carry a label and follow the same rules. They run on the testnet only, where the coins are worth nothing, to show the way from a lock to a
  payment. On the main network the owner enters nothing.
- Something does not work, or you have an idea? Say it with your miner: [on the page](https://lastping.org/mine#say), or `lastping say "YOUR WORDS"` with the command line. The words are signed, stand on the chain and
  [on our page](https://lastping.org/feedback), and nobody can take them back. Before you have a place in the subnet, ask in the [Bittensor Discord](https://discord.gg/bittensor).
