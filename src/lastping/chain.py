"""The only file that talks to Bittensor (library version 11).

Reads need no key. Everything that signs takes a wallet and returns what the chain answered.
"""

import json
import time

from .config import LOCK_CHANNEL
from .locks import fetch, lock_text


class ChainError(RuntimeError):
    pass


def open_wallet(name, hotkey, path=None):
    import bittensor as bt

    return bt.Wallet(name=name, hotkey=hotkey, **({"path": str(path)} if path else {}))


def _text(fields):
    """The plain text of a record, or None. Strangers also write hashes, flags and sealed data there."""
    kind, value = next(iter(fields[0].items()), ("", None)) if fields and isinstance(fields[0], dict) else ("", None)
    if "Raw" not in kind or not isinstance(value, str):
        return None
    try:
        return bytes.fromhex(value[2:]).decode() if value.startswith("0x") else value
    except ValueError:
        return None


class Chain:
    fetch = staticmethod(fetch)

    def __init__(self, network, netuid=None, wallet=None, log=print):
        import bittensor as bt

        self.bt, self.s = bt, bt.Subtensor(network)
        self.netuid, self.wallet, self.log = netuid, wallet, log

    # --- reading ------------------------------------------------------------------------
    def _state(self, name, *key, pallet="SubtensorModule"):
        item = getattr(getattr(self.bt.storage, pallet), name)
        return self.s.query(item, [self.netuid, *key])

    def alpha(self, hotkey):
        """Everything a hotkey has earned and holds in this subnet."""
        v = self.s.query(self.bt.storage.SubtensorModule.TotalHotkeyAlpha, [hotkey, self.netuid])
        return float(getattr(v, "rao", v)) / 1e9

    def _channel(self, channel):
        """(hotkey, text, block) of every hotkey that wrote plain text to a channel, as of the last final block."""
        item = self.bt.storage.Commitments.ChannelCommitmentOf
        for (hotkey, number), v in self.s.query_map(item, [self.netuid], block=self.s.finalized_block):
            text = _text(v["info"]["fields"]) if number == channel else None
            if text is not None:
                yield str(hotkey), text, int(v["block"])

    def locks(self, seen=()):
        """New locks with the time of their block and their place in it."""
        found = []
        for hotkey, text, block in self._channel(LOCK_CHANNEL):
            if (hotkey, block) in seen:
                continue
            info = self.s.block_info(block)
            if info is None:
                self.log(f"block {block} with a lock of {hotkey[:8]} cannot be read now, the next start tries again")
                continue
            place = [i for i, x in enumerate(info.extrinsics) if hotkey in json.dumps(x, default=str)]
            found.append({"hotkey": hotkey, "text": text, "block": block, "index": min(place, default=9999),
                          "block_hash": str(info.hash), "locked_at": info.timestamp.timestamp()})
        return found

    def witness(self, night, value, hotkey, extrinsic):
        """When a validator wrote the fingerprint of a night. None if that transaction says something else."""
        block, place = map(int, extrinsic.split("-"))
        info = self.s.block_info(block)
        if info is None or place >= len(info.extrinsics):
            return None
        x = json.dumps(info.extrinsics[place], default=str)
        text = f"lastping1:{night}:{value}"
        return info.timestamp if hotkey in x and (text in x or text.encode().hex() in x) else None

    def uids(self):
        return {str(h): i for i, h in enumerate(self.s.subnets.metagraph(self.netuid).hotkeys)}

    def owner_uid(self):
        return self.uids()[str(self._state("SubnetOwnerHotkey"))]

    def weights(self):
        """{validator uid: {uid: share}} as the chain has them now."""
        out = {}
        for uid, row in dict(self.s.weights.weights(netuid=self.netuid)).items():
            total = sum(row.values()) or 1
            out[int(uid)] = {int(u): w / total for u, w in row.items()}
        return out

    # --- writing ------------------------------------------------------------------------
    def send(self, what, intent, wallet=None, tries=3, how=None):
        """Sign and send. Tries again when the network drops a transaction."""
        for attempt in range(tries):
            try:
                r = (how or self.s.execute)(intent, wallet or self.wallet)
            except Exception as e:
                r, why = None, f"{type(e).__name__}: {e}"
            else:
                if r.success:
                    return {"ok": True, "block_hash": r.block_hash, "extrinsic": r.extrinsic_id}
                why = str(r.message)
            self.log(f"{what}: {why[:200]}")
            if attempt + 1 < tries:
                time.sleep(13)
        return {"ok": False, "note": why[:200]}

    def lock(self, wallet, file_sha256, url):
        text = lock_text(wallet.hotkey.ss58_address, file_sha256, url)
        return self.send("lock", self.bt.SetChannelCommitment(netuid=self.netuid, mechid=0, channel=LOCK_CHANNEL, data=text), wallet)

    def publish_fingerprint(self, night, value):
        """Signed by the hotkey and free, so the validator's machine never needs the coldkey."""
        text = f"lastping1:{night}:{value}".encode()
        call = self.bt.calls.Commitments.set_commitment(netuid=self.netuid, info={"fields": [[{f"Raw{len(text)}": text}]]})
        sent = self.send("fingerprint", call, how=lambda c, w: self.s.submit_call(c, w, signer="hotkey"))
        return {**sent, "hotkey": self.wallet.hotkey.ss58_address}

    def set_weights(self, weights):
        return self.send("weights", self.bt.SetWeights(netuid=self.netuid, weights={int(k): float(v) for k, v in weights.items()}))

    def join(self, wallet):
        return self.send("register", self.bt.BurnedRegister(netuid=self.netuid), wallet)

    def open_subnet(self, wallet, validator=None):
        """Create a subnet and return its number. Costs TAO: see `subnet_price`.

        `validator` is the address of the hotkey that will do the nightly work, by default the one of the wallet."""
        before = {x.netuid for x in self.s.subnets.all()}
        done = self.send("open subnet", self.bt.RegisterSubnet(hotkey_ss58=validator), wallet, tries=1)
        if not done["ok"]:
            raise ChainError(done["note"])
        new, me = {x.netuid for x in self.s.subnets.all()} - before, wallet.coldkeypub.ss58_address
        ours = [n for n in new if str(self.s.query(self.bt.storage.SubtensorModule.SubnetOwner, [n])) == me]
        if not ours:                                                    # others open subnets at the same time
            raise ChainError("the transaction went through but the new subnet was not found, look with: btcli subnets list")
        self.netuid = ours[0]
        return self.netuid

    def subnet_price(self):
        return self.s.subnets.subnet_registration_cost()

    def setup_subnet(self, wallet, settings, identity=None, split=None):
        """Start emissions, publish the name and set the rules that differ from the chain's defaults.

        `split` says which part of the emission goes where: burn, recycle, owner, validator, miner."""
        done = {"start": self.send("start", self.bt.StartCall(netuid=self.netuid), wallet)}
        if identity:
            done["name"] = self.send("name", self.bt.SetSubnetIdentity(netuid=self.netuid, **identity), wallet)
        for name, value in settings.items():
            done[name] = self.send(name, self.bt.SetHyperparameter(netuid=self.netuid, name=name, value=value), wallet)
        if split:
            parts = self.bt.SetSubnetEmissionWeights(netuid=self.netuid, slots=list(split), values=list(split.values()))
            done["split"] = self.send("split", parts, wallet)
        return done

    def split(self):
        """The parts of the emission as the chain holds them, None if they were never changed."""
        v = self._state("SubnetEmissionWeights")
        return v and {k: int(x) / (2 ** 64 - 1) for k, x in zip(("burn", "recycle", "owner", "validator", "miner"), v)}
