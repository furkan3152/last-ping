// The sentences that follow from the record, in states that the real one may never see. All of these records are made up.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { soFar, noChampion, farOff, fewProve, hid, noMap, foundSilent, spelled, tried, waiting, inTheRace, plainly, reason, whoseAnswers } from "../js/words.js";
import { hoursAtSea } from "../js/area.js";

const read = name => readFileSync(new URL(`../../${name}`, import.meta.url), "utf8"), plain = text => text.replaceAll("&nbsp;", " ");           // a number and its unit stay on one line
const night = (d, more = {}) => ({ night: `2027-01-${String(d).padStart(2, "0")}`, valid: true, cases: 1170, files: 5, note: "", ...more });
const at = (d, hour = 15) => Date.UTC(2027, 0, d, hour), ours = ["starter", "strong"].map(key => ({ key, hotkey: "", base: true, status: "base", share: 0, label: {} }));
const file = (hotkey, status, share = 0, label = {}) => ({ key: `${hotkey}-1`, hotkey, base: false, status, share, label });
const record = (nights, more = {}) => ({ nights, scores: Object.fromEntries(nights.slice(0, -3).map(n => [n.night, {}])), line: ours, netuid: null, network: null, last_payment: null, reached: null, updated_at: "2027-01-01T06:55:00Z", ...more });
const open = { netuid: 7, network: "test" }, days = (from, to) => Array.from({ length: to - from + 1 }, (_, k) => night(from + k));

test("the line about what has happened is true before the subnet opens", () => {
  assert.equal(soFar(record([]), at(1)), "The nightly exam has not begun yet.");
  assert.equal(soFar(record(days(1, 1)), at(1)), "The nightly exam has run since 1 January 2027: one night asked, none finished yet, because each takes three days. The subnet is not open yet, so nobody else takes part and nobody is paid.");
  assert.equal(soFar(record(days(1, 6)), at(6)), "The nightly exam has run since 1 January 2027: six nights asked, three finished. The subnet is not open yet, so nobody else takes part and nobody is paid.");
  assert.equal(soFar({ ...record(days(1, 6)), scores: {} }, at(6)), "The nightly exam has run since 1 January 2027: six nights asked, none finished yet. The subnet is not open yet, so nobody else takes part and nobody is paid.");        // three days are over
});

test("the line about what has happened names the subnet, the files of others and who of them is paid", () => {
  const run = "The nightly exam has run since 1 January 2027, now as subnet 7 on the Bittensor testnet: nine nights asked, six finished. ", say = (line, more = {}) => soFar(record(days(1, 9), { ...open, line: [...ours, ...line], ...more }), at(9));
  const burned = { ok: true, shares: {}, weights: { 0: 1 }, to: { 0: "owner" } }, first = { ok: true, shares: { "a-1": 0.1 }, weights: { 0: 0.9, 3: 0.1 }, to: { 0: "owner", 3: "a" } }, reached = { less: 0.03, night: "2027-01-06" };
  const voters = (...ours) => ({ validators: { rows: ours.map(v => ({ label: { ours: v } })) } });
  assert.equal(say([]), run + "So far every file is ours, and nobody has been paid.");
  assert.equal(say([], voters(true)), run + "So far every file and the only validator are ours, and nobody has been paid.");
  assert.equal(say([file("we", "waiting", 0, { ours: true })], voters(true, true, true)), run + "So far every file and all three validators are ours, and nobody has been paid.");
  assert.equal(say([], voters(true, false)), run + "So far every file is ours, and nobody has been paid.");
  assert.equal(say([file("we", "champion", 0.2, { ours: true })], { last_payment: burned, reached, ...voters(true, true, true) }), run + "So far every file and all three validators are ours, and nobody from outside has been paid.");
  assert.equal(say([file("a", "waiting"), file("b", "failed"), file("c", "void"), file("d", "new")], { last_payment: burned }), run + "One file from somebody else is in the race, it has not been paid yet.");
  assert.equal(say([file("a", "champion", 0.1), file("b", "waiting")], { last_payment: first, reached }), run + "Two files from others are in the race, one of them is paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0.1), file("b", "champion", 0.1)], { last_payment: { ...first, to: { 0: "owner", 3: "a", 4: "b" } }, reached }), run + "Two files from others are in the race, two of them are paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0.1)], { last_payment: { ...first, ok: false }, reached }), run + "One file from somebody else is in the race, it has earned a share that the chain has not taken yet.");
  assert.equal(say([file("a", "champion", 0.1)], { last_payment: first, reached }), run + "One file from somebody else is in the race, it is paid, in test coins that are worth no money.");
  assert.equal(say([file("a", "champion", 0)], { last_payment: burned, reached }), run + "One file from somebody else is in the race, it is not paid at the moment.");
  assert.equal(say([file("a", "waiting"), file("b", "waiting")]), run + "Two files from others are in the race, none of them has been paid yet.");
  const many = Array.from({ length: 28 }, (_, k) => file(`m${k}`, "waiting")), long = soFar(record(days(1, 31), { ...open, line: [...ours, ...many] }), at(31));
  assert.ok(long.includes("31 nights asked, 28 finished. 28 files from others are in the race, "), long);
});

