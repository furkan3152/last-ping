// The box: it keeps the model files of miners who have no web address of their own. One file for Cloudflare, without any other. How to run it: README.md.
// It takes a file only when the chain already holds a lock with this very address and a seal that fits the bytes. Only registered hotkeys can write a lock, each has one at a
// time, and a new one is another transaction. So there is no cheaper way in, nobody can hand in a file under somebody else's lock, and what is here never changes.
const MOST = 3 * 1024 * 1024;                                           // MAX_FILE_BYTES in src/lastping/config.py
const NODES = ["https://test.finney.opentensor.ai", "https://test.chain.opentensor.ai"];            // public nodes of the Bittensor testnet, as in site/js/chain.js
const LOCKS = "ca407206ec1ab726b2636c4b145ac2879c5c69a0275b3557148363741c6560ca", CHANNEL = "01";     // where the chain keeps Commitments.ChannelCommitmentOf, and the channel for locks
const FILE = /^\/f\/([a-z0-9][a-z0-9-]{0,22}[a-z0-9]\/([0-9a-f]{16}))\.onnx$/;
const OPEN = { "access-control-allow-origin": "*", "x-content-type-options": "nosniff" };             // any page may ask, and no browser takes a file for a page
const MAY = { ...OPEN, "access-control-allow-methods": "GET, HEAD, PUT", "access-control-allow-headers": "x-hotkey, content-type", "access-control-max-age": "86400" };
const MEMORY = 30;                                                      // seconds for which Cloudflare remembers that a file is missing. It allows no less

export default {
  async fetch(request, env) {
    try { return await answer(request, env); } catch (e) { return e instanceof Response ? e : no(503, `The box cannot do this right now: ${e.message}`, 10); }
  },
};

// A refusal. With `seconds` it is one that can change by itself.
const no = (status, error, seconds) => Response.json({ error }, { status,
  headers: { ...OPEN, "cache-control": "no-store", "access-control-expose-headers": "retry-after", ...seconds && { "retry-after": seconds } } });

function answer(request, env) {
  const { host, pathname, search } = new URL(request.url), [, key, id] = (pathname + search).match(FILE) ?? [], { method } = request;
  if (method === "OPTIONS") return new Response(null, { status: 204, headers: MAY });
  if (key && method === "PUT") return take(request, env, key, id, (env.HOST || host).split(" ").map(h => `https://${h}${pathname}`));
  if (key && (method === "GET" || method === "HEAD")) return give(method, env, key);
  return no(404, "There is nothing here. This box only keeps the model files of Last Ping miners.");
}

// Always the whole file, and always as a download.
async function give(method, env, key) {
  const bytes = await env.FILES.get(key, { type: "arrayBuffer", cacheTtl: MEMORY });
  if (!bytes) return no(404, "There is no file here. A new one can take a minute until it is seen everywhere.");
  return new Response(method === "HEAD" ? null : bytes, { headers: { ...OPEN, "content-type": "application/octet-stream", "content-length": bytes.byteLength, "content-disposition": "attachment",
    "cache-control": "public, max-age=31536000, immutable" } });
}

// The cheap questions first, and the chain last. Nothing is written down but the file and its seal.
async function take(request, env, key, id, urls) {
  const hotkey = request.headers.get("x-hotkey") ?? "", owner = account(hotkey), length = request.headers.get("content-length") ?? "";
  if (!owner) throw no(400, "The header x-hotkey has to be the address of your hotkey, 48 letters and digits that begin with 5.");
  if (!/^\d+$/.test(length)) throw no(411, "The header content-length has to say how long the file is.");
  if (+length > MOST) throw no(413, "The file is larger than 3 MB.");
  const bytes = await read(request.body, +length);
  if (!model(bytes)) throw no(415, "This is not an ONNX file.");
  const seal = await sha256(`${hotkey}:${await sha256(bytes)}`);
  if (!seal.startsWith(id)) throw no(422, `This file of this hotkey belongs to another address, because its seal begins with ${seal.slice(0, 16)}.`);
  const { value, metadata } = await env.FILES.getWithMetadata(key, { type: "stream", cacheTtl: MEMORY });
  await value?.cancel();
  if (value && metadata?.seal !== seal) throw no(422, "Another file has this address already, and nothing here is ever replaced.");
  const url = value ? urls[0] : await locked(env, owner, seal, urls);
  if (!value) await env.FILES.put(key, bytes, { metadata: { seal } });
  return Response.json({ url }, { status: value ? 200 : 201, headers: { ...OPEN, "cache-control": "no-store" } });
}

// The body in one piece: a home connection can bring it in two thousand, and waking up for each takes longer than the free plan allows. There is room for one byte more
// than announced: if that one comes, the rest is not read.
async function read(body, size) {
  const reader = body?.getReader({ mode: "byob" });
  let room = new ArrayBuffer(size + 1), at = 0, done = !reader, value;
  while (!done && at <= size) {
    ({ done, value } = await reader.read(new Uint8Array(room, at), { min: size - at || 1 }));
    room = value.buffer;                                                // reading takes the memory away and gives it back
    at += value.length;
  }
  if (at !== size) throw no(400, at > size ? "The file is longer than content-length says." : "Not all of it has arrived: the file is shorter than content-length says.");
  return new Uint8Array(room, 0, size);
}

