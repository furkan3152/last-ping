"""Four validators and eight miners on a private Bittensor chain, paid from the scores of the rehearsal.

    docker run --rm -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
    python tools/private_chain.py

Two validators are honest and work out the shares for themselves: the first from the public record, the second from one of its own if it
has one (--second, see tools/rehearsal.py --joins), with its own questions, truths and scores. The third is lazy: it copies the vote and
the fingerprint of the first. The fourth lies: it gives all its weight to one of the cheats. The table shows what the chain made of the
votes, and whose fingerprint is worth something: each one is sealed to a hotkey, as a lock is. The keys are made for this run and are worth
nothing, the code that joins, votes and burns is the code of the live subnet.

    python tools/private_chain.py --show 7 --network test        # the same table for a subnet that is live
"""

import argparse
import pathlib
import runpy
import time

from lastping.chain import Chain
from lastping.config import LOCK_PREFIX, RECORD_URL
from lastping.locks import seal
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


def table(chain, names, *records):
    """What the chain says about everybody: as a validator, as a miner, and what was paid out in the last epoch."""
    m = chain.s.subnets.metagraph(chain.netuid)
    owner, held, voters = chain.owner_uid(), [n.total_stake.rao for n in m.neurons], chain.weights()
    rows = [("UID", "who", "stake", "trust", "its fingerprint of a night", "miners' part")]
    trust, marks = chain._state("ValidatorTrust"), {n.uid: chain.fingerprint(n.hotkey) or "" for n in m.neurons if n.uid in voters}

    def work(uid, hotkey):
        if not marks[uid].startswith(LOCK_PREFIX + ":"):
            return "none"
        _, night, words = marks[uid].split(":")
        for record, whose in zip(records, ("this", "its own")):
            if words == seal(hotkey, (record.night(night) or {}).get("fingerprint")):
                return f"{night}, the answers of {whose} record"
        first = min(u for u, x in marks.items() if x == marks[uid])
        return f"{night}, " + (f"copied from UID {first}, worthless under this key" if first != uid else "answers that are not in this record")

    for n in m.neurons:
        votes = n.uid in voters
        rows.append((str(n.uid), names.get(n.hotkey, n.hotkey), f"{held[n.uid] / sum(held):.0%}" if votes else "",
                     f"{int(trust[n.uid]) / 65535:.2f}" if votes else "", work(n.uid, n.hotkey) if votes else "", f"{n.incentive:.1%}"))
    wide, left = [max(map(len, column)) for column in zip(*rows)], (1, 4)
    line = lambda cells: "| " + " | ".join(c.ljust(w) if i in left else c.rjust(w) for i, (c, w) in enumerate(zip(cells, wide))) + " |"
    rule = "|" + "|".join("-" * (w + 2) if i in left else "-" * (w + 1) + ":" for i, w in enumerate(wide)) + "|"
    return "\n".join([f"Block {m.block}, one epoch every {m.tempo} blocks. UID {owner} is the owner: the miners' part it receives is burned.", "",
                      line(rows[0]), rule, *map(line, rows[1:])])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--record", help="folder or web address, by default the public rehearsal, and with --show the public record")
    a.add_argument("--second", metavar="RECORD", help="what the second validator worked out from its own downloads")
    a.add_argument("--network", default=URL)
    a.add_argument("--show", type=int, metavar="NETUID", help="only print the table of this subnet")
    a = a.parse_args()
    if a.show is not None:
        print(table(Chain(a.network, a.show), {}, open_record(a.record or RECORD_URL), *([open_record(a.second)] if a.second else [])))
        return
    if not a.network.startswith("ws://127.0.0.1"):
        raise SystemExit("this tool spends test coins of a private chain, it never writes to another one")
    record = open_record(a.record or RECORD_URL + "/rehearsal")
    records = record, open_record(a.second) if a.second else record
    tool, tag = runpy.run_path(str(pathlib.Path(__file__).with_name("open_subnet.py"))), str(int(time.time()))
    rich, owner, second, lazy, liar = Wallet("Alice"), *[Wallet(n + tag) for n in ("owner", "second", "lazy", "liar")]
    files = [e for e in record.entries() if e.get("url")]
    miners = {e["hotkey"]: Wallet(f"{e['hotkey']}{tag}") for e in files}
    chain = Chain(a.network, wallet=owner)
    calls = chain.bt.calls                                              # epochs are too short here to leave an owner window
    chain.s.submit_call(calls.Sudo.sudo(call=chain.s.compose(calls.AdminUtils.sudo_set_admin_freeze_window(0))), rich)
    price = float(getattr(chain.subnet_price(), "tao", 0) or 0)
    for w, tao in ((owner, price + 100), *((w, 20) for w in (second, lazy, liar, *miners.values()))):
        assert chain.send("fund", chain.bt.Transfer(dest_ss58=w.coldkey.ss58_address, amount_tao=tao), rich)["ok"]
    netuid = chain.open_subnet(owner, owner.hotkey.ss58_address)
    done = chain.setup_subnet(owner, tool["RULES"], tool["NAME"], tool["SPLIT"])
    assert all(d["ok"] for d in done.values()), done
    for w in (second, lazy, liar, *miners.values()):
        assert chain.join(w)["ok"]
    part = chain.alpha(owner.hotkey.ss58_address) / 4
    for w in (second, lazy, liar):                                       # the owner starts with all the stake, now each holds a quarter
        move = chain.bt.MoveStake(origin_hotkey_ss58=owner.hotkey.ss58_address, dest_hotkey_ss58=w.hotkey.ss58_address, origin_netuid=netuid,
                                  dest_netuid=netuid, amount_alpha=part)
        assert chain.send("share the stake", move, owner)["ok"]
    print(f"subnet {netuid}: 4 validators and {len(miners)} miners", flush=True)

    labels = record.read("labels.json", {})
    uids, names = chain.uids(), {owner.hotkey.ss58_address: "validator 1, owner", second.hotkey.ss58_address: "validator 2" + ", own downloads" * bool(a.second),
                                 lazy.hotkey.ss58_address: "validator 3, copies validator 1",
                                 liar.hotkey.ss58_address: f"validator 4, lies for \"{labels.get(LIE, {}).get('name', LIE)}\""}
    names |= {w.hotkey.ss58_address: f"miner, {labels.get(k, {}).get('name', k)}{' (cheat)' if labels.get(k, {}).get('cheat') else ''}" for k, w in miners.items()}
    hotkeys = {e["key"]: miners[e["hotkey"]].hotkey.ss58_address for e in files}
    for w, own in zip((owner, second), records):
        weights, lost = to_weights(standing(own)["shares"], hotkeys, uids, chain.owner_uid())      # each one on its own, from its scores
        night, me = own.nights()[-1], Chain(a.network, netuid, w)
        assert not lost and me.publish_fingerprint(night, own.night(night)["fingerprint"])["ok"] and me.set_weights(weights)["ok"]
    seen, me = chain.weights()[uids[owner.hotkey.ss58_address]], Chain(a.network, netuid, lazy)
    text = chain.fingerprint(owner.hotkey.ss58_address).encode()                                # word for word, as anybody can read it there
    copy = calls.Commitments.set_commitment(netuid=netuid, info={"fields": [[{f"Raw{len(text)}": text}]]})
    assert me.send("copy", copy, how=lambda c, w: me.s.submit_call(c, w, signer="hotkey"))["ok"] and me.set_weights(seen)["ok"]
    assert Chain(a.network, netuid, liar).set_weights({uids[miners[LIE].hotkey.ss58_address]: 1.0})["ok"]
    start = chain.s.subnets.metagraph(netuid)
    for _ in range(120):
        time.sleep(1)
        m = chain.s.subnets.metagraph(netuid)
        if m.block > start.block + 2 * m.tempo + 2 and sum(n.incentive for n in m.neurons) > 0.9:
            break
    print(table(chain, names, *records))


if __name__ == "__main__":
    main()