test("until somebody gets in, the page says why nobody is paid, and what will change that", () => {
  const all = "The exam has run since 1 January, and two free files of ours answer every night. They are never paid. A new file needs five finished nights, and a night is finished when we know where its buoys were 72 hours later. ";
  const run = "There is no champion in the live race yet. " + all, burned = "So nobody has been paid yet, and the whole miners' pay is burned.";
  const say = (line, now) => noChampion(record(days(1, 9), { ...open, line: [...ours, ...line] }), now), waits = (d, n) => ({ ...file("a", "waiting"), locked_at: at(d) / 1000, days: days(d + 1, d + n).map(v => v.night) });
  assert.equal(say([], at(4)), run + burned + " The first file can be paid on 12 January 2027 at the earliest.");                       // whoever locks today
  assert.equal(say([waits(2, 0)], at(4)), run + burned + " The first file can be paid on 10 January 2027 at the earliest.");
  assert.equal(say([waits(2, 4), waits(3, 3)], at(9)), run + burned + " The first file can be paid on 10 January 2027 at the earliest.");
  assert.equal(say([waits(2, 5), waits(3, 4)], at(10)), run + "One file has had its five nights, and it does not save enough sea yet. " + burned);
  assert.equal(say([waits(2, 7), waits(3, 6), { ...waits(3, 6), status: "failed" }], at(13)), run + "Two files have had their five nights, and none of them saves enough sea yet. " + burned);
  assert.equal(say([waits(2, 4)], at(12)), run + burned);                                                                              // it missed a night, and nobody can say which day it will be
  const hole = more => noChampion(record([...days(1, 3), ...more, ...days(5, 6)], { ...open, line: [...ours, waits(2, 1)] }), at(6)).split(". ").at(-1);
  assert.equal(hole([night(4)]), "The first file can be paid on 10 January 2027 at the earliest.");
  assert.equal(hole([night(4, { valid: false, cases: 0, files: 0 })]), "The first file can be paid on 11 January 2027 at the earliest.");       // a night that does not count costs a day
  assert.equal(hole([]), "The first file can be paid on 11 January 2027 at the earliest.");
  assert.equal(noChampion(record(days(1, 2)), at(2)), "The subnet itself is not open yet, so the nightly exam runs without a chain and nobody is paid. " + all + burned + " The first file can be paid on 10 January 2027 at the earliest.");
});

