import { test } from "node:test";
import assert from "node:assert/strict";
import { place } from "../js/geo.js";

test("a place is never written with sixty minutes", () => {
  assert.equal(place(21.99999, -116.41667), "22°00.0′N 116°25.0′W");
  assert.equal(place(-0.0001, 179.99999), "0°00.0′S 180°00.0′E");
  assert.equal(place(43.9483, -67.4283), "43°56.9′N 67°25.7′W");
});
