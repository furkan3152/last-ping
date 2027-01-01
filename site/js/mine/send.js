// What the chain knows of a miner, and the two transactions that a miner needs: a place in the subnet and the lock of a file. The coldkey signs and pays both.
import { toHex } from "../../vendor/substrate.min.mjs";
import { moving, pause, Refusal, withNode } from "./nodes.js";
import { because, last, PASSING, poor } from "./reasons.js";
import { ERA, runtimeOf } from "./runtime.js";
import { addressOk, coldkeyOf } from "./wallet.js";
import { room, SAY, tidy } from "../said.js";

export { NODES } from "../chain.js";

const MECHANISM = 0, CHANNEL = 1, LONGEST = 512, SHORT = 128;           // where a lock stands (src/lastping/config.py), and how many bytes the chain takes in which kind of field
const PATIENCE = 90000, STEP = 3000, AGAIN = 24000, TRIES = 3, TAO = 1e9;

// --- reading -----------------------------------------------------------------------------------------------------------

// The plain text of a record, or null. Others also write hashes, flags and sealed data there.
function textOf(record) {
  const [field] = record ? record.info : [];
  if (!/^(Raw\d+|BigRaw)$/.test(field?.type)) return null;
  const { value } = field, bytes = typeof value === "string" ? (value.slice(2).match(/../g) ?? []).map(v => parseInt(v, 16)) : [value ?? []].flat();
  try { return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(value instanceof Uint8Array ? value : Uint8Array.from(bytes)); } catch { return null; }
}

// Everything that matters to one miner, as it stood at the end of a block.
async function stateAt(ask, runtime, at, { netuid, coldkey, hotkey, channel = CHANNEL }) {
  const [account, burn, uid, record, block, now] = await runtime.read(ask, at, [["System", "Account", coldkey], ["SubtensorModule", "Burn", netuid],
    ["SubtensorModule", "Uids", netuid, hotkey], ["Commitments", "ChannelCommitmentOf", netuid, hotkey, channel], ["System", "Number"], ["Timestamp", "Now"]]);
  const text = textOf(record), lock = text === null ? null : { text, block: record.block };
  return { hash: at, free: Number(account.data.free) / TAO, nonce: account.nonce, price: Number(burn) / TAO, uid: uid ?? null, lock, block, now: Number(now) };
}

// A node that does not know a block says null, and it takes a question about the block null for one about the newest. So we ask another node instead.
async function hashOf(ask, block) {
  const [hash] = await ask([["chain_getBlockHash", block]]);
  if (!hash) throw new Error(`does not know block ${block}`);
  return hash;
}

const times = new Map();                                                // by the hash of the block, whose time never changes
async function timeOf(ask, runtime, block) {
  const hash = await hashOf(ask, block);
  if (!times.has(hash)) times.set(hash, runtime.clock((await ask([["chain_getBlock", hash]]))[0].block.extrinsics[0]));
  return times.get(hash);
}

function check(...addresses) {
  if (!addresses.every(addressOk)) throw new Error("This is no address of the Bittensor network. Copy it again, from the first letter to the last.");
}

export async function look({ network, netuid, coldkey, hotkey }) {
  check(coldkey, hotkey);
  return withNode(network, async ask => {
    const [head] = await ask([["chain_getBlockHash"]]), runtime = await runtimeOf(network, ask, head);
    const { free, price, uid, lock, block, now } = await stateAt(ask, runtime, head, { netuid, coldkey, hotkey });
    moving(network, block);
    return { free, price, uid, lock: lock && { ...lock, at: await timeOf(ask, runtime, lock.block) }, block, now };
  });
}

// --- the two calls -------------------------------------------------------------------------------------------------------

export const registerCall = (runtime, { netuid, hotkey }) => runtime.call("SubtensorModule", "burned_register", { netuid, hotkey });

export function lockCall(runtime, { netuid, hotkey, text, channel = CHANNEL }) {
  const bytes = new TextEncoder().encode(text), n = bytes.length;
  const field = n > SHORT ? { type: "BigRaw", value: bytes } : { type: `Raw${n}`, value: n === 1 ? bytes[0] : toHex(bytes) };
  return runtime.call("Commitments", "set_commitment_to", { netuid, mecid: MECHANISM, channel, hotkey, info: [field], max_burn: 0 });
}

