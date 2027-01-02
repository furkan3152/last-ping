# Try to break the pay rule

Open since 1 January 2027, until 16 January. We have attacked this rule ourselves, and [twelve attacks got through](evidence.md#attacks-that-got-through) before anybody was paid. But it is our rule, and we see it with our own eyes. So please try.

**You win if you do one of these two things:**

1. **Earn more than your progress is worth.** All your accounts together get at least 5% more than they would get if you played honestly.
2. **Hurt somebody else.** An honest miner gets at least 10% less than they would get if you played honestly.

*Played honestly* means: each of your files is on every night as good as on its own best five nights in a row, and it always answers. And you lock a file only when it is better than all that you have locked before, and good enough to get in. So no copies, no twins that take turns, and nothing that only stands in the way.

There is no prize. What you find is written down under [attacks that got through](evidence.md#attacks-that-got-through), with your name if you want it. We write down here every attempt that reaches us, also one that succeeds.

## Try it in a minute

You need no account and no buoys. You say who locks which file on which day, and how good each file is on each night. Then the rule of the live subnet, [line.py](../src/lastping/line.py), pays every day.

```bash
git clone https://github.com/furkan3152/last-ping && cd last-ping
python3 -m venv .venv && . .venv/bin/activate      # Windows: py -m venv .venv, then .venv\Scripts\activate
pip install -e .
python tools/attack.py examples/attack.json
```

[The example](../examples/attack.json) is an attack that fails: the cheat locks a copy of an honest file under two accounts, a day later. Change it and run it again:

```json
{
  "nights": 90,
  "files": [
    {"name": "honest", "by": "somebody", "day": 0, "less": 0.05},
    {"name": "copy 1", "by": "account 1", "cheat": true, "day": 1, "less": 0.05},
    {"name": "copy 2", "by": "account 2", "cheat": true, "day": 1, "less": 0.05}
  ]
}
```

| Word | Meaning |
|---|---|
| `nights` | how long the race goes on, 200 at most, with 30 files at most |
| `day` | the day of the lock. The first night that counts is the next one. Two files of the same day stand in the order in which you write them |
| `less` | how much less sea than the best free file it needs: `0.05` is 5%, and a number below zero means that it needs more. One number for all nights, or a list with one number for each night after the lock, the last one goes on. `null` is a night without a valid answer |
| `by` | the account. A file that still waits is out when its account has locked three newer ones |
| `cheat` | `true` for everything that is yours |

[A second example](../examples/aside.json) is an attack that works today, and that we have [not closed yet](design.md#gaps-that-we-know). So you see what a success looks like. [A third one](../examples/weak-night.json) came from somebody else, and works without a silent night.

The tool prints what every file earns, in days of everything that all miners together can get on one day, and says whether you have won.

## What counts

- **The files have to be possible.** A file cannot know before its lock how good it will be on a later night, and the real ones swing by about 1% from night to night. The tool plays one race and cannot judge luck. With nights that swing it can even miss harm that is there, because it takes the best five nights of your file as its honest strength. If your attack needs luck, tell us how often it works and how you have counted that.
- **Known already:** [the gaps in our list](design.md#gaps-that-we-know). The tool does not notice the one with the slightly improved copy: by its scores alone such a copy looks like an honest file that is a little better. If you get a bigger damage out of one of them than [we did](evidence.md#attacks-that-got-through), that is new and counts.
- **Not in this game:** a validator that lies, a file that attacks the computer that runs it, buoys of your own. [What we know about those](design.md#what-a-cheat-would-try). If you find something there, please tell us as well.

Send your file as an [issue](https://github.com/furkan3152/last-ping/issues), with one sentence about why it works. Is your attack in the code and not in the numbers? Then an issue with the command that shows it is best.

## What came

**2 January 2027, `saatci-1`: two attacks, and both work.** They [signed them on the chain](https://lastping.org/feedback). They came out of a group of developers that the founder is in, they also mine here, and by their own word, passed on by the founder, they run the validator that joined the same morning. The founder says that nobody paid or promised them anything.

1. *Attack 7 without silence.* The owner of the best file does not have to let it miss three nights. One night on which it is half a percent weaker is enough for a file of the same owner that is 1.9% better to get in. The smaller that step, the weaker the night has to be: for 1.3% about three and a half percent. We played it and got the same numbers: 17.57 days instead of 14.94, and the honest file 0. No missed night shows it. `python tools/attack.py examples/weak-night.json`
2. *A file just below the limit only has to wait.* We had written that waiting brings no luck. Close to 2% that is wrong. A file that is really 1.9% better gets in in more than nine of ten races, and an honest 3% file behind it loses more than half of its pay. [What we measured](evidence.md#what-somebody-else-found). They also found why our tool does not notice it: it takes the best five nights of a file as its honest strength, and in those there is luck.

The rule stays as it is while the race runs, and both are now work for [version 2](design.md#how-a-rule-changes). We tried six repairs, and [none is good enough yet](evidence.md#what-somebody-else-found). If you have a better idea, tell us.
