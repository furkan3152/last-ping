// The keys of a miner and its two transactions, without any network. What the Python library of Bittensor makes of the same things stands in mine-chain.json
// (tools/substrate/fixture.py writes it), and mine-node.mjs plays the chain.
import { test, beforeEach, mock } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createBase58check, fromHex, sha256, toHex, wordlist } from "../vendor/substrate.min.mjs";
import { addressOk, coldkeyOf, newWallet, openWallet } from "../js/mine/wallet.js";
import { Runtime } from "../js/mine/runtime.js";
import { lock, lockCall, look, needs, NODES, register, registerCall, say } from "../js/mine/send.js";
import { plain, readSaid, room, tidy } from "../js/said.js";
import { Chain, fixture, metadata } from "./mine-node.mjs";

const { version, genesis, wallets, live } = fixture, NETUID = 775, TEXT = `lastping1:${"5e".repeat(32)}:https://box.example.org/f/my-name/5e5e5e5e5e5e5e5e.onnx`;
const runtime = new Runtime(metadata, version, genesis), random = crypto.getRandomValues.bind(crypto);
let spec = version.specVersion;                                         // the page keeps what it has read under this number, so every other description needs its own

// The entropy behind twelve words: eleven bits each, and the last four are a checksum.
const entropy = words => words.split(" ").map(w => wordlist.indexOf(w).toString(2).padStart(11, "0")).join("").slice(0, 128).match(/.{8}/g).map(v => parseInt(v, 2));
async function walletFrom(cold, hot) {
  const drawn = [...entropy(cold), ...entropy(hot)];
  mock.method(crypto, "getRandomValues", into => { into.set(drawn.splice(0, into.length)); return into; });
  try { return await newWallet(); } finally { mock.restoreAll(); }
}
const miner = await walletFrom(wallets[4].words, wallets[5].words), rich = { [miner.coldkey]: 1 };

// The test has a clock of its own: ninety seconds pass in no time.
beforeEach(() => { mock.timers.reset(); mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1798200000000 }); });
async function fast(job) {
  let over = false;
  const end = Promise.resolve(job).finally(() => { over = true; });
  end.catch(() => {});
  while (!over) {
    for (let i = 0; i < 20; i++) await new Promise(setImmediate);
    if (!over) mock.timers.tick(500);
  }
  return end;
}
const now = () => Date.now();
const see = (more = {}) => fast(look({ network: "test", netuid: NETUID, coldkey: miner.coldkey, hotkey: miner.hotkey, ...more }));
async function go(what, more = {}) {
  const states = [], end = await fast(what({ network: "test", netuid: NETUID, wallet: miner, onState: s => states.push(s), ...more }));
  return { ...end, states };
}
async function registered(chain) {
  assert.equal((await go(register)).ok, true);
  chain.came.length = chain.asked.length = 0;
  return chain;
}

// --- keys --------------------------------------------------------------------------------------------------------------

test("words and addresses are those of Substrate and btcli", async () => {
  for (const [i, cold] of wallets.entries()) {
    const hot = wallets[(i + 1) % wallets.length], w = await walletFrom(cold.words, hot.words);
    assert.deepEqual([w.words, w.coldkey, w.hotkey], [{ coldkey: cold.words, hotkey: hot.words }, cold.address, hot.address]);
    assert.deepEqual(await openWallet(w.secret), w);
  }
});

test("every new wallet is another one, drawn by the browser", async () => {
  const drawn = [];
  mock.method(crypto, "getRandomValues", into => { drawn.push(into.length); return random(into); });
  mock.method(Math, "random", () => assert.fail("this is no place for guessable numbers"));
  const [a, b] = [await newWallet(), await newWallet()];
  mock.restoreAll();
  assert.equal(drawn.filter(n => n === 32).length, 2);                  // the library draws a few more, to hide its calculation
  assert.equal(new Set([a, b].flatMap(w => [w.secret, w.coldkey, w.hotkey, w.words.coldkey, w.words.hotkey])).size, 10);
});

test("the secret fits into a web address, and a typing error is noticed", async () => {
  const { secret } = miner;
  assert.match(secret, /^[1-9A-HJ-NP-Za-km-z]{40,60}$/);
  assert.deepEqual(await openWallet(`  ${secret.slice(0, 20)}\n ${secret.slice(20)}\r\n`), miner);           // a mail may have broken the line
  const wrong = [...secret].map((c, i) => secret.slice(0, i) + (c === "7" ? "8" : "7") + secret.slice(i + 1));
  const swapped = [...secret].map((c, i) => secret.slice(0, i) + (secret[i + 1] ?? "") + c + secret.slice(i + 2)).filter(s => s !== secret);
  const others = [16, 31, 33, 64].map(n => createBase58check(sha256).encode(new Uint8Array(n)));                 // a good checksum, but not the bytes of two keys
  const more = [secret.slice(1), secret.slice(0, -1), secret + "1", "1" + secret, secret + secret, "", "0OIl", "ş", null, undefined, 7, miner.hotkey, miner.words.coldkey];
  for (const bad of [...wrong, ...swapped, ...others, ...more])
    await assert.rejects(openWallet(bad), e => /damaged/.test(e.message) && !e.message.includes(secret.slice(5, 15)), String(bad));
});