test("a night that is missing or does not count is named", () => {
  const some = (nights, d, hour, updated_at) => soFar(record(nights, { ...open, ...updated_at && { updated_at } }), at(d, hour)).replace(/^.*testnet: /, "").replace(/ So far.*/, "");
  const lost = { valid: false, note: "only 312 buoys could be asked about", cases: 312, files: 0 }, never = { valid: false, note: "it could not be asked in time", cases: 0, files: 0 };
  assert.equal(some(days(1, 6), 7, 3), "six nights asked, three finished.");                                    // it is still early in the day
  assert.equal(some(days(1, 6), 7, 13, "2027-01-07T12:55:00Z"), "six nights asked, three finished. The night of 7 January has not been asked yet, because the public data for it are late. We look again at 18:50 UTC.");
  assert.equal(some(days(1, 6), 7, 20, "2027-01-07T18:55:00Z"), "six nights asked, three finished. The night of 7 January has not been asked yet, because the public data for it are late. We look again at 00:50 UTC.");
  assert.equal(some(days(1, 6), 7, 13, "2027-01-06T18:55:00Z"), "six nights asked, three finished. The night of 7 January has not been asked yet. Our server last wrote to the record on 6 January at 18:55 UTC.");
  assert.equal(some(days(1, 6), 8, 1), "six nights asked, three finished. The night of 7 January is missing.");       // its day is over, and nobody can ask it any more
  assert.equal(some([night(1), night(2), night(4), night(5)], 5), "four nights asked, one finished. The night of 3 January is missing.");
  assert.equal(some([night(1), night(2, never), night(3), night(4), night(5)], 6, 15, "2027-01-06T12:55:00Z"), "four nights asked, one finished. The night of 6 January has not been asked yet, because the public data for it are late. We look again at 18:50 UTC. The night of 2 January is missing.");
  assert.equal(some([night(1), night(2, lost), night(3), night(4), night(5)], 5), "four nights asked, one finished. The night of 2 January does not count: only 312 buoys could be asked about.");
  assert.equal(some([night(1), night(2, { valid: false, note: "late" }), night(3, { valid: false, note: "late" }), night(4), night(5), night(6)], 6), "six nights asked, one finished. The nights of 2 January and 3 January do not count.");
  assert.equal(some([night(1), night(2, never), night(3), night(4), night(5)], 7, 3), "four nights asked, one finished. The nights of 2 January and 6 January are missing.");
  assert.equal(some(days(1, 6), 12, 7), "six nights asked, three finished. Five nights are missing.");
});

test("the first results of a night are announced, and when they are late the page says why and when we look again", () => {
  const tonight = { night: "2027-01-05", files: 5 }, drawn = "Five prediction files have each drawn maps for 1,164 buoys. Where the buoys really were 24 hours later is not in the record yet. ", before = "2027-01-05T18:55:00Z", after = "2027-01-06T08:53:00Z";
  assert.equal(waiting(tonight, 1164, before, at(5, 17) + 30 * 6e4), drawn + "The first results come in 15 hours and 30 minutes, on 6 January around 09:00 UTC, or later that day if the public list of buoy positions is late.");
  assert.equal(waiting({ ...tonight, files: 1 }, 1164, before, at(6, 7) + 59 * 6e4), "One prediction file has drawn maps for 1,164 buoys. Where the buoys really were 24 hours later is not in the record yet. The first results come in 1 hour and 1 minute, on 6 January around 09:00 UTC, or later that day if the public list of buoy positions is late.");
  assert.match(waiting(tonight, 1164, before, at(6, 8) + 4 * 6e4), / come in 56 minutes, on 6 January /);
  assert.equal(waiting(tonight, 1164, after, at(6, 9) + 6e4), drawn + "The first results are late, because the public list of buoy positions does not reach that far yet. We look again at 12:50 UTC.");
  assert.equal(waiting(tonight, 1164, before, at(6, 9) + 6e4), drawn + "The first results have been due since 09:00 UTC on 6 January. Our server last wrote to the record on 5 January at 18:55 UTC.");
  const [, minute, hours] = read("deploy/render.yaml").match(/schedule: "(\d+) ([\d,]+) \* \* \*"/), looks = hours.split(",").map(h => h * 60 + +minute), start = looks.find(v => v >= 480);       // the look after NOAA's list is complete
  assert.match(waiting(tonight, 1164, before, at(6, 0) + (start + 5) * 6e4), /The first results come in/, "the server is still at it");
  assert.match(waiting(tonight, 1164, before, at(6, 0) + (start + 30) * 6e4), /have been due since/);
  const said = [...looks, 1440 + looks[0]].map(v => waiting(tonight, 1164, after, at(7, 0) + (v - 1) * 6e4).match(/We look again at (\d\d):(\d\d) UTC\.$/).slice(1));
  assert.deepEqual(said.map(([h, m]) => h * 60 + +m), [...looks, looks[0]], "the page knows the hours of the server");
});

