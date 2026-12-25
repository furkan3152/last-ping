// The box that keeps the files, box/worker.js, and the miner's side of it, site/js/mine/box.js. Shelf, chain, network and clock are made up here, nothing is asked outside.
// locks.json holds three real locks as a public node gave them on 25 December 2026, and three that the chain's own Python library wrote for the small file in it.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import test from "node:test";
import worker from "../../box/worker.js";
import { NODES } from "../js/chain.js";
import { address, cleanName, put, reach } from "../js/mine/box.js";

const read = name => readFileSync(new URL(`../../${name}`, import.meta.url)), locks = JSON.parse(read("site/tests/locks.json"));
const [SHORT, LONG, BOBS] = locks.made, SMALL = Buffer.from(locks.body, "hex"), BOX = "lastping.pages.dev", { hotkey: ALICE, key: PLACE } = LONG;
const hash = v => createHash("sha256").update(v).digest("hex"), sealOf = (hotkey, body) => hash(`${hotkey}:${hash(body)}`), hex = v => Buffer.from(v).toString("hex");
const urlOf = lock => lock.text.slice(75), pathOf = lock => urlOf(lock).slice(`https://${BOX}`.length), PATH = pathOf(LONG);
const pathFor = (hotkey, body, name = "cagri") => `/f/${name}/${sealOf(hotkey, body).slice(0, 16)}.onnx`;

// A lock as the chain writes it: the deposit, the block, one field, and its kind before the text. Up to 128 bytes the kind says how many there are.
const written = (text, size = Buffer.byteLength(text), long = size > 128) => `0x${"00".repeat(8)}6e52850004${hex(long ? [136, (size * 4 + 1) & 255, size >> 6] : [size + 1])}${hex(text)}`;
// From outside a model of so many bytes: the version of the format, and a network that fills the rest. Its length takes four bytes.
const model = size => Buffer.concat([Buffer.from([8, 10, 58, ...[0, 7, 14, 21].map(by => (size - 7) >> by & 127 | (by < 21 ? 128 : 0))]), Buffer.alloc(size - 7, 1)]);

// Workers KV, as far as the box uses it.
function shelf() {
  const files = new Map(), find = (key, { cacheTtl }) => { assert.ok(cacheTtl >= 30, "Cloudflare refuses less"); return files.get(key); };
  return {
    files, writes: 0,
    async get(key, how) { assert.equal(how.type, "arrayBuffer"); return find(key, how)?.value.slice().buffer ?? null; },
    async getWithMetadata(key, how) { const file = find(key, how); return { value: file ? new Blob([file.value]).stream() : null, metadata: file?.metadata ?? null }; },
    async put(key, value, { metadata }) { this.writes++; files.set(key, { value: new Uint8Array(value).slice(), metadata }); },
  };
}

// A box with an empty shelf, and the two public nodes. A node is what stands in its storage, or a function that answers as it likes.
function world(...nodes) {
  const asked = [], env = { FILES: shelf(), NETUID: "775", HOST: BOX };
  globalThis.fetch = async (url, init) => {
    const { method, params } = JSON.parse(init.body), node = nodes[NODES.test.indexOf(url)];
    asked.push([url, method, ...params]);
    return typeof node === "function" ? node(init) : Response.json({ jsonrpc: "2.0", id: 1, result: node[params[0]] ?? null });
  };
  const ask = (method, path, headers, body) => worker.fetch(new Request(`https://${BOX}${path}`, { method, headers, body, duplex: "half" }), env);
  const send = (path, hotkey, body, headers) => ask("PUT", path, { "x-hotkey": hotkey, "content-length": body.length, ...headers }, body);
  return { asked, env, files: env.FILES.files, ask, send };
}
const silent = () => { throw new TypeError("fetch failed"); };

// A refusal says why in words that a page can show, any page may read it, and nobody remembers it.
async function refused(answer, status, why) {
  const r = await answer, { error, ...more } = await r.json();
  assert.equal(r.status, status, error);
  assert.match(error, why);
  assert.deepEqual([more, ...["content-type", "cache-control", "access-control-allow-origin"].map(name => r.headers.get(name))], [{}, "application/json", "no-store", "*"]);
  if (status === 409 || status === 503) assert.ok(+r.headers.get("retry-after") > 0, "when to come back");
  return error;
}