test("an address of this network, or something else", () => {
  for (const w of wallets) assert.equal(addressOk(w.address), true);
  const [good] = wallets.map(w => w.address);
  const others = ["15oF4uVJwmo4TdGW7VfQxNLavjCXviqxT9S1MgbjMNHr6Sp5", "HNZata7iMYWmk5RvZRTiAsSDhV8366zq2YGb3tLH5Upf74F"];      // the same kind of key on two other networks
  for (const bad of [good.slice(0, -1), good + "1", good.replace("D", "E"), ` ${good}`, ...others, miner.secret, "", "0", null, undefined, 42, {}])
    assert.equal(addressOk(bad), false, String(bad));
});

// --- the same bytes as the Python library --------------------------------------------------------------------------------

const callOf = a => a.text === undefined ? registerCall(runtime, a) : lockCall(runtime, a);

test("both calls are byte for byte those of the Python library", () => {
  assert.equal(fixture.calls.length, 16);
  for (const c of fixture.calls) assert.equal(toHex(callOf(c)), c.bytes, `${c.netuid} ${c.text?.length}`);
});

test("so are the bytes that get signed, and the whole transaction", () => {
  assert.deepEqual(fixture.transactions.map(t => t.signed.length / 2 - 1), [114, 114, 256, 32, 32]);
  for (const t of fixture.transactions) {
    let signed;
    const key = { address: fixture.signer, sign: message => { signed = toHex(message); return Uint8Array.from({ length: 64 }, (_, i) => i); } };
    assert.equal(runtime.sign(callOf(t), key, { nonce: t.nonce, block: t.block, hash: t.birth }), t.whole);
    assert.equal(signed, t.signed);
  }
});

test("a text that the chain cannot keep", async () => {
  new Chain({ free: rich }).serve();
  for (const [text, why] of [["x".repeat(513), /513.*512/], ["ğ".repeat(300), /600.*512/], ["", /empty/]]) {
    const r = await go(lock, { text });
    assert.deepEqual([r.ok, why.test(r.note)], [false, true], r.note);
  }
});

// --- a word to everybody ------------------------------------------------------------------------------------------------

test("what a miner says stands beside its lock, and everybody can read it", async () => {
  const chain = await registered(new Chain({ free: rich }).serve()), words = "Clear guide.\n\nThe \u201eslow\u201c way took all night \ud83c\udf0a";
  assert.equal((await go(lock, { text: TEXT })).ok, true);
  const first = await go(say, { text: `  ${words}\u202e\r\n` }), { lock: stands } = await see();
  assert.deepEqual([first.ok, stands.text], [true, TEXT]);
  const read = async () => { const { said, times } = await fast(readSaid({ network: "test", netuid: NETUID })); await fast(times()); return said; }, [mine, ...others] = await read();
  assert.deepEqual([others, mine.text, mine.block, mine.name, mine.hotkey], [[], words, first.block, "my-name", miner.hotkey]);
  assert.equal(mine.at, chain.blocks.find(b => b.number === first.block).time);
  const second = await go(say, { text: "Better now." });
  assert.ok(second.block > first.block);
  assert.deepEqual((await read()).map(v => v.text), ["Better now."]);
});

test("nobody without a place can say anything, and neither can somebody who has no words or too many", async () => {
  new Chain({ free: rich }).serve();
  for (const [text, why] of [["Hello", /no place in the subnet/], [" \u200b\n", /nothing to send/], ["x".repeat(499), /1 bytes too long/], [undefined, /nothing to send/],
    [`My miner is ${miner.secret}, help`, /secret key/], [miner.secret.slice(0, 20) + "\n" + miner.secret.slice(20), /secret key/], [`The words: ${miner.words.coldkey.toUpperCase().replaceAll(" ", "\n")}`, /secret key/],
    [miner.words.hotkey.split(" ").map((v, i) => `${i + 1}. ${v},\t`).join(""), /secret key/]]) {
    const r = await go(say, { text });
    assert.deepEqual([r.ok, why.test(r.note)], [false, true], r.note);
  }
  assert.deepEqual([room("x".repeat(498)), room("\u00e7".repeat(249)), tidy("a\n\n\n\nb\u202ec\u0000\td"), tidy("\u3164 \u200d"), tidy("x" + "\u0301".repeat(99)).length], [0, 0, "a\n\nbc d", "", 5]);
});

test("other things that strangers write there are no messages and stop nothing", () => {
  const head = "0x" + "00".repeat(8) + "01000000", text = t => [...new TextEncoder().encode(t)].map(v => v.toString(16).padStart(2, "0")).join("");
  assert.deepEqual(plain(`${head}0104${text("abc")}`), { block: 1, text: "abc" });
  assert.deepEqual(["abc", "x".repeat(63), "y".repeat(64), "z".repeat(499)].map(t => plain(`${head}0188${t.length < 64 ? (t.length << 2).toString(16).padStart(2, "0") : [(t.length << 2 | 1) & 255, t.length >> 6].map(v => v.toString(16).padStart(2, "0")).join("")}${text(t)}`)?.text.length), [3, 63, 64, 499]);
  for (const bad of ["0x", head, head + "00", `${head}0188`, `${head}0104${text("ab")}`, `${head}0103ff00`, `${head}0182${"00".repeat(32)}`, `${head}01880110`]) assert.equal(plain(bad), null, bad);
});

// --- reading -----------------------------------------------------------------------------------------------------------