test("each of a handful of maps has a row of its own, and nothing is called typical", () => {
  const one = { code: "21413", night: "2026-12-23", after: 24, inside: true, kept: 20.2, miss: 13, stayed: 10.7 }, two = { code: "44027", night: "2026-12-24", after: 24, inside: false, kept: 9.1, miss: 8.24, stayed: 30 };
  assert.deepEqual(farOff({ n: 0, inside: 0, kept: null, miss: null, stayed: null }, []), []);
  const rows = farOff({ n: 2, inside: 1, kept: 14.7, miss: 10.6, stayed: 20.4 }, [one, two]);
  assert.deepEqual(rows, [{ name: "Buoy 21413", more: "map of 23 December", far: ["11 km", "20 km", "13 km"], best: 0, inside: "yes" },
    { name: "Buoy 44027", more: "map of 24 December", far: ["30 km", "9.1 km", "8.2 km"], best: 2, inside: "no" }]);
  assert.equal(farOff({ n: 1 }, [{ ...two, kept: 5 }])[0].best, 1, "a simple guess that was better than our map is the bold one");
  const all = { n: 5, inside: 4, kept: 14.7, miss: 10.6, stayed: 20.4 }, told = { name: "The buoys above, so far", more: "5 maps, typical values", far: ["20 km", "15 km", "11 km"], best: 2, inside: "4 of 5" };
  assert.deepEqual(farOff(all, []), [told]);                                              // a record from before the buoys were counted
  assert.deepEqual(farOff({ ...all, buoys: 3 }, []), [{ ...told, more: "5 reports of 3 buoys, typical values" }]);
  assert.deepEqual(tried([{ hours: 24.2, stayed: 30.1, kept: 9.14, miss: 8.2, inside: false }]), [{ name: "24 hours hidden", more: "", far: ["30 km", "9.1 km", "8.2 km"], best: 2, inside: "no" }]);
  assert.equal(hid({ hours: 23.8, miss: 8.2, inside: false }), "The last 24 hours of this track are hidden, and the same file drew this map from the rest. Really it was 8.2 km from the middle of the map, outside the 90% area.");
  assert.deepEqual([0, 1, 4, 5].map(fewProve), ["The first maps are drawn. How good they are is known a day later.", "One case proves nothing.", "So few cases prove nothing.", ""]);
});

test("the older cases on the page are those of docs/evidence.md", () => {
  const cases = [...read("docs/evidence.md").matchAll(/^\| .*(?:UK Met Office|PIRATA|RAMA|All five).* \| (\d+) \| ([\d, ]+) \| \**([\d, ]+)\** \| ([\d, ]+) \|/gm)].map(([, n, ...km]) => [+n, ...km.map(v => v.split(", ").map(Number))]);
  const inside = read("docs/evidence.md").match(/^\| All five.* \| (\d+), \d+, \d+% \|$/m)[1], [questions, stayed, kept, ours] = cases.pop(), asGood = cases.map(([, , kept, ours]) => kept.map((v, k) => v <= ours[k]).join());        // after one, two and three days
  assert.equal(cases.reduce((s, [n]) => s + n, 0), questions);
  assert.deepEqual(asGood.sort(), ["false,false,false", "false,false,false", "true,false,false", "true,true,true", "true,true,true"]);
  const page = plain(read("site/find.html")), row = page.match(/<th scope="row">Five buoys that tore loose earlier<small>(\d+) test cases, typical values<\/small><\/th>(.*)<\/tr>/);
  assert.equal(+row[1], questions);
  assert.deepEqual([...row[2].matchAll(/<td [^>]+>(.*?)<\/td>/g)].map(m => m[1]), [`${stayed[0]} km`, `${kept[0]} km`, `<b>${ours[0]} km</b>`, `${inside}%`]);
  assert.ok(page.includes(" In two of the five older drifts the guess from the old speed was as good as our map or better, in a third one on the first day only. "));
});

