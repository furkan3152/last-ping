// The browser's copy of the rules has to let in and to pay whom src/lastping/line.py lets in and pays. tests/test_line.py looks at the same invented races.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { decide } from "../js/line.js";
import { shares } from "../js/pay.js";

const races = JSON.parse(readFileSync(new URL("./pay.json", import.meta.url)));
const near = (a, b, digits, what) => assert.ok(a === b || Math.abs(a - b) < digits, `${what}: ${a} is not ${b}`);

test("the page lets in whom the validator lets in, for the same reason", () => {
  for (const race of races) {
    const verdicts = decide(race), here = race.line.filter(e => e.status !== "void");
    assert.deepEqual([...verdicts.keys()], here.map(e => e.key), race.what);
    for (const { key, status, days, against, ratio, asks } of here) {
      const mine = verdicts.get(key), what = `${race.what}, ${key}`;
      assert.deepEqual([mine.status, mine.days, mine.against], [status, days, against], what);
      near(mine.ratio, ratio, 1e-12, what);
      near(mine.asks, asks, 1e-12, what);
    }
  }
});

test("the page pays exactly what the validator pays", () => {
  for (const { what, line, scores, shares: right } of races) {
    const here = shares({ line, scores });
    assert.deepEqual(Object.keys(here).sort(), Object.keys(right).sort(), what);
    for (const k in right) near(here[k], right[k], 1e-9, `${what}, ${k}`);
  }
});

test("without a champion nobody is paid", () => {
  const line = races[0].line.map(e => ({ ...e, status: e.base ? "base" : "waiting" }));
  assert.deepEqual(shares({ line, scores: races[0].scores }), {});
});
