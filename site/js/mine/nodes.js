// Asks the public nodes of a network, with plain HTTPS requests.
import { NODES } from "../chain.js";

export const pause = ms => new Promise(done => setTimeout(done, ms));

// A sentence for the miner. Another node would not change it.
export class Stop extends Error {}

// A node that says no is no trouble on the way.
export class Refusal extends Error {
  constructor({ code, message, data }) {
    super([message, data].filter(v => typeof v === "string").join(": "));
    this.code = code;
  }
}

async function put(node, calls, patience) {
  const body = JSON.stringify(calls.map(([method, ...params], id) => ({ jsonrpc: "2.0", id, method, params })));
  const r = await fetch(node, { method: "POST", headers: { "content-type": "application/json" }, body, signal: AbortSignal.timeout(patience) });
  if (!r.ok) throw new Error(`${r.status} from ${node}`);
  const all = await r.json();
  return calls.map((_, id) => {
    const { error, result } = all.find(v => v.id === id);
    if (error) throw new Refusal(error);
    return result;
  });
}

const last = new Map();                                                 // the node that answered last comes first, so that a dead one costs its time only once

const STILL = 30000, tops = new Map();                                  // the newest block that we know of each network, and when we saw it first
// A chain that lives makes a block every twelve seconds. A node that shows no new one for longer may have lost the others, so the next one has to go on. Only the time
// between two looks counts here, because the clock of a computer may be wrong.
export function moving(network, block) {
  const { top, since } = tops.get(network) ?? {}, now = Date.now();
  if (!(block <= top) || now < since) tops.set(network, { top: block, since: now });
  else if (now - since > STILL) {
    tops.delete(network);                                               // the next node starts from the beginning
    throw new Error(`stands still at block ${block}`);
  }
}

// Does a whole step with one node, because another one may not know the newest block yet. When something goes wrong, the next node starts the step again.
export async function withNode(network, step, rounds = 3) {
  if (!NODES[network]) throw new Stop(`There is no network "${network}" here.`);
  const nodes = NODES[network].toSorted((a, b) => (b === last.get(network)) - (a === last.get(network)));
  let trouble;
  for (let round = 0; round < rounds; round++) {
    if (round) await pause(2000 * round);
    for (const node of nodes) {
      try {
        const out = await step((calls, patience = 15000) => put(node, calls, patience));
        last.set(network, node);
        return out;
      } catch (e) {
        if (e instanceof Stop) throw e;
        console.info(`${node}: ${e.message}`);
        trouble = e;
      }
    }
  }
  throw new Error(`No public node of the network gives an answer right now. Is this computer online? (${trouble.message})`);
}
