// Asks the Bittensor chain what our validator wrote there, and compares it with the record. The browser asks a public node by itself,
// with plain HTTPS requests. Nothing of ours is in between.
import { cell, node } from "./dom.js";

export const NODES = {
  test: ["https://test.finney.opentensor.ai", "https://test.chain.opentensor.ai"],
  finney: ["https://archive.chain.opentensor.ai", "https://entrypoint-finney.opentensor.ai"],
};
// Where the chain keeps a thing: the hashes of the pallet's name and of its own name, as `twox128` makes them, and then the numbers it is asked for.
const SUBTENSOR = "658faa385070e074c85bf6b568cf0555", PLACES = {
  Keys: SUBTENSOR + "9f99a2ce711f3a31b2fc05604c93f179", Weights: SUBTENSOR + "a1e7036061f484bc3048a64b64e35ec4", LastUpdate: SUBTENSOR + "696e262a16e52255a69d8acd79354146",
  CommitmentOf: "ca407206ec1ab726b2636c4b145ac287419a60ae8b01e6dcaebd7317e43c69bf", Now: "f0c365c3cf59d671eb72da0e7a4113c49f1f0515f462cdcf84e0f1d6045dfcbb",
};
export const two = n => [n & 255, n >> 8].map(v => v.toString(16).padStart(2, "0")).join("");
export const key = (name, ...numbers) => "0x" + PLACES[name] + numbers.map(two).join("");

const bytes = hex => Uint8Array.from((hex ?? "0x").slice(2).match(/../g) ?? [], v => parseInt(v, 16));
const number = (b, at, size) => b.subarray(at, at + size).reduceRight((n, v) => n * 256 + v, 0);
// The chain writes the length of a list first, in one, two or four bytes. The last two bits say how many.
function list(b, size, read) {
  const kind = b[0] & 3, wide = [1, 2, 4][kind], n = number(b, 0, wide) >>> 2;
  return Array.from({ length: n }, (_, i) => read(b, wide + i * size));
}

// Where anybody can look at a block, in a public block explorer that is not ours.
const blockLink = (network, block) => `https://polkadot.js.org/apps/?rpc=${encodeURIComponent(NODES[network][0].replace("https", "wss") + ":443")}#/explorer/query/${block}`;
export const blockNamed = (network, n) => { const name = `block ${n.toLocaleString("en-GB")}`; return NODES[network] ? node("a", { href: blockLink(network, n) }, name) : name; };

const LETTERS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
// The 32 bytes behind an address, as the chain writes them.
export function account(address) {
  let n = 0n;
  for (const c of address) n = n * 58n + BigInt(LETTERS.indexOf(c));
  return n.toString(16).padStart(70, "0").slice(-68, -4);              // one byte for the network in front, two for typing errors behind
}

const sha256 = async words => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(words)))].map(v => v.toString(16).padStart(2, "0")).join("");

// Puts several questions to the first public node that answers.
export async function reach(network, questions) {
  for (const node of NODES[network] ?? []) {
    const ask = async (...calls) => {
      const body = JSON.stringify(calls.map(([method, ...params], id) => ({ jsonrpc: "2.0", id, method, params })));
      const r = await fetch(node, { method: "POST", headers: { "content-type": "application/json" }, body, signal: AbortSignal.timeout(15000) });
      if (!r.ok) throw new Error(`${r.status} from ${node}`);
      const all = (await r.json()).sort((x, y) => x.id - y.id), bad = all.find(v => v.error);
      if (bad) throw new Error(bad.error.message);
      return all.map(v => v.result);
    };
    try { return { node, ask, answers: await ask(...questions) }; } catch (e) { console.info(`${node}: ${e.message}`); }
  }
  throw new Error("no public node of the network answers right now");
}