test("what a real node answered, read as the Python library reads it", async () => {
  const { said, state, first } = live;
  const node = {
    chain_getBlockHash: n => n === 0 ? genesis : n === said.lock_block ? "0x10c4" : fixture.head,
    chain_getBlock: hash => hash === "0x10c4" && { block: { extrinsics: [first, "0x00"] } },
    state_getRuntimeVersion: () => version, state_call: what => what === "Metadata_metadata_versions" ? "0x080e0000000f000000" : toHex(metadata),
    state_getStorage: (key, at) => { assert.ok(key in state && at === fixture.head, key); return state[key]; },
  };
  const answer = ({ id, method, params }) => ({ jsonrpc: "2.0", id, result: node[method](...params) });
  globalThis.fetch = async (url, { body }) => new Response(JSON.stringify(JSON.parse(body).map(answer)));
  const { netuid, hotkey, coldkey } = live, { free, price, uid, text, lock_block, locked_at, block } = said;
  assert.deepEqual(await see({ netuid, coldkey, hotkey }), { free, price, uid, lock: { text, block: lock_block, at: locked_at }, block, now: said.now });
});

test("a block that does not begin with its time", () => {
  const { first, said } = live, other = at => first.slice(0, at) + "77" + first.slice(at + 2);
  assert.equal(runtime.clock(first), said.locked_at);
  for (const at of [6, 8]) assert.throws(() => runtime.clock(other(at)), /does not begin with its time/);     // the number of the part of the chain, and of the call in it
});

test("a node that does not know the block of a lock says nothing about its time", async () => {
  const chain = await registered(new Chain({ free: rich }).serve()), { block } = await go(lock, { text: TEXT }), known = chain.chain_getBlockHash;
  for (let i = 0; i < 9; i++) chain.make();
  let asked = 0;
  chain.chain_getBlockHash = function (n) { return n === block && ++asked === 1 ? null : known.call(this, n); };      // and whoever asks for the block null gets the newest one
  assert.equal((await see()).lock.at, chain.blocks.find(b => b.number === block).time);
  assert.equal(asked, 2);
});

test("a miner that nobody knows yet", async () => {
  const chain = new Chain().serve();
  assert.deepEqual(await see(), { free: 0, price: 0.0005, uid: null, lock: null, block: chain.best.number, now: chain.best.time });
});

test("strange things that others wrote are no text", async () => {
  const chain = new Chain({ free: rich }).serve(), at = `${NETUID} ${miner.hotkey} 1`;
  const strange = [{ type: "Sha256", value: "0x" + "00".repeat(32) }, { type: "ResetBondsFlag" }, { type: "Raw4", value: "0xff00ff00" },
    { type: "TimelockEncrypted", value: { encrypted: fromHex("0xd107"), reveal_round: 5n } }];
  for (const info of [[], ...strange.map(field => [field])]) {
    chain.best.state.locks[at] = { deposit: 0n, block: chain.best.number, info };
    assert.equal((await see()).lock, null);
  }
  chain.best.state.locks[at].info = [{ type: "Raw1", value: 97 }];
  assert.deepEqual((await see()).lock, { text: "a", block: chain.best.number, at: chain.best.time });
});

test("the page reads a lock as the validators do, with marks that nobody sees", async () => {
  const chain = await registered(new Chain({ free: rich }).serve()), marked = "\uFEFF" + TEXT;                          // a text file from Windows may begin like this
  const put = field => { chain.best.state.locks[`${NETUID} ${miner.hotkey} 1`] = { deposit: 0n, block: chain.best.number, info: [field] }; };
  put({ type: "Raw0" });
  assert.equal((await see()).lock.text, "");
  put({ type: "BigRaw", value: new TextEncoder().encode(marked) });
  assert.equal((await see()).lock.text, marked);
  assert.deepEqual([(await go(lock, { text: TEXT })).ok, chain.came.length], [true, 1]);                               // it does not count, so the right one still has to be written
});

// --- a place and a lock --------------------------------------------------------------------------------------------------

test("a new miner registers, locks its file, and locks a better one", async () => {
  const chain = new Chain({ free: rich }).serve(), place = await go(register);
  assert.deepEqual([place.ok, place.states], [true, ["sending", "waiting", "done"]], place.note);
  assert.equal(chain.sure.state.places[`${NETUID} ${miner.hotkey}`].block, place.block);                  // the chain is sure of it, not only the newest block
  const first = await go(lock, { text: TEXT }), second = await go(lock, { text: TEXT + "2" });
  assert.deepEqual([first.ok, second.ok, first.block < second.block], [true, true, true], first.note ?? second.note);
  const seen = await see();
  assert.deepEqual([seen.uid, seen.lock.text, seen.lock.block], [1, TEXT + "2", second.block]);
  assert.equal(seen.lock.at, chain.blocks.find(b => b.number === second.block).time);
  assert.equal(seen.free, (1e9 - 500000 - 1089641 - 2 * 408919) / 1e9);
  assert.equal(chain.came.length, 3);
});

test("what is already there is not sent again", async () => {
  const chain = await registered(new Chain({ free: rich }).serve()), first = await go(lock, { text: TEXT });
  const [place, again] = [await go(register), await go(lock, { text: TEXT })];
  assert.deepEqual([place.ok, again.ok, again.block], [true, true, first.block]);
  assert.deepEqual([place.states, again.states], [["done"], ["done"]]);
  assert.equal(chain.came.length, 1);
  assert.equal(chain.asked.filter(m => m === "author_submitExtrinsic").length, 1);
  const anew = await go(lock, { text: TEXT, after: first.block });                   // the file came too late for its night: the same words in a newer block are a new entry
  assert.deepEqual([anew.ok, anew.block > first.block, chain.came.length], [true, true, 2], anew.note);
});

