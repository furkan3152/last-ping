"""How the chain part reads what strangers have written. No chain is needed here, see test_chain_local.py for a real one."""

import datetime as dt
import random
import types

import pytest

from lastping.chain import Chain, ChainError

NOW = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc)


def chain_with(rows=(), blocks=None, subnets=(), times=None):
    """A Chain whose library is replaced by fixed answers in the form that the real one gives."""
    ns, c = types.SimpleNamespace, Chain.__new__(Chain)
    seen = iter(subnets)
    c.netuid, c.wallet, c.log = 7, None, lambda text: None
    c.bt = ns(storage=ns(Commitments=ns(ChannelCommitmentOf="locks"), SubtensorModule=ns(SubnetOwner="owner", Keys="keys", Weights="weights")), RegisterSubnet=lambda **k: None)
    times = times or {n: NOW + dt.timedelta(seconds=12 * n) for n in range(1, 101)}
    c.s = ns(finalized_block=max(times), timestamp=lambda block: times[block], block_time=lambda: 12.0,
             query_map=lambda item, key, block: rows(item, block) if callable(rows) else rows, block_info=lambda n: (blocks or {}).get(n),
             subnets=ns(all=lambda: [ns(netuid=n) for n in next(seen)]),
             query=lambda item, key: {40: "somebody else", 41: "me"}.get(key[0]),
             execute=lambda intent, wallet: ns(success=True, block_hash="0x", extrinsic_id="1-1"))
    return c


def row(hotkey, field, block=90, channel=1):
    return (hotkey, channel), {"block": block, "info": {"fields": [] if field is None else [field]}}


def test_strange_records_of_strangers_do_not_stop_the_job():
    text = "lastping1:" + "a" * 64 + ":https://example.org/x.onnx"
    rows = [row("timelock", {"TimelockEncrypted": {"encrypted": "0xd107", "reveal_round": 5}}), row("flag", "ResetBondsFlag"), row("empty", None),
            row("hash", {"Sha256": "0x" + "00" * 32}), row("bytes", {"Raw4": "0xff00ff00"}), row("odd", {"Raw3": "0xabc"}), row("none", {"None": None}),
            row("other", {"Raw3": "0x616263"}, channel=2),
            row("good", {"BigRaw": "0x" + text.encode().hex()}), row("plain", {"Raw3": "abc"})]
    block = types.SimpleNamespace(extrinsics=[{"signer": "plain"}, {"signer": "good"}], hash="0x90", timestamp=NOW)
    found = {x["hotkey"]: x for x in chain_with(rows, {90: block}).locks(NOW + dt.timedelta(minutes=19))}
    assert found["good"]["text"] == text and found["good"]["index"] == 1 and found["good"]["locked_at"] == NOW.timestamp()
    assert set(found) == {"good"}
    assert chain_with([*rows, row("hello", {"Raw3": "abc"}, block=91)], {90: block}).locks(NOW + dt.timedelta(minutes=19)) == list(found.values())
    with pytest.raises(ChainError, match="block 91"):          # a lock in a block that cannot be read now: the night waits
        chain_with([*rows, row("lost", {"BigRaw": "0x" + text.encode().hex()}, block=91)], {90: block}).locks(NOW + dt.timedelta(minutes=19))


def test_somebody_else_opens_a_subnet_in_the_same_moment():
    me = types.SimpleNamespace(coldkey=types.SimpleNamespace(ss58_address="me"), coldkeypub=types.SimpleNamespace(ss58_address="me"))
    assert chain_with(subnets=[[1, 2], [1, 2, 40, 41, 42]]).open_subnet(me) == 41
    with pytest.raises(ChainError, match="not found"):
        chain_with(subnets=[[1, 2], [1, 2, 40]]).open_subnet(me)


def test_every_validator_finds_the_same_block_before_midnight():
    """Blocks come every 12 seconds, but some are left out, and a validator may look hours or days later."""
    rng, at, times = random.Random(1), NOW, {}
    for n in range(1, 3000):
        at += dt.timedelta(seconds=12 * rng.choice([1, 1, 1, 1, 2, 5]))
        times[n] = at
    midnight = NOW + dt.timedelta(hours=9)
    right = max(n for n, t in times.items() if t < midnight)
    for now in (right + 1, right + 40, 2999):
        assert chain_with(times={n: t for n, t in times.items() if n <= now}).last_block_before(midnight) == right
    with pytest.raises(ChainError, match="not reached"):
        chain_with(times={n: t for n, t in times.items() if n <= right}).last_block_before(midnight)
    assert chain_with(times=times).last_block_before(NOW) == 0                      # the chain is younger than that


def test_only_what_stood_there_at_midnight_is_a_lock():
    """The chain keeps the newest lock of a hotkey. Whoever looks later must not see another one."""
    day = lambda n: row("alice", {"Raw3": "0x" + f"lastping1:{n}".encode().hex()}, block=n)
    block = types.SimpleNamespace(extrinsics=[], hash="0x", timestamp=NOW)
    c = chain_with(lambda item, at: [day(20 if at < 60 else 60)], {20: block, 60: block})
    assert [x["text"] for x in c.locks(NOW + dt.timedelta(seconds=12 * 50))] == ["lastping1:20"]
    assert [x["text"] for x in c.locks(NOW + dt.timedelta(seconds=12 * 80))] == ["lastping1:60"]
    assert c.locks(NOW) == []


