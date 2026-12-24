"""Three validators and eight miners on a private Bittensor chain, paid from the scores of the rehearsal.

    docker run --rm -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
    python tools/private_chain.py

Every validator works out the shares for itself. Two of them are honest: the first reads the public record, the second may have one of
its own (--second, see tools/rehearsal.py --joins), with its own questions, truths and scores. The third one lies: it gives all its
weight to one of the cheats. The table shows what the chain made of the three votes. The keys are made for this run and are worth
nothing, the code that joins, votes and burns is the code of the live subnet.

    python tools/private_chain.py --show 7 --network test        # the same table for a subnet that is live
"""

import argparse
import pathlib
import runpy
import time

from lastping.chain import Chain
from lastping.config import RECORD_URL
from lastping.record import open_record
from lastping.validator import standing, to_weights

URL, LIE = "ws://127.0.0.1:9944", "bluff"


class Wallet:
    """Keys that exist only in memory."""

    def __init__(self, name):
        from bittensor.keyfiles import Keypair

        self.name, self.hotkey_str = name, "default"
        self.coldkey = self.coldkeypub = Keypair.create_from_uri(f"//{name}")
        self.hotkey = self.hotkeypub = Keypair.create_from_uri(f"//{name}//hot")


def table(chain, names):
    """What the chain says about everybody: as a validator, as a miner, and what was paid out in the last epoch."""
    m = chain.s.subnets.metagraph(chain.netuid)
    owner, held, voters = chain.owner_uid(), [n.total_stake.rao for n in m.neurons], chain.weights()
    lines = [f"Block {m.block}, one epoch every {m.tempo} blocks. UID {owner} is the owner: the miners' part it receives is burned.\n",
             "| UID | who | stake | trust in its vote | miners' part |", "|--:|---|--:|--:|--:|"]
    trust = chain._state("ValidatorTrust")
    for n in m.neurons:
        votes = n.uid in voters
        lines.append(f"| {n.uid} | {names.get(n.hotkey, n.hotkey)} | {f'{held[n.uid] / sum(held):.0%}' if votes else ''} | "
                     f"{f'{int(trust[n.uid]) / 65535:.2f}' if votes else ''} | {n.incentive:.1%} |")
    return "\n".join(lines)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", default=RECORD_URL + "/rehearsal", help="folder or web address")
    a.add_argument("--second", metavar="RECORD", help="what the second validator worked out from its own downloads")
    a.add_argument("--network", default=URL)
    a.add_argument("--show", type=int, metavar="NETUID", help="only print the table of this subnet")
    a = a.parse_args()
    if a.show is not None:
        print(table(Chain(a.network, a.show), {}))
        return
    if not a.network.startswith("ws://127.0.0.1"):
        raise SystemExit("this tool spends test coins of a private chain, it never writes to another one")
    record = open_record(a.record)
    records = record, open_record(a.second) if a.second else record
    tool, tag = runpy.run_path(str(pathlib.Path(__file__).with_name("open_subnet.py"))), str(int(time.time()))
    rich, owner, second, liar = Wallet("Alice"), *[Wallet(n + tag) for n in ("owner", "second", "liar")]
    files = [e for e in record.entries() if e.get("url")]
    miners = {e["hotkey"]: Wallet(f"{e['hotkey']}{tag}") for e in files}
    chain = Chain(a.network, wallet=owner)
    calls = chain.bt.calls                                              # epochs are too short here to leave an owner window
    chain.s.submit_call(calls.Sudo.sudo(call=chain.s.compose(calls.AdminUtils.sudo_set_admin_freeze_window(0))), rich)
    price = float(getattr(chain.subnet_price(), "tao", 0) or 0)
    for w, tao in ((owner, price + 100), (second, 20), (liar, 20), *((w, 20) for w in miners.values())):
        assert chain.send("fund", chain.bt.Transfer(dest_ss58=w.coldkey.ss58_address, amount_tao=tao), rich)["ok"]
    netuid = chain.open_subnet(owner, owner.hotkey.ss58_address)
    done = chain.setup_subnet(owner, tool["RULES"], tool["NAME"], tool["SPLIT"])
    assert all(d["ok"] for d in done.values()), done
    for w in (second, liar, *miners.values()):
        assert chain.join(w)["ok"]
    alpha, third = lambda w: chain.alpha(w.hotkey.ss58_address), chain.alpha(owner.hotkey.ss58_address) / 3
    for w in (second, liar):                                             # the owner starts with all the stake, now each holds a third
        move = chain.bt.MoveStake(origin_hotkey_ss58=owner.hotkey.ss58_address, dest_hotkey_ss58=w.hotkey.ss58_address, origin_netuid=netuid,
                                  dest_netuid=netuid, amount_alpha=third)
        assert chain.send("share the stake", move, owner)["ok"]
    print({w.name: round(alpha(w), 1) for w in (owner, second, liar)})
    print(f"subnet {netuid}: 3 validators and {len(miners)} miners", flush=True)

    uids, names = chain.uids(), {owner.hotkey.ss58_address: "validator 1, owner", second.hotkey.ss58_address: "validator 2",
                                 liar.hotkey.ss58_address: f"validator 3, lies for \"{LIE}\""}
    labels = record.read("labels.json", {})
    names |= {w.hotkey.ss58_address: f"miner, {labels.get(k, {}).get('name', k)}{' (cheat)' if labels.get(k, {}).get('cheat') else ''}" for k, w in miners.items()}
    hotkeys = {e["key"]: miners[e["hotkey"]].hotkey.ss58_address for e in files}
    for w, own in zip((owner, second), records):
        weights, lost = to_weights(standing(own)["shares"], hotkeys, uids, chain.owner_uid())      # each one on its own, from its scores
        assert not lost and Chain(a.network, netuid, w).set_weights(weights)["ok"]
    assert Chain(a.network, netuid, liar).set_weights({uids[miners[LIE].hotkey.ss58_address]: 1.0})["ok"]
    start = chain.s.subnets.metagraph(netuid)
    for _ in range(120):
        time.sleep(1)
        m = chain.s.subnets.metagraph(netuid)
        if m.block > start.block + 2 * m.tempo + 2 and sum(n.incentive for n in m.neurons) > 0.9:
            break
    print(table(chain, names))


if __name__ == "__main__":
    main()
