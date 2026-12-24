// A public node of the Bittensor chain that knows only what a test tells it. No test here asks the real one.
import { createHash } from "node:crypto";
import { account, key } from "../js/chain.js";

export const HEAD = 8733500;
const turned = (n, size) => n.toString(16).padStart(size * 2, "0").match(/../g).reverse().join("");
export const count = n => turned(n * 4 + (n < 64 ? 0 : 1), n < 64 ? 1 : 2);        // how the chain writes the length of a list
export const weights = row => "0x" + count(row.length) + row.map(([uid, w]) => turned(uid, 2) + turned(w, 2)).join("");
export const blocks = all => "0x" + count(all.length) + all.map(n => turned(n, 8)).join("");
export const time = at => "0x" + turned(Date.parse(at), 8);
export const seal = (hotkey, fingerprint) => createHash("sha256").update(`${hotkey}:${fingerprint}`).digest("hex");
export function mark(night, sealed, block) {                                       // a commitment: deposit, block, and one field of plain text
  const text = `lastping1:${night}:${sealed}`;
  return `0x${"00".repeat(8)}${turned(block, 4)}04${(text.length + 1).toString(16)}${Buffer.from(text).toString("hex")}`;
}

// The state of the chain, as this record says that it is. Our validator sits on the first place.
export function chainOf({ netuid, last_payment: paid, nights }, change = {}) {
  const night = nights.findLast(n => n.on_chain?.ok), block = v => +v.extrinsic.split("-")[0];
  const state = { [key("Keys", netuid, 0)]: `0x${account(paid.hotkey)}`, [key("LastUpdate", netuid)]: blocks([block(paid)]),
    [key("Weights", netuid, 0)]: weights(Object.entries(paid.weights).map(([uid, w]) => [+uid, Math.round(w * 65535)])),
    [key("Now")]: time(`${night.night}T06:51:00Z`), [`${key("CommitmentOf", netuid)}:${account(paid.hotkey)}`]: mark(night.night, seal(paid.hotkey, night.fingerprint), block(night.on_chain)), ...change };
  return Object.fromEntries(Object.entries(state).filter(([, v]) => v !== undefined));
}

export function reply(state, calls) {
  const answer = (method, [a]) => method === "chain_getHeader" ? { number: `0x${HEAD.toString(16)}` } : method === "chain_getBlockHash" ? `0x${a.toString(16)}`
    : method === "state_queryStorageAt" ? [{ block: "0x0", changes: a.map(k => [k, state[k] ?? null]) }]
      : method === "state_getKeysPaged" ? Object.keys(state).filter(k => k.startsWith(a)) : state[a] ?? null;
  return calls.map(({ id, method, params }) => ({ jsonrpc: "2.0", id, result: answer(method, params) }));
}