test("the page keeps the description of the chain until the chain has a new one", async () => {
  const chain = new Chain({ free: rich, spec: ++spec }).serve(), reads = () => chain.asked.filter(m => m === "Metadata_metadata_at_version").length;
  await registered(chain);
  await go(lock, { text: TEXT });
  assert.equal(reads(), 0);
  chain.spec = ++spec;
  assert.equal((await go(lock, { text: TEXT + "2" })).ok, true);
  assert.equal(reads(), 1);
});

// --- when the chain says no ----------------------------------------------------------------------------------------------

test("too little money is said before anything is sent", async () => {
  for (const [free, how] of [[0, /has 0 test TAO/], [0.0004, /costs 0\.0005 test TAO.*0\.00109 test TAO.*has 0\.0004/], [0.0015, /has 0\.0015 test TAO, which is too little/]]) {
    const chain = new Chain({ free: { [miner.coldkey]: free } }).serve(), from = now(), r = await go(register);
    assert.deepEqual([r.ok, how.test(r.note), now() - from < 10000], [false, true, true], r.note);
    assert.equal(chain.asked.includes("author_submitExtrinsic"), false);
  }
});

test("a lock needs more in the wallet than it costs, and we say how much", async () => {
  const chain = new Chain({ free: { [miner.coldkey]: 0.0159 } }).serve(), all = await fast(needs({ network: "test", netuid: NETUID }));
  assert.deepEqual([all.register, all.lock].map(n => Math.round(n * 1e9)), [500000 + 1089641 + 500, 14368671 + 500]);
  assert.equal((await go(register)).ok, true);
  const r = await go(lock, { text: TEXT });
  assert.equal(r.ok, false);
  assert.equal(r.note, "The network takes a fee of 0.014369 test TAO first and gives back what it does not need. This wallet has 0.01431 test TAO, which is too little.");
  chain.best.state.accounts[miner.coldkey].free += 100000;
  assert.equal((await go(lock, { text: TEXT })).ok, true);
});

test("other reasons, in words for a beginner", async () => {
  const chain = new Chain({ free: rich }).serve();
  assert.match((await go(register, { netuid: 9 })).note, /no subnet 9/);
  assert.match((await go(lock, { text: TEXT })).note, /no place in the subnet/);
  chain.run = () => ({ invalid: { type: "Invalid", value: { type: "Call" } } });
  assert.match((await go(register)).note, /no reason that we know.*Invalid, Call/);
  chain.run = () => ({ invalid: { type: "Invalid", value: { type: "BadProof" } } });
  assert.match((await go(register)).note, /did not accept the signature/);
  chain.run = () => ({ invalid: { type: "Invalid", value: { type: "Custom", value: 6 } } });
  assert.match((await go(register)).note, /too much in a short time/);
  assert.equal(chain.came.length, 0);
});

test("a transaction that fails in its block ends with the reason, not with a timeout", async () => {
  const chain = new Chain({ free: rich }).serve(), from = now();
  chain.fails = "TooManyRegistrationsThisInterval";
  const r = await go(register);
  assert.deepEqual([r.ok, /too many miners/i.test(r.note), chain.came.length], [false, true, 1], r.note);
  assert.ok(now() - from < 60000);
  chain.fails = "ChannelMigrationPending";                              // the page has no words of its own for everything: then the chain's description speaks
  chain.best.state.places[`${NETUID} ${miner.hotkey}`] = { uid: 1, block: 1, owner: miner.coldkey };
  assert.match((await go(lock, { text: TEXT })).note, /hotkey-swap migration/);
});

test("a transaction has failed, but no node gives its block: the page does not say that it may still come in", async () => {
  const chain = new Chain({ free: rich }).serve();
  chain.fails = "TooManyRegistrationsThisInterval";
  chain.chain_getBlock = () => { throw new Error("no block"); };
  assert.match((await go(register)).note, /cannot see whether it came in/);
});

test("a full block is no reason to give up", async () => {
  const chain = new Chain({ free: rich }).serve(), place = chain.burned_register, asked = [];
  chain.burned_register = function (...all) { asked.push(1); return asked.length < 3 ? "TooManyRegistrationsThisBlock" : place.apply(this, all); };
  const r = await go(register);
  assert.deepEqual([r.ok, chain.came.length], [true, 1], r.note);
});

// --- trouble on the way --------------------------------------------------------------------------------------------------

test("a lost answer: the page looks first and pays once", async () => {
  const chain = new Chain({ free: rich }).serve();
  chain.lost = 1;
  const r = await go(register);
  assert.deepEqual([r.ok, chain.came.length], [true, 1], r.note);
  assert.equal(chain.sure.state.accounts[miner.coldkey].nonce, 1);
});

test("no answer because nothing arrived: the next node gets the very same bytes at once", async () => {
  const chain = new Chain({ free: rich }).serve(), handed = [], submit = chain.author_submitExtrinsic;
  chain.author_submitExtrinsic = function (hex) {
    if (handed.push([hex, now()]) === 1) throw new TypeError("Failed to fetch");
    return submit.call(this, hex);
  };
  const r = await go(register), [[first, at], [second, then]] = handed;
  assert.deepEqual([r.ok, handed.length, first === second, then - at < 5000, chain.came.length], [true, 2, true, true, 1], r.note);
});

