// The sentences that follow from the record, in states that the real one may never see. All of these records are made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { soFar, marked, noMap, foundSilent, waiting, inTheRace, whoseAnswers } from "../js/words.js";

const read = name => readFileSync(new URL(`../../${name}`, import.meta.url), "utf8");
const night = (d, more = {}) => ({ night: `2027-01-${String(d).padStart(2, "0")}`, valid: true, cases: 1170, files: 5, note: "", ...more });
const at = (d, hour = 15) => Date.UTC(2027, 0, d, hour), ours = ["starter", "strong"].map(key => ({ key, hotkey: "", base: true, status: "base", share: 0, label: {} }));
const file = (hotkey, status, share = 0, label = {}) => ({ key: `${hotkey}-1`, hotkey, base: false, status, share, label });
const record = (nights, more = {}) => ({ nights, scores: Object.fromEntries(nights.slice(0, -3).map(n => [n.night, {}])), line: ours, netuid: null, network: null, last_payment: null, reached: null, ...more });
const open = { netuid: 7, network: "test" }, days = (from, to) => Array.from({ length: to - from + 1 }, (_, k) => night(from + k));

test("the line about what has happened is true before the subnet opens", () => {
  assert.equal(soFar(record([]), at(1)), "The nightly exam has not begun yet.");
  assert.equal(soFar(record(days(1, 1)), at(1)), "The nightly exam has run since 1 January 2027: 1 night asked, none finished yet, because each takes three days. The subnet is not open yet, so nobody else takes part and nobody is paid.");
  assert.equal(soFar(record(days(1, 6)), at(6)), "The nightly exam has run since 1 January 2027: 6 nights asked, 3 finished. The subnet is not open yet, so nobody else takes part and nobody is paid.");
  assert.equal(soFar({ ...record(days(1, 6)), scores: {} }, at(6)), "The nightly exam has run since 1 January 2027: 6 nights asked, none finished yet. The subnet is not open yet, so nobody else takes part and nobody is paid.");        // three days are over
});

test("the line about what has happened names the subnet, the files of others and who of them is paid", () => {
  const run = "The nightly exam has run since 1 January 2027, now as subnet 7 on the Bittensor testnet: 9 nights asked, 6 finished. ", say = (line, more = {}) => soFar(record(days(1, 9), { ...open, line: [...ours, ...line], ...more }), at(9));
  const burned = { ok: true, shares: {}, weights: { 0: 1 }, to: { 0: "owner" } }, first = { ok: true, shares: { "a-1": 0.1 }, weights: { 0: 0.9, 3: 0.1 }, to: { 0: "owner", 3: "a" } }, reached = { less: 0.03, night: "2027-01-06" };
  assert.equal(say([]), run + "No file from anybody else is in the race yet.");
  assert.equal(say([file("we", "champion", 0.2, { ours: true })], { last_payment: burned, reached }), run + "No file from anybody else is in the race yet.");
  assert.equal(say([file("a", "waiting"), file("b", "failed"), file("c", "void"), file("d", "new")], { last_payment: burned }), run + "1 file from somebody else is in the race, it has not been paid yet.");
  assert.equal(say([file("a", "champion", 0.1), file("b", "waiting")], { last_payment: first, reached }), run + "2 files from others are in the race, 1 of them is paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0.1), file("b", "champion", 0.1)], { last_payment: { ...first, to: { 0: "owner", 3: "a", 4: "b" } }, reached }), run + "2 files from others are in the race, 2 of them are paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0.1)], { last_payment: { ...first, ok: false }, reached }), run + "1 file from somebody else is in the race, it has earned a share that the chain has not taken yet.");
  assert.equal(say([file("a", "champion", 0.1)], { last_payment: first, reached }), run + "1 file from somebody else is in the race, it is paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0)], { last_payment: burned, reached }), run + "1 file from somebody else is in the race, it is not paid at the moment.");
  assert.equal(say([file("a", "waiting"), file("b", "waiting")]), run + "2 files from others are in the race, none of them has been paid yet.");
});

