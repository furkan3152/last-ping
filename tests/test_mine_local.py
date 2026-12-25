"""The miner's keys and transactions of the page (site/js/mine) on a private chain: what they write there, the validator has to read. Start a chain first:

docker run --rm -p 127.0.0.1:9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
pytest -m localnet

Needs Node 22 as well.
"""

import datetime as dt
import hashlib
import json
import pathlib
import runpy
import subprocess
import time

import pytest
from test_chain_local import URL, Wallet

pytestmark = pytest.mark.localnet
ROOT = pathlib.Path(__file__).parents[1]


def page(work, **names):
    """Runs a few words of JavaScript with the code of the page and gives back what they return."""
    code = f"""
      const {{ newWallet, openWallet }} = await import("{(ROOT / "site/js/mine/wallet.js").as_uri()}");
      const {{ look, lock, needs, NODES, register }} = await import("{(ROOT / "site/js/mine/send.js").as_uri()}");
      NODES.local = ["{URL.replace("ws", "http")}"];
      const network = "local", {{ {", ".join(names) or "none"} }} = JSON.parse(process.argv[1]);
      console.log(JSON.stringify(await (async () => {{ {work} }})()));"""
    done = subprocess.run(["node", "--input-type=module", "-e", code, json.dumps(names)], capture_output=True, text=True, timeout=150, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


def test_the_page_registers_and_locks_and_the_validator_reads_it():
    from bittensor.keyfiles import Keypair

    from lastping.chain import Chain
    from lastping.locks import fits, lock_text, parse

    tool, tag = runpy.run_path(str(ROOT / "tools/open_subnet.py")), str(int(time.time()))
    rich, owner, server = Wallet("Alice"), Wallet("page-owner" + tag), Wallet("page-server" + tag)
    chain = Chain(URL, wallet=owner)
    calls = chain.bt.calls                                              # epochs are too short here to leave an owner window
    chain.s.submit_call(calls.Sudo.sudo(call=chain.s.compose(calls.AdminUtils.sudo_set_admin_freeze_window(0))), rich)
    fund = lambda to, tao: chain.send("fund", chain.bt.Transfer(dest_ss58=to, amount_tao=tao), rich)["ok"]
    assert fund(owner.coldkey.ss58_address, float(getattr(chain.subnet_price(), "tao", 0) or 0) + 100)
    chain.open_subnet(owner, server.hotkey.ss58_address)
    assert all(d["ok"] for d in chain.setup_subnet(owner, tool["RULES"], tool["NAME"], tool["SPLIT"]).values())
    netuid = chain.netuid

    def now():
        """A moment that the chain has reached."""
        moment = dt.datetime.now(dt.timezone.utc)
        while chain.s.timestamp(block=chain.s.finalized_block) < moment:
            time.sleep(0.5)
        return moment

    wallet = page("return newWallet();")
    for key in ("coldkey", "hotkey"):                                   # the words open the same account in the Python library
        assert Keypair.create_from_mnemonic(wallet["words"][key]).ss58_address == wallet[key]
    look = lambda: page("return look({ network, netuid, coldkey, hotkey });", netuid=netuid, coldkey=wallet["coldkey"], hotkey=wallet["hotkey"])
    seen = look()
    assert (seen["free"], seen["uid"], seen["lock"]) == (0, None, None) and abs(seen["now"] / 1000 - time.time()) < 60
    refused = page("return register({ network, netuid, wallet });", netuid=netuid, wallet=wallet)
    assert not refused["ok"] and "too little" in refused["note"]

    needs = page("return needs({ network, netuid });", netuid=netuid)
    assert fund(wallet["coldkey"], needs["register"] + needs["lock"])
    body, url = b"a model from the page", "https://box.example.org/f/somebody/0123456789abcdef.onnx"
    text = lock_text(wallet["hotkey"], hashlib.sha256(body).hexdigest(), url)
    states, sent = page("""const states = [], onState = s => states.push(s), wallet = await openWallet(secret);
        return [states, [await register({ network, netuid, wallet, onState }), await lock({ network, netuid, wallet, text, onState })]];""",
                        netuid=netuid, secret=wallet["secret"], text=text)
    assert [r["ok"] for r in sent] == [True, True], sent
    assert states == ["sending", "waiting", "done"] * 2

    lock, = chain.locks(now())
    assert (lock["hotkey"], lock["text"], lock["block"]) == (wallet["hotkey"], text, sent[1]["block"])
    assert fits(parse(lock["text"]), wallet["hotkey"], body)
    seen = look()
    assert seen["uid"] == chain.uids()[wallet["hotkey"]]
    assert seen["lock"] == {"text": text, "block": lock["block"], "at": round(lock["locked_at"] * 1000)}
    account = chain.s.query(chain.bt.storage.System.Account, [wallet["coldkey"]])
    assert (seen["free"], account["nonce"]) == (account["data"]["free"] / 1e9, 2)

    again = page("return [await register({ network, netuid, wallet }), await lock({ network, netuid, wallet, text })];", netuid=netuid, wallet=wallet, text=text)
    assert again == sent                                                # nothing is sent a second time
    assert chain.s.query(chain.bt.storage.System.Account, [wallet["coldkey"]])["nonce"] == 2
    assert chain.locks(now()) == [lock]
