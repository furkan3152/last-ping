// A small Bittensor chain in memory, with the real description of the public testnet. It makes a block every twelve seconds of the test's clock, is sure of it two
// blocks later, and checks every transaction as the real one does. It takes transactions apart by hand, in the layout of the Python library (mine-chain.json),
// so a mistake of the page cannot hide here.
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { AccountId, Blake2256, compact, decAnyMetadata, fromHex, getDynamicBuilder, getLookupFn, mergeUint8, toHex, u32, unifyMetadata, verify } from "../vendor/substrate.min.mjs";
import { NODES } from "../js/chain.js";

export const fixture = JSON.parse(readFileSync(new URL("./mine-chain.json", import.meta.url)));
export const metadata = new Uint8Array(gunzipSync(readFileSync(new URL("./mine-metadata.gz", import.meta.url))));
// What the real chain takes first for each call, and what it keeps in the end.
const FEES = { burned_register: [1089641, 1089641], set_commitment_to: [14368671, 408919] };
const FIRST = 8737000, BLOCK = 12000, TAO = 1e9, name = n => n ? "0xb10c" + n.toString(16).padStart(60, "0") : fixture.genesis;
const no = (code, message, data) => Object.assign(new Error(message), { answer: { code, message, data } });
const invalid = type => ({ invalid: { type: "Invalid", value: { type } } });

export class Chain {
  // blob, spec: another description and its number. travels, silent: what an extension that the page has never seen adds to a transaction and to what is signed.
  constructor({ blob = metadata, spec = fixture.version.specVersion, travels = "0x", silent = "0x", free = {} } = {}) {
    const about = unifyMetadata(decAnyMetadata(blob)), dyn = getDynamicBuilder(getLookupFn(about));
    Object.assign(this, { blob, spec, dyn, travels: fromHex(travels), silent: fromHex(silent), calls: dyn.buildDefinition(about.extrinsic.call), price: 500000, subnets: [1, 775],
      pool: [], came: [], asked: [], dead: [], lost: 0, stuck: false, fails: null, late: 2 });
    const accounts = Object.fromEntries(Object.entries(free).map(([who, tao]) => [who, { nonce: 0, free: Math.round(tao * TAO) }]));
    this.blocks = [{ number: FIRST, time: Date.now() - 5000, state: { accounts, places: {}, locks: {} }, body: [this.clock(Date.now() - 5000)], events: [] }];
  }

  get best() { return this.blocks.at(-1); }
  get sure() { return this.blocks[Math.max(0, this.blocks.length - 1 - this.late)]; }
  clock(time) {
    const { codec, location } = this.dyn.buildCall("Timestamp", "set"), call = mergeUint8([Uint8Array.of(5, ...location), codec.enc({ now: BigInt(time) })]);
    return toHex(mergeUint8([Uint8Array.of(call.length << 2), call]));
  }

  grow() { while (Date.now() >= this.best.time + BLOCK) this.make(); }
  make() {
    const { number, state } = this.best, time = this.best.time + BLOCK, next = { number: number + 1, time, state: structuredClone(state), body: [this.clock(time)], events: [] };
    for (const hex of this.stuck ? [] : this.pool.splice(0)) {
      const result = this.run(hex, next.state, next.number, this.fails);
      if (result.invalid) continue;                                     // its number was used by another one, or it is too old: a node forgets such a transaction
      const phase = [0, ...u32.enc(next.body.push(hex) - 1)], info = [4, 4, 0, 0], topics = [0];
      next.events.push(result.error ? [...phase, ...this.dyn.buildEvent("System", "ExtrinsicFailed").location, ...this.wrong(result.error), ...info, ...topics]
        : [...phase, ...this.dyn.buildEvent("System", "ExtrinsicSuccess").location, ...info, ...topics]);
      this.came.push(hex);
    }
    this.blocks.push(next);
  }

  // How the chain writes an error of one of its parts: the number of the part, and four bytes for the number of the error.
  wrong([pallet, type]) { return [3, ...this.dyn.buildError(pallet, type).location, 0, 0, 0]; }