test("a night that is missing or does not count is named", () => {
  const some = (nights, d, hour) => soFar(record(nights, open), at(d, hour)).replace(/^.*testnet: /, "").replace(/ No file.*/, "");
  const lost = { valid: false, note: "only 312 buoys could be asked about", cases: 312, files: 0 }, never = { valid: false, note: "it could not be asked in time", cases: 0, files: 0 };
  assert.equal(some(days(1, 6), 7, 3), "6 nights asked, 3 finished.");                                    // it is still early in the day
  assert.equal(some(days(1, 6), 7, 13), "6 nights asked, 3 finished. The night of 7 January is missing.");
  assert.equal(some([night(1), night(2), night(4), night(5)], 5), "4 nights asked, 1 finished. The night of 3 January is missing.");
  assert.equal(some([night(1), night(2, never), night(3), night(4), night(5)], 6), "4 nights asked, 1 finished. The nights of 2 January and 6 January are missing.");
  assert.equal(some([night(1), night(2, lost), night(3), night(4), night(5)], 5), "4 nights asked, 1 finished. The night of 2 January does not count: only 312 buoys could be asked about.");
  assert.equal(some([night(1), night(2, { valid: false, note: "late" }), night(3, { valid: false, note: "late" }), night(4), night(5), night(6)], 6), "6 nights asked, 1 finished. The nights of 2 January and 3 January do not count.");
  assert.equal(some(days(1, 6), 12), "6 nights asked, 3 finished. 6 nights are missing.");
});

test("the first results of a night are announced, and nothing is promised when they are late", () => {
  const tonight = { night: "2027-01-05", files: 5 };
  assert.equal(waiting(tonight, 1164, at(5, 17) + 30 * 6e4), "1,164 buoys have been asked about and 5 model files have answered. The first results come on 6 January, around 07:00 UTC. That is in 13 h 30 min.");
  assert.equal(waiting({ ...tonight, files: 1 }, 1164, at(6, 9)), "1,164 buoys have been asked about and 1 model file has answered. The first results have been due since 07:00 UTC on 6 January.");
  const [, minute, hours] = read("deploy/render.yaml").match(/schedule: "(\d+) ([\d,]+) \* \* \*"/), start = hours.split(",").find(h => h >= 6) * 60 + +minute;       // the truth is frozen six hours after the day
  assert.match(waiting(tonight, 1164, at(6, 0) + (start + 5) * 6e4), /The first results come on/, "the server is still at it");
  assert.match(waiting(tonight, 1164, at(6, 0) + (start + 30) * 6e4), /have been due since/);
});

test("a handful of marked maps is told case by case, and nothing is called typical", () => {
  const one = { code: "21413", night: "2026-12-23", after: 24, inside: true, kept: 20.2, miss: 13, stayed: 10.7 }, two = { code: "44027", night: "2026-12-24", after: 24, inside: false, kept: 9.1, miss: 8.24, stayed: 30 };
  assert.equal(marked({ n: 0, inside: 0, kept: null, miss: null, stayed: null }, []), "The first maps are drawn, the buoys have not marked them yet.");
  assert.equal(marked({ n: 1, ...one }, [one]), "One of these maps has been marked by its buoy so far. Map of 23 December: after a day buoy 21413 was 11 km from its last place, inside the 90% area. "
    + "The middle of the map missed it by 13 km, a guess from its speed of the day before by 20 km. Here its last place was a better guess than the map. One case proves nothing.");
  const said = marked({ n: 2, inside: 1, kept: 14.7, miss: 10.6, stayed: 20.4 }, [one, two]);
  for (const part of [/^2 of these maps have been marked by the buoys so far\./, /Map of 23 December: after a day buoy 21413 was 11 km/, /Map of 24 December: after a day buoy 44027 was 30 km from its last place, outside the 90% area\. .* by 8\.2 km, .* by 9\.1 km\. So few cases prove nothing\.$/]) assert.match(said, part);
  assert.doesNotMatch(said, /typical/);
  assert.match(marked({ n: 1 }, [{ ...two, kept: 5 }]), /Here its old speed was a better guess than the map\./);
  assert.match(marked({ n: 5, inside: 4, kept: 14.7, miss: 10.6, stayed: 20.4 }, []), /^5 of these maps .* typically 20 km .* typically missed it by 11 km, .* by 15 km\. 4 of 5 were inside/);
});

