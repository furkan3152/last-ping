"""A full cycle on a private chain. Start one first:

docker run --rm -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
pytest -m localnet
"""

import datetime as dt
import hashlib
import pathlib
import runpy
import time

import pytest

pytestmark = pytest.mark.localnet
URL = "ws://127.0.0.1:9944"


class Wallet:
    """Keys that exist only in memory, from the public development phrases of the test node."""

    def __init__(self, name):
        from bittensor.keyfiles import Keypair

        self.name, self.hotkey_str = name, "default"
        self.coldkey = self.coldkeypub = Keypair.create_from_uri(f"//{name}")
        self.hotkey = self.hotkeypub = Keypair.create_from_uri(f"//{name}//hot")


def on_disk(bt, hotkey, path):
    """A wallet as it lies on the validator's machine: the small key and nothing else."""
    wallet = bt.Wallet(name="validator", hotkey="default", path=str(path))
    wallet.hotkey_file.set_keypair(hotkey, encrypt=False)
    return wallet


def test_open_lock_pay_and_burn(tmp_path):
    from lastping.chain import Chain, TooEarly
    from lastping.locks import fits, parse, seal

    tool = runpy.run_path(str(pathlib.Path(__file__).parents[1] / "tools" / "open_subnet.py"))
    RULES, NAME, SPLIT = tool["RULES"], tool["NAME"], tool["SPLIT"]

    tag = str(int(time.time()))
    rich, owner, server, alice, copycat, stranger = Wallet("Alice"), *[Wallet(n + tag) for n in ("owner", "server", "alice", "copycat", "stranger")]
    chain = Chain(URL, wallet=owner)
    calls = chain.bt.calls                                              # epochs are too short here to leave an owner window
    chain.s.submit_call(calls.Sudo.sudo(call=chain.s.compose(calls.AdminUtils.sudo_set_admin_freeze_window(0))), rich)
    price = float(getattr(chain.subnet_price(), "tao", 0) or 0)          # doubles with every new subnet
    for w, tao in ((owner, price + 100), (alice, 20), (copycat, 20), (stranger, 20)):
        assert chain.send("fund", chain.bt.Transfer(dest_ss58=w.coldkey.ss58_address, amount_tao=tao), rich)["ok"]
    chain.open_subnet(owner, server.hotkey.ss58_address)
    assert chain.split() is None or chain.split()["owner"] == pytest.approx(0.18, abs=0.001)
    done = chain.setup_subnet(owner, RULES, NAME, SPLIT)
    assert all(d["ok"] for d in done.values()), done
    assert chain.split() == pytest.approx({"burn": 0.18, "recycle": 0, "owner": 0, "validator": 0.41, "miner": 0.41}, abs=0.001)
    for w in (alice, copycat):
        assert chain.join(w)["ok"]
    body = b"a model"
    sha = hashlib.sha256(body).hexdigest()
    assert chain.lock(alice, sha, "https://example.org/alice.onnx")["ok"]

    def now():
        """A moment that the chain has reached."""
        moment = dt.datetime.now(dt.timezone.utc)
        while chain.s.timestamp(block=chain.s.finalized_block) < moment:
            time.sleep(0.5)
        return moment

    lock, = chain.locks(now())
    assert lock["hotkey"] == alice.hotkey.ss58_address and fits(parse(lock["text"]), lock["hotkey"], body)
    assert abs(lock["locked_at"] - time.time()) < 120 and 0 < lock["index"] < 50
    assert chain.locks(now(), {(lock["hotkey"], lock["block"])}) == []
    assert not chain.lock(stranger, sha, "https://example.org/alice.onnx")["ok"]            # nobody can lock without a place in the subnet
    assert chain.locks(now()) == [lock]
    midnight = now()                                                    # what stands there at midnight counts, whenever one looks
    assert chain.lock(alice, "ef" * 32, "https://example.org/second.onnx")["ok"]
    assert chain.locks(now())[0]["text"].endswith("second.onnx")
    assert chain.locks(midnight) == [lock]

    chain.wallet = on_disk(chain.bt, server.hotkey, tmp_path)
    sent = chain.publish_fingerprint("2027-01-01", "ab" * 32)
    assert sent["ok"] and sent["hotkey"] == server.hotkey.ss58_address
    assert chain.fingerprint(sent["hotkey"], now()) == f"lastping1:2027-01-01:{seal(sent['hotkey'], 'ab' * 32)}"
    assert chain.fingerprint(sent["hotkey"]) == chain.fingerprint(sent["hotkey"], now())
    with pytest.raises(TooEarly):
        chain.fingerprint(sent["hotkey"], now() + dt.timedelta(days=1))
    assert chain.fingerprint(sent["hotkey"], midnight) is None and chain.fingerprint(alice.hotkey.ss58_address, now()) is None

    uids = chain.uids()
    a, c, o = uids[alice.hotkey.ss58_address], uids[copycat.hotkey.ss58_address], chain.owner_uid()
    paid = chain.set_weights({a: 0.25, o: 0.75})
    assert paid["ok"]
    seen = chain.weights()[o]
    assert seen[a] == pytest.approx(0.25, abs=0.001) and seen[o] == pytest.approx(0.75, abs=0.001) and c not in seen
    block = int(paid["extrinsic"].split("-")[0])
    last, moment = chain.last_vote(server.hotkey.ss58_address)
    assert last == block and abs(moment.timestamp() - time.time()) < 120
    assert chain.last_vote(server.hotkey.ss58_address, block + 1)[0] == block > chain.last_vote(server.hotkey.ss58_address, block - 1)[0]
    assert chain.weights(block)[chain.uids(block)[server.hotkey.ss58_address]] == seen                        # as `lastping verify --chain` reads it
    alpha = lambda w: chain.alpha(w.hotkey.ss58_address)
    before = alpha(alice), alpha(copycat)
    for _ in range(50):
        time.sleep(1)
        if alpha(alice) > before[0]:
            break
    assert alpha(alice) > before[0] and alpha(copycat) == before[1]