// What has to lie in a wallet, in TAO, at the moment when it sends one of the two. A lock costs little in the end, but the chain takes thirty times as much first.
export async function needs({ network, netuid }) {
  return withNode(network, async ask => {
    const [hash] = await ask([["chain_getBlockHash"]]), runtime = await runtimeOf(network, ask, hash);
    const [burn, block] = await runtime.read(ask, hash, [["SubtensorModule", "Burn", netuid], ["System", "Number"]]);
    const nobody = { address: "5C4hrfjw9DjXZTzV3MwzrrAr9P1MJhSrvWGWqi1eSuyUpnhM", sign: () => new Uint8Array(64) };
    const args = { netuid, hotkey: nobody.address, text: "x".repeat(LONGEST) };
    const [place, lock] = await Promise.all([registerCall, lockCall].map(call => runtime.fee(ask, hash, runtime.sign(call(runtime, args), nobody, { nonce: 0, block, hash }))));
    const rest = Number(runtime.constant("Balances", "ExistentialDeposit")) / TAO;                    // an account with less than this is wiped out, so it has to stay
    return { register: Number(burn) / TAO + place + rest, lock: lock + rest };
  });
}

// --- sending -------------------------------------------------------------------------------------------------------------

// Signs the call with the first number that the wallet has not used. A node tries it first, so that nobody pays a fee for something that cannot work. A node may be too busy
// for that, or a block behind. Then the next one is asked, and only when nobody does it the transaction goes out untried.
async function prepare(ask, runtime, job, best, sure) {
  job.say("sending");
  const { block, hash } = best.block - sure.block < ERA / 2 ? sure : best;      // the transaction is born here and good for the next blocks, fewer than ERA
  const bytes = runtime.sign(job.call(runtime), job.key, { nonce: best.nonce, block, hash });
  let error = null;
  try { error = await runtime.rehearse(ask, best.hash, bytes); } catch (e) { if (!(e instanceof Refusal) || ++job.untried < TRIES) throw e; }
  if (!error) return { sent: { bytes, nonce: best.nonce, born: block, seen: best, next: 0 } };
  const fee = poor(error) && await runtime.fee(ask, best.hash, bytes).catch(() => null);
  return { why: because(error, runtime, { ...job, seen: { ...best, fee } }), passing: PASSING.includes(last(error)) };
}

// Gives the signed bytes to a node. They may be handed in as often as one likes, the network takes them once. Gives a sentence if no node wants them.
async function handIn(ask, job) {
  if (job.sent.given) {                                                 // in no block after a while: this node may keep it to itself, so the next one gets it too
    job.sent.given = false;
    throw new Error("has our transaction for a while, but it is in no block");
  }
  job.sent.next = Date.now() + AGAIN;
  try { await ask([["author_submitExtrinsic", job.sent.bytes]]); } catch (e) {
    // 1012 to 1014: the network has it already, or another one with the same number. Outdated: it stands in a block, or another one does. The next looks will tell.
    const there = e instanceof Refusal && ([1012, 1013, 1014].includes(e.code) || /outdated/.test(e.message));
    if (!there) job.sent.next = 0;
    if (!(e instanceof Refusal)) throw e;                               // no answer: it may have arrived all the same
    if (!there && job.sent.refused) return `The network does not take it at the moment. Try again in a few minutes. (${e.message})`;
    if (!there) { job.sent.refused = true; throw e; }                   // the next node may take it
  }
  job.sent.given = true;
  job.say("waiting");
}

// What became of a transaction whose number is used up although its result does not show. null when another one had the same number and came first.
async function fate(ask, runtime, job, sure) {
  for (let n = job.sent.born + 1; n < job.sent.born + ERA && n <= sure.block; n++) {      // the computer may have slept for hours meanwhile
    const hash = await hashOf(ask, n), [{ block }] = await ask([["chain_getBlock", hash]]), number = block.extrinsics.indexOf(job.sent.bytes);
    if (number < 0) continue;
    const error = await runtime.failure(ask, hash, number);
    if (error) return because(error, runtime, { ...job, seen: job.sent.seen });
    return "It came in, but something newer has already taken its place. Does another computer work with the same wallet?";
  }
  return null;
}

// One look at the chain, and the one thing that has to be done now. Gives the end of the story, or null when it is not over yet.
async function step(ask, job) {
  const heads = await ask([["chain_getFinalizedHead"], ["chain_getBlockHash"]]), runtime = await runtimeOf(job.network, ask, heads[1]);
  const [sure, best] = await Promise.all(heads.map(at => stateAt(ask, runtime, at, job)));
  if (job.done(sure)) {
    job.say("done");
    return { ok: true, block: await job.since(ask, runtime, sure) };
  }
  moving(job.network, best.block);
  if (job.sent && sure.nonce > job.sent.nonce) {
    const note = await fate(ask, runtime, job, sure);
    if (note) return { ok: false, note };
    job.sent = null;
    if (++job.tries === TRIES) return { ok: false, note: "Another computer or another tab works with the same wallet and was faster every time. Try again in a few minutes." };
  }
  Object.assign(job, { near: job.done(best), blind: false });
  if (job.near) job.say("waiting");
  else if (!job.sent) {
    const { sent, why, passing } = await prepare(ask, runtime, job, best, sure);
    if (why && !passing) {                                              // this node may be behind, so a no counts only when the next one says it too
      if (job.refused) return { ok: false, note: why };
      job.refused = true;
      throw new Error(`says no: ${why}`);
    }
    Object.assign(job, sent ? { sent, why: null, end: Date.now() + PATIENCE } : { why });
  }
  if (job.near || !job.sent || Date.now() < job.sent.next) return null;
  job.why = await handIn(ask, job);
  if (job.why) job.sent = null;                                         // no node has it, so the next round signs a new one
  return job.why && ++job.tries === TRIES ? { ok: false, note: job.why } : null;
}