test("the older cases on the page are those of docs/evidence.md", () => {
  const cases = [...read("docs/evidence.md").matchAll(/^\| .*(?:UK Met Office|PIRATA|RAMA|All five).* \| (\d+) \| ([\d, ]+) \| \**([\d, ]+)\** \| ([\d, ]+) \|/gm)].map(([, n, ...km]) => [+n, ...km.map(v => v.split(", ").map(Number))]);
  const [questions, stayed, kept, ours] = cases.pop(), asGood = cases.map(([, , kept, ours]) => kept.map((v, k) => v <= ours[k]).join());        // after one, two and three days
  assert.equal(cases.reduce((s, [n]) => s + n, 0), questions);
  assert.deepEqual(asGood.sort(), ["false,false,false", "false,false,false", "true,false,false", "true,true,true", "true,true,true"]);
  assert.ok(read("site/index.html").includes(` In five older cases with ${questions} questions the middle of our map was typically ${ours[0]} km from the buoy after a day, a guess from its speed of the day before ${kept[0]} km and its last place ${stayed[0]} km. `
    + "In two of the five the guess from its speed was as good as our map or better, in a third one on the first day only. "), "site/index.html says something else");
});

test("the glider on the page is the one of docs/evidence.md", () => {
  const [, stayed, , ours] = read("docs/evidence.md").split("## A glider that could not dive").at(-1).match(/^\| 48 hours \| \d+ \| (\d+) km \| (\d+) km \| (\d+) km \|/m);
  assert.ok(read("site/index.html").includes(`After two days the middle of our map was typically ${ours} km off, its last known place ${stayed} km.`));
});

test("the page counts the attacks that got through as docs/evidence.md does", () => {
  const [, through, changed] = read("docs/evidence.md").match(/(\w+) attacks got through, [^.]+\. Against (\w+) of them we changed the rules\. The last one is small and still open/);
  assert.ok(read("site/index.html").includes(`${through} attacks of our own got through, and against ${changed} of them we changed the rules. The last one is small and still open: `));
});

test("a buoy without a map is told why, also when the reason has gone in the meantime", () => {
  const buoy = { code: "41044", i: null }, places = step => Array.from({ length: 65 }, (_, k) => [k * 3600, 21.7 + Math.max(0, k - 55) * 0.01 + Math.min(k, 55) * step, -58.6]);
  assert.equal(noMap({ ...buoy, why: "stranded" }), "No map for buoy 41044: it hardly moves.");
  assert.equal(noMap({ ...buoy, why: "aboard" }), "No map for buoy 41044: it moves like a ship.");
  assert.equal(noMap({ ...buoy, why: "silent" }), "No map for buoy 41044: it has sent nothing for three days.");
  assert.equal(noMap({ ...buoy, why: null }, places(0.0002), 54.5 * 3600), "No map for buoy 41044 tonight: when the maps were drawn it hardly moved, only 1.1 km in the 48 hours before.");
  const back = [...places(0.01), [150 * 3600, 23, -58.6]];                              // nothing between hour 64 and hour 150
  assert.equal(noMap({ ...buoy, why: null }, back, 137 * 3600), "No map for buoy 41044 tonight: when the maps were drawn it had sent nothing for three days.");
  for (const [track, drawn] of [[places(0.01), 54.5 * 3600], [back, 135 * 3600], [places(0), -1], [places(0), 0]]) assert.equal(noMap({ ...buoy, why: null }, track, drawn), "No map for buoy 41044 tonight: the record does not say why.");
  const reasons = [...read("src/lastping/package.py").matchAll(/return "(\w+)", None/g), ...read("src/lastping/adrift.py").matchAll(/why = "(\w+)"/g)];
  assert.ok(reasons.length > 3);
  const adrift = [...readFileSync(new URL("../../src/lastping/adrift.py", import.meta.url), "utf8").matchAll(/why = "(\w+)"/g)];
  assert.equal(adrift.length, 1);
  for (const [, why] of [...reasons, ...adrift]) assert.match(noMap({ ...buoy, why }), /: (it|its|too) [a-z ]+\.$/);
});

