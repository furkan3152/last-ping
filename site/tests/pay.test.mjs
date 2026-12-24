// The browser's copy of the pay rule has to pay what src/lastping/line.py pays. tests/test_line.py looks at the same invented races.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { shares } from "../js/pay.js";

const races = JSON.parse(readFileSync(new URL("./pay.json", import.meta.url)));

test("the page pays exactly what the validator pays", () => {
  for (const { line, scores, shares: right } of races) {
    const here = shares({ line, scores });
    assert.deepEqual(Object.keys(here).sort(), Object.keys(right).sort());
    for (const k in right) assert.ok(Math.abs(here[k] - right[k]) < 1e-9, `${k}: ${here[k]} is not ${right[k]}`);
  }
});

test("without a champion nobody is paid", () => {
  const line = races[0].line.map(e => ({ ...e, status: e.base ? "base" : "waiting" }));
  assert.deepEqual(shares({ line, scores: races[0].scores }), {});
});
