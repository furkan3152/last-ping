// What the page reads from the Bittensor chain, with answers that a public node gave on 24 December 2026. Some are bent on purpose.
import { test } from "node:test";
import assert from "node:assert/strict";
import { account, askChain, key, NODES } from "../js/chain.js";
import { blocks, chainOf, HEAD, mark, reply, seal, weights } from "./node.mjs";

const US = "5Enm39fxNTwgeVoHd2ezX74V629dHwmgZ9foh6J9ezADD3xi", ACCOUNT = "788b7b2bc1f4a6d63142f236e3f69d3dec011ade7ca310294f36288811471345";
const VOTE = 8732872, MARK = 8732869, OURS = key("CommitmentOf", 775) + ":" + ACCOUNT;
const index = {
  netuid: 775, network: "test",
  last_payment: { at: "2026-12-24T18:57:24Z", extrinsic: "8732872-0007", hotkey: US, weights: { 0: 1 } },
  nights: [{ night: "2026-12-23", on_chain: null, fingerprint: "00" },
    { night: "2026-12-24", fingerprint: "a5d41438983801938015feced947fa43543b06381a17f26d2d27c5b032ff6c5d", on_chain: { ok: true, extrinsic: "8732869-0006", hotkey: US } }],
};
function node(change, dead = []) {
  const asked = [], state = chainOf(index, change);
  globalThis.fetch = async (url, { body }) => {
    asked.push(url);
    if (dead.includes(url)) throw new TypeError("Failed to fetch");
    return new Response(JSON.stringify(reply(state, JSON.parse(body))));
  };
  return asked;
}

test("the places where the chain keeps things, and how it writes them", () => {
  assert.equal(key("Weights", 775, 0), "0x658faa385070e074c85bf6b568cf0555a1e7036061f484bc3048a64b64e35ec407030000");
  assert.equal(key("CommitmentOf", 775), "0xca407206ec1ab726b2636c4b145ac287419a60ae8b01e6dcaebd7317e43c69bf0703");
  assert.equal(account(US), ACCOUNT);
  const state = chainOf(index);                                         // what a real node answered, digit by digit
  assert.equal(state[key("Weights", 775, 0)], "0x040000ffff");
  assert.equal(state[key("LastUpdate", 775)], "0x04c840850000000000");
  assert.equal(seal(US, index.nights[1].fingerprint), "79cda05714a72307a00d786ddf7f01a20a3acd616e14b991aa5cacd56da053ad");
});

test("the record says what the chain says", async () => {
  const asked = node(), r = await askChain(index);
  assert.equal(r.node, NODES.test[0]);
  assert.equal(r.block, HEAD);
  assert.deepEqual(r.vote, { block: VOTE, weights: { 0: 1 }, right: true, later: false });
  assert.deepEqual([r.mark.night, r.mark.block, r.mark.right], ["2026-12-24", MARK, true]);
  assert.equal(r.right, true);
  assert.equal(asked.length, 3);
});

test("a record that says something else is not right", async () => {
  node({ [key("Weights", 775, 0)]: weights([[0, 32767], [1, 32767]]) });
  let r = await askChain(index);
  assert.deepEqual(r.vote.weights, { 0: 0.5, 1: 0.5 });
  assert.deepEqual([r.vote.right, r.right], [false, false]);
  node({ [OURS]: mark("2026-12-24", seal(US, "another night"), MARK) });
  r = await askChain(index);
  assert.deepEqual([r.vote.right, r.mark.right, r.right], [true, false, false]);
  node({ [OURS]: undefined, [OURS.replace(ACCOUNT, "11".repeat(32))]: mark("2026-12-24", seal(US, index.nights[1].fingerprint), MARK) });
  assert.equal((await askChain(index)).mark.right, false, "the seal stands under somebody else's name");
  node({ [key("Keys", 775, 0)]: `0x${"11".repeat(32)}` });
  assert.equal((await askChain(index)).right, false);
});

test("a vote that is newer than the record is no lie", async () => {
  node({ [key("Weights", 775, 0)]: weights([[0, 32767], [1, 32767]]), [key("LastUpdate", 775)]: blocks([VOTE + 1]) });
  const r = await askChain(index);
  assert.deepEqual([r.vote.later, r.vote.right, r.right], [true, true, true]);
});

test("another node is asked when the first one is silent", async () => {
  node({}, [NODES.test[0]]);
  assert.equal((await askChain(index)).node, NODES.test[1]);
  node({}, NODES.test);
  await assert.rejects(askChain(index), /no public node/i);
});
