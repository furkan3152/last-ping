// The chain describes itself: its calls, its state, and what belongs into a signature. This file takes everything from that description. So a new version of the
// chain does not stop us as long as the calls of a miner mean the same, and when they do not, we notice it before anything is signed.
import { Blake2256, compact, decAnyMetadata, fromHex, getDynamicBuilder, getLookupFn, mergeUint8, toHex, u32, unifyMetadata, Vector } from "../../vendor/substrate.min.mjs";
import { Refusal, Stop } from "./nodes.js";

export const ERA = 64;                                                  // blocks for which a transaction is good
const SIGNED = 0x80, LAYOUT = 4, FORMS = [15, 16];                      // the versions of the formats that we know
const join = (...parts) => mergeUint8(parts.map(p => p instanceof Uint8Array ? p : Uint8Array.from(p)));
const stranger = what => new Stop(`The chain has a new version ${what}. This page cannot work with it yet, so it sends nothing. Please come back later.`);

// Two values are the same when this makes the same text of them. The chain may turn the order of the fields around, and a field that is left out is an empty one.
const plain = value => JSON.stringify(value, (_, v) => typeof v === "bigint" ? `${v}` : v instanceof Uint8Array ? toHex(v)
  : v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => a < b ? -1 : 1)) : v);
// Large numbers have a type of their own in JavaScript.
const sized = (type, value) => typeof value === "number" && (type?.isBig || /^[iu](64|128|256)$/.test(type?.value)) ? BigInt(value) : value;

// What to write for something that we do not know: nothing if it takes no room, and "none" if it is optional. null when it cannot be left empty.
function blank(type) {
  if (type.type === "void") return [];
  if (type.type === "option") return [0];
  if (type.type === "array") return type.len ? null : [];
  if (type.type !== "struct" && type.type !== "tuple") return null;
  const parts = Object.values(type.value).map(blank);
  return parts.includes(null) ? null : parts.flat();
}

// The names in an error of the chain, from the outside in: ["Module", "SubtensorModule", "SubnetNotExists"] or ["Invalid", "Payment"].
const names = e => e?.type === undefined ? typeof e === "number" ? [e] : [] : [e.type, ...names(e.value)];

export class Runtime {
  constructor(description, { specVersion, transactionVersion }, genesis) {
    this.about = unifyMetadata(decAnyMetadata(description));
    this.type = getLookupFn(this.about);
    this.build = getDynamicBuilder(this.type);
    Object.assign(this, { specVersion, transactionVersion, genesis });
  }

  get types() { return this.about.lookup.length; }
  get extensions() { return this.about.extrinsic.extensionsByVersion[0]; }
  pallet(name) { return this.about.pallets.find(p => p.name === name); }
  constant(pallet, name) { return this.build.buildConstant(pallet, name).dec(this.pallet(pallet).constants.find(c => c.name === name).value); }

  // Writes a value in the form that the chain asks for and reads it back. If something else comes out, the form is not the one that we know.
  write(codec, value, what) {
    let bytes = null;
    try { bytes = codec.enc(value); } catch { /* it does not fit at all */ }
    if (bytes && plain(codec.dec(bytes)) === plain(value)) return bytes;
    throw stranger(`with another form of ${what}`);
  }

  call(pallet, name, args) {
    const calls = this.pallet(pallet)?.calls, fields = calls && this.type(calls.type).value[name]?.value;
    if (!fields) throw stranger(`without ${pallet}.${name}`);
    const { codec, location } = this.build.buildCall(pallet, name);
    return join(location, this.write(codec, Object.fromEntries(Object.entries(args).map(([k, v]) => [k, sized(fields[k], v)])), `${pallet}.${name}`));
  }

  // What every signature covers besides the call: what travels with the transaction, and what both sides know already.
  around(nonce, block, hash) {
    const phase = block % ERA, era = { type: `Mortal${(Math.log2(ERA) - 1) | (phase & 15) << 4}`, value: phase >> 4 };
    const known = {
      CheckSpecVersion: [, this.specVersion], CheckTxVersion: [, this.transactionVersion], CheckGenesis: [, this.genesis], CheckMortality: [era, hash], CheckNonce: [nonce],
      ChargeTransactionPayment: [0], CheckMetadataHash: [{ type: "Disabled" }],                               // no tip, and no hash of the description
    };
    const one = (id, value, name) => {
      const type = this.type(id), empty = blank(type);
      if (value !== undefined) return this.write(this.build.buildDefinition(id), sized(type, value), `"${name}"`);
      if (!empty) throw stranger(`that asks for "${name}" in every transaction`);
      return empty;
    };
    return ["type", "additionalSigned"].map((part, i) => join(...this.extensions.map(e => one(e[part], known[e.identifier]?.[i], e.identifier))));
  }