test("pressed again while the first transaction is only in the newest block", async () => {
  const chain = new Chain({ free: rich }).serve();
  for (let i = 0; i < 4; i++) chain.make();
  chain.best.state.places[`${NETUID} ${miner.hotkey}`] = { uid: 1, block: chain.best.number, owner: miner.coldkey };
  const r = await go(register);
  assert.deepEqual([r.ok, r.states, chain.asked.includes("author_submitExtrinsic")], [true, ["waiting", "done"], false], r.note);
});

test("one node is down, then the other one", async () => {
  const chain = new Chain({ free: rich }).serve();
  chain.dead = [NODES.test[0]];
  assert.equal((await go(register)).ok, true);
  assert.ok(chain.urls.filter(u => u === NODES.test[0]).length <= 1);   // whoever is down is not asked first every time
  chain.dead = [NODES.test[1]];
  assert.equal((await go(lock, { text: TEXT })).ok, true);
  assert.equal(chain.came.length, 2);
});

// One node has lost the others: it answers everything, makes no blocks and gives nothing on.
function stands(sick, healthy, state) {
  const still = new Chain(state), honest = globalThis.fetch;
  still.grow = () => {};
  globalThis.fetch = async (url, all) => url === sick ? new Response(JSON.stringify(still.answer(JSON.parse(all.body)))) : honest(url, all);
  return healthy;
}

test("a node that stands still is left for the other one", async () => {
  for (const sick of NODES.test) {
    const chain = stands(sick, new Chain({ free: rich }).serve(), { free: rich }), r = await go(register);
    assert.deepEqual([r.ok, chain.came.length], [true, 1], `${sick}: ${r.note}`);
  }
});

test("money that has arrived is seen, although the node that we ask stands still", async () => {
  for (const sick of NODES.test) {
    stands(sick, new Chain({ free: rich }).serve());
    let seen = await see();
    for (let i = 0; i < 5; i++) { mock.timers.tick(10000); seen = await see(); }
    assert.equal(seen.free, 1, sick);
  }
});

test("one node alone sends nobody away, because it may be behind", async () => {
  for (const sick of NODES.test) {
    const chain = stands(sick, await registered(new Chain({ free: rich }).serve()), { free: rich }), r = await go(lock, { text: TEXT });       // it does not know our place yet
    assert.deepEqual([r.ok, chain.came.length], [true, 1], `${sick}: ${r.note}`);
  }
});

test("a node that is too busy to try a transaction: the next one does it, and only when nobody does it goes out untried", async () => {
  const chain = new Chain({ free: rich }).serve(), call = chain.state_call;
  let busy = 2;
  chain.state_call = function (what, ...more) {
    if (what === "BlockBuilder_apply_extrinsic" && busy-- > 0) throw Object.assign(new Error(), { answer: { code: -32005, message: "too many requests" } });
    return call.call(this, what, ...more);
  };
  const r = await go(lock, { text: TEXT });                             // it would cost a fee and bring nothing
  assert.deepEqual([/no place in the subnet/.test(r.note), chain.asked.includes("author_submitExtrinsic")], [true, false], r.note);
  busy = Infinity;
  const place = await go(register);
  assert.deepEqual([place.ok, chain.came.length], [true, 1], place.note);
});

test("one node takes no transactions: the other one gets it", async () => {
  const full = new Set(), refuse = () => new Response(JSON.stringify([{ id: 0, error: { code: 1016, message: "Immediately Dropped" } }]));
  const serve = () => {
    const chain = new Chain({ free: rich }).serve(), honest = globalThis.fetch;
    globalThis.fetch = async (url, all) => full.has(url) && all.body.includes("author_submitExtrinsic") ? refuse() : honest(url, all);
    return chain;
  };
  for (const node of NODES.test) {
    full.clear();
    full.add(node);
    const chain = serve(), r = await go(register);
    assert.deepEqual([r.ok, chain.came.length], [true, 1], `${node}: ${r.note}`);
  }
  NODES.test.forEach(node => full.add(node));
  serve();
  assert.match((await go(register)).note, /does not take it at the moment\. Try again in a few minutes\. \(Immediately Dropped\)/);
});

test("one node takes a transaction and keeps it to itself: after a while the other one gets it too", async () => {
  for (const keeper of NODES.test) {
    const chain = new Chain({ free: rich }).serve(), honest = globalThis.fetch;
    globalThis.fetch = async (url, all) => url === keeper && all.body.includes("author_submitExtrinsic") ? new Response(JSON.stringify([{ id: 0, result: "0x" }])) : honest(url, all);
    const r = await go(register);
    assert.deepEqual([r.ok, chain.came.length], [true, 1], `${keeper}: ${r.note}`);
  }
});

test("no node answers", async () => {
  const chain = new Chain({ free: rich }).serve();
  chain.dead = NODES.test;
  for (const job of [go(register), go(lock, { text: TEXT }), see()]) await assert.rejects(job, /no public node.*online/i);
  assert.deepEqual(new Set(chain.urls), new Set(NODES.test));
  assert.ok(chain.urls.length >= 6 * 3);
  await assert.rejects(see({ network: "mars" }), /network "mars"/);
});