  open(hex) {
    const b = fromHex(hex), take = n => b.slice(at, at += n);
    let at = 0;
    const count = () => { const size = [1, 2, 4][b[at] & 3]; return Math.floor(take(size).reduceRight((n, v) => n * 256 + v, 0) / 4); };
    if (count() !== b.length - at) throw no(1010, "Invalid Transaction", "wrong length");
    if (toHex(take(2)) !== "0x8400") throw no(1010, "Invalid Transaction", "not a signed transaction of version 4 from an account");
    const signer = take(32), [kind] = take(1), signature = take(64), from = at;
    const [low, high] = take(2), nonce = count(), tip = count(), [mode] = take(1), more = toHex(take(this.travels.length));
    if (kind !== 1 || tip !== 0 || mode !== 0 || more !== toHex(this.travels)) throw no(1010, "Invalid Transaction", "something in it is not what it should be");
    const period = 2 << (low & 15), phase = (low >> 4) + high * 16, call = b.slice(at);
    return { signer, who: AccountId(42).dec(signer), signature, nonce, period, phase, call, travels: b.slice(from, at) };
  }

  // What becomes of a transaction in a block, as the real chain tells it. Changes the state.
  run(hex, state, number, fails) {
    const t = this.open(hex), account = state.accounts[t.who] ??= { nonce: 0, free: 0 }, birth = Math.floor((number - t.phase) / t.period) * t.period + t.phase;
    const versions = [u32.enc(this.spec), u32.enc(fixture.version.transactionVersion)], blocks = [fromHex(fixture.genesis), fromHex(name(birth))];
    let signed = mergeUint8([t.call, t.travels, ...versions, ...blocks, Uint8Array.of(0), this.silent]);
    if (signed.length > 256) signed = Blake2256(signed);
    if (!verify(signed, t.signature, t.signer)) return invalid("BadProof");
    if (t.nonce !== account.nonce) return invalid(t.nonce < account.nonce ? "Stale" : "Future");
    const { type: pallet, value: { type, value } } = this.calls.dec(t.call), [first, kept] = FEES[type];
    if (account.free < first) return invalid("Payment");
    account.nonce++;
    account.free -= first;
    const error = fails ?? this[type](value, state, number, t.who, account);
    account.free += first - kept;
    return { error: error && [pallet, error] };
  }

  burned_register({ netuid, hotkey }, state, number, who, account) {
    if (!this.subnets.includes(netuid)) return "SubnetNotExists";
    if (state.places[`${netuid} ${hotkey}`]) return "HotKeyAlreadyRegisteredInSubNet";
    if (account.free < this.price) return "NotEnoughBalanceToStake";
    account.free -= this.price;
    state.places[`${netuid} ${hotkey}`] = { uid: Object.keys(state.places).length + 1, block: number, owner: who };
  }

  set_commitment_to({ netuid, mecid, channel, hotkey, info, max_burn }, state, number, who) {
    if (!state.places[`${netuid} ${hotkey}`]) return "AccountNotAllowedCommit";
    if (state.places[`${netuid} ${hotkey}`].owner !== who || mecid !== 0 || max_burn !== 0n) return "AccountNotAuthorized";
    state.locks[`${netuid} ${hotkey} ${channel}`] = { deposit: 0n, block: number, info };
  }

  // --- what a public node answers ---------------------------------------------------------------------------------------

  storage({ number, time, state, events }) {
    const all = {}, put = (pallet, item, value, ...key) => { const { keys, value: codec } = this.dyn.buildStorage(pallet, item); all[keys.enc(...key)] = toHex(codec.enc(value)); };
    const data = free => ({ free: BigInt(free), reserved: 0n, frozen: 0n, flags: 1n << 127n });
    for (const [who, { nonce, free }] of Object.entries(state.accounts)) put("System", "Account", { nonce, consumers: 0, providers: 1, sufficients: 0, data: data(free) }, who);
    for (const n of this.subnets) put("SubtensorModule", "Burn", BigInt(this.price), n);
    for (const [at, { uid, block }] of Object.entries(state.places)) {
      put("SubtensorModule", "Uids", uid, +at.split(" ")[0], at.split(" ")[1]);
      put("SubtensorModule", "BlockAtRegistration", BigInt(block), +at.split(" ")[0], uid);
    }
    for (const [at, lock] of Object.entries(state.locks)) put("Commitments", "ChannelCommitmentOf", lock, +at.split(" ")[0], at.split(" ")[1], +at.split(" ")[2]);
    put("System", "Number", number);
    put("Timestamp", "Now", BigInt(time));
    all[this.dyn.buildStorage("System", "Events").keys.enc()] = toHex(mergeUint8([compact.enc(events.length), ...events.map(e => Uint8Array.from(e))]));
    return all;
  }