// What to say when the time is over.
function unsure({ near, why, blind }) {
  if (blind) return "No public node gives a useful answer any more, so we cannot see whether it came in. Look again before you do anything else.";
  if (near) return "It is in the newest blocks, but the chain is not sure of them yet. Look again in a few minutes.";
  return why ?? "The chain has not taken it within 90 seconds. It may still come in during the next minutes, so look again before you do anything else.";
}

// Brings one call onto the chain, once, also when an answer gets lost or somebody presses the button twice. Every round looks first. As long as our transaction
// may still come in, only the same bytes are handed in again. A new one takes the first number that the wallet has not used, and of all transactions with one number
// the chain takes one.
async function bring({ onState, wallet, ...rest }) {
  check(wallet.hotkey);
  const key = coldkeyOf(wallet), job = { ...rest, key, coldkey: key.address, hotkey: wallet.hotkey };
  Object.assign(job, { sent: null, why: null, near: false, tries: 0, untried: 0, end: Date.now() + PATIENCE });
  let said = null;
  job.say = state => { if (state !== said) onState?.(said = state); };
  for (;;) {
    job.blind = true;                                                   // until a node shows us the chain
    try {
      const end = await withNode(job.network, ask => step(ask, job), job.sent ? 1 : TRIES);
      if (end) return end;
    } catch (e) {
      if (!job.sent) throw e;                                           // after sending, the end can still be seen once the network is back
    }
    if (Date.now() >= job.end) return { ok: false, note: unsure(job) };
    await pause(STEP);
  }
}

export async function register({ network, netuid, wallet, onState }) {
  return bring({
    network, netuid, wallet, onState, buys: true, call: runtime => registerCall(runtime, { netuid, hotkey: wallet.hotkey }), done: seen => seen.uid !== null,
    since: async (ask, runtime, { hash, uid }) => Number((await runtime.read(ask, hash, [["SubtensorModule", "BlockAtRegistration", netuid, uid]]))[0]),
  });
}

// `after`: a lock with the same words that stood there before this block does not count.
export async function lock({ network, netuid, wallet, text, after = 0, onState }) {
  const size = new TextEncoder().encode(text ?? "").length;
  if (!size) return { ok: false, note: "The lock is empty." };
  if (size > LONGEST) return { ok: false, note: `The lock is too long: ${size} bytes, and the chain takes ${LONGEST} at most. Use a shorter web address for the file.` };
  return bring({
    network, netuid, wallet, onState, call: runtime => lockCall(runtime, { netuid, hotkey: wallet.hotkey, text }), done: seen => seen.lock?.text === text && seen.lock.block > after,
    since: (ask, runtime, seen) => seen.lock.block,
  });
}

// What the miner wants to tell everybody. It is signed like a lock and stands beside it, in a channel of its own, so no lock is touched. A newer message takes the place of the older one.
export async function say({ network, netuid, wallet, text, onState }) {
  const words = tidy(text ?? "");
  if (!words) return { ok: false, note: "There is nothing to send yet." };
  const letters = text.toLowerCase().replace(/[^a-z]/g, ""), signs = text.replace(/[^A-Za-z0-9]/g, "");                   // however somebody has divided them
  if (signs.includes(wallet.secret) || Object.values(wallet.words).some(s => letters.includes(s.replaceAll(" ", "")))) return { ok: false, note: "Your secret key stands in this text, so it was not sent. Take it out, and never show it to anybody." };
  if (room(words) < 0) return { ok: false, note: `This is ${-room(words)} bytes too long for the chain. Make it a little shorter.` };
  const whole = SAY.prefix + words, { channel } = SAY, place = { netuid, hotkey: wallet.hotkey, text: whole, channel };
  return bring({ network, netuid, wallet, onState, channel, call: runtime => lockCall(runtime, place), done: seen => seen.lock?.text === whole, since: (ask, runtime, seen) => seen.lock.block });
}