test("a wrong address or a damaged wallet is no trouble of the network", async () => {
  const chain = new Chain({ free: rich }).serve();
  for (const wrong of [{ hotkey: miner.hotkey.slice(1) }, { coldkey: undefined }]) await assert.rejects(see(wrong), /no address/);
  await assert.rejects(go(register, { wallet: { ...miner, hotkey: "my miner" } }), /no address/);
  await assert.rejects(go(register, { wallet: { ...miner, secret: miner.secret.slice(1) } }), /damaged/);
  assert.equal(chain.urls.length, 0);
});

test("a node that talks nonsense counts as one that is down", async () => {
  const chain = new Chain({ free: rich }).serve(), honest = globalThis.fetch;
  for (const nonsense of ["<html>busy</html>", "[]", '{"jsonrpc":"2.0","id":null,"error":{"code":-32005,"message":"too many requests"}}', "null"]) {
    globalThis.fetch = async (url, all) => url === NODES.test[0] ? new Response(nonsense) : honest(url, all);
    assert.equal((await see()).free, 1);
  }
  globalThis.fetch = async (url, all) => url === NODES.test[1] ? new Response("", { status: 429 }) : honest(url, all);
  assert.equal((await go(register)).ok, true);
  assert.equal(chain.came.length, 1);
});

test("the network goes away after sending, and comes back", async () => {
  const chain = new Chain({ free: rich }).serve(), submit = chain.author_submitExtrinsic;
  chain.author_submitExtrinsic = function (hex) { const r = submit.call(this, hex); chain.dead = NODES.test; setTimeout(() => { chain.dead = []; }, 40000); return r; };
  const r = await go(register);
  assert.deepEqual([r.ok, chain.came.length], [true, 1], r.note);
});

test("the network goes away after sending, and stays away", async () => {
  const chain = new Chain({ free: rich }).serve(), submit = chain.author_submitExtrinsic, from = now();
  chain.author_submitExtrinsic = function (hex) { chain.dead = NODES.test; return submit.call(this, hex); };
  const r = await go(register);
  assert.deepEqual([r.ok, /cannot see whether it came in/.test(r.note)], [false, true], r.note);
  assert.ok(now() - from >= 90000 && now() - from < 130000);
  chain.dead = [];
  assert.deepEqual([(await go(register)).ok, chain.came.length], [true, 1]);
});

test("nothing comes in: an honest answer after ninety seconds, and a second try cannot pay twice", async () => {
  const chain = new Chain({ free: rich }).serve(), from = now();
  chain.stuck = true;
  const r = await go(register), took = now() - from;
  assert.deepEqual([r.ok, r.block, /may still/.test(r.note)], [false, undefined, true], r.note);
  assert.ok(took >= 90000 && took < 110000, `${took}`);
  assert.equal(chain.pool.length, 1);
  chain.stuck = false;
  const again = await go(register);
  assert.deepEqual([again.ok, chain.came.length, chain.sure.state.accounts[miner.coldkey].nonce], [true, 1, 1], again.note);
});

test("nothing comes in, and one node is dead: the page does not say that nobody answers", async () => {
  for (const wait of [0, 3000, 6000, 9000, 12000, 15000]) {
    const chain = new Chain({ free: rich }).serve(), honest = globalThis.fetch;
    chain.stuck = true;
    globalThis.fetch = async (url, all) => {
      if (url === NODES.test[0]) return honest(url, all);
      await new Promise(done => setTimeout(done, wait));
      throw new TypeError("Failed to fetch");
    };
    assert.match((await go(register)).note, /has not taken it within 90 seconds/, `the dead node takes ${wait} ms`);
  }
});

test("the newest block has it, but the chain does not get sure of it", async () => {
  const chain = new Chain({ free: rich }).serve();
  chain.late = 1000;
  for (const behind of [0, 80]) {                                       // a transaction is good for 64 blocks, so it must not begin at the last sure one when that is older
    for (let i = 0; i < behind; i++) chain.make();
    for (const b of chain.blocks) b.time -= behind * 12000;
    const wallet = behind ? await walletFrom(wallets[6].words, wallets[7].words) : miner;
    chain.best.state.accounts[wallet.coldkey] = { nonce: 0, free: 1e9 };
    const r = await go(register, { wallet });
    assert.deepEqual([r.ok, /sure/.test(r.note), chain.came.splice(0).length], [false, true, 1], r.note);
  }
});

test("a transaction that the network has forgotten is handed in again, the very same bytes", async () => {
  const chain = new Chain({ free: rich }).serve(), handed = [], submit = chain.author_submitExtrinsic;
  chain.author_submitExtrinsic = function (hex) { handed.push(hex); return handed.length === 1 ? "0x00" : submit.call(this, hex); };
  const r = await go(register);
  assert.deepEqual([r.ok, handed.length, new Set(handed).size, chain.came.length], [true, 2, 1, 1], r.note);
});

// --- several computers with the same wallet --------------------------------------------------------------------------------

// So many times another computer hands in a transaction with the same number just before the page does.
function outrun(chain, times) {
  const submit = chain.author_submitExtrinsic, key = coldkeyOf(miner);
  chain.author_submitExtrinsic = function (hex) {
    const { number: block } = this.sure, at = { nonce: this.open(hex).nonce, block, hash: this.chain_getBlockHash(block) };
    if (times-- > 0) submit.call(this, runtime.sign(lockCall(runtime, { netuid: NETUID, hotkey: miner.hotkey, text: `another one ${times}` }), key, at));
    return submit.call(this, hex);
  };
}

