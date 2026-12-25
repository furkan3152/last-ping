"""Open the subnet and give it its name and rules. The owner runs this once.

    python tools/open_subnet.py --wallet owner --validator 5...

The address after --validator is the one that the validator's machine prints when it starts (see deploy/README.md).
The tool shows the price first and asks. Afterwards write the number it prints into src/lastping/config.py.
The rules can be sent again at any time with --netuid, for example after a network error.
"""

import argparse

from lastping.chain import Chain, open_wallet
from lastping.config import NETWORK

RULES = {
    "immunity_period": 65535,                    # 9.1 days, the longest there is: an exam takes 8 days without income
    "commit_reveal_weights_enabled": False,      # everybody can work out the weights from the public record anyway
}
SPLIT = {"burn": 0.18, "recycle": 0.0, "owner": 0.0, "validator": 0.41, "miner": 0.41}   # no progress, no pay: also for the owner
NAME = {
    "subnet_name": "Last Ping", "github_repo": "https://github.com/furkan3152/last-ping",
    "subnet_url": "https://lastping.org/", "logo_url": "https://lastping.org/icon.svg",
    "description": "Maps where a silent drifting object is now. Examined every night on more than a thousand real buoys.",
}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--network", default=NETWORK)
    a.add_argument("--netuid", type=int, help="the subnet is open already, only send the name and the rules")
    a.add_argument("--wallet", required=True)
    a.add_argument("--validator", help="address of the validator's hotkey, needed to open")
    a.add_argument("--wallet-path")
    a.add_argument("--yes", action="store_true", help="do not ask")
    a = a.parse_args()
    wallet = open_wallet(a.wallet, "default", a.wallet_path)
    chain = Chain(a.network, a.netuid, wallet)
    if a.netuid is None:
        if not a.validator:
            raise SystemExit("--validator is missing")
        print(f"network {a.network}, owner {wallet.coldkeypub.ss58_address}, validator {a.validator}, price {chain.subnet_price()}")
        if not a.yes and input("Open the subnet for this price? Type yes: ") != "yes":
            return
        print("opened subnet", chain.open_subnet(wallet, a.validator))
    for step, done in chain.setup_subnet(wallet, RULES, NAME, SPLIT).items():
        print(f"{step}: {'done' if done['ok'] else done['note']}")


if __name__ == "__main__":
    main()