// --- the box ---------------------------------------------------------------------------------------------------------

test("a file whose lock stands on the chain is kept, and comes back as it was", async () => {
  assert.deepEqual([SHORT, LONG, BOBS].map(l => written(l.text)), [SHORT, LONG, BOBS].map(l => l.value), "this test writes a lock as the chain does");
  for (const [{ hotkey, key, text }, value] of [[SHORT, SHORT.value], [SHORT, written(SHORT.text, 128, true)], [LONG, LONG.value], [BOBS, BOBS.value]]) {
    const { asked, files, env, ask, send } = world({ [key]: value }, silent), path = pathOf({ text });
    const first = await send(path, hotkey, SMALL);
    assert.deepEqual([first.status, await first.json()], [201, { url: `https://${BOX}${path}` }]);
    assert.deepEqual(asked, [[NODES.test[0], "state_getStorage", key]]);
    assert.deepEqual([...files], [[path.slice(3, -5), { value: new Uint8Array(SMALL), metadata: { seal: text.slice(10, 74) } }]], "nothing but the file and its seal");
    assert.deepEqual([(await send(path, hotkey, SMALL)).status, asked.length, env.FILES.writes], [200, 1, 1], "it is there, so nobody is asked and nothing is written");
    const got = await ask("GET", path), head = await ask("HEAD", path);
    for (const r of [got, head]) {
      assert.equal(r.status, 200);
      assert.deepEqual(Object.fromEntries(r.headers), { "access-control-allow-origin": "*", "cache-control": "public, max-age=31536000, immutable", "content-disposition": "attachment",
        "content-length": `${SMALL.length}`, "content-type": "application/octet-stream", "x-content-type-options": "nosniff" });
    }
    assert.deepEqual([Buffer.from(await got.arrayBuffer()), (await head.arrayBuffer()).byteLength], [SMALL, 0]);
  }
});

test("a real model is taken, and one of 3 MB, but not one byte more", async () => {
  const most = read("src/lastping/config.py").toString().match(/^MAX_FILE_BYTES = ([\d *]+)$/m)[1].split("*").reduce((a, b) => a * b, 1);
  for (const body of [read("src/lastping/files/plain.onnx"), read("examples/around.onnx"), model(most)]) {
    const path = pathFor(ALICE, body), w = world({ [PLACE]: written(`lastping1:${sealOf(ALICE, body)}:https://${BOX}${path}`) }, silent);
    assert.equal((await w.send(path, ALICE, body)).status, 201);
    assert.deepEqual(Buffer.from(await (await w.ask("GET", path)).arrayBuffer()), Buffer.from(body));
  }
  const body = model(most + 1), path = pathFor(ALICE, body), w = world({ [PLACE]: written(`lastping1:${sealOf(ALICE, body)}:https://${BOX}${path}`) }, silent);
  await refused(w.send(path, ALICE, body), 413, /larger than 3 MB/);
  await refused(w.send(path, ALICE, body, { "content-length": most }), 400, /longer/);
  assert.equal(w.files.size, 0);
});

test("a file that comes in the small pieces of a home connection does not wake the box for each of them", async t => {
  const body = model(3 * 1024 * 1024), path = pathFor(ALICE, body), w = world({ [PLACE]: written(`lastping1:${sealOf(ALICE, body)}:https://${BOX}${path}`) }, silent);
  const reads = t.mock.method(ReadableStreamBYOBReader.prototype, "read").mock, pieces = new ReadableStream({ type: "bytes", start() { this.at = 0; }, pull(c) {
    if (this.at < body.length) return c.enqueue(new Uint8Array(body.subarray(this.at, this.at += 1400)));
    c.close();
    c.byobRequest?.respond(0);
  } });
  assert.equal((await w.ask("PUT", path, { "x-hotkey": ALICE, "content-length": body.length }, pieces)).status, 201);
  assert.ok(Buffer.from(w.files.get(path.slice(3, -5)).value).equals(body));
  assert.ok(reads.callCount() < 5, `it wakes up ${reads.callCount()} times`);
});