test("another computer with the same wallet is a moment faster", async () => {
  const chain = await registered(new Chain({ free: rich }).serve());
  outrun(chain, 1);
  const r = await go(lock, { text: TEXT });
  assert.deepEqual([r.ok, chain.came.length, chain.sure.state.accounts[miner.coldkey].nonce], [true, 2, 3], r.note);
  assert.equal((await see()).lock.text, TEXT);
});

test("another computer with the same wallet is faster every time", async () => {
  const chain = await registered(new Chain({ free: rich }).serve());
  outrun(chain, Infinity);
  const r = await go(lock, { text: TEXT });
  assert.deepEqual([r.ok, /faster every time/.test(r.note), chain.came.length], [false, true, 3], r.note);
});

test("another computer is faster, and then ours sleeps for hours: only the blocks that can hold our transaction are searched", async () => {
  const chain = await registered(new Chain({ free: rich }).serve());
  outrun(chain, 1);
  const submit = chain.author_submitExtrinsic, asleep = 500;
  chain.author_submitExtrinsic = function (hex) {
    const first = !this.came.length;
    try { return submit.call(this, hex); } finally {
      if (first) for (let i = 0; i < asleep; i++) this.make();
      if (first) for (const b of this.blocks) b.time -= asleep * 12000;
    }
  };
  const r = await go(lock, { text: TEXT }), searched = chain.asked.filter(m => m === "chain_getBlock").length;
  assert.deepEqual([r.ok, chain.came.length, searched < 64], [true, 2, true], `${r.note} ${searched}`);
});

test("a newer lock of another computer has taken the place of ours", async () => {
  const chain = await registered(new Chain({ free: rich }).serve()), put = chain.set_commitment_to, known = chain.chain_getBlockHash;
  let ours;
  chain.set_commitment_to = function (args, state, number, who) {
    const r = put.call(this, args, state, number, who), at = `${NETUID} ${miner.hotkey} 1`;
    if (number > chain.best.number) state.locks[at] = { ...state.locks[at], info: [{ type: "Raw5", value: toHex(new TextEncoder().encode("other")) }] }, ours = number;
    return r;
  };
  chain.chain_getBlockHash = function (n) { if (n !== ours) return known.call(this, n); ours = 0; return null; };            // the first node does not know this block yet
  const r = await go(lock, { text: TEXT });
  assert.deepEqual([r.ok, /another computer/.test(r.note), chain.came.length], [false, true, 1], r.note);
});

test("three computers with the same wallet register at the same time and pay once, and their locks come one after the other", async () => {
  const chain = new Chain({ free: rich }).serve(), three = make => Promise.all([1, 2, 3].map(make)), all = await three(() => go(register));
  assert.deepEqual([all.map(r => r.ok), chain.came.length], [[true, true, true], 1], JSON.stringify(all));
  const locks = await three(i => go(lock, { text: TEXT + i }));
  assert.deepEqual([locks.map(r => r.ok), chain.came.length], [[true, true, true], 4], JSON.stringify(locks));
});

test("three computers with a wallet each do not get in each other's way", async () => {
  const wallets = await Promise.all([1, 2, 3].map(() => newWallet()));
  const chain = new Chain({ free: Object.fromEntries(wallets.map(w => [w.coldkey, 0.1])) }).serve();
  const all = await Promise.all(wallets.map(async wallet => [await go(register, { wallet }), await go(lock, { wallet, text: TEXT })]));
  assert.deepEqual([all.flat().map(r => r.ok), chain.came.length], [Array(6).fill(true), 6], JSON.stringify(all));
  assert.equal(Object.keys(chain.sure.state.places).length, 3);
});

// --- a new version of the chain --------------------------------------------------------------------------------------------

test("the chain gets a new version between signing and sending", async () => {
  const chain = new Chain({ free: rich }).serve(), handed = [], submit = chain.author_submitExtrinsic;
  chain.author_submitExtrinsic = function (hex) { if (handed.push(hex) === 1) this.spec = ++spec; return submit.call(this, hex); };
  const r = await go(register);
  assert.deepEqual([r.ok, new Set(handed).size, chain.came.length], [true, 2, 1], r.note);
});

test("the description of the chain gets lost on the way", async () => {
  const chain = new Chain({ free: rich, spec: ++spec }).serve(), call = chain.state_call;
  let lost = 0;
  chain.state_call = function (what, ...more) {
    if (what === "Metadata_metadata_at_version" && ++lost === 1) throw new TypeError("Failed to fetch");
    return call.call(this, what, ...more);
  };
  assert.equal((await go(register)).ok, true);
  assert.equal(lost, 2);
});

