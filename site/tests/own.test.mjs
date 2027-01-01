// A file from somebody's own program gets the same mark on the page as `lastping exam` gives it, and a broken one gets a reason.
//
//   RECORD=../last-ping-record node --test site/tests/own.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { bytes } from "../js/bytes.js";
import { write } from "../js/mine/file.js";
import { examine, fresh } from "../js/mine/own.js";
import { ask } from "../js/model.js";
import { sha256 } from "../js/mine/hash.js";
import { odd } from "../js/mine/plain.js";

const place = process.env.RECORD ?? "https://furkan3152.github.io/last-ping-record/", record = (/^https?:/.test(place) ? place : pathToFileURL(place).href).replace(/\/*$/, "/"), NIGHTS = 2;
const read = async name => JSON.parse(new TextDecoder().decode(await bytes(record + name))), about = await read("training/lessons/index.json"), { line } = await read(`${about.record}index.json`);

// Only the last nights, so that this takes seconds.
const real = fetch, short = { ...about, exam: about.exam.slice(-NIGHTS), bar: about.bar.slice(-NIGHTS) };
globalThis.fetch = (url, ...more) => String(url).includes("/lessons/index.json") ? Promise.resolve(new Response(JSON.stringify(short))) : real(url, ...more);
const lessons = "https://short.test/lessons/", at = { lessons, record };
globalThis.fetch = (old => (url, ...more) => String(url).startsWith(lessons) && !String(url).includes("index.json") ? Promise.resolve(bytes(String(url).replace(lessons, `${record}training/lessons/`)).then(b => new Response(b))) : old(url, ...more))(globalThis.fetch);

test("the mark is the one of the validators", async () => {
  const marks = await Promise.all(short.exam.map(n => read(`${about.record}nights/${n}/scores.json`))), loss = key => marks.map(m => m[key].score);
  for (const key of [about.best, "strong"]) {
    const body = await bytes(`${record}${about.record}files/${line.find(e => e.key === key).sha256}.onnx`), heard = [], got = await examine(body, at, p => heard.push(p)), want = Math.exp(loss(key).reduce((s, v, i) => s + v - loss(about.best)[i], 0) / NIGHTS) - 1;
    assert.ok(Math.abs(got.ahead - want) < 0.004, `${key}: ${got.ahead} and not ${want}`);
    assert.ok(got.pace > 0 && heard.every(p => p >= 0 && p < 1));
  }
});

test("the notes of a file say what it has seen", async () => {
  const body = new Uint8Array(await bytes(`${record}${about.record}files/${line.find(e => e.key === about.best).sha256}.onnx`)), noted = async notes => examine(write(body, { layers: [], members: 0, places: [] }, 0, [], notes).buffer, at);
  const late = await noted({ learned_until: "2099-01-01", practice: "-0.2842" });               // no live night is newer than that
  assert.deepEqual([late.fair, late.live, late.practice, late.until, late.last, late.nights], [false, false, -0.2842, "2099-01-01", about.practice_until, NIGHTS]);
});

test("a file that has seen the practice nights is asked about the live ones, and gets the mark of the validators", async () => {
  const live = await read("index.json"), newest = fresh(live, about.nights.at(-1), about.nights.at(-1)).slice(0, 5), until = about.nights.at(-1);
  const few = { ...live, scores: Object.fromEntries(newest.map(n => [n, live.scores[n]])) }, had = globalThis.fetch;
  const plain = new Uint8Array(await bytes(`${record}files/${live.line.find(e => e.key === "past-winds").sha256}.onnx`)), body = write(plain, { layers: [], members: 0, places: [] }, 0, [], { learned_until: until }).buffer;
  const there = "https://live.test/";
  globalThis.fetch = (url, ...more) => !String(url).startsWith(there) ? had(url, ...more) : String(url).startsWith(`${there}index.json`) ? Promise.resolve(new Response(JSON.stringify(few)))
    : bytes(String(url).replace(there, record)).then(b => new Response(b));
  try {
    const got = await examine(body, { lessons, record: there }), want = Math.exp(newest.reduce((s, n) => s + live.scores[n]["past-winds"][0] - live.scores[n][live.best][0], 0) / newest.length) - 1;
    assert.deepEqual([got.fair, got.live, got.nights, got.practice], [false, true, 5, null]);
    assert.ok(Math.abs(got.ahead - want) < 0.004, `${got.ahead} and not ${want}`);
  } finally { globalThis.fetch = had; }
});

test("only nights count whose end the file cannot know", () => {
  const scores = Object.fromEntries(["2026-12-22", "2026-12-23", "2026-12-26", "2026-12-27", "2026-12-28"].map(n => [n, { best: [7] }])), nights = until => fresh({ scores: { ...scores, "2026-12-29": {} }, best: "best" }, until, "2026-12-22");
  assert.deepEqual(nights("2026-12-22"), ["2026-12-23", "2026-12-26", "2026-12-27", "2026-12-28"]);        // the nights that everybody has
  assert.deepEqual(nights("2026-12-23"), ["2026-12-27", "2026-12-28"]);                                    // its buoys were known until 26 December
  assert.deepEqual(nights("2026-12-28"), []);
});

test("a note that is no share is refused, before it can count", async () => {
  const body = new Uint8Array(await bytes(`${record}${about.record}files/${line.find(e => e.key === about.best).sha256}.onnx`));
  for (const practice of ["-27.1%", "-27.1", "good"]) await assert.rejects(examine(write(body, { layers: [], members: 0, places: [] }, 0, [], { learned_until: "2026-12-22", practice }).buffer, at), e => e.wrong && /plain number/.test(e.message));
});

test("a lost connection is not a fault of the file", async () => {
  const body = await bytes(`${record}${about.record}files/${line.find(e => e.key === about.best).sha256}.onnx`);
  await assert.rejects(examine(body, { ...at, record: `${record}nowhere/` }), e => !e.wrong);
});

test("a file that cannot take part is told why", async () => {
  await assert.rejects(examine(new ArrayBuffer(3 * 1024 * 1024 + 1), at), /larger than 3 MB/);
  await assert.rejects(examine(new TextEncoder().encode("not a model").buffer, at), /not a model in the format ONNX/);
});

test("what the validators refuse at first sight is refused here too", async () => {
  const text = s => [...new TextEncoder().encode(s)], size = n => n < 128 ? [n] : [n & 127 | 128, ...size(n >> 7)], put = (field, ...parts) => { const b = parts.flat(); return [field << 3 | 2, ...size(b.length), ...b]; };
  const node = (kind, home = "", ...more) => put(1, put(2, text("out")), put(4, text(kind)), home ? put(7, text(home)) : [], ...more), out = name => put(12, put(1, text(name)));
  const model = (graph, ...more) => odd(Uint8Array.from([8, 8, ...put(7, graph.flat()), ...more.flat()]));
  assert.equal(model([node("Relu"), node("Relu", "ai.onnx"), out("maps")]), undefined);
  for (const { sha256 } of line) assert.equal(odd(await bytes(`${record}${about.record}files/${sha256}.onnx`)), undefined);
  assert.match(model([node("TreeEnsembleRegressor", "ai.onnx.ml"), out("maps")]), /ai\.onnx\.ml\.TreeEnsembleRegressor/);
  assert.match(model([node("RandomUniform"), out("maps")]), /draws random numbers/);
  assert.match(model([node("If", "", put(5, put(6, node("Gelu", "com.microsoft")))), out("maps")]), /com\.microsoft\.Gelu/);
  assert.match(model([node("Dropout", "", put(1, text("x")), put(1, text("rate")), put(1, text("training"))), out("maps")]), /draws random numbers/);
  assert.match(model([node("Relu"), out("maps"), out("more")]), /exactly one output/);
  assert.match(model([node("Relu"), put(5, [14 << 3, 1]), out("maps")]), /outside the file/);
  assert.match(model([node("Relu"), out("maps")], put(25, text("f"))), /functions of its own/);
});

// The file of the same test in tests/test_runner.py. ONNX Runtime spoils it with one of its own rewrites.
test("a sound file that the runtime spoils by itself still answers", async () => {
  const body = new Uint8Array(Buffer.from("CAg6pAQKIQoMc2F0ZWxsaXRlX29rCgRoYWxmEgZzY2FsZWQiA011bAoaCgZzY2FsZWQKBGhhbGYSBWFnYWluIgNNdWwKHQoGc2NhbGVkCgZzY2FsZWQSA29uZSIGTWF0TXVsChwKBnNjYWxlZAoFYWdhaW4SA3R3byIGTWF0TXVsChUKA29uZQoDdHdvEgRib3RoIgNTdW0KGQoEbGVmdAoEYm90aBIDcm93IgZNYXRNdWwKGwoDcm93CgRvbmVzEgZudW1iZXIiBk1hdE11bAoaCgZudW1iZXIKBGVhc3QSBXNoaWZ0IgNNdWwKGAoEYmFzZQoFc2hpZnQSBG1hcHMiA0FkZBIBZyoOEAFCBGhhbGZKBAAAAD8qIggBCAUQAUIEbGVmdEoUCtcjPArXIzwK1yM8CtcjPArXIzwqIggFCAEQAUIEb25lc0oUAACAPwAAgD8AAIA/AACAPwAAgD8qJggBCAYQAUIEZWFzdEoYAAAAAAAAgD8AAAAAAAAAAAAAAAAAAAAAKloIAQgDCAEIBhABQgRiYXNlSkgAAIA/AAAAAAAAAAAAAKBAAACgQAAAAAAAAIA/AAAAAAAAAAAAAKBAAACgQAAAAAAAAIA/AAAAAAAAAAAAAKBAAACgQAAAAABaIgoMc2F0ZWxsaXRlX29rEhIKEAgBEgwKAggBCgIIBQoCCAViHgoEbWFwcxIWChQIARIQCgIIAQoCCAMKAggBCgIIBkIECgAQEQ==", "base64"));
  const { maps } = await ask({ file: async () => body }, await sha256(body), { satellite_ok: [new Float32Array(25).fill(1), [1, 5, 5]] });
  assert.ok(Math.abs(maps[1][0][1] - 0.01 * 0.375 * 125) < 1e-5, maps[1][0].join(" "));
});

test("a file that is none says why", async () => {
  await assert.rejects(ask({ file: async () => new Uint8Array(9) }, await sha256(new Uint8Array(9)), {}));
});