  at(hash) {
    const b = hash ? this.blocks.find(v => name(v.number) === hash) : this.best;
    if (!b) throw no(-32000, "Client error: UnknownBlock: Header was not found in the database");
    return b;
  }

  chain_getBlockHash(n) { return n === undefined ? name(this.best.number) : n === 0 || this.blocks.some(b => b.number === n) ? name(n) : null; }
  chain_getFinalizedHead() { return name(this.sure.number); }
  chain_getBlock(hash) { return { block: { header: {}, extrinsics: this.at(hash).body } }; }
  state_getRuntimeVersion(hash) { return this.at(hash) && { ...fixture.version, specVersion: this.spec }; }
  chain_getHeader() { return { number: "0x" + this.best.number.toString(16) }; }
  state_getKeysPaged(prefix, count, start) { return Object.keys(this.storage(this.best)).filter(k => k.startsWith(prefix) && (!start || k > start)).sort().slice(0, count); }
  state_queryStorageAt(keys) { const all = this.storage(this.best); return [{ block: name(this.best.number), changes: keys.map(k => [k, all[k] ?? null]) }]; }
  state_getStorage(key, hash) { return this.storage(this.at(hash))[key] ?? null; }
  state_call(what, data, hash) {
    const { state, number } = this.at(hash);
    if (what === "Metadata_metadata_versions") return "0x080e0000000f000000";
    if (what === "Metadata_metadata_at_version") return data === "0x0f000000" ? toHex(this.blob) : "0x00";
    if (what === "TransactionPaymentApi_query_info") {                  // it looks neither at the signature nor at the sender
      const { value: { type } } = this.calls.dec(this.open(data.slice(0, -8)).call), { value } = this.dyn.buildRuntimeCall("TransactionPaymentApi", "query_info");
      return toHex(value.enc({ weight: { ref_time: 1n, proof_size: 1n }, class: { type: "Normal" }, partial_fee: BigInt(FEES[type][0]) }));
    }
    if (what !== "BlockBuilder_apply_extrinsic") throw no(4003, "Client error: Execution failed: Runtime api not found");
    const { error, invalid: value } = this.run(data, structuredClone(state), number);
    if (value) return toHex(this.dyn.buildRuntimeCall("BlockBuilder", "apply_extrinsic").value.enc({ success: false, value }));
    return toHex(Uint8Array.from(error ? [0, 1, ...this.wrong(error)] : [0, 0]));
  }

  author_submitExtrinsic(hex) {
    const { who, nonce } = this.open(hex), { state, number } = this.best;
    if (this.pool.includes(hex)) throw no(1013, "Transaction is already in the pool", undefined);
    if (nonce < (state.accounts[who]?.nonce ?? 0)) throw no(1010, "Invalid Transaction", "Transaction is outdated");
    if (this.run(hex, structuredClone(state), number).invalid?.value.type === "BadProof") throw no(1010, "Invalid Transaction", "Transaction has a bad signature");
    if (this.pool.map(v => this.open(v)).some(v => v.who === who && v.nonce === nonce))
      throw no(1014, "Priority is too low: (1 vs 1)", "The transaction has too low priority to replace another transaction already in the pool.");
    this.pool.push(hex);
    if (this.lost > 0) { this.lost--; throw new TypeError("Failed to fetch"); }
    return toHex(Blake2256(fromHex(hex)));
  }

  answer(calls) {
    this.grow();
    return calls.map(({ id, method, params }) => {
      this.asked.push(method === "state_call" ? params[0] : method);
      try { return { jsonrpc: "2.0", id, result: this[method](...params) }; } catch (e) {
        if (!e.answer) throw e;
        return { jsonrpc: "2.0", id, error: e.answer };
      }
    });
  }

  // Stands in for the network. Only the nodes that the page really knows are there.
  serve() {
    this.urls = [];
    globalThis.fetch = async (url, { body }) => {
      this.urls.push(url);
      if (!Object.values(NODES).flat().includes(url) || this.dead.includes(url)) throw new TypeError("Failed to fetch");
      return new Response(JSON.stringify(this.answer(JSON.parse(body))));
    };
    return this;
  }
}
