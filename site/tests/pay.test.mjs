// The browser's copy of the pay rule. The rule itself is tested in tests/test_line.py.
import assert from "node:assert/strict";
import test from "node:test";
import { shares } from "../js/pay.js";

const day = i => new Date(Date.UTC(2027, 0, 1 + i)).toISOString().slice(0, 10), FULL = Math.log(4 / 3);
const file = (key, lock, done) => ({ key, base: lock === null, status: lock === null ? "base" : "champion", locked_at: (Date.UTC(2027, 0, 1 + lock) - 36e5) / 1000,
  days: lock === null ? [] : [day(done)] });

test("a step that somebody brings back finds the old clock still running", () => {
  const scores = Object.fromEntries(Array.from({ length: 35 }, (_, i) => [day(i), { starter: [8], old: [i < 12 ? 7.9 : 8], new: [7.9], better: [7.85] }]));
  const line = [file("starter", null), file("old", 0, 4)], near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);
  assert.deepEqual(shares({ line, scores }), {});
  near(shares({ line: [...line, file("new", 21, 25)], scores }).new, 0.1 / FULL * 0.5);
  near(shares({ line: [...line, file("better", 30, 34)], scores }).better, 0.1 / FULL * 0.5 + 0.05 / FULL);
});
