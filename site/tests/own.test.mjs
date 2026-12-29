// A file from somebody's own program gets the same mark on the page as `lastping exam` gives it, and a broken one gets a reason.
//
//   RECORD=../last-ping-record node --test site/tests/own.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { bytes } from "../js/bytes.js";
import { write } from "../js/mine/file.js";
import { examine } from "../js/mine/own.js";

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
  const late = await noted({ learned_until: "2026-12-22", practice: "-0.2842" });
  assert.deepEqual([late.fair, late.practice, late.until, late.last], [false, -0.2842, "2026-12-22", about.practice_until]);
});

test("a file that cannot take part is told why", async () => {
  await assert.rejects(examine(new ArrayBuffer(3 * 1024 * 1024 + 1), at), /larger than 3 MB/);
  await assert.rejects(examine(new TextEncoder().encode("not a model").buffer, at), /does not run here/);
});
