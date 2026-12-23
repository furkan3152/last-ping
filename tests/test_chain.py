"""How the chain part reads what strangers have written. No chain is needed here, see test_chain_local.py for a real one."""

import datetime as dt
import types

import pytest

from lastping.chain import Chain, ChainError

NOW = dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc)


def chain_with(rows=(), blocks=None, subnets=()):
    """A Chain whose library is replaced by fixed answers in the form that the real one gives."""
    ns, c = types.SimpleNamespace, Chain.__new__(Chain)
    seen = iter(subnets)
    c.netuid, c.wallet, c.log = 7, None, lambda text: None
    c.bt = ns(storage=ns(Commitments=ns(ChannelCommitmentOf=None), SubtensorModule=ns(SubnetOwner="owner")), RegisterSubnet=lambda **k: None)
    c.s = ns(finalized_block=100, query_map=lambda item, key, block: rows, block_info=lambda n: (blocks or {}).get(n),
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
            row("other", {"Raw3": "0x616263"}, channel=2), row("lost", {"BigRaw": "0x" + text.encode().hex()}, block=91),
            row("good", {"BigRaw": "0x" + text.encode().hex()}), row("plain", {"Raw3": "abc"})]
    block = types.SimpleNamespace(extrinsics=[{"signer": "plain"}, {"signer": "good"}], hash="0x90", timestamp=NOW)
    found = {x["hotkey"]: x for x in chain_with(rows, {90: block}).locks()}
    assert found["good"]["text"] == text and found["good"]["index"] == 1 and found["good"]["locked_at"] == NOW.timestamp()
    assert set(found) == {"good", "plain"}                    # "lost" is tried again at the next start: its block could not be read


def test_somebody_else_opens_a_subnet_in_the_same_moment():
    me = types.SimpleNamespace(coldkey=types.SimpleNamespace(ss58_address="me"), coldkeypub=types.SimpleNamespace(ss58_address="me"))
    assert chain_with(subnets=[[1, 2], [1, 2, 40, 41, 42]]).open_subnet(me) == 41
    with pytest.raises(ChainError, match="not found"):
        chain_with(subnets=[[1, 2], [1, 2, 40]]).open_subnet(me)