test("the glider on the page is the one of docs/evidence.md", () => {
  const [, stayed, kept, ours] = read("docs/evidence.md").split("## A glider that could not dive").at(-1).match(/^\| 48 hours \| \d+ \| (\d+) km \| (\d+) km \| (\d+) km \|/m);
  assert.ok(plain(read("site/index.html")).includes(`After two days the middle of our map was typically ${ours} km off, a guess from its old speed ${kept} km, its last known place ${stayed} km.`));
});

test("the numbers of the story are those of the buoy's own messages and of docs/evidence.md", () => {
  const page = plain(read("site/index.html")), story = JSON.parse(read("site/data/last-message.json")), evidence = read("docs/evidence.md");
  const at = hours => new Date((story.time + hours * 3600) * 1000).toISOString().slice(0, 13);
  assert.deepEqual([at(story.messages[0][0]), at(0), story.messages.length], ["2024-11-24T08", "2024-12-06T14", 295]);
  assert.deepEqual(story.messages.map(([h]) => h), Array.from({ length: 295 }, (_, k) => k - 294), "one message every hour, none is missing");
  assert.deepEqual([...page.matchAll(/<b>([\d.]+)<\/b><span>(\d\d):00<\/span>/g)].map(([, hPa, hour]) => [+hPa, +hour]), story.pressure.map(([h, hPa]) => [hPa, h + 14]));
  const [, stayed, , ours] = evidence.match(/^\| 24 Nov 2024, UK Met Office, [^|]+\| \d+ \| ([\d, ]+) \| ([\d, ]+) \| ([\d, ]+) \|/m), [a, b, c] = ours.split(", "), [d, e, f] = stayed.split(", ");
  assert.ok(page.includes(`The middle of its map was typically ${a} km off after one day, ${b} km after two and ${c} km after three. The last known place was ${d}, ${e} and ${f} km off.`));
  const [, area] = evidence.match(/typically have found the British buoy after ([\d,]+), [\d,]+ and [\d,]+ km²/);
  assert.ok(page.includes(`For the one of this story our file typically leaves about ${area} km² after a day, `));
  const searches = [...page.matchAll(/<dd>([\d,]+) km²<\/dd><dd>(\d+) hours<\/dd>/g)].map(([, km2, hours]) => [hoursAtSea(+km2), `about ${hours} hours`]);
  assert.equal(searches.length, 3);
  for (const [right, said] of searches) assert.equal(said, right);
});