test("the real locks are found where the chain keeps them, and read", async () => {
  for (const lock of locks.real) {
    const { asked, send, files } = world({ [lock.key]: lock.value }, {});
    const why = await refused(send(pathFor(lock.hotkey, SMALL), lock.hotkey, SMALL), 409, /another one/);
    assert.ok(why.includes(urlOf(lock)), why);
    assert.deepEqual([asked, files.size], [NODES.test.map(node => [node, "state_getStorage", lock.key]), 0]);
  }
});

test("only a lock of this hotkey counts, for this file and address, in this channel and subnet", async () => {
  const other = (from, to) => ({ [PLACE]: written(LONG.text.replace(from, to)) }), none = /does not show a lock/, field = LONG.value.slice(28);
  for (const [what, state, why] of [
    ["nothing", {}, none],
    ["the lock of somebody else", { [BOBS.key]: LONG.value }, none],
    ["another channel", { [PLACE.replace(/01$/, "00")]: LONG.value, [PLACE.replace(/01$/, "02")]: LONG.value }, none],
    ["another subnet", { [PLACE.replace("6560ca0703", "6560ca0700")]: LONG.value }, none],
    ["another name", other("/cagri/", "/veli/"), /for https:\/\/lastping\.pages\.dev\/f\/veli\//],
    ["another box", other(BOX, "example.org"), /for https:\/\/example\.org\//],
    ["an address without https", other("https:", "http:"), /another one/],
    ["another file", other(LONG.text.slice(26, 74), "0".repeat(48)), /another one/],
    ["something behind it", other(/$/, "?"), /another one/],
    ["something before it", other(/^/, " "), /another one/],
    ["a mark before it that nobody sees", other(/^/, "\ufeff"), /another one/],
    ["no lock but a hash", { [PLACE]: `0x${"00".repeat(12)}0483${"ab".repeat(32)}` }, /another one/],
    ["the same letters, but not as a text", { [PLACE]: `0x${"00".repeat(12)}04${hex([LONG.text.length + 1])}${hex(LONG.text)}` }, /another one/],
    ["a second field", { [PLACE]: `0x${"00".repeat(12)}080161${field}` }, /another one/],
    ["an answer that is cut off", { [PLACE]: LONG.value.slice(0, -2) }, /another one/],
    ["next to nothing", { [PLACE]: "0x00" }, /another one/],
  ]) {
    const w = world(state, state);
    await refused(w.send(PATH, ALICE, SMALL), 409, why);
    assert.deepEqual([w.files.size, w.asked.length], [0, 2], what);
  }
});

test("a node that is silent or talks nonsense has no say", async () => {
  const good = { [PLACE]: LONG.value }, say = (body, how) => () => new Response(body, how), send = (...nodes) => world(...nodes).send(PATH, ALICE, SMALL);
  const nonsense = ["<h1>Hello</h1>", "", "{", "null", "[]", "{}", '{"error":{"code":-32601,"message":"Method not found"}}', '{"result":7}', '{"result":"hello"}', '{"result":"0xabc"}', '{"result":["0xab"]}'];
  for (const bad of [silent, ...nonsense.map(body => say(body)), say('{"result":null}', { status: 500 }), say(JSON.stringify({ result: LONG.value }), { status: 429 })]) {
    assert.equal((await send(bad, good)).status, 201);
    assert.equal((await send(good, bad)).status, 201);
    await refused(send(bad, {}), 409, /does not show a lock/);
    await refused(send({}, bad), 409, /does not show a lock/);
    await refused(send(bad, bad), 503, /no public node/i);
  }
  const w = world({}, good);                                            // a new block reaches one node some seconds before the other
  assert.equal((await w.send(PATH, ALICE, SMALL)).status, 201);
  assert.deepEqual(w.asked.map(([node]) => node), NODES.test);
});

test("a node gets five seconds", async t => {
  const limits = [], hang = ({ signal }) => new Promise((_, stop) => { signal.aborted ? stop(signal.reason) : signal.onabort = () => stop(signal.reason); });
  t.mock.method(AbortSignal, "timeout", ms => { limits.push(ms); return AbortSignal.abort(); });
  await refused(world(hang, hang).send(PATH, ALICE, SMALL), 503, /no public node/i);
  assert.deepEqual(limits, [5000, 5000]);
});

test("what is no model, badly announced or not for this address is refused before anybody is asked", async () => {
  const w = world({ [PLACE]: LONG.value }, silent), size = { "content-length": SMALL.length }, tiny = Buffer.alloc(3 * 1024 * 1024);
  const endless = seen => new ReadableStream({ type: "bytes", pull(c) { seen.parts++; c.enqueue(new Uint8Array(1000)); } });
  for (const hotkey of [undefined, "", "Alice", ALICE.slice(1), `${ALICE}1`, ALICE.replace("G", "0"), "z".repeat(48), "5".padEnd(48, "z"), "15oF4uVJwmo4TdGW7VfQxNLavjCXviqxT9S1MgbjMNHr6Sp5", `${ALICE}, ${ALICE}`])
    await refused(w.ask("PUT", PATH, { ...size, ...hotkey !== undefined && { "x-hotkey": hotkey } }, SMALL), 400, /x-hotkey/);
  for (const length of [undefined, "many", "-1", "1.5"]) await refused(w.ask("PUT", PATH, { "x-hotkey": ALICE, ...length && { "content-length": length } }, SMALL), 411, /content-length/);
  const large = { parts: 0 }, longer = { parts: 0 };
  await refused(w.ask("PUT", PATH, { "x-hotkey": ALICE, "content-length": 3 * 1024 * 1024 + 1 }, endless(large)), 413, /larger than 3 MB/);
  assert.equal(large.parts, 0, "not one byte of it is read");
  await refused(w.ask("PUT", PATH, { "x-hotkey": ALICE, "content-length": 2500 }, endless(longer)), 400, /longer/);
  assert.equal(longer.parts, 3, "and no more than needed to see that it is longer");
  await refused(w.send(PATH, ALICE, SMALL, { "content-length": SMALL.length - 1 }), 400, /longer/);
  await refused(w.send(PATH, ALICE, SMALL, { "content-length": SMALL.length + 1 }), 400, /not all of it/i);
  for (let i = 0; i < tiny.length; i += 2) tiny.set(i ? [40, 1] : [58, 0], i);       // a version and an empty network, and then a million and a half fields of two bytes: that would take too much time
  tiny.set([8, 10], 2);
  for (const body of ["", "Hello, I am a model.", "<!doctype html><title>Hi</title>", "\x89PNG\r\n\x1a\n0000", "PK\x03\x04", SMALL.subarray(0, -1), Buffer.concat([SMALL, Buffer.from([0])]), SMALL.subarray(0, 12), SMALL.subarray(2),
    Buffer.from([8, 10, 58, 255, 255, 255, 255, 255, 255, 255, 255, 255, 1]), Buffer.from([8, 10, 58, 128]), Buffer.concat([SMALL, Buffer.from([45, 1])]), tiny].map(v => Buffer.from(v, "latin1")))
    await refused(w.send(pathFor(ALICE, body), ALICE, body), 415, /not an ONNX file/);
  await refused(w.send(PATH, BOBS.hotkey, SMALL), 422, /another address/);
  await refused(w.send(PATH, ALICE, Buffer.concat([SMALL, Buffer.from([40, 1])])), 422, /another address/);
  await refused(w.send(PATH.replace(/.\.onnx/, "5.onnx"), ALICE, SMALL), 422, /another address/);
  assert.deepEqual([w.asked.length, w.files.size], [0, 0]);
});

test("there is nothing else in the box", async () => {
  const w = world({ [PLACE]: LONG.value }, silent), id = PATH.slice(9, -5);
  assert.equal((await w.send(PATH, ALICE, SMALL)).status, 201);
  for (const path of ["/", "/f/", "/f/cagri", `/f/${id}.onnx`, `/f/c/${id}.onnx`, `/f/-cagri/${id}.onnx`, `/f/cagri-/${id}.onnx`, `/f/Cagri/${id}.onnx`, `/f/${"c".repeat(25)}/${id}.onnx`, `/f/ca.gri/${id}.onnx`, `/f/%63agri/${id}.onnx`,
    `/f/cagri/${id}`, `/f/cagri/${id}.onnx/`, `/f/cagri/${id}.onnx?x=1`, `/f/cagri/${id}xonnx`, `/f/cagri/${id.slice(1)}.onnx`, `/f/cagri/${id}0.onnx`, `/f/cagri/${id.toUpperCase()}.onnx`, `//f/cagri/${id}.onnx`]) {
    await refused(w.ask("GET", path), 404, /nothing here/);
    await refused(w.send(path, ALICE, SMALL), 404, /nothing here/);
  }
  for (const path of [`/f/veli/${id}.onnx`, "/f/cagri/0123456789abcdef.onnx"]) await refused(w.ask("GET", path), 404, /no file here/i);
  const missing = await w.ask("HEAD", "/f/cagri/0123456789abcdef.onnx");
  assert.deepEqual([missing.status, missing.headers.get("cache-control"), missing.headers.get("access-control-allow-origin")], [404, "no-store", "*"]);
  for (const name of ["ab", "a1", "1-", "c".repeat(24), "a--b"].map(n => n.replace(/-$/, "-1"))) await refused(w.ask("GET", `/f/${name}/${id}.onnx`), 404, /no file here/i);     // these are good names
});

test("what is here cannot be changed or taken away", async () => {
  const w = world({ [PLACE]: LONG.value }, silent), key = PATH.slice(3, -5), before = { value: new Uint8Array([1, 2, 3]), metadata: { seal: `${PATH.slice(9, -5)}${"0".repeat(48)}` } };
  w.files.set(key, before);                                             // two files with the same first 16 letters: somebody has tried four billion of his own
  await refused(w.send(PATH, ALICE, SMALL), 422, /another file/i);
  for (const method of ["DELETE", "POST", "PATCH"]) await refused(w.ask(method, PATH, { "x-hotkey": ALICE }, SMALL), 404, /nothing here/);
  assert.deepEqual([[...w.files], w.asked.length, w.env.FILES.writes], [[[key, before]], 0, 0]);
});

test("when the shelf fails the box says so, and does not claim to have the file", async () => {
  const full = async () => { throw new Error("KV put() limit exceeded for the day."); };
  for (const [what, ask] of [["put", w => w.send(PATH, ALICE, SMALL)], ["getWithMetadata", w => w.send(PATH, ALICE, SMALL)], ["get", w => w.ask("GET", PATH)]]) {
    const w = world({ [PLACE]: LONG.value }, silent);
    w.env.FILES[what] = full;
    await refused(ask(w), 503, /limit exceeded for the day/);
    assert.equal(w.files.size, 0);
  }
});

test("another subnet and another host need no change of the code", async () => {
  const seventh = PLACE.replace("6560ca0703", "6560ca0700"), good = { [PLACE]: LONG.value, [seventh]: LONG.value }, home = `https://${BOX}${PATH}`;
  const send = async (url, env) => {
    const w = world(good, silent), r = await worker.fetch(new Request(url, { method: "PUT", body: SMALL, headers: { "x-hotkey": ALICE, "content-length": SMALL.length } }), { FILES: w.env.FILES, ...env });
    return [r.status, w.asked[0][2], (await r.json()).url];
  };
  assert.deepEqual(await send(home, {}), [201, PLACE, home], "without settings it is subnet 775 and the host that was asked");
  assert.deepEqual(await send(home, { NETUID: "7" }), [201, seventh, home]);
  assert.deepEqual(await send(home.replace("https://", "https://3f2a."), { HOST: BOX }), [201, PLACE, home], "Cloudflare gives every version of a project a host of its own");
  assert.equal((await send(home.replace("https://", "https://3f2a."), {}))[0], 409);
  const second = home.replace(BOX, "files.example.org");
  for (const url of [home, second]) assert.deepEqual(await send(url, { HOST: `files.example.org ${BOX}` }), [201, PLACE, home], "a box with two addresses takes a lock with either, and says which one it was");
  assert.equal((await send(home, { HOST: "files.example.org other.example.org" }))[0], 409);
});

test("any page may send a file", async () => {
  const w = world(silent, silent);
  for (const path of [PATH, "/anywhere"]) {
    const r = await w.ask("OPTIONS", path, { origin: "https://example.org", "access-control-request-method": "PUT", "access-control-request-headers": "x-hotkey" }), all = name => r.headers.get(name).split(", ");
    assert.deepEqual([r.status, r.headers.get("access-control-allow-origin"), await r.text()], [204, "*", ""]);
    assert.ok(all("access-control-allow-methods").includes("PUT") && all("access-control-allow-headers").includes("x-hotkey") && +r.headers.get("access-control-max-age") > 0);
  }
  const r = await world({}, {}).send(PATH, ALICE, SMALL);
  assert.equal(r.headers.get("access-control-expose-headers"), "retry-after", "or a page would not see when to come back");
});

// --- the miner's side --------------------------------------------------------------------------------------------------

test("a name becomes one that can stand in the address, or none", () => {
  const names = { Çağrı: "cagri", "IŞIK Öğütücü": "isik-ogutucu", İstanbul: "istanbul", "Şükrü Ünsal": "sukru-unsal", "  Ada  Lovelace!  ": "ada-lovelace", Łukasz: "lukasz", "Bjørn Weiß": "bjorn-weiss", "a_b.c": "a-b-c",
    "-ab-": "ab", x1: "x1", "a--b": "a-b", [`${"c".repeat(23)} dd`]: "c".repeat(23), ["d".repeat(40)]: "d".repeat(24), "": null, "?": null, a: null, "- a -": null, Мария: null, 李: null };
  assert.deepEqual(Object.fromEntries(Object.keys(names).map(text => [text, cleanName(text)])), names);
  assert.deepEqual([cleanName(undefined), cleanName(null)], [null, null]);
  for (const name of Object.values(names).filter(Boolean)) assert.deepEqual([cleanName(name), /^[a-z0-9][a-z0-9-]{0,22}[a-z0-9]$/.test(name)], [name, true]);
});

test("the address is known before the file is anywhere", () => {
  assert.equal(address({ box: BOX, name: "cagri", seal: LONG.text.slice(10, 74) }), urlOf(LONG));
});

test("some providers close an address, and then there is another door to the same box", async t => {
  const w = world({}, {}), box = () => w.ask("GET", "/"), page = () => new Response("<h1>This page is closed by order</h1>"), slow = (_, { signal }) => new Promise((_, stop) => signal.addEventListener("abort", () => stop(signal.reason)));
  t.mock.method(AbortSignal, "timeout", () => AbortSignal.abort());
  const at = doors => { globalThis.fetch = async (url, init) => { assert.equal(init.cache, "no-store"); return doors[new URL(url).host](url, init); }; return reach(Object.keys(doors)); };
  assert.equal(await at({ "one.org": box }), "one.org");
  for (const closed of [silent, page, () => Response.json({ error: "Not found" }, { status: 404 }), () => Response.json(null)]) assert.equal(await at({ "one.org": closed, "two.org": box }), "two.org");
  t.mock.restoreAll();
  t.mock.method(AbortSignal, "timeout", ms => { assert.ok(ms <= 30000); const c = new AbortController(); queueMicrotask(() => c.abort(new Error("time"))); return c.signal; });
  assert.equal(await at({ "one.org": slow, "two.org": box }), "two.org", "an address that never answers holds nobody up");
  await assert.rejects(at({ "one.org": silent, "two.org": page, "three.org": slow }), e => e.where === "closed" && /one\.org, two\.org, three\.org/.test(e.message));
});

// The miner's page and the box, joined by a network. Nobody waits here: the clock jumps. `odd` can answer instead of the box, or say nothing and let it.
function page(t, nodes, odd = () => {}) {
  const w = world(...nodes), nodesFetch = globalThis.fetch, start = Date.now(), calls = [], states = [];
  let now = start;
  t.mock.method(Date, "now", () => now);
  t.mock.method(globalThis, "setTimeout", (go, ms) => { now += ms; queueMicrotask(go); });
  globalThis.fetch = async (url, init = {}) => {
    if (NODES.test.includes(url)) return nodesFetch(url, init);
    const { method = "GET", body, headers } = init;
    assert.ok(init.signal, "no try may hang for ever");
    assert.ok(!body || body.buffer instanceof ArrayBuffer, "a browser does not send memory that threads share");
    assert.ok(method === "PUT" || init.cache === "no-store", "the question is what the box has, not what this browser remembers");
    calls.push(method);
    return await odd({ method, count: calls.length, seconds: (now - start) / 1000 }) ?? worker.fetch(new Request(url, { method, body, headers: { ...headers, ...body && { "content-length": body.length } } }), w.env);
  };
  const hand = more => put({ box: BOX, name: "cagri", hotkey: ALICE, seal: LONG.text.slice(10, 74), body: SMALL, onState: s => states.push(s), ...more });
  return { ...w, calls, states, hand, seconds: () => (now - start) / 1000 };
}
const steps = states => states.map(s => s.step).join(" ");

test("the miner's side waits until the chain shows the lock, then fetches the file back and compares it", async t => {
  let since = Date.now();
  const late = () => Response.json({ result: Date.now() - since < 14000 ? null : LONG.value }), p = page(t, [late, late]);
  since = Date.now();
  assert.deepEqual(await p.hand(), { url: urlOf(LONG) });
  assert.equal(steps(p.states), "send wait send wait send wait send check");
  assert.deepEqual(p.states[1], { step: "wait", why: "The chain does not show a lock of this hotkey yet.", seconds: 6 });
  assert.deepEqual([p.calls.join(" "), p.seconds(), p.files.size], ["PUT PUT PUT PUT GET", 18, 1]);
  assert.deepEqual(await p.hand({ onState: undefined, body: SMALL.buffer.slice(SMALL.byteOffset, SMALL.byteOffset + SMALL.length) }), { url: urlOf(LONG) }, "a second time does no harm");
  const shared = new Uint8Array(new SharedArrayBuffer(SMALL.length));
  shared.set(SMALL);
  for (const body of [shared, shared.buffer]) assert.deepEqual(await p.hand({ body }), { url: urlOf(LONG) });
});

test("the file can go through another door, and its address stays the one in the lock", async t => {
  const p = page(t, [{ [PLACE]: LONG.value }, {}]), asked = [], go = globalThis.fetch;
  globalThis.fetch = (url, init) => { if (!NODES.test.includes(url)) asked.push(new URL(url).host); return go(url, init); };
  assert.deepEqual(await p.hand({ door: "door.example.org" }), { url: urlOf(LONG) });
  assert.deepEqual([asked, p.files.size], [["door.example.org", "door.example.org"], 1]);
});

test("after two minutes it gives up, with the last reason of the box", async t => {
  let p = page(t, [{}, {}]);
  await assert.rejects(p.hand(), /^Error: The chain does not show a lock of this hotkey yet\. .*two minutes/);
  assert.ok(p.seconds() > 100 && p.seconds() <= 120 && p.calls.length <= 21, `${p.calls.length} tries in ${p.seconds()} seconds`);
  t.mock.restoreAll();
  p = page(t, [silent, silent]);
  await assert.rejects(p.hand(), /No public node/);
  assert.ok(p.seconds() > 100 && p.seconds() <= 120);
  t.mock.restoreAll();
  p = page(t, [silent, silent], silent);
  await assert.rejects(p.hand(), /does not answer/);
  assert.ok(p.seconds() > 100 && p.seconds() <= 120);
});

test("a slow line gets the time that it needs", async t => {
  const limits = [], p = page(t, [{ [PLACE]: LONG.value }, {}]), real = AbortSignal.timeout.bind(AbortSignal);
  t.mock.method(AbortSignal, "timeout", ms => { if (ms !== 5000) limits.push(ms / 1000); return real(ms); });               // 5 seconds are for the nodes
  assert.deepEqual(await p.hand(), { url: urlOf(LONG) });
  const needed = 3 * 1024 * 1024 * 8 / 1e5;                              // seconds for the largest file with 100 kilobits a second: three computers on a very slow line
  assert.ok(limits.length === 2 && limits.every(v => v >= needed), `${limits} seconds, but it needs ${Math.round(needed)}`);
});

test("a miner whose lock was replaced by another computer with the same wallet hears what to do", async t => {
  const other = { [PLACE]: written(LONG.text.replace("/cagri/", "/veli/")) }, p = page(t, [other, other]);
  await assert.rejects(p.hand(), e => /another one, for https:\S+\/f\/veli\//.test(e.message) && /lock this file again/i.test(e.message) && /same wallet/.test(e.message));
});

test("a refusal that waiting does not change is told at once", async t => {
  const p = page(t, [{ [PLACE]: LONG.value }, {}]);
  await assert.rejects(p.hand({ hotkey: BOBS.hotkey }), /another address/);
  await assert.rejects(p.hand({ body: Buffer.from("Hello") }), /not an ONNX file/);
  await assert.rejects(p.hand({ name: "Çağrı" }), /nothing here/);
  assert.deepEqual([p.calls.join(" "), p.seconds(), p.files.size], ["PUT PUT PUT", 0, 0]);
});

test("a connection that breaks and a server in trouble get another try", async t => {
  const trouble = [silent, () => new Response("<h1>502</h1>", { status: 502 }), () => new Response("error code: 1027", { status: 429, headers: { "retry-after": "3600" } }), () => new Response("", { status: 503, headers: { "retry-after": "-1" } })];
  const p = page(t, [{ [PLACE]: LONG.value }, {}], ({ count }) => trouble[count - 1]?.());
  assert.deepEqual(await p.hand(), { url: urlOf(LONG) });
  assert.equal(steps(p.states), "send wait send wait send wait send wait send check");
  assert.deepEqual(p.states.filter(s => s.why).map(s => [s.why, s.seconds]), [["The box does not answer.", 5], ["The box answers with error 502.", 5], ["The box answers with error 429.", 30], ["The box answers with error 503.", 2]],
    "neither a storm of tries nor an hour of silence");
});

test("a new file can stay unseen for a minute, that is no error", async t => {
  const p = page(t, [{ [PLACE]: LONG.value }, {}], ({ method, seconds }) => method === "GET" && seconds < 60 ? Response.json({ error: "There is no file here." }, { status: 404 }) : undefined);
  assert.deepEqual(await p.hand(), { url: urlOf(LONG) });
  assert.ok(p.seconds() >= 60 && p.calls.filter(c => c === "PUT").length === 1);
  assert.match(steps(p.states), /^send check wait check( wait check)+$/);
});

test("a box that gives back something else, or half of it, is caught", async t => {
  const wrong = Buffer.from(SMALL);
  wrong[wrong.length - 1] ^= 1;
  for (const body of [wrong, SMALL.subarray(1), Buffer.concat([SMALL, SMALL]), ""]) {
    const p = page(t, [{ [PLACE]: LONG.value }, {}], ({ method }) => method === "GET" ? new Response(body) : undefined);
    await assert.rejects(p.hand(), /gives back another file/);
    t.mock.restoreAll();
  }
  const broken = () => new Response(new ReadableStream({ start(c) { c.enqueue(new Uint8Array(SMALL.subarray(0, 5))); }, pull(c) { c.error(new TypeError("terminated")); } }));
  const p = page(t, [{ [PLACE]: LONG.value }, {}], ({ method, count }) => method === "GET" && count < 4 ? broken() : undefined);
  assert.deepEqual(await p.hand(), { url: urlOf(LONG) }, "a download that breaks off says nothing about the file");
  assert.equal(steps(p.states), "send check wait check wait check");
});