// Does it look like an ONNX file? Its outermost fields have to be numbers (kind 0) or so many bytes (kind 2) and fill the file exactly, and the version of the format (field 1)
// and the network (field 7) have to be among them. This only stops mistakes, a web page for example. The validators look inside: src/lastping/sandbox.py.
function model(b) {
  const seen = new Set();
  let at = 0;
  const number = () => { let n = 0; for (let step = 1, v = 128; v & 128 && step < 2 ** 70; step *= 128) { v = b[at++]; n += (v & 127) * step; } return n; };
  for (let fields = 0; at < b.length && fields < 10000; fields++) {     // a real one has a handful, and time is short
    const field = number(), kind = field % 8, size = number();
    if (kind === 2) at += size; else if (kind) return false;
    seen.add(field);
  }
  return at === b.length && seen.has(1 * 8) && seen.has(7 * 8 + 2);
}

// --- the chain -------------------------------------------------------------------------------------------------------

// The address in the lock of this account, if the chain holds one with this very seal and one of these addresses. One node that shows it is enough, because a new block reaches one of
// them some seconds before the other.
async function locked(env, owner, seal, urls) {
  const place = "0x" + LOCKS + little(env.NETUID || 775, 2) + xxhash64(owner) + owner + CHANNEL, seen = [];
  for (const node of NODES) {
    const lock = await ask(node, place).catch(() => undefined);
    const url = urls.find(u => lock === `lastping1:${seal}:${u}`);
    if (url) return url;
    if (lock !== undefined) seen.push(lock);
  }
  if (!seen.length) throw no(503, "No public node of the chain answers right now.", 10);
  const other = seen.find(lock => lock !== null), where = other?.match(/^lastping1:[0-9a-f]{64}:(https:\/\/[!-~]+)$/)?.[1];
  throw no(409, other === undefined ? "The chain does not show a lock of this hotkey yet." : `The newest lock of this hotkey on the chain is another one${where ? `, for ${where}` : ""}. `
    + "If that stays so, lock this file again, and make sure that no other computer works with the same wallet.", 6);
}

// What one node says that stands in this place: a text, or null for nothing at all.
async function ask(node, place) {
  const body = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "state_getStorage", params: [place] });
  const r = await fetch(node, { method: "POST", headers: { "content-type": "application/json", "user-agent": "lastping" }, body, signal: AbortSignal.timeout(5000) });
  const { result } = await r.json();
  if (r.ok && result === null) return null;
  if (!r.ok || !/^0x([0-9a-f]{2})+$/.test(result)) throw new Error("no answer");
  return textOf(Uint8Array.from(result.slice(2).match(/../g), v => parseInt(v, 16)));
}

// A lock as the chain writes it: the deposit (8 bytes), the block (4), how many fields there are (1), and the first field. Its kind comes first: 1 to 129 is a text of 0 to 128
// bytes, 136 a longer one with its length in the next two bytes. Everything else is no text. The validators read only the first field too, `_text` in src/lastping/chain.py.
function textOf(b) {
  const kind = b[13], long = kind === 136, start = long ? 16 : 14, size = long ? (b[14] | b[15] << 8) >> 2 : kind - 1;
  return long || kind <= 129 ? new TextDecoder("utf-8", { ignoreBOM: true }).decode(b.subarray(start, start + size)) : "";       // with every mark, seen or not
}

const LETTERS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
// The 32 bytes behind an address of this network, or nothing. A wrong letter in it is found later, because then the seal does not fit.
function account(address) {
  let n = 0n;
  for (const c of /^5[1-9A-HJ-NP-Za-km-z]{47}$/.test(address) ? address : "") n = n * 58n + BigInt(LETTERS.indexOf(c));
  return n.toString(16).match(/^2a([0-9a-f]{64})[0-9a-f]{4}$/)?.[1];     // one byte for the network in front, two for typing errors behind
}

// The chain writes numbers with the last byte first.
const turned = hex => hex.match(/../g).reverse().join(""), little = (n, size) => turned(BigInt(n).toString(16).padStart(2 * size, "0"));
const hex = buffer => Array.from(new Uint8Array(buffer), v => v.toString(16).padStart(2, "0")).join("");
const sha256 = async v => hex(await crypto.subtle.digest("SHA-256", typeof v === "string" ? new TextEncoder().encode(v) : v));

// xxhash64 of the 32 bytes of an account. The chain puts it before the account itself, so that the places are spread evenly.
const [A, B, C, D] = [0x9e3779b185ebca87n, 0xc2b2ae3d27d4eb4fn, 0x165667b19e3779f9n, 0x85ebca77c2b2ae63n];
const cut = n => BigInt.asUintN(64, n), roll = (n, by) => cut(n << by | n >> 64n - by), mix = (sum, part) => cut(roll(cut(sum + part * B), 31n) * A);
function xxhash64(owner) {
  const parts = owner.match(/.{16}/g).map(v => BigInt("0x" + turned(v))), sums = [A + B, B, 0n, -A].map((start, i) => mix(start, parts[i]));
  let h = [1n, 7n, 12n, 18n].reduce((all, by, i) => all + roll(sums[i], by), 0n);
  for (const sum of sums) h = cut((cut(h) ^ mix(0n, sum)) * A + D);
  h = cut(h + 32n);
  h = cut((h ^ h >> 33n) * B);
  h = cut((h ^ h >> 29n) * C);
  return little(h ^ h >> 32n, 8);
}
