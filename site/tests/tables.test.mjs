// The page and the command line have to read a table in the same way. tests/test_tables.py looks at the same tables.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { decode, readTracks, TrackProblem } from "../js/tables.js";

const tables = JSON.parse(readFileSync(new URL("./tables.json", import.meta.url)));
const read = text => Object.fromEntries([...readTracks(text)].map(([name, points]) => [name, points.map(p => [new Date(p.t * 1000).toISOString().slice(0, 19), p.lat, p.lon])]));

for (const { what, lines, tracks, zone, problem } of tables) test(what, () => {
  const text = lines.join("\n");
  if (problem) return assert.throws(() => readTracks(text), e => { assert.ok(e instanceof TrackProblem); assert.equal(e.message, problem); return true; });
  assert.deepEqual(read(text), tracks);
  assert.equal(readTracks(text).zone, zone);
  assert.deepEqual(read("\uFEFF" + lines.join("\r\n") + "\r\n"), tracks, "as Windows writes it");
});

test("a file in any of the usual encodings", () => {
  const text = "Zeit (UTC);Lat;Lon;Gerät;Temp [°C]\n2026-12-24 18:30;44,115;-67,472;Boje Süd;4", wide = Buffer.from("\uFEFF" + text, "utf16le");
  for (const bytes of [Buffer.from(text), Buffer.from(text, "latin1"), wide, Buffer.from(wide).swap16()]) assert.equal(decode(bytes).replace("\uFEFF", ""), text);
});
