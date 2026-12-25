"""Writes what site/tests/mine-chain.test.mjs compares the page with: keys, calls and transactions as the Python library of Bittensor makes them.

    pip install bittensor==11.3.11 && python tools/substrate/fixture.py        # reads the public testnet, signs and sends nothing

The accounts are the public development phrase of Substrate and phrases that nobody uses.
"""

import gzip
import json
import pathlib
import urllib.request

from bittensor._transport.codec import RuntimeCodec, strip_option_opaque_metadata
from bittensor.intents.commitments import commitment_info
from bittensor.keyfiles import Keypair

NODE = "https://test.finney.opentensor.ai"
OUT = pathlib.Path(__file__).parents[2] / "site/tests"
NETUID, MINER = 775, "5CosJQUdBhBP7XYgHDcm3yZwgBDTHqiqEgUMxaTA6u9Pb8Ai"        # examples/around.onnx in the live race
DEV = "bottom drive obey lake curtain smoke basket hold race lonely fit walk"
WORDS = ["legal winner thank year wave sausage worth useful legal winner thank yellow",                     # these three come from the examples of BIP39
         "letter advice cage absurd amount doctor acoustic avoid letter advice cage above",
         "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong", *(Keypair.generate_mnemonic() for _ in range(4))]


def ask(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(NODE, body, {"content-type": "application/json", "user-agent": "lastping"})
    with urllib.request.urlopen(request, timeout=60) as r:
        answer = json.load(r)
    if "error" in answer:
        raise RuntimeError(answer["error"])
    return answer["result"]


def hexed(data):
    return "0x" + bytes(data).hex()


at, version = ask("chain_getFinalizedHead"), ask("state_getRuntimeVersion")
metadata = bytes.fromhex(ask("state_call", "Metadata_metadata_at_version", "0x0f000000", at)[2:])
codec = RuntimeCodec(strip_option_opaque_metadata(metadata), spec_version=version["specVersion"], transaction_version=version["transactionVersion"])
genesis = ask("chain_getBlockHash", 0)
dev, alice = Keypair.create_from_mnemonic(DEV), Keypair.create_from_uri("//Alice")

texts = ["a", "ab", *("x" * n for n in (75, 76, 77, 127, 128, 129, 200, 511, 512)), "dalga ölçer 𐍈",
         "lastping1:" + "5e" * 32 + ":https://box.example.org/f/my-name/5e5e5e5e5e5e5e5e.onnx"]
joins = [{"netuid": n, "hotkey": k.ss58_address} for n, k in ((1, alice), (775, dev), (65535, alice))]
locks = [{"netuid": 775, "hotkey": dev.ss58_address, "text": text} for text in texts]


def call(args):
    if "text" not in args:
        return codec.compose_call("SubtensorModule", "burned_register", args).data
    info, _ = commitment_info(args["text"])
    return codec.compose_call("Commitments", "set_commitment_to", {"netuid": args["netuid"], "mecid": 0, "channel": 1, "hotkey": args["hotkey"], "info": info, "max_burn": 0}).data


def transaction(args, nonce, block):
    """What gets signed, and the whole transaction around a made-up signature."""
    era, birth = {"period": 64, "current": block}, "0x" + "b1" * 32
    common = {"era": era, "nonce": nonce, "tip": 0, "tip_asset_id": None}
    signed = codec.signature_payload(call(args), genesis_hash=genesis, era_block_hash=birth, **common)
    whole, _ = codec.encode_signed_extrinsic(call(args), public_key=alice.public_key, signature=bytes(range(64)), signature_version=1, **common)
    return {**args, "nonce": nonce, "block": block, "birth": birth, "signed": hexed(signed), "whole": hexed(whole)}


def stored(pallet, name, *key):
    """(key, value, what Python reads there) of one thing in the state of the chain."""
    entry = codec.storage_entry(pallet, name)
    where = hexed(codec.storage_key(entry, list(key)))
    value = ask("state_getStorage", where, at)
    return where, value, codec.decode(entry.value_type, bytes.fromhex(value[2:]))


owner = stored("SubtensorModule", "Owner", MINER)[2]
uid = stored("SubtensorModule", "Uids", NETUID, MINER)
things = {"account": stored("System", "Account", owner), "price": stored("SubtensorModule", "Burn", NETUID), "uid": uid,
          "joined": stored("SubtensorModule", "BlockAtRegistration", NETUID, uid[2]), "lock": stored("Commitments", "ChannelCommitmentOf", NETUID, MINER, 1),
          "now": stored("Timestamp", "Now"), "block": stored("System", "Number")}
lock = things["lock"][2]
text = next(iter(lock["info"]["fields"][0].values()))
first = ask("chain_getBlock", ask("chain_getBlockHash", lock["block"]))["block"]["extrinsics"][0]
said = {"free": things["account"][2]["data"]["free"] / 1e9, "price": things["price"][2] / 1e9, "uid": uid[2], "joined": things["joined"][2], "nonce": things["account"][2]["nonce"],
        "text": text if not text.startswith("0x") else bytes.fromhex(text[2:]).decode(), "lock_block": lock["block"],
        "locked_at": next(a["value"] for a in codec.decode_extrinsic(first)["call"]["call_args"]), "now": things["now"][2], "block": things["block"][2]}

(OUT / "mine-metadata.gz").write_bytes(gzip.compress(metadata, 9, mtime=0))
(OUT / "mine-chain.json").write_text(json.dumps({
    "version": {k: version[k] for k in ("specName", "specVersion", "transactionVersion")}, "genesis": genesis, "head": at,
    "wallets": [{"words": w, "address": Keypair.create_from_mnemonic(w).ss58_address} for w in (DEV, *WORDS)],
    "signer": alice.ss58_address, "calls": [{**a, "bytes": hexed(call(a))} for a in (*joins, *locks)],
    # Up to 256 bytes are signed as they are, and the hash of anything longer. The third and the fourth stand on the two sides of that line.
    "transactions": [transaction(a, nonce, block) for a, nonce, block in ((joins[1], 0, 8_000_000), (joins[0], 63, 8_000_063), (locks[5], 16384, 8_000_031), (locks[6], 16384, 17),
                                                                          (locks[-1], 64, 8_000_031))],
    "live": {"netuid": NETUID, "hotkey": MINER, "coldkey": owner, "state": {k: v for k, v, _ in things.values()}, "first": first, "said": said},
}, ensure_ascii=False, separators=(",", ":")) + "\n")
print(f"spec {version['specVersion']}, block {said['block']}: {said}")