  // The whole signed transaction, good for the 64 blocks after the named one. key: { address, sign }.
  sign(call, key, { nonce, block, hash }) {
    const { version, address, signature } = this.about.extrinsic, [travels, silent] = this.around(nonce, block, hash), type = id => this.build.buildDefinition(id);
    if (!version.includes(LAYOUT)) throw stranger("with another kind of transactions");
    const message = join(call, travels, silent), signed = key.sign(message.length > 256 ? Blake2256(message) : message);
    const who = this.write(type(address), { type: "Id", value: key.address }, "addresses");
    const proof = this.write(type(signature), { type: "Sr25519", value: toHex(signed) }, "signatures");
    const body = join([SIGNED | LAYOUT], who, proof, travels, call);
    return toHex(join(compact.enc(body.length), body));
  }

  // Reads things from the state after a block: [pallet, name, ...key] each. What is not there comes as the chain's own default, or as undefined.
  async read(ask, at, things) {
    const items = things.map(([pallet, name, ...key]) => {
      if (!this.pallet(pallet)?.storage?.items.some(v => v.name === name)) throw stranger(`that no longer keeps ${pallet}.${name}`);
      return { ...this.build.buildStorage(pallet, name), key };
    });
    const found = await ask(items.map(v => ["state_getStorage", v.keys.enc(...v.key), at]));
    return items.map((v, i) => found[i] === null ? v.fallback : v.value.dec(found[i]));
  }

  // Lets a node work something out with the chain's own program, on a copy of the state. Nothing of it stays.
  async work(ask, at, api, method, input) {
    if (!this.about.apis.some(a => a.name === api && a.methods.some(m => m.name === method))) throw new Refusal({ message: `this chain has no ${api}.${method}` });
    const [answer] = await ask([["state_call", `${api}_${method}`, input, at]]);
    return this.build.buildRuntimeCall(api, method).value.dec(answer);
  }

  // Tries a transaction without sending it. Gives the names in the error, or null if it would work.
  async rehearse(ask, at, transaction) {
    const { success, value } = await this.work(ask, at, "BlockBuilder", "apply_extrinsic", transaction);
    return success && value.success ? null : names(success ? value.value : value);
  }

  // The fee of a transaction in TAO, as the chain takes it first. It gives back what was not needed.
  async fee(ask, at, transaction) {
    const length = toHex(u32.enc(transaction.length / 2 - 1)).slice(2), { partial_fee } = await this.work(ask, at, "TransactionPaymentApi", "query_info", transaction + length);
    return Number(partial_fee) / 1e9;
  }

  // The names in the error of the transaction with this number in its block, or null if it worked.
  async failure(ask, hash, number) {
    const [events] = await this.read(ask, hash, [["System", "Events"]]);
    const ours = events.filter(({ phase }) => phase.type === "ApplyExtrinsic" && phase.value === number);
    const failed = ours.find(({ event }) => event.type === "System" && event.value.type === "ExtrinsicFailed");
    return failed ? names(failed.event.value.value.dispatch_error) : null;
  }

  // What the chain's own programmers say about an error.
  explain([, pallet, name]) {
    const errors = this.pallet(pallet)?.errors;
    return errors && this.type(errors.type).innerDocs[name]?.join(" ").replace(/\s+/g, " ").trim();
  }

  // The first transaction of every block sets its clock. Nodes that have forgotten an old state still have the block.
  clock(first) {
    const { codec, location } = this.build.buildCall("Timestamp", "set"), bytes = fromHex(first).slice(2);                 // the length and the version stand in front
    if (bytes[0] !== location[0] || bytes[1] !== location[1]) throw new Error("this block does not begin with its time");
    return Number(codec.dec(bytes.slice(2)).now);
  }
}

const kept = new Map();
function keep(key, make) {
  if (!kept.has(key)) kept.set(key, make().catch(e => { kept.delete(key); throw e; }));
  return kept.get(key);
}

async function open(ask, at, version) {
  const [offered] = await ask([["state_call", "Metadata_metadata_versions", "0x", at]]), form = FORMS.find(v => Vector(u32).dec(offered).includes(v));
  if (!form) throw stranger("that describes itself in another form");
  const [description, genesis] = await ask([["state_call", "Metadata_metadata_at_version", toHex(u32.enc(form)), at], ["chain_getBlockHash", 0]], 60000);  // a megabyte
  return new Runtime(fromHex(description), version, genesis);
}

// The version of the chain after a block. Its description is read once and stays good until the number changes. Both are asked for the same block, because the chain
// may change in between, and behind one address there can be a machine that is late. A new number with an old description would sign something else than we mean.
export async function runtimeOf(network, ask, at) {
  const [version] = await ask([["state_getRuntimeVersion", at]]);
  return keep(`${network} ${version.specVersion}`, () => open(ask, at, version));
}