def test_a_miner_sees_the_lock_that_the_chain_holds_for_him_now():
    lock = {"BigRaw": "0x" + ("lastping1:" + "a" * 64 + ":https://example.org/x.onnx").encode().hex()}
    c = chain_with([row("me", lock, block=40), row("other", lock, block=50), row("wordy", {"Raw3": "abc"}, block=60)])
    assert c.newest_lock("me") == (40, NOW + dt.timedelta(seconds=480)) and c.newest_lock("wordy") is None and c.newest_lock("nobody") is None


def test_what_a_miner_says_stands_beside_its_lock_and_is_no_lock():
    lock, word = "lastping1:" + "a" * 64 + ":https://example.org/x.onnx", lambda text: {"BigRaw": "0x" + text.encode().hex()}
    rows = [row("me", word(lock), block=40), row("me", word("lastping1:say:Too slow."), block=60, channel=2), row("you", word("lastping1:say:Good\nçok iyi"), block=70, channel=2),
            row("odd", {"Raw3": "abc"}, block=80, channel=2), row("hash", {"Sha256": "0x" + "00" * 32}, block=81, channel=2)]
    c = chain_with(rows, {40: types.SimpleNamespace(extrinsics=[], hash="0x", timestamp=NOW)})
    assert c.said() == [("you", "Good\nçok iyi", 70), ("me", "Too slow.", 60)]
    assert [x["text"] for x in c.locks(NOW + dt.timedelta(minutes=19))] == [lock] and c.newest_lock("me")[0] == 40
    c.bt.SetChannelCommitment = lambda **k: sent.append(k)
    sent = []
    assert c.say(None, " x" * 249 + "\n")["ok"] and sent[0]["channel"] == 2 and sent[0]["data"] == "lastping1:say:" + (" x" * 249).strip()
    for bad, why in ("  ", "nothing"), ("ç" * 250, "2 bytes too long"):
        with pytest.raises(ValueError, match=why):
            c.say(None, bad)


def test_weights_and_members_are_read_as_they_were_after_a_block():
    keys = {10: [(0, "val"), (1, "old")], 20: [(0, "val"), (1, "new")]}
    c = chain_with(lambda item, at: keys[at] if item == "keys" else [(0, [(0, 65535), (1, 21845)])])
    assert c.uids(10) == {"val": 0, "old": 1} and c.uids(20) == {"val": 0, "new": 1} and c.weights(10) == {0: {0: 0.75, 1: 0.25}}
    c.bt.storage.SubtensorModule.LastUpdate, c.s.query = "last", lambda item, key, block: [7, 0]
    assert c.last_vote("val", 10) == (7, NOW + dt.timedelta(seconds=84)) and c.last_vote("old", 10) == c.last_vote("nobody", 10) == (0, None)


def test_the_fingerprint_that_stood_there_in_time_is_read():
    """A hotkey has one such place, so what stood there at the end of the first day is what the validator knew before the truth."""
    said = lambda n: {"block": n, "info": {"fields": [{"Raw9": "0x" + f"night {n}".encode().hex()}]}}
    c = chain_with()
    c.bt.storage.Commitments.CommitmentOf = "fingerprints"
    c.s.query = lambda item, key, block: said(block) if item == "fingerprints" and key == [7, "val"] else None
    assert c.fingerprint("val", NOW + dt.timedelta(seconds=12 * 50)) == "night 49" and c.fingerprint("val", NOW) is None
    assert c.fingerprint("other", NOW + dt.timedelta(seconds=12 * 50)) is None


def test_a_setting_waits_until_the_chain_takes_settings_again(monkeypatch):
    """In the last ten blocks of an epoch, two minutes, the owner may change nothing. Other refusals are final after three tries."""
    monkeypatch.setattr("lastping.chain.time.sleep", lambda seconds: slept.append(seconds))
    closed = types.SimpleNamespace(success=False, message="Admin operation is prohibited during the protected weights window.")
    good, poor = types.SimpleNamespace(success=True, block_hash="0x1", extrinsic_id="1-1"), types.SimpleNamespace(success=False, message="too poor")
    for answers, ok in ([closed] * 9 + [good], True), ([poor] * 9 + [good], False), ([closed] * 99 + [good], False):
        slept, left = [], iter(answers)
        chain = Chain.__new__(Chain)
        chain.log, chain.wallet = (lambda *a: None), None
        assert chain.send("split", None, how=lambda intent, wallet: next(left))["ok"] is ok
        assert sum(slept) >= 117 if answers[0] is closed else len(slept) == 2
        assert sum(slept) < 240


def test_what_is_already_so_counts_as_done(monkeypatch):
    """The rules may be sent again at any time, but a subnet can be started only once."""
    monkeypatch.setattr("lastping.chain.time.sleep", lambda seconds: pytest.fail("nothing to wait for"))
    chain = Chain.__new__(Chain)
    chain.log, chain.wallet = (lambda *a: None), None
    answer = types.SimpleNamespace(success=False, message="FirstEmissionBlockNumber is already set.")
    assert chain.send("start", None, how=lambda intent, wallet: answer)["ok"]