test("the page counts the attacks that got through as docs/evidence.md does", () => {
  const [, through, changed] = read("docs/evidence.md").match(/(\w+) attacks got through, [^.]+\. Against (\w+) of them we changed the rules\. The last one is small and still open/);
  const [, tries, of] = read("docs/evidence.md").match(/\| (\d+) tries of (\d+), and [\d.]+ \|/);
  assert.equal(`${through} ${changed}`, "Twelve eleven");                                  // and of the eleven two, the seventh and the ninth, are closed only in part
  const open = "Nine are closed, two are closed only in part, and one is still open. What remains of them: the owner of the best file can let it be silent for three nights and bring in a step that is too small, a slightly improved copy can sometimes get in before its original, and a file that is a little too weak can get in by luck.";
  assert.ok(plain(read("site/check.html")).includes(`${through} attacks of our own got through on 24 December, before anybody was paid. ${open} With 1.4% less sea instead of 2% it did so in ${tries} tries of ${of}.`));
  assert.ok(read("site/champions.html").includes("three of our own attacks are not fully closed"));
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

test("silent buoys are counted by the times that it happened, because one buoy can do it more than once", () => {
  const seen = { asked: 3, returned: 0, inside: 0, since: "2026-12-23" };
  assert.equal(foundSilent(seen, false), "Since 23 December this has happened three times. No such buoy has been heard again so far.");
  assert.equal(foundSilent({ ...seen, asked: 1, returned: 1, inside: 1 }, false), "Since 23 December this has happened once. The buoy was heard again within three days, inside our 90% area.");
  assert.equal(foundSilent({ ...seen, asked: 4, returned: 1, inside: 1 }, false), "Since 23 December this has happened four times. In one of these cases the buoy was heard again within three days, inside our 90% area.");
  assert.equal(foundSilent({ ...seen, returned: 2, inside: 1 }, false), "Since 23 December this has happened three times. In two of these cases the buoy was heard again within three days, once inside our 90% area.");
  assert.equal(foundSilent({ ...seen, asked: 44, returned: 6, inside: 6 }, true), "In our rehearsal on past nights this happened 44 times. In six of these cases the buoy was heard again within three days, each time inside our 90% area.");
  assert.equal(foundSilent({ ...seen, asked: 2 }, true), "In our rehearsal on past nights this happened twice. No buoy was heard again within three days.");
});

test("the short codes of the American list are spelled out", () => {
  assert.equal(spelled("20 sea miles SE of Jonesport, ME"), "20 sea miles SE of Jonesport, Maine");
  assert.equal(spelled("240 sea miles SW of Manzanillo, MX"), "240 sea miles SW of Manzanillo, Mexico");
  assert.equal(spelled("330 sea miles NE St Martin Is"), "330 sea miles NE of St Martin Island");
  for (const name of ["195 sea miles WSW of Negril, Jamaica", "Somewhere, QQ"]) assert.equal(spelled(name), name);
});

test("a file in the race: over how many nights, what it still needs, and which night it missed", () => {
  const e = (n, more = {}) => ({ days: days(1, n).map(d => d.night), ratio: null, asks: null, why: "", ...more });
  assert.equal(inTheRace(e(0)), "In the race. None of its nights is finished yet. Each one takes three days, and it needs at least five.");        // it may have answered three already
  assert.equal(inTheRace(e(1)), "Has raced for one finished night and needs at least five.");
  assert.equal(inTheRace(e(4, { why: "no valid answer on 2027-01-03" })), "Has raced for four finished nights and needs at least five. No valid answer on 3\u00a0January.");
  assert.equal(inTheRace(e(5, { ratio: 0.9852, asks: 0.02 }), "“Strong formula”"), "Has raced for five finished nights. Over all of them it needs 1.5% less sea than “Strong formula”, and the rules ask for 2% less.");
  assert.equal(inTheRace(e(23, { ratio: 1.0000001, asks: 0.0185 }), "“Past winds”"), "Has raced for 23 finished nights. Over all of them it needs as much sea as “Past winds”, and the rules ask for 1.9% less.");
  assert.equal(inTheRace(e(6, { ratio: 1.04, asks: 0.02, why: "no valid answer on 2027-01-07" }), "“Strong formula”"),
    "Has raced for six finished nights. Over all of them it needs 4.0% more sea than “Strong formula”, and the rules ask for 2% less. No valid answer on 7\u00a0January.");
  const most = +read("src/lastping/config.py").match(/^RACE_NIGHTS = (\d+)/m)[1], old = { ...e(0), days: Array(most).fill("2027-01-05"), ratio: 0.9852, asks: 0.02 };     // the record keeps the newest thirty
  assert.equal(inTheRace(old, "“Strong formula”"), `Has raced for ${most} finished nights or more. Over the newest ${most} it needs 1.5% less sea than “Strong formula”, and the rules ask for 2% less.`);
});

test("why a file is out is said in our words, and never in those that somebody has written into a file or an address", () => {
  const out = why => reason(`no valid answer for 5 nights, the last on 2026-12-31: ${why}`), started = "no valid answer for five nights, the last on 31\u00a0December";
  assert.equal(reason("the same miner has locked 3 newer files"), "the same miner has locked three newer files");
  assert.equal(reason("no valid answer for 5 nights, the last on 2026-12-31"), started);
  assert.equal(out("takes more than 4 times as long as strong"), `${started}: takes more than four times as long as our strong formula`);
  assert.equal(out("the miner has left the subnet"), `${started}: the miner has left the subnet`);
  assert.equal(out("Fail: [ONNXRuntimeError] : 1 : FAIL : Name:'/decoder/layers.3/Reshape_4' Status Message: broken"), `${started}: it stopped with an error`);
  // Every text that the program itself has for a broken file stands on the page as it is, or has a sentence of its own.
  const texts = ["runner", "sandbox", "locks", "validator"].flatMap(name => [...read(`src/lastping/${name}.py`).matchAll(/raise (?:Refused|Slow|BadModel|TooSlow|BadLock|Broken)\(f?"([^"]+)"/g)].map(m => m[1].replace(/\{[^}]*\}/g, "7")));
  assert.ok(texts.length > 24, texts.join("\n"));
  for (const text of [...texts, "a map holds a value that is not a number", "the weights of a map must be positive and sum to 1", "a map has an ellipse with an impossible place or size"]) assert.notEqual(out(text), out("Fail: something"), text);
  const theirs = "free coins at example.com";
  for (const text of [`operator ${theirs}.x is not a standard operator`, `operator X draws random numbers, ${theirs}.x is not a standard operator`, `unknown input ${theirs}`, `InvalidGraph: ${theirs}: the end`, `Fail: the ${theirs}`]) assert.ok(!out(text).includes("free"), out(text));
  for (const text of [`cannot find free-coins.example.com: [Errno -2] Name or service not known`, "free-coins.example.com is not a public address", `bad address: ${theirs}`, `download failed: ${theirs}`]) assert.ok(!plainly(text).includes("free"), plainly(text));
  assert.equal(plainly("the server answered 404"), "the server answered 404");
  assert.equal(inTheRace({ days: [], ratio: null, asks: null, why: `no valid answer on 2027-01-03: unknown input ${theirs}` }).split(". ").at(-1), "No valid answer on 3\u00a0January: it asks for an input that no file gets.");
});

test("whose answers stand behind the vote of a validator", () => {
  const say = (work, more = {}) => whoseAnswers({ work, night: "2027-01-05", copied_from: null, ...more });
  assert.equal(say("this record"), "5 January, the answers of this record");
  assert.equal(say("own record"), "5 January, the answers of its own record");
  assert.equal(say("copied", { copied_from: 0 }), "5 January, copied from validator 0 and worth nothing under this key");
  assert.equal(say("unknown"), "5 January, answers that nobody can look up here");
  assert.equal(say("unread"), "5 January, its own record could not be read just now");
  assert.equal(say("none", { night: null }), "none yet, so nobody can see what this vote rests on");
  const known = [...readFileSync(new URL("../../src/lastping/voters.py", import.meta.url), "utf8").matchAll(/"(this record|own record|copied|unknown|unread|none)"/g)].map(m => m[1]);
  assert.equal(new Set(known).size, 6);
  for (const work of known) assert.doesNotMatch(say(work, { copied_from: 0 }), /undefined|null/);
});

test("the page and the program know the same version of the rules", () => {
  assert.equal(read("site/js/check.js").match(/\bRULES = (\d+)/)?.[1], read("src/lastping/config.py").match(/^RULES = (\d+)/m)[1]);
});
