"""What would a step be worth? The subnets of today as a measure, read from Bittensor's main network. It writes nothing.

    python tools/worth.py

Miners are paid in the token of their subnet, and buyers make its price. So nobody can say today what ours would be worth. What can be
said is what the same work would bring at the prices of the subnets that exist.
"""

import argparse
import math

from lastping.chain import Chain
from lastping.config import FULL_PAY, HALF_LIFE_DAYS

STEPS = 0.02, 0.05, 0.10, 0.15, 0.20, 0.25
MINERS, BLOCKS_A_DAY, YOUNG = 0.41, 7200, 120


def pool_days(less, days=10_000):
    """What a step is paid within so many days, counted in days of the whole pool."""
    return min(1, -math.log(1 - less) / FULL_PAY) * sum(0.5 ** (d / HALF_LIFE_DAYS) for d in range(days))


def at(values, share):
    return sorted(values)[round(share * (len(values) - 1))]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--network", default="finney")
    chain = Chain(a.parse_args().network, 0)
    store, block = chain.bt.storage.SubtensorModule, chain.s.block
    read = lambda item: {int(k[0] if isinstance(k, (tuple, list)) else k): float(v) for k, v in chain.s.query_map(getattr(store, item), [], block=block)}
    paid = {k: v / 1e9 for k, v in read("SubnetAlphaOutEmission").items() if v > 0 and k > 0}
    tao, alpha, born = read("SubnetTAO"), read("SubnetAlphaIn"), read("NetworkRegisteredAt")
    price = {k: tao[k] / alpha[k] for k in paid if alpha.get(k)}
    young = [p for k, p in price.items() if block - born[k] < YOUNG * BLOCKS_A_DAY]
    pool = at([v for v in paid.values()], 0.5) * BLOCKS_A_DAY * MINERS
    middle, cheap = at(price.values(), 0.5), at(price.values(), 0.25)
    print(f"Block {block}: {len(paid)} subnets get emission. The miners of one share {pool:,.0f} tokens a day. A token costs {middle:.4f} TAO in the middle,\n"
          f"{cheap:.4f} at the end of the cheapest quarter, {at(price.values(), 0.75):.4f} at the start of the dearest one. The {len(young)} subnets younger than "
          f"{YOUNG} days: {at(young, 0.5):.4f} in the middle.\n")
    row = lambda name, values, form: print(f"| {name} | " + " | ".join(format(v, form) for v in values) + " |")
    row("The step: less sea by", STEPS, ".0%")
    print("|---|" + "--:|" * len(STEPS))
    row("The first 30 days, in days of the whole pool", [pool_days(x, 30) for x in STEPS], ".1f")
    row("All in all, in days of the whole pool", [pool_days(x) for x in STEPS], ".1f")
    row("All in all, in TAO, at the middle price", [pool_days(x) * pool * middle for x in STEPS], ",.0f")
    row("All in all, in TAO, at the cheaper price", [pool_days(x) * pool * cheap for x in STEPS], ",.0f")


if __name__ == "__main__":
    main()