// Puts one more extension at the end of the list in the chain's description. The types are numbers of that same description.
function extended(extension, type, silentType) {
  const text = s => { const b = new TextEncoder().encode(s); return [b.length << 2, ...b]; }, small = n => n < 64 ? [n << 2] : [((n << 2) | 1) & 255, n >> 6];
  const find = part => Buffer.from(metadata).lastIndexOf(Buffer.from(part));               // the same names stand once more in front, among the types
  const first = find(text("CheckNonZeroSender")) - 1, last = find(text("CheckMetadataHash")), { type: a, additionalSigned: b } = runtime.extensions.at(-1);
  assert.equal(metadata[first], runtime.extensions.length << 2);
  const end = last + text("CheckMetadataHash").length + small(a).length + small(b).length;
  const blob = [...metadata.slice(1 + 4, end), ...text(extension), ...small(type), ...small(silentType), ...metadata.slice(end)];
  blob[first - 5] += 4;
  const n = blob.length;
  return Uint8Array.from([1, (n << 2 | 2) & 255, n >> 6 & 255, n >> 14 & 255, n >>> 22, ...blob]);
}
const typed = test => Array.from({ length: runtime.types }, (_, i) => i).find(i => test(runtime.type(i))) ?? assert.fail("there is no such type");
const NOTHING = typed(t => t.type === "void"), OPTION = typed(t => t.type === "option" && t.value.type === "AccountId32");
const NUMBER = typed(t => t.type === "primitive" && t.value === "u32");

test("new extensions that may stay empty do not stop us", async () => {
  const byte = type => type === OPTION ? "0x00" : "0x";
  for (const [type, silentType] of [[NOTHING, NOTHING], [OPTION, NOTHING], [NOTHING, OPTION], [OPTION, OPTION]]) {
    const chain = new Chain({ free: rich, spec: ++spec, blob: extended("CheckTheWeather", type, silentType), travels: byte(type), silent: byte(silentType) }).serve();
    await registered(chain);
    assert.equal((await go(lock, { text: TEXT })).ok, true);
    assert.equal(chain.came.length, 1);
  }
});

test("an extension that we cannot fill in is named, and nothing is signed", async () => {
  for (const types of [[NUMBER, NOTHING], [NOTHING, NUMBER]]) {
    const chain = new Chain({ free: rich, spec: ++spec, blob: extended("CheckTheWeather", ...types) }).serve();
    await assert.rejects(go(register), /^Error: The chain has a new version that asks for "CheckTheWeather".*it sends nothing/);
    assert.equal(chain.asked.some(m => /submit|apply/.test(m)), false);
    assert.equal((await see()).free, 1);                                // reading goes on
  }
});

// The same description with another name of the same length in it.
function renamed(old, other) {
  const text = Buffer.from(metadata).toString("latin1");
  assert.ok(text.includes(old) && old.length === other.length);
  return Uint8Array.from(Buffer.from(text.replaceAll(old, other), "latin1"));
}

test("a new version never gets the description of the old one", async () => {
  // Two machines stand behind one address. The one that is asked for the description is a block late, and has not seen the new version yet.
  const chain = new Chain({ free: rich, spec: ++spec }).serve(), late = new Chain({ blob: renamed("burned_register", "burned_registry") }), call = chain.state_call;
  let asked = 0;
  chain.make();
  chain.state_call = function (what, ...more) { return /^Metadata/.test(what) && ++asked <= 2 ? late.state_call(what, ...more) : call.call(this, what, ...more); };
  assert.equal((await go(register)).ok, true);
});

test("a state that has changed is not guessed", async () => {
  new Chain({ spec: ++spec, blob: renamed("ChannelCommitmentOf", "ChannelCommitmentBy") }).serve();
  await assert.rejects(see(), /^Error: The chain has a new version that no longer keeps Commitments\.ChannelCommitmentOf/);
});

test("neither is a call", async () => {
  // The library writes a zero for a small number that is missing and says nothing. So the page reads back what it has written.
  for (const [old, other] of [["max_burn", "max_cost"], ["mecid", "maybe"], ["set_commitment_to", "set_commitment_at"]]) {
    const chain = new Chain({ free: rich, spec: ++spec, blob: renamed(old, other) }).serve();
    chain.best.state.places[`${NETUID} ${miner.hotkey}`] = { uid: 1, block: 1, owner: miner.coldkey };
    await assert.rejects(go(lock, { text: TEXT }), /^Error: The chain has a new version with.*set_commitment_to.*it sends nothing/);
    assert.equal(chain.asked.includes("author_submitExtrinsic"), false);
  }
});

test("a version that we do not know comes after sending: the page does not say that it sent nothing", async () => {
  const chain = new Chain({ free: rich }).serve(), submit = chain.author_submitExtrinsic;
  chain.author_submitExtrinsic = function (hex) { const r = submit.call(this, hex); Object.assign(this, { spec: ++spec, blob: renamed("ChannelCommitmentOf", "ChannelCommitmentBy") }); return r; };
  const r = await go(register);
  assert.deepEqual([r.ok, /cannot see whether it came in/.test(r.note)], [false, true], r.note);
});

// --- other people's libraries ----------------------------------------------------------------------------------------------

test("the file with the libraries was built from the pinned versions, and every licence is there", async () => {
  const read = name => readFile(new URL(name, import.meta.url), "utf8"), licences = await read("../vendor/LICENSES.txt");
  const { packages } = JSON.parse(await read("../../tools/substrate/package-lock.json")), [first] = (await read("../vendor/substrate.min.mjs")).split("\n");
  for (const [name, version] of Object.entries(packages[""].dependencies)) assert.equal(first.includes(`${name} ${version}`), name !== "esbuild", name);
  for (const [path, { version }] of Object.entries(packages)) {
    const name = path.replace("node_modules/", "");
    if (name && !name.includes("esbuild")) assert.ok(licences.includes(`${name} ${version}`), name);
  }
});
