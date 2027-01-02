# How to help

- **You have tried it.** Tell everybody [how it went](https://lastping.org/mine#say): your miner signs your words and writes them to the chain, and [they stand on the page](https://lastping.org/feedback). What was unclear
  helps us most.
- **You found a hole in the rules, or a number that is wrong.** Please open an [issue](https://github.com/furkan3152/last-ping/issues). The command that shows it is the best
  report. Until 16 January 2027 we ask everybody to [try to break the pay rule](docs/break-it.md): you write your attack into a small file, and one command says what it would earn. [Our own attacks](docs/evidence.md#attacks-that-got-through) are written as small functions in [tools/cheats.py](tools/cheats.py), and yours may be the next one.
- **You have a better model.** That is no pull request. Hand the file in and let the sea decide: [the guide for developers](https://lastping.org/build), and [docs/miner.md](docs/miner.md) with every detail.
- **You want to run a validator.** [docs/validator.md](docs/validator.md). Three of the four that vote today are ours, so every one from outside is worth a lot.
- **You want to change the code.** Every change comes with a test that fails without it:

  ```bash
  git clone https://github.com/furkan3152/last-ping && cd last-ping
  python3 -m venv .venv && . .venv/bin/activate
  pip install -e ".[train,data,dev]"
  pytest -m "not live and not localnet and not slow"       # a few minutes. Without -m it also tells every lie, that takes longer
  node --test "site/tests/*.test.mjs"                      # only for the page, needs Node 22 and Playwright
  ```

- **You want to change a rule.** It needs a new version number, a reason and two weeks of notice: [how a rule changes](docs/design.md#how-a-rule-changes). Show what
  `python tools/cheats.py` prints before and after.