test("buoys were found silent since a night, they fell silent before", () => {
  const seen = { asked: 3, returned: 0, inside: 0, since: "2026-12-23" };
  assert.equal(foundSilent(seen, false), "Since 23 December, 3 have been found silent, and none of them has been heard again so far");
  assert.equal(foundSilent({ ...seen, returned: 1, inside: 1 }, false), "Since 23 December, 3 have been found silent, 1 of them has been heard again so far, and 1 of those was inside the 90% area");
  assert.equal(foundSilent({ ...seen, asked: 44, returned: 6, inside: 6 }, true), "44 fell silent in our rehearsal on past nights, 6 of them were heard again within three days, and 6 of those were inside the 90% area");
});

test("a file in the race: over how many nights, what it still needs, and which night it missed", () => {
  const e = (n, more = {}) => ({ days: days(1, n).map(d => d.night), ratio: null, asks: null, why: "", ...more });
  assert.equal(inTheRace(e(0)), "In the race, the first night is still to come. It needs at least five");
  assert.equal(inTheRace(e(1)), "In the race for 1 night. It needs at least five");
  assert.equal(inTheRace(e(4, { why: "no valid answer on 2027-01-03" })), "In the race for 4 nights. It needs at least five. No valid answer on 3 January");
  assert.equal(inTheRace(e(5, { ratio: 0.9852, asks: 0.02 }), "Strong formula"), "In the race for 5 nights, over all of them 1.5% less sea than Strong formula, 2% needed");
  assert.equal(inTheRace(e(23, { ratio: 1.0000001, asks: 0.0185 }), "Past winds"), "In the race for 23 nights, over all of them no less sea than Past winds, 1.9% needed");
  assert.equal(inTheRace(e(6, { ratio: 0.97, asks: 0.02, why: "no valid answer on 2027-01-07" }), "Strong formula"),
    "In the race for 6 nights, over all of them 3.0% less sea than Strong formula, 2% needed. No valid answer on 7 January");
  const most = +read("src/lastping/config.py").match(/^RACE_NIGHTS = (\d+)/m)[1], old = { ...e(0), days: Array(most).fill("2027-01-05"), ratio: 0.9852, asks: 0.02 };     // the record keeps the newest thirty
  assert.equal(inTheRace(old, "Strong formula"), `In the race for ${most} nights or more, over the newest ${most} of them 1.5% less sea than Strong formula, 2% needed`);
});

test("whose answers stand behind the vote of a validator", () => {
  const say = (work, more = {}) => whoseAnswers({ work, night: "2027-01-05", copied_from: null, ...more });
  assert.equal(say("this record"), "5 January, the answers of this record");
  assert.equal(say("own record"), "5 January, the answers of its own record");
  assert.equal(say("copied", { copied_from: 0 }), "5 January, copied from validator 0 and worth nothing under this key");
  assert.equal(say("unknown"), "5 January, answers that nobody can look up here");
  assert.equal(say("unread"), "5 January, its own record could not be read just now");
  assert.equal(say("none", { night: null }), "None");
  const known = [...readFileSync(new URL("../../src/lastping/voters.py", import.meta.url), "utf8").matchAll(/"(this record|own record|copied|unknown|unread|none)"/g)].map(m => m[1]);
  assert.equal(new Set(known).size, 6);
  for (const work of known) assert.doesNotMatch(say(work, { copied_from: 0 }), /undefined|null/);
});

test("the page and the program know the same version of the rules", () => {
  assert.equal(read("site/js/check.js").match(/\bRULES = (\d+)/)?.[1], read("src/lastping/config.py").match(/^RULES = (\d+)/m)[1]);
});
