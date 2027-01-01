"""The only file that talks to Bittensor (library version 11).

Reads need no key. Everything that signs takes a wallet and returns what the chain answered.
"""

import json
import time

from .config import LOCK_CHANNEL, LOCK_PREFIX, MAX_LOCK_BYTES, SAY_CHANNEL, SAY_PREFIX
from .locks import fetch, lock_text, mark


class ChainError(RuntimeError):
    pass


class TooEarly(ChainError):
    """Somebody asks what will stand on the chain at a moment that is still to come."""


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

    @property
    def hotkey(self):
        """The address of the validator that signs here."""
        return self.wallet.hotkey.ss58_address

    # --- reading ------------------------------------------------------------------------
    def _state(self, name, *key, pallet="SubtensorModule"):
        item = getattr(getattr(self.bt.storage, pallet), name)
        return self.s.query(item, [self.netuid, *key])

    def alpha(self, hotkey):
        """Everything a hotkey has earned and holds in this subnet."""
        v = self.s.query(self.bt.storage.SubtensorModule.TotalHotkeyAlpha, [hotkey, self.netuid])
        return float(getattr(v, "rao", v)) / 1e9

    def last_block_before(self, moment):
        """The number of the last block before a moment. Every validator finds the same one, whenever it looks. 0 if there was none."""
        when = lambda n: self.s.timestamp(block=n)
        high = low = self.s.finalized_block
        if when(high) < moment:
            raise TooEarly(f"the chain has not reached {moment:%Y-%m-%d %H:%M} UTC yet")
        while low > 1 and (late := when(low)) >= moment:
            high, low = low, max(1, low - int((late - moment).total_seconds() / self.s.block_time()) - 1)
        if low == 1 and when(1) >= moment:
            return 0
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if when(middle) < moment else (low, middle)
        return low

    def _channel(self, channel, at):
        """(hotkey, text, block) of every hotkey whose plain text stood in a channel after block `at`."""
        item = self.bt.storage.Commitments.ChannelCommitmentOf
        for (hotkey, number), v in self.s.query_map(item, [self.netuid], block=at):
            text = _text(v["info"]["fields"]) if number == channel else None
            if text is not None:
                yield str(hotkey), text, int(v["block"])

    def locks(self, until, seen=()):
        """The locks that stood on the chain at the end of the last block before `until`, with the time of their own block and their place in it.

        The chain keeps only the newest lock of a hotkey, so what is there now may depend on when one looks. This does not."""
        at, found = self.last_block_before(until), []
        for hotkey, text, block in self._channel(LOCK_CHANNEL, at) if at else ():
            if (hotkey, block) in seen or not text.startswith(LOCK_PREFIX + ":"):
                continue
            info = self.s.block_info(block)
            if info is None:
                raise ChainError(f"block {block} with a lock of {hotkey[:8]} cannot be read now")
            place = [i for i, x in enumerate(info.extrinsics) if hotkey in json.dumps(x, default=str)]
            found.append({"hotkey": hotkey, "text": text, "block": block, "index": min(place, default=9999),
                          "block_hash": str(info.hash), "locked_at": info.timestamp.timestamp()})
        return found

    def newest_lock(self, hotkey):
        """(block, time) of the one lock that the chain holds for a hotkey now, or None."""
        block = next((b for name, text, b in self._channel(LOCK_CHANNEL, None) if name == hotkey and text.startswith(LOCK_PREFIX + ":")), None)
        return block and (block, self.s.timestamp(block=block))

    def fingerprint(self, hotkey, before=None, block=None):
        """What a validator had written about its latest night: now, after a block, or at the end of the last block before a moment."""
        at = self.last_block_before(before) if before else block
        v = at != 0 and self.s.query(self.bt.storage.Commitments.CommitmentOf, [self.netuid, hotkey], block=at)
        return _text(v["info"]["fields"]) if v else None

    def opened(self):
        """The block in which this subnet was opened."""
        return int(self._state("NetworkRegisteredAt"))

    def uids(self, block=None):
        """{hotkey: number} of everybody in the subnet, now or after a block."""
        return {str(hotkey): int(uid) for uid, hotkey in self.s.query_map(self.bt.storage.SubtensorModule.Keys, [self.netuid], block=block)}

    def owner_uid(self, block=None):
        return self.uids(block)[str(self.s.query(self.bt.storage.SubtensorModule.SubnetOwnerHotkey, [self.netuid], block=block))]

    def weights(self, block=None):
        """{validator uid: {uid: share}} as the chain has them, now or after a block."""
        out = {}
        for uid, row in self.s.query_map(self.bt.storage.SubtensorModule.Weights, [self.netuid], block=block):
            total = sum(w for _, w in row) or 1
            out[int(uid)] = {int(u): w / total for u, w in row}
        return out

    def block(self):
        """The number of the newest block."""
        return int(self.s.block)

    def voices(self, block=None):
        """{uid: (stake as the chain counts it for the votes, trust between 0 and 1, block of the last vote)} of everybody, now or after a block."""
        trust, last = [self.s.query(getattr(self.bt.storage.SubtensorModule, name), [self.netuid], block=block) for name in ("ValidatorTrust", "LastUpdate")]
        members = self.s.subnets.metagraph(self.netuid, block, commitments=False).neurons
        return {n.uid: (n.total_stake.rao / 1e9, int(trust[n.uid]) / 65535, int(last[n.uid])) for n in members}

    def time_of(self, block):
        return self.s.timestamp(block=block)

    def last_vote(self, hotkey, block=None):
        """(block, time) of the last weights that one validator had sent, now or after a block. A hotkey that was not there had sent none."""
        uid = self.uids(block).get(hotkey)
        last = 0 if uid is None else int(self.s.query(self.bt.storage.SubtensorModule.LastUpdate, [self.netuid], block=block)[uid])
        return last, self.s.timestamp(block=last) if last else None

    # --- writing ------------------------------------------------------------------------
    def send(self, what, intent, wallet=None, tries=3, how=None):
        """Sign and send. Tries again when the network drops a transaction, and waits for the last two minutes of an epoch to pass,
        in which an owner may change nothing."""
        waits = 0
        while tries:
            try:
                r = (how or self.s.execute)(intent, wallet or self.wallet)
            except Exception as e:
                r, why = None, f"{type(e).__name__}: {e}"
            else:
                if r.success:
                    return {"ok": True, "block_hash": r.block_hash, "extrinsic": r.extrinsic_id}
                why = str(r.message)
                if "is already set" in why:                             # a subnet starts only once, the rules can be sent again
                    return {"ok": True, "note": why}
            if "protected weights window" in why and waits < 12:
                waits += 1
            else:
                tries -= 1
            self.log(f"{what}: {why[:200].rstrip('.')}{', trying again' * bool(tries)}")
            if tries:
                time.sleep(13)
        return {"ok": False, "note": why[:200]}

    def lock(self, wallet, file_sha256, url):
        text = lock_text(wallet.hotkey.ss58_address, file_sha256, url)
        return self.send("lock", self.bt.SetChannelCommitment(netuid=self.netuid, mechid=0, channel=LOCK_CHANNEL, data=text), wallet)

    def say(self, wallet, words):
        """What a miner tells everybody, signed like a lock. It touches no lock, and a newer message takes the place of the older one."""
        text = SAY_PREFIX + words.strip()
        long = len(text.encode()) - MAX_LOCK_BYTES
        if text == SAY_PREFIX or long > 0:
            raise ValueError("there is nothing to say" if long <= 0 else f"this is {long} bytes too long for the chain")
        return self.send("message", self.bt.SetChannelCommitment(netuid=self.netuid, mechid=0, channel=SAY_CHANNEL, data=text), wallet)

    def said(self):
        """(hotkey, words, block) of everybody who has told something, the newest first."""
        found = [(h, text[len(SAY_PREFIX):], b) for h, text, b in self._channel(SAY_CHANNEL, None) if text.startswith(SAY_PREFIX)]
        return sorted(found, key=lambda x: -x[2])

    def publish_fingerprint(self, night, value):
        """Signed by the hotkey and free, so the validator's machine never needs the coldkey. The answer says when the block came that holds it."""
        text = mark(night, self.hotkey, value).encode()
        call = self.bt.calls.Commitments.set_commitment(netuid=self.netuid, info={"fields": [[{f"Raw{len(text)}": text}]]})
        sent = self.send("fingerprint", call, how=lambda c, w: self.s.submit_call(c, w, signer="hotkey"))
        if sent["ok"]:
            sent["at"] = self.s.timestamp(block=int(sent["extrinsic"].split("-")[0])).isoformat()
        return {**sent, "hotkey": self.hotkey}

    def set_weights(self, weights):
        sent = self.send("weights", self.bt.SetWeights(netuid=self.netuid, weights={int(k): float(v) for k, v in weights.items()}))
        return {**sent, "hotkey": self.hotkey}

    def purse(self, wallet):
        """(free TAO of a wallet, what a place in this subnet costs now)."""
        return self.s.query(self.bt.storage.System.Account, [wallet.coldkeypub.ss58_address])["data"]["free"] / 1e9, int(self._state("Burn")) / 1e9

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