// The newest vote of the validator that keeps this record, and the newest night whose answers it has written to the chain.
export async function askChain({ netuid, network, last_payment: paid, nights }) {
  const night = nights.findLast(n => n.on_chain?.ok), us = paid?.hotkey ?? night?.on_chain.hotkey, blockOf = v => +v.extrinsic.split("-")[0];
  if (!us) throw new Error("this record has written nothing to the chain yet");
  const all = Array.from({ length: 256 }, (_, uid) => key("Keys", netuid, uid));
  const { node, ask, answers: [head, last, [{ changes }], hash] } = await reach(network, [["chain_getHeader"], ["state_getStorage", key("LastUpdate", netuid)], ["state_queryStorageAt", all],
    ["chain_getBlockHash", night ? blockOf(night.on_chain) : 0]]);
  const uid = all.indexOf(changes.find(([, v]) => v?.slice(2) === account(us))?.[0]), out = { node, block: parseInt(head.number, 16), us, uid, vote: null, mark: null, right: uid >= 0 };
  if (uid < 0) return out;                                              // our validator has no place in this subnet any more
  const [row, places] = await ask(["state_getStorage", key("Weights", netuid, uid)], ["state_getKeysPaged", key("CommitmentOf", netuid), 1000, null, hash]);
  if (paid) {
    const votes = list(bytes(row), 4, (b, at) => [number(b, at, 2), number(b, at + 2, 2)]), sum = votes.reduce((s, [, w]) => s + w, 0);
    const weights = Object.fromEntries(votes.map(([u, w]) => [u, w / sum])), block = list(bytes(last), 8, (b, at) => number(b, at, 8))[uid], later = block > blockOf(paid);
    const same = [...new Set([...Object.keys(weights), ...Object.keys(paid.weights)])].every(u => Math.abs((weights[u] ?? 0) - (paid.weights[u] ?? 0)) < 1e-4);
    out.vote = { block, weights, right: later || (block === blockOf(paid) && same), later };           // a later vote is on its way into the record
  }
  if (night) {
    const place = places.find(k => k.endsWith(account(us))), [wrote, now] = place ? await ask(["state_getStorage", place, hash], ["state_getStorage", key("Now"), hash]) : [];
    const text = new TextDecoder().decode(bytes(wrote)).match(/lastping1:\S*/)?.[0] ?? "", seal = await sha256(`${us}:${night.fingerprint}`);
    out.mark = { night: night.night, block: blockOf(night.on_chain), at: number(bytes(now), 0, 8), right: text === `lastping1:${night.night}:${seal}` };
  }
  out.right = [out.vote, out.mark].every(v => !v || v.right);
  return out;
}

// --- on the page -----------------------------------------------------------------------------------------------------

const day = t => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }).replace(" at ", ", ") + " UTC";

export function chainAsker(button, box, source) {
  const { network, last_payment: paid } = source.index, number = n => n.toLocaleString("en-US");
  const block = n => blockNamed(network, n);
  const whose = uid => +uid === paid.owner ? "burned, because no miner has earned it" : `to number ${uid}, ${source.name(Object.keys(paid.shares).find(k => source.entry(k)?.hotkey === paid.to[uid]) ?? "a miner")}`;
  const row = (what, says, right) => node("tr", { className: right ? "" : "bad" }, node("th", { scope: "row" }, what), node("td", {}, ...says), cell("The record says", right ? "the same" : "something else"));
  button.onclick = async () => {
    const state = node("p", { role: "status" }, "Asking a public node…"), body = node("tbody");
    button.disabled = true;
    box.replaceChildren(state);
    try {
      const r = await askChain(source.index);
      if (r.vote) body.append(row("The validator's newest vote on who is paid", [block(r.vote.block), ": ", Object.entries(r.vote.weights).sort((a, b) => b[1] - a[1]).map(([u, w]) => `${+(w * 100).toFixed(1)}% ${whose(u)}`).join(", "),
        r.vote.later ? ". This vote is newer than the record, which will have it in a few minutes" : ""], r.vote.right));
      if (r.mark) {
        const hours = Math.floor((Date.parse(r.mark.night + "T00:00:00Z") + 864e5 - r.mark.at) / 36e5);
        body.append(row(`The fingerprint of all answers of ${day(r.mark.night).split(",")[0]}`, [block(r.mark.block), `, written on ${day(r.mark.at)}`, hours >= 0 ? `, ${hours} h before anybody could know the first true place` : ""], r.mark.right));
      }
      box.append(node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["", "The chain says", "The record says"].map(t => node("th", { scope: "col" }, t)))), body)));
      state.textContent = `Your browser asked ${new URL(r.node).host}, a public node of the Bittensor ${network === "test" ? "testnet" : "network"}, which stands at block ${number(r.block)}. `
        + (r.uid < 0 ? "The validator of this record has no place in the subnet there." : r.right ? "The record says what the chain says." : "Something in the record is not what the chain says.");
      state.className = r.right ? "good" : "bad";
    } catch (e) {
      console.info(e);
      state.textContent = `This did not work here: ${e.message}.`;
      state.className = "bad";
    }
    button.disabled = false;
  };
}
