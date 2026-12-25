// The pages in a real browser, on a phone and on a desktop, with a real record.
//
//   RECORD=../last-ping-record node --test "site/tests/*.test.mjs"
//
// Needs Playwright with Chromium. RECORD is a folder or the address of a published record.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { NODES, key } from "../js/chain.js";
import { chainOf, reply, weights } from "./node.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const site = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const record = process.env.RECORD ?? "https://furkan3152.github.io/last-ping-record/";
const online = record.startsWith("http"), OURS = "https://furkan3152.github.io/last-ping-record/";                 // the address that stands in every page
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".woff2": "font/woff2" };
let server, browser, address;

before(async () => {
  server = http.createServer(async (q, r) => {
    const url = decodeURIComponent(new URL(q.url, "http://x").pathname), [, top, ...rest] = url.split("/");
    const root = top === "last-ping" ? site : path.resolve(record), name = path.join(root, rest.join("/") || "index.html"), file = root === site && !path.extname(name) ? `${name}.html` : name;           // /how is how.html, as where we publish it
    try {
      if (!file.startsWith(root)) throw new Error("outside");
      const body = await readFile(file);
      r.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" }).end(!online && file.endsWith(".html") ? body.toString().replaceAll(`="${OURS}`, '="/last-ping-record/') : body);
    } catch { r.writeHead(404).end(); }
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  address = `http://127.0.0.1:${server.address().port}/last-ping/`;
  browser = await chromium.launch();
});
after(async () => { await browser.close(); server.close(); });

const at = (name, part = "") => `${address}${name}${online && record !== OURS ? `?record=${encodeURIComponent(record)}` : ""}${part}`;
// The six pages that show the record, and what says that all of one is there.
const READY = {
  "": () => document.querySelector("#world .dots circle"), how: () => document.querySelector("#case-text").textContent, nights: () => document.querySelector("#tonight[aria-busy=false] #one-chart .way"),
  find: () => document.querySelector("#example").onclick, champions: () => document.querySelector("#lines h2"), check: () => document.querySelector("#check-run").onclick,
};

async function open(name, phone, prepare = async () => {}, height = 844, ready = READY[name]) {
  const context = await browser.newContext(phone ? { viewport: { width: 390, height }, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 } });
  const page = await context.newPage(), problems = [];
  page.on("pageerror", e => problems.push(e.message));
  page.on("console", m => m.type() === "error" && !m.text().includes("404") && problems.push(m.text()));
  await prepare(page);
  await page.goto(at(name));
  await page.waitForFunction(ready, null, { timeout: 30000 });
  return { page, problems, close: async () => { await page.unrouteAll({ behavior: "ignoreErrors" }); await context.close(); } };
}

// A slow connection: these files of the record arrive only when the test lets them.
async function hold(page, pattern) {
  let free;
  const gate = new Promise(done => { free = done; });
  await page.route(pattern, async route => { await gate; await route.continue(); });
  return async () => {
    const late = page.waitForResponse(pattern);
    free();
    await (await late).finished();
    await page.evaluate(() => new Promise(done => setTimeout(done, 300)));
  };
}

// A track of 60 hourly places that ends at the newest midnight whose winds and currents are in the record.
async function drifting(page, lat, lon, north, east) {
  const end = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js"), source = (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).find(s => s?.nights(n => n.world).length);
    return Date.parse(source.nights(n => n.world).at(-1).night);
  });
  const lines = Array.from({ length: 61 }, (_, k) => `${new Date(end - (60 - k) * 36e5).toISOString()},${(lat - (60 - k) * north).toFixed(4)},${(lon - (60 - k) * east).toFixed(4)}`);
  return { name: "track.csv", mimeType: "text/csv", buffer: Buffer.from(["time,lat,lon", ...lines].join("\n")) };
}
const answered = page => page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });

for (const phone of [false, true]) {
  const where = phone ? "phone" : "desktop";

  test(`${where}: a tap on the chart brings the answer`, async () => {
    const { page, problems, close } = await open("", phone);
    await page.waitForSelector("#hero-chart .ring");
    await page.locator("#hero-chart").scrollIntoViewIfNeeded();           // with a record from another address a note stands on top and pushes the chart down
    const box = await page.locator("#hero-chart").boundingBox();
    const [x, y] = [box.x + box.width * 0.6, box.y + Math.min(box.height * 0.45, 500)];
    await (phone ? page.touchscreen.tap(x, y) : page.mouse.click(x, y));
    await page.waitForSelector("#hero-chart .found");
    assert.match(await page.textContent("#hero-text"), /You were [\d.]+\skm off\..*found it after [\d,]+\skm²\. The model was 90% sure that it was inside the outer ring, and (it was|this time it was not)\./);
    if (phone) assert.ok(await page.evaluate(() => { const { top, bottom } = document.querySelector("#hero-text").getBoundingClientRect(); return top >= 0 && bottom <= innerHeight; }), "the answer in words is in view");
    assert.equal(await page.locator("#hero-chart .tint").count(), 4);
    await page.locator("#hero-next").click();
    await page.waitForSelector("#hero-chart .ring");
    assert.equal(await page.locator("#hero-chart .found").count(), 0);
    await page.locator("#hero-hours button").nth(2).click();
    assert.match(await page.textContent("#hero-text"), /72 hours later/);
    await page.locator("#hero-show").focus();                                 // the two buttons take turns, and the keyboard goes from one to the other
    await page.keyboard.press("Enter");
    assert.match(await page.textContent("#hero-text"), /^The model's best single guess/);
    assert.equal(await page.evaluate(() => document.activeElement.id), "hero-next");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.activeElement.id === "hero-show");
    await page.locator("#hero-hours button").first().click();
    await page.locator("#hero-chart .seachart").click({ position: { x: box.width * 0.6, y: box.height * 0.3 } });
    await page.waitForSelector("#hero-chart .found");
    assert.match(await page.textContent("#hero-score"), /^After 2 tries you were [\d.]+ km off on average, the model [\d.]+ km\.$/);
    assert.deepEqual(problems, []);
    await close();
  });

  test(`${where}: every night opens`, async () => {
    const { page, problems, close } = await open("nights", phone);
    const names = await page.locator("#nights button b").allTextContents();
    assert.deepEqual(names, [...new Set(names)], "a night is listed twice");
    for (const night of await page.locator("#nights button").all()) {
      await night.click();
      await page.waitForSelector("#tonight[aria-busy=false] #one-chart .way");
    }
    assert.match(await page.textContent("#tonight-text"), /buoys/);
    const [wide, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    assert.ok(wide <= screen, `${wide} > ${screen}`);
    assert.deepEqual(problems, []);
    await close();
  });

  test(`${where}: the model runs in the browser`, async () => {
    const { page, problems, close } = await open("find", phone);
    await page.locator("#example").click();
    await page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
    assert.match(await page.textContent("#tool-text"), /answered in \d+ ms on your device/);
    const area = async h => {
      await page.locator("#elapsed").fill(String(h));
      return Number((await page.locator("#facts dd").nth(3).textContent()).replace(/[^\d]/g, ""));
    };
    const [a, b, c] = [await area(6), await area(24), await area(72)];
    assert.ok(a < b && b < c, `${a} ${b} ${c}`);
    assert.match(await page.textContent("#elapsed-label"), /^Example, a real buoy: 72 hours after the last ping, /);
    assert.equal(await page.locator("#elapsed").getAttribute("aria-valuetext"), await page.textContent("#elapsed-label"));
    await page.locator("#elapsed").fill("1");
    assert.match(await page.textContent("#elapsed-label"), /^Example, a real buoy: 1 hour after the last ping, /);
    const [file] = await Promise.all([page.waitForEvent("download"), page.locator("#save").click()]);
    const geo = JSON.parse(await readFile(await file.path(), "utf8"));
    assert.deepEqual(geo.features.map(f => f.properties.probability), [0.9, 0.75, 0.5, 0.25]);
    assert.ok(geo.features.every(f => f.geometry.coordinates[0][0].every(([x, y]) => Math.abs(x) <= 180 && Math.abs(y) <= 90)));
    assert.deepEqual(problems, []);
    await close();
  });
}

test("on a slow connection the night that was pressed last is shown, never another one under its date", async () => {
  const { page, problems, close } = await open("nights", false);
  const nights = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    const all = (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).filter(Boolean).flatMap(s => s.nights());
    return all.filter((n, i) => all.findIndex(m => m.night === n.night) === i).sort((a, b) => a.night < b.night ? 1 : -1).slice(0, 14).map(n => [n.night, n.cases]);
  });
  const slow = nights.length - 1, quick = nights.findLastIndex(n => n[1] !== nights[slow][1]), buttons = page.locator("#nights button");
  const free = await hold(page, `**/${nights[slow][0]}/view.json*`);
  await buttons.nth(slow).click();
  await buttons.nth(quick).click();
  await page.waitForFunction(n => document.querySelectorAll("#world .dots circle").length === n, nights[quick][1]);
  const told = await page.textContent("#tonight-text"), hours = page.locator("#world-legend .choice button");
  await buttons.nth(slow).click();                                                     // it is still on its way, and the reader looks at another hour of the night that is there
  if (await hours.count()) { await hours.last().click(); assert.match(await page.textContent("#tonight-text"), new RegExp(`the last pings of ${told.match(/the last pings of (\d+\s\w+)/)[1]}, [\\d,]+ of ${nights[quick][1].toLocaleString("en-US")} buoys`)); }
  await buttons.nth(quick).click();
  await free();
  assert.equal(await page.locator("#world .dots circle").count(), nights[quick][1]);
  assert.equal(await buttons.nth(quick).getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#tonight").getAttribute("aria-busy"), "false");
  assert.deepEqual(problems, []);
  await close();
});

test("a night that does not load is named, and pressing it once more tries again", async () => {
  const { page, problems, close } = await open("nights", false);
  const last = page.locator("#nights button").last(), lost = route => route.abort(), shown = await page.locator("#nights button[aria-pressed=true]").textContent(), told = await page.textContent("#tonight-text");
  await page.route("**/view.json*", lost);
  await last.click();
  await page.waitForFunction(() => /could not be loaded. Press it once more/.test(document.querySelector("#tonight-text").textContent));
  assert.deepEqual([await page.locator("#tonight").getAttribute("aria-busy"), await page.locator("#nights button[aria-pressed=true]").textContent()], ["false", shown], "the maps are still those of the night before");
  const hours = page.locator("#world-legend .choice button[aria-pressed=true]");
  if (await hours.count()) { await hours.click(); assert.equal(await page.textContent("#tonight-text"), told); }
  await page.unroute("**/view.json*", lost);
  await last.click();
  await page.waitForSelector("#tonight[aria-busy=false] #one-chart .way");
  assert.match(await page.textContent("#tonight-text"), /buoys/);
  assert.deepEqual(problems.filter(p => !/net::ERR_FAILED/.test(p)), []);
  await close();
});

test("a file of the site or of the record that does not arrive is named at the top of the page", async () => {
  const missing = { "": ["land-50m.json", "land-110m.json", "tracks.bin", "view.json"], how: ["land-50m.json", "view.json"], nights: ["land-50m.json", "tracks.bin"], find: ["land-50m.json", "adrift.json"] };
  for (const [name, files] of Object.entries(missing)) for (const file of files) {
    const { close } = await open(name, false, page => page.route(`**/${file}*`, route => route.fulfill({ status: 404 })), 844,
      () => document.querySelector("#notice").textContent === "A part of this page could not be loaded. Please load the page again in a minute." && !document.querySelector("#notice").hidden);
    await close();
  }
});

test("a track that is given while the page is still loading is read as soon as it can be, and no example stands in its place", async () => {
  for (const way of ["file", "paste"]) {
    let free;
    const { page, problems, close } = await open("find", false, async page => { free = await hold(page, "**/land-50m.json"); }, 844, () => document.querySelector("#example"));
    const track = await drifting(page, 40, -30, 0.01, 0.01);
    assert.equal(await page.locator("#example").isDisabled(), true);
    await (way === "file" ? page.setInputFiles("#file", track) : page.fill("#paste", track.buffer.toString()));
    await free();
    await answered(page);
    assert.match(await page.textContent("#elapsed-label"), /^Your track: /, way);
    assert.equal(await page.locator("#example").isEnabled(), true);
    assert.deepEqual(problems, []);
    await close();
  }
});

test("on a slow connection the buoy that was pressed last is shown", async () => {
  const { page, problems, close } = await open("find", false);
  const other = page.locator("#loose-list button, #gone-list button").last(), text = () => page.textContent("#tool-text");
  if (await other.count()) {
    const free = await hold(page, "**/world.bin");
    await page.locator("#example").click();
    await page.waitForFunction(() => document.querySelector("#tool-text").textContent.startsWith("Fetching the winds"));
    await other.click();
    await page.waitForFunction(code => document.querySelector("#tool-text").textContent.startsWith(code), await other.locator("b").textContent());
    const said = await text();
    await free();
    assert.equal(await text(), said);
    assert.equal(await other.getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator("#tool-out").isVisible(), true);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("an hour that is pressed before the first track has arrived counts, and the answer cannot be asked for yet", async () => {
  let free;
  const { page, problems, close } = await open("", true, async page => { free = await hold(page, "**/tracks.bin"); }, 844, () => document.querySelector("#hero-hours button"));
  await page.locator("#hero-hours button").nth(1).click();
  assert.deepEqual([await page.locator("#hero-show").isVisible(), await page.locator("#hero-next").isVisible()], [false, false]);
  await free();
  await page.waitForSelector("#hero-chart .ring");
  assert.match(await page.textContent("#hero-text"), / where you think it was 48 hours later\.$/);
  await page.locator("#hero-show").click();
  assert.match(await page.textContent("#hero-text"), /^The model's best single guess/);
  assert.equal(await page.locator("#hero-hours button").nth(1).getAttribute("aria-pressed"), "true");
  assert.deepEqual(problems, []);
  await close();
});

test("an old copy of a night in the browser's memory is never mixed with a newer index", async () => {
  const asked = [], { page, close } = await open("nights", false, async page => page.on("request", r => asked.push(r.url())));
  for (const name of ["", "find"]) {
    await page.goto(at(name));
    await page.waitForFunction(READY[name]);
  }
  const stamps = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).filter(Boolean).map(s => s.index.updated_at);
  });
  const nights = asked.filter(u => /\/(view|silent|adrift)\.json/.test(u));                     // these change when the truth comes in
  assert.ok(nights.length);
  for (const u of nights) assert.ok(stamps.includes(decodeURIComponent(new URL(u).search.slice(1))), u);
  await close();
});

test("somebody else's record is named on every page, nothing in it can run here, and the menu goes on with it", async () => {
  const real = online ? record : new URL("/last-ping-record/", address).href, foreign = `${new URL(real).protocol}//record.example/`;
  const trap = `<img src=x onerror="window.ran = true">`, context = await browser.newContext(), page = await context.newPage();
  await page.route(foreign + "**", async route => {
    const url = route.request().url(), response = await route.fetch({ url: url.replace(foreign, real) });
    const answer = { response, headers: { ...response.headers(), "access-control-allow-origin": "*" } };
    if (url.endsWith("index.json") && response.ok()) {
      answer.json = await response.json();
      answer.json.nights.forEach(n => n.cases = trap);
      answer.json.line.forEach(e => Object.assign(e, { label: { name: trap, about: trap }, note: trap, why: trap }));
      answer.json.nights.forEach(n => n.note = trap);
      answer.json.burned = "1;position:fixed;inset:0;width:100vw;height:100vh;z-index:99;background:red";
    }
    await route.fulfill(answer);
  });
  const query = `?record=${encodeURIComponent(foreign)}`;
  const menu = async () => [...new Set(await page.locator("#menu a").evaluateAll(all => all.map(a => new URL(a.href)).filter(u => u.origin === location.origin).map(u => u.search)))];
  for (const [name, ready] of Object.entries(READY)) {
    await page.goto(address + name + query);
    await page.waitForFunction(ready, null, { timeout: 30000 });
    assert.equal(await page.locator("#notice").isVisible(), true, name);
    assert.ok((await page.textContent("#notice")).includes(foreign), name);
    if (name === "champions") for (const part of ["#lines", "#cheat-notes"]) assert.ok((await page.textContent(part)).includes(trap), "the words of the record are shown as words");
    assert.equal(await page.locator("img[src=x]").count(), 0, name);
    assert.equal(await page.evaluate(() => window.ran), undefined, name);
    assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("[style]")].filter(e => /position|url|background/.test(e.getAttribute("style"))).map(e => e.outerHTML)), [], "nothing of the record becomes a style");
    assert.deepEqual(await menu(), [query], name);
  }
  await page.route(foreign + "**", () => {});                                         // the record never comes, and still nobody takes it for ours
  await page.goto(address + "nights" + query);
  await page.waitForSelector("#notice:not([hidden])");
  assert.deepEqual(await menu(), [query]);
  await page.goto(address + "mine" + query);                                           // where a key is open, only our own record counts
  assert.equal(await page.evaluate(async () => { const { FOREIGN, RECORD } = await import("./js/data.js"); return FOREIGN || RECORD.includes("record.example"); }), false);
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await context.close();
});

test("the whole search area lies inside the chart, and the first buoy is a typical one", async () => {
  const { page, problems, close } = await open("", false);
  await page.locator("#hero-show").click();
  await page.waitForSelector("#hero-chart .found");
  assert.match(await page.textContent("#hero-text"), /inside the outer ring, and it was\. /);
  const inside = id => page.evaluate(id => {
    const box = document.querySelector(id), a = box.querySelector(".tint.t3").getBBox();
    return a.x >= 0 && a.y >= 0 && a.x + a.width <= box.clientWidth && a.y + a.height <= box.clientHeight;
  }, id);
  assert.ok(await inside("#hero-chart"));
  const degrees = await page.locator("#hero-chart .degree").allTextContents();
  assert.deepEqual(degrees, [...new Set(degrees)], "a degree is written twice");
  await page.goto(at("find"));
  await page.waitForFunction(READY.find);
  for (const luck of [0.1, 0.5, 0.77, 0.9]) {
    await page.evaluate(v => { Math.random = () => v; document.querySelector("#tool-text").textContent = ""; }, luck);
    await page.locator("#example").click();
    await page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
    await page.locator("#elapsed").fill("72");
    assert.ok(await inside("#tool-chart"), `example ${luck}`);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("a buoy that really went silent is shown with its map and, if it came back, with the place", async () => {
  const { page, problems, close } = await open("find", false);
  const rows = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).flatMap(s => [...(s?.index.silent?.now ?? []), ...(s?.index.silent?.back ?? [])]);
  });
  const buttons = await page.locator("#gone-list button").all();
  assert.equal(buttons.length, Math.min(rows.length, 24));
  assert.equal(await page.locator("#gone").isVisible(), rows.length > 0);
  for (const b of buttons.slice(0, 6)) {
    const back = (await b.textContent()).includes("heard again after");
    await b.click();
    await page.waitForFunction(code => document.querySelector("#tool-text").textContent.includes(code), (await b.locator("b").textContent()).replace("Buoy ", ""));
    assert.match(await page.textContent("#tool-text"), back ? /It was heard again \d+ hours later, [\d.]+ km from the middle/ : /nobody knows yet|not been heard again/);
    assert.equal(await page.locator("#tool-chart .found").count(), back ? 1 : 0);
    assert.equal(await page.locator("#tool-chart .tint").count(), 4);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("weather buoys that are adrift are shown with tonight's map and, a day later, with the place", async () => {
  const { page, problems, close } = await open("find", true);
  const { now, marks } = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Source.open(RECORD)).index.adrift ?? { now: [] };
  });
  const drawn = now.filter(b => b.i !== null).sort((a, b) => (b.since ?? "").localeCompare(a.since ?? "")), buttons = await page.locator("#loose-list button").all();
  assert.equal(buttons.length, drawn.length);
  assert.equal(await page.locator("#loose").isVisible(), drawn.length > 0);
  if (drawn.length) {
    if (marks[24].n) await page.waitForSelector("#loose-off tr");
    const text = await page.textContent("#loose-text"), rows = await page.locator("#loose-off tr").allTextContents(), how = rows.join("\n") + await page.textContent("#loose-few");
    assert.equal(/prove(s)? nothing\.$/.test(how), marks[24].n > 0 && marks[24].n < 5, how);
    assert.equal(/typical/.test(how), marks[24].n >= 5, how);
    assert.equal(rows.length, Math.min(marks[24].n, marks[24].n < 5 ? 4 : 1));
    assert.equal(new Set(rows.map(r => r.match(/^Buoy \w+map of \d+ \w+|^The buoys above, so far/)[0])).size, rows.length, "two maps of one buoy are told apart");
    assert.equal(await page.locator("#loose-off b").count(), rows.length, "the best guess of each row is bold");
    for (const b of now) assert.equal(new RegExp(`No map for buoy ${b.code}( tonight)?: [a-z]`).test(text), b.i === null, text);
    assert.doesNotMatch(text + how, /undefined|NaN|null/);
    assert.equal(await page.locator("#loose a[href$='evidence.md#weather-buoys-that-tore-loose']").count(), 1);
    await page.waitForSelector("#tool-chart .tint");                         // the first one is there before anybody asks
    assert.equal(await page.evaluate(() => scrollY), 0);
  }
  for (const [k, b] of drawn.entries()) {
    await buttons[k].click();
    await page.waitForFunction(code => document.querySelector("#tool-text").textContent.startsWith(`Buoy ${code}`), b.code);
    const said = await page.textContent("#tool-text");
    assert.equal(await page.locator("#tool-chart .found").count(), /km from the middle of the map, (in|out)side/.test(said) ? 1 : 0);
    assert.equal(await page.locator("#tool-chart .tint").count(), 4);
    assert.ok(!/undefined|NaN|null/.test(said), said);
  }
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
  assert.deepEqual(problems, []);
  await close();
});

test("a buoy adrift that has sent nothing for three days is not said to report still", async () => {
  const { page, problems, close } = await open("find", true, page => page.route(/record\/index\.json/, async route => {
    const response = await route.fetch(), json = await response.json();
    json.adrift.now = ["silent", "stranded", "aboard"].map((why, k) => ({ code: `9999${k}`, night: json.nights.at(-1).night, i: null, why }));               // made up: nobody knows who is adrift tomorrow
    await route.fulfill({ response, json });
  }));
  await page.waitForFunction(() => /No map for buoy/.test(document.querySelector("#loose-text").textContent));
  assert.match(await page.textContent("#loose-text"), /^3 anchored buoys .* 2 of them still report, so that somebody can go and get them\. .* No map for buoy 99990: it has sent nothing for three days\./);
  assert.deepEqual(problems, []);
  await close();
});

test("why a buoy has no map is told from the hour of the maps, also when the server wrote the night again later", async () => {
  const { page, problems, close } = await open("find", true, page => page.route(/record\/index\.json/, async route => {
    const response = await route.fetch(), json = await response.json(), row = json.nights.at(-1), day = Date.parse(row.night) / 1000;
    json.adrift.now = [{ code: "99999", night: row.night, i: null, why: null }];         // made up: it lay still until thirty hours after midnight, and then went 111 km
    row.built_at = new Date((day + 40 * 3600) * 1000).toISOString();
    await page.route(`**/nights/${row.night}/adrift.json*`, route => route.fulfill({ json: [{ code: "99998", last: day + 6 * 3600 }] }));
    await page.route("**/adrift/99999.json*", route => route.fulfill({ json: { places: Array.from({ length: 101 }, (_, k) => [day + (k - 60) * 3600, k > 90 ? 21 : 20, -50]) } }));
    await route.fulfill({ response, json });
  }));
  await page.waitForFunction(() => /No map for buoy/.test(document.querySelector("#loose-text").textContent));
  assert.match(await page.textContent("#loose-text"), /No map for buoy 99999 tonight: when the maps were drawn it hardly moved, only 0\.0 km in the 48 hours before\./);
  assert.deepEqual(problems, []);
  await close();
});

test("the newest map of a buoy adrift and the feed of all maps are linked as soon as the record has them, and not before", async () => {
  for (const watch of [undefined, true]) {
    const { page, problems, close } = await open("find", true, page => page.route(/record\/index\.json/, async route => {
      const response = await route.fetch(), json = await response.json();
      json.adrift.watch = watch;
      await route.fulfill({ response, json });
    }));
    const buttons = await page.locator("#loose-list button").all(), base = await page.evaluate(async () => (await import("./js/data.js")).RECORD);
    if (buttons.length) await page.waitForSelector("#tool-chart .tint");
    for (const b of buttons.slice(0, 3)) {
      await b.click();
      const code = (await b.locator("b").textContent()).replace("Buoy ", "");
      await page.waitForFunction(code => document.querySelector("#tool-text").textContent.startsWith(`Buoy ${code}`), code);
      assert.equal(await page.locator("#watch").isVisible(), Boolean(watch));
      if (watch) assert.deepEqual(await page.locator("#watch a").evaluateAll(a => a.map(v => v.href)), [`${base}watch/${code}.geojson`, `${base}watch/feed.xml`]);
    }
    const silent = page.locator("#gone-list button");
    if (await silent.count()) {
      await silent.first().click();                                          // this one is not on the list of the buoys adrift
      await page.waitForFunction(() => /sent its last ping on/.test(document.querySelector("#tool-text").textContent));
      assert.equal(await page.locator("#watch").isVisible(), false);
    }
    assert.deepEqual(problems, []);
    await close();
  }
});

test("who votes, and whose answers stand behind each vote, is shown as soon as the record has it", async () => {
  const row = (uid, name, work, more = {}) => ({ uid, hotkey: `5Validator${uid}${"x".repeat(30)}`, stake: 0.25, trust: 1, voted_at: "2027-01-05T06:55:00Z", night: "2027-01-05", work, copied_from: null, label: name ? { name, ours: true } : {}, ...more });
  const rows = [row(5, "<b>odd</b>", "none", { night: null, trust: 0 }), row(0, "Our nightly job", "this record", { stake: 0.5 }), row(4, "", "copied", { copied_from: 0, trust: 0.98 })];
  for (const validators of [null, { block: 8733000, rows }]) {
    const { page, problems, close } = await open("champions", true, page => page.route(/record\/index\.json/, async route => {
      const response = await route.fetch(), json = await response.json();
      await route.fulfill({ response, json: { ...json, validators } });
    }));
    await page.waitForSelector("#lines table");
    assert.equal(await page.locator("#voters").isVisible(), Boolean(validators));
    if (validators) {
      const cells = await page.locator("#voters tbody tr").evaluateAll(r => r.map(x => [...x.children].map(c => c.textContent)));
      assert.deepEqual(cells, [["Our nightly jobLast Ping, validator 0", "50.0%", "100%", "5 January, the answers of this record"], ["5Vali…xxxxvalidator 4", "25.0%", "98%", "5 January, copied from validator 0 and worth nothing under this key"],
        ["<b>odd</b>Last Ping, validator 5", "25.0%", "0%", "none yet, so nobody can see what this vote rests on"]]);
      assert.deepEqual(await page.locator("#voters tbody tr").first().locator("td.n").evaluateAll(c => c.map(x => getComputedStyle(x, "::before").content)), ['"Share of the vote "', '"Agrees with the others "', '"Newest fingerprint: "']);
      assert.doesNotMatch(await page.locator("#voters").textContent(), /all of them are ours/);
      assert.match(await page.locator("#voters").textContent(), /after block 8,733,000/);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    assert.deepEqual(problems, []);
    await close();
  }
});

test("how good the maps were is told even if one night could not read the list of the buoys adrift", async () => {
  const { page, problems, close } = await open("find", false, page => page.route(/record\/index\.json/, async route => {
    const response = await route.fetch(), json = await response.json(), before = new Date(Date.parse(json.nights[0].night) - 864e5).toISOString().slice(0, 10);
    json.nights.unshift({ ...json.nights[0], night: before });                          // made up: the record has no files of this night
    json.adrift.since = before;
    json.adrift.marks[24].n = Math.min(json.adrift.marks[24].n, 4);
    json.adrift.now.push({ code: "99999", night: json.nights.at(-1).night, i: null, why: "stranded" });                 // nothing is told about an empty list
    await route.fulfill({ response, json });
  }));
  await page.waitForFunction(() => document.querySelector("#loose-few").textContent, null, { timeout: 5000 });
  assert.deepEqual(problems, []);
  await close();
});

test("what has happened so far is worked out from the record, the same on every page", async () => {
  const { page, problems, close } = await open("", true);
  const told = await page.evaluate(async () => { const { RECORD, Source } = await import("./js/data.js"); return (await Source.open(RECORD)).nights(n => n.known[0] !== null).length > 0; });
  if (told) await page.waitForFunction(() => document.querySelector("#newest").textContent);
  const said = () => page.evaluate(async () => {
    const [{ RECORD, Source }, { soFar }] = [await import("./js/data.js"), await import("./js/words.js")];
    return [document.querySelector("#so-far").textContent, soFar((await Source.open(RECORD)).index), document.querySelector("#newest")?.textContent];
  }), [line, right, news] = await said();
  assert.equal(line, right);
  assert.match(line, /^The nightly exam has run since \d+ \w+ 20\d\d.* asked, /);
  assert.match(news, told ? /^The newest result, (24|48|72) hours after the last pings of \d+ \w+: [\d,]+ of [\d,]+ buoys were heard again, typically [\d.]+ km from the middle of the best file's map, and \d+% of them were inside / : /^$/);
  await page.goto(at("nights"));
  await page.waitForFunction(READY.nights);
  assert.deepEqual(await said(), [right, right, undefined]);
  const rows = await page.locator("#log tr").allTextContents(), nights = await page.evaluate(async () => { const { RECORD, Source } = await import("./js/data.js"); return (await Source.open(RECORD)).index.nights.length; });
  assert.equal(rows.length, nights);
  for (const row of rows) assert.match(row, /^\d+ \w+(Does not count(: .+)?)?[\d,]+(not yet|[\d,]+){3}(no|(\d+ \w+, )?\d\d:\d\d UTC, block [\d,]+)$/);
  await page.goto(at("find"));
  await page.waitForFunction(READY.find);
  assert.match(await page.textContent("#gone-text"), /Since \d+ \w+ this has happened (once|twice|\d+ times)\.|In our rehearsal on past nights this happened/);
  assert.doesNotMatch(await page.textContent("#gone-text"), /fallen silent since/);
  assert.deepEqual(problems, []);
  await close();
});

test("a tracker that seldom reports is given to a file that knows such tracks", async () => {
  const { page, problems, close } = await open("find", false);
  const [csv, ours] = await page.evaluate(async () => {
    const [{ RECORD, Source }, { moveKm }] = await Promise.all(["data", "geo"].map(m => import(`./js/${m}.js`)));
    const source = (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).find(s => s?.nights(n => n.world).length);
    const night = await source.night(source.nights(n => n.world).at(-1).night);
    for (let i = 0; i < night.count; i++) {
      const track = await night.track(i), rare = track.filter(([h]) => h % 6 === 0);
      if (rare.length < 21) continue;
      const lines = rare.reverse().map(([h, e, n]) => `${new Date((night.start[i] + h * 3600) * 1000).toISOString()},${moveKm(night.lat[i], night.lon[i], e, n).join(",")}`);
      return [["time,latitude,longitude", ...lines].join("\n"), source.name(source.index.line.filter(e => e.base).at(-1).key)];
    }
  });
  await page.setInputFiles("#file", { name: "track.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
  const said = await page.textContent("#tool-text");
  assert.ok(said.startsWith(`Our public file “${ours}” answered in`), said);
  assert.match(said, /This tracker reports about every 6 hours, so the area is usually larger/);
  assert.deepEqual(problems, []);
  await close();
});

test("the words of the first chart stay inside its frame, also with the answer, and the found buoy of the last step is named beside its own mark", async () => {
  const { page, problems, close } = await open("", false);
  for (const [width, height] of [[1920, 1080], [1440, 900], [1366, 768], [1280, 720], [1180, 820], [1024, 768]]) {
    await page.setViewportSize({ width, height });
    await page.reload();
    await page.waitForFunction(READY[""]);
    await page.locator("#hero-show").click();
    await page.waitForSelector("#hero-chart .found");
    const seen = await page.evaluate(() => {
      const box = what => document.querySelector(what).getBoundingClientRect(), far = (a, b) => Math.hypot(Math.max(a.left - b.right, b.left - a.right, 0), Math.max(a.top - b.bottom, b.top - a.bottom, 0));
      const name = box("#step-pay .found text"), pings = [...document.querySelectorAll("#step-pay .way circle")].at(-1).getBoundingClientRect();
      return { room: box("#hero-chart").bottom - box(".hero .title").bottom, name: document.querySelector("#step-pay .found text").textContent, own: far(name, box("#step-pay .found circle")), other: far(name, pings) };
    });
    assert.ok(seen.room > 20, `${width}x${height}: ${seen.room} px`);
    assert.equal(seen.name, "found");
    assert.ok(seen.own < seen.other, `${width} px: ${seen.own} px to its own mark, ${seen.other} px to the last ping`);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("a tap beside the open menu closes it and is no guess", async () => {
  const { page, problems, close } = await open("", true, undefined, 1200);
  await page.waitForSelector("#hero-chart .ring");
  await page.getByRole("button", { name: "Menu" }).tap();
  const { y } = await page.locator("#hero-chart").boundingBox(), menu = await page.locator("#menu").boundingBox();
  assert.ok(y + 100 < 1200 && y + 100 > menu.y + menu.height);
  await page.touchscreen.tap(200, y + 100);
  assert.equal(await page.locator("#menu").isVisible(), false);
  await page.waitForTimeout(300);
  assert.equal(await page.locator("#hero-chart .found").count(), 0);
  assert.deepEqual(problems, []);
  await close();
});

test("no label of the guessing chart is cut or lies on another one", async () => {
  for (const phone of [true, false]) {
    const { page, problems, close } = await open("", phone, async page => {                  // always the same night of the rehearsal, so that this says the same every day
      await page.route(/record\/index\.json/, route => route.fulfill({ status: 404 }));
      await page.route(/rehearsal\/index\.json/, async route => {
        const response = await route.fetch(), index = await response.json();
        await route.fulfill({ response, json: { ...index, nights: index.nights.filter(n => n.night <= "2026-11-28") } });
      });
    });
    await page.waitForSelector("#hero-chart .ring");
    const box = await page.locator("#hero-chart").boundingBox(), wrong = [];
    for (let k = 0; k < 36; k++) {
      const before = await page.getAttribute("#hero-chart .seachart", "aria-label");
      await page.evaluate(v => { Math.random = () => v; }, 0.049 * k % 1);              // every 57th buoy of the night
      if (!k) await page.locator("#hero-show").click();                                // the next buoy comes after an answer
      await page.locator("#hero-next").click();
      await page.waitForFunction(before => document.querySelector("#hero-chart .seachart").getAttribute("aria-label") !== before && !document.querySelector("#hero-chart .found"), before);
      await page.locator("#hero-hours button").nth(k % 3).click();
      const at = [box.width * (phone ? 0.15 + 0.7 * (k % 7) / 6 : 0.5 + 0.35 * (k % 7) / 6), box.height * (0.25 + 0.5 * (k % 5) / 4)];
      await page.locator("#hero-chart .seachart").click({ position: { x: at[0], y: at[1] } });
      await page.waitForSelector("#hero-chart .found");
      wrong.push(...await page.evaluate(() => {
        const svg = document.querySelector("#hero-chart .seachart"), { width } = svg.viewBox.baseVal;
        const texts = where => [...svg.querySelectorAll(where)].map(t => [t.textContent, t.getBoundingClientRect()]), names = texts(".way text, .found text, .guess text, .tints text");
        const all = [...names, ...texts(".degree, .sea-name, .scale text, .rose text")], at = svg.getBoundingClientRect();
        const over = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
        return [...names.filter(([, b]) => b.left - at.left < 13 || b.right - at.left > width - 13).map(([t]) => `${t} is cut`),
          ...names.flatMap(([t, a], i) => all.slice(i + 1).filter(([, b]) => over(a, b)).map(([u]) => `${t} lies on ${u}`))];
      }));
    }
    assert.deepEqual(wrong, [], phone ? "phone" : "desktop");
    assert.deepEqual(problems, []);
    await close();
  }
});

test("after its first finished night the live exam speaks of one night, and of a reward only once there is a subnet", async () => {
  for (const netuid of [null, 417]) {
    const { page, problems, close } = await open("champions", true, page => page.route(/record\/index\.json/, async route => {
      const response = await route.fetch(), json = await response.json();
      const scores = { [json.nights[0].night]: Object.fromEntries(json.line.map(({ key }, i) => [key, [7.5, 100 + i, 500 + i, 1200 + i]])) };          // made up
      await route.fulfill({ response, json: { ...json, netuid, scores } });
    }));
    const said = await page.locator("#lines > .line").innerText();
    assert.match(said, /One night so far, \d+ \w+\./);
    assert.equal(/The subnet itself is not open yet, .* nobody is paid\./.test(said), netuid === null, said);
    assert.equal(/The miners' reward today/.test(said), netuid !== null, said);
    assert.deepEqual(problems, []);
    await close();
  }
});

test("every circle of the champions has its whole label, on a small phone too", async () => {
  const { page, problems, close } = await open("champions", true);
  for (const width of [320, 390, 640, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    await page.reload();
    await page.waitForSelector("#lines .sizes svg");
    await page.evaluate(() => document.querySelectorAll("#lines details").forEach(d => { d.open = true; }));      // the rehearsal is folded away as soon as a live night is finished
    for (const button of await page.locator("#lines .sizes button").all()) {
      await button.click();
      const cut = await page.evaluate(() => [...document.querySelectorAll("#lines .sizes text")].filter(t => {
        const { width, height } = t.ownerSVGElement.viewBox.baseVal, b = t.getBBox();
        return b.x + b.width > width || b.y < 0 || b.y + b.height > height;
      }).map(t => t.textContent));
      assert.deepEqual(cut, [], `${width} px, ${await button.textContent()}`);
    }
  }
  assert.match(await page.textContent("#lines .sizes figcaption"), /every buoy and all three maps together/);
  assert.deepEqual(problems, []);
  await close();
});

const text = name => readFile(path.join(site, "..", name), "utf8");

test("every trick gets the answer of the rules and the published shares, and all of it fits on every screen", async () => {
  const table = (await text("docs/evidence.md")).split("## Which rule stops what").at(-1);
  const [ours, ourCrowd, good, goodCrowd] = [...table.matchAll(/^\| .* \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|$/gm)].map(([, ...shares]) => shares.map(Number));
  const tricks = {                                                                 // what the rules say, our shares, and those if every good file were paid. The files that play alone here stand in no other table
    copy: [/^Your copy saves nothing new, and only new savings are paid\. You get nothing\.$/, ours, [62.5, 37.5, 0]],
    crowd: [/^Sixty copies save no more sea than one, .* All sixty get nothing\.$/, ourCrowd, goodCrowd],
    change: [/ needs 0\.3% more sea than “Past winds”, .* You get nothing\.$/, ours, [100, 0, 0]],
    join: [/ need 0\.9% less sea than “Past winds”, .* the rules ask for 2%\. You get nothing\.$/, ours, [86.4, 13.6, 0]],
    smaller: [/ Over 14 nights your file needs 1\.9% more sea than “Five networks”, .* You get nothing\.$/, ours, [100, 0, 0]],
    better: [/^Your file gets in after five nights and earns 31\.9% of the miners' pay\. The honest files keep theirs, /, [ours[0], 31.9, 17.6], [51.3, 48.7, 0]],
  };
  const { page, problems, close } = await open("champions", true);
  await page.emulateMedia({ reducedMotion: "reduce" });                            // the bars stand still at once
  assert.equal(await page.textContent("#cheat-all"), `${good[1]}%`);
  for (const width of [320, 390, 1440]) {
    await page.setViewportSize({ width, height: 844 });
    for (const [trick, [said, ...shares]] of Object.entries(tricks)) {
      await page.locator(`#cheat label:has([value=${trick}])`).click();
      assert.match(await page.textContent("#cheat-answer"), said);
      const seen = await page.evaluate(() => {
        const box = e => e.getBoundingClientRect(), all = (css, from = document) => [...from.querySelectorAll(css)];
        return {
          names: all("#cheat ul").map(ul => ul.textContent.replace(/ [\d.]+%/g, " ")),
          shares: all("#cheat ul").map(ul => all("b", ul).map(b => parseFloat(b.textContent))),
          drawn: all("#cheat .bar").map(bar => all("i", bar).map(i => 100 * box(i).width / box(bar).width)),
          rows: all("#cheat ul").map(ul => new Set(all("li", ul).map(li => box(li).top)).size),
          cut: all("#cheat *").filter(e => box(e).left < 0 || box(e).right > innerWidth + 0.5).map(e => e.outerHTML),
          wide: document.documentElement.scrollWidth - innerWidth,
        };
      });
      assert.deepEqual(seen.names, Array(2).fill("Honest files You Burned "));
      assert.deepEqual(seen.shares, shares, trick);
      seen.drawn.flat().forEach((v, i) => assert.ok(Math.abs(v - shares.flat()[i]) < 1, `${trick}, ${width} px: a part of ${v}% stands for ${shares.flat()[i]}%`));
      assert.deepEqual([seen.rows, seen.cut, seen.wide], [[1, 1], [], 0], `${trick}, ${width} px`);
    }
  }
  assert.deepEqual(problems, []);
  await close();
});

test("a trick can be picked and a better file be built with the keyboard alone", async () => {
  const { page, problems, close } = await open("champions", false), said = () => page.textContent("#cheat-answer"), on = () => page.evaluate(() => document.activeElement.value), answers = [await said()];
  await page.locator("#to-cheat").focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  assert.equal(await on(), "copy");
  for (const trick of ["crowd", "change", "join", "smaller", "better"]) {
    assert.equal(await page.locator("#less").isVisible(), false);
    await page.keyboard.press("ArrowDown");
    assert.equal(await on(), trick);
    answers.push(await said());
  }
  assert.equal(new Set(answers).size, 6);
  assert.equal(await page.getByRole("group", { name: "What do you try?" }).getByRole("radio", { name: "Bring a better file" }).isChecked(), true);
  await page.keyboard.press("Tab");
  assert.equal(await on(), "10");
  for (const [press, less, answer] of [["ArrowRight", 11, /^Your file gets in after five nights and earns 35\.\d% /], ["Home", 0, /^With 0% it is a copy\. You get nothing\.$/], ["ArrowRight", 1, /^1% less sea is too little\. .* You get nothing\.$/],
    ["ArrowRight", 2, /^Your file gets in after five nights and earns 6\.1% /], ["End", 25, /^Your file gets in .* every share is cut alike\.$/]]) {
    await page.keyboard.press(press);
    assert.equal(await page.getByRole("slider", { name: `${less}% less sea than the best file` }).inputValue(), String(less));
    assert.match(await said(), answer);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("a better file earns on its first day what we promise to miners, or every share is cut alike", async () => {
  const miners = await text("docs/miner.md"), [less, part] = ["You need less sea by", "Part of the pool on the first day"].map(name => miners.match(new RegExp(`^\\| ${name} \\| (.*) \\|$`, "m"))[1].split(" | ").map(parseFloat));
  const { page, problems, close } = await open("champions", false);
  await page.locator("#cheat [value=better]").check();
  for (const [i, v] of less.entries()) {
    await page.locator("#less").fill(String(v));
    const said = await page.innerText("#cheat .pay"), first = Number(said.match(/ On its first day it earned ([\d.]+)%\. /)[1]);
    if (/ cut alike/.test(said)) assert.ok(first < part[i], `${v}%: ${first}`);
    else assert.equal(Math.round(first), part[i], `${v}%`);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("without our rehearsal nobody is asked to cheat, and with it a link leads there", async () => {
  for (const change of [null, line => line.filter(e => e.hotkey !== "bluff")]) {
    const { page, close } = await open("champions", true, page => page.route(/rehearsal\/index\.json/, async route => {
      if (!change) return route.fulfill({ status: 404 });
      const response = await route.fetch(), index = await response.json();
      await route.fulfill({ response, json: { ...index, line: change(index.line) } });
    }), 844, () => document.querySelector("#lines").childElementCount || document.querySelector("#live").textContent);
    assert.deepEqual([await page.locator("#cheat").isVisible(), await page.locator("#to-cheat").isVisible()], [false, false]);
    await close();
  }
  const { page, close } = await open("champions", true);
  await page.goto("about:blank");
  await page.goto(at("champions", "#cheat"));
  await page.waitForFunction(() => Math.abs(document.querySelector("#cheat").getBoundingClientRect().top) < 5);
  await close();
});

test("a link to a part of the page stays there while the parts above it fill, until the reader moves", async () => {
  for (const phone of [true, false]) {
    const { page, problems, close } = await open("champions", phone);
    for (const [name, part] of [["", "so-title"], ["champions", "cheat"], ["find", "loose"], ["nights", "log-title"]]) {
      await page.goto("about:blank");
      await page.unrouteAll({ behavior: "ignoreErrors" });
      const free = await hold(page, /last-ping-record\/index\.json/);         // everything above the part is filled from it
      await page.goto(at(name, `#${part}`));
      await page.waitForTimeout(300);
      await free();
      await page.waitForFunction(READY[name]);
      await page.waitForTimeout(500);
      const top = () => page.evaluate(part => Math.round(document.querySelector(`#${part}`).getBoundingClientRect().top), part);
      assert.ok(Math.abs(await top()) < 5 || await page.evaluate(() => innerHeight + scrollY >= document.documentElement.scrollHeight - 2), `${part}: ${await top()}`);
      if (part !== "cheat") continue;
      await page.mouse.wheel(0, 700);                                        // now the reader moves, and nothing may pull the page back
      await page.waitForFunction(part => document.querySelector(`#${part}`).getBoundingClientRect().top < -300, part);
      await page.evaluate(() => { document.querySelector("#lines").style.paddingBottom = "300px"; });
      await page.waitForTimeout(300);
      assert.ok(Math.abs(await top()) > 200);
    }
    assert.deepEqual(problems, []);
    await close();
  }
});

test("when the live record cannot be reached, every page says that it shows the rehearsal, and when nothing can, it says that too", async () => {
  const { page, problems, close } = await open("", false, page => page.route(/record\/index\.json/, route => route.fulfill({ status: 404 })));
  for (const [name, ready] of Object.entries(READY)) {
    await page.goto(at(name));
    await page.waitForFunction(ready);
    assert.equal(await page.textContent("#notice"), "The live record cannot be reached right now. What you see here is our rehearsal on past nights.", name);
  }
  await page.route(/\/index\.json/, route => route.fulfill({ status: 404 }));
  for (const name of Object.keys(READY)) {
    await page.goto(at(name));
    await page.waitForFunction(() => document.querySelector("#notice").textContent);
    await page.waitForTimeout(300);
    assert.equal(await page.textContent("#notice"), "The public record cannot be reached right now. Please try again in a minute.", name);
    assert.doesNotMatch(await page.innerText("main"), /undefined|NaN|null|Loading/, name);
  }
  assert.deepEqual(problems, []);
  await close();
});

test("the browser gives the answers of the record", async () => {
  const { page, close } = await open("find", false);
  const result = await page.evaluate(async () => {
    const [{ RECORD, HOURS, Source }, { parseTrack, toCase, toInputs }, { ask }, { middle, field }, { moveKm, km }] = await Promise.all(
      ["data", "track", "model", "area", "geo"].map(m => import(`./js/${m}.js`)));
    const source = await Source.open(RECORD), row = source.nights(n => n.world).at(-1);
    const night = await source.night(row.night), world = await source.world(row.night), sha = source.entry(night.shown).sha256;
    const off = [], ratio = [];
    for (let i = 0; i < night.count; i += Math.ceil(night.count / 120)) {
      const lines = (await night.track(i)).map(([h, e, n]) => {
        const [lat, lon] = moveKm(night.lat[i], night.lon[i], e, n);
        return `${new Date((night.start[i] + h * 3600) * 1000).toISOString()},${lat.toFixed(6)},${lon.toFixed(6)}`;
      });
      const { maps } = await ask(source, sha, toInputs(toCase(parseTrack("time,lat,lon\n" + lines.join("\n"))), [world]));
      HOURS.forEach((_, h) => {
        const theirs = night.map(i, h);
        off.push(km(middle(maps[h]), middle(theirs)) / Math.sqrt(field(theirs).areas[1]));
        ratio.push(field(maps[h]).areas[3] / field(theirs).areas[3]);
      });
    }
    const at = (a, q) => [...a].sort((x, y) => x - y)[Math.floor(q * (a.length - 1))];
    return { cases: off.length, off: [at(off, 0.5), at(off, 0.95)], ratio: [at(ratio, 0.05), at(ratio, 0.5), at(ratio, 0.95)] };
  });
  console.log("browser against record:", JSON.stringify(result));
  // rounder winds and currents may move the middle a little, but not by a real part of the area itself
  assert.ok(result.off[0] < 0.05 && result.off[1] < 0.2, JSON.stringify(result));
  assert.ok(result.ratio[0] > 0.85 && result.ratio[2] < 1.15, JSON.stringify(result));
  await close();
});

test("a tracker that still reports can be tested: the end of its track is hidden, and the marks are those of the exam", async () => {
  const { page, problems, close } = await open("find", false);
  const result = await page.evaluate(async () => {
    const [{ RECORD, HOURS, Source }, { parseTrack, toInputs }, { ask }, { middle }, { moveKm, km }, { cuts, compare }] = await Promise.all(
      ["data", "track", "model", "area", "geo", "trial"].map(m => import(`./js/${m}.js`)));
    const source = await Source.open(RECORD), rows = source.nights(n => n.world), at = n => Date.parse(n.night) / 1000, nights = rows.map(n => [n.night, at(n)]).reverse();
    const pair = rows.findLast(n => n.known[0] !== null && rows.some(m => at(m) === at(n) + 86400)), next = rows.find(m => at(m) === at(pair) + 86400);
    const [first, second, world] = await Promise.all([source.night(pair.night), source.night(next.night), source.world(pair.night)]), sha = source.entry(first.shown).sha256;
    const same = [...second.code.keys()].map(j => [first.code.indexOf(second.code[j]), j]).filter(([i, j]) => i >= 0 && first.truthAt(i, 0) && Math.abs(first.start[i] + 86400 - second.start[j]) < 60);
    const off = [], verdict = [];
    for (const [i, j] of same.filter((_, k) => k % Math.ceil(same.length / 60) === 0)) {
      const lines = (await second.track(j)).map(([h, e, n]) => [second.start[j] + h * 3600, ...moveKm(second.lat[j], second.lon[j], e, n)]);
      const [part] = cuts(parseTrack("time,lat,lon\n" + lines.map(([t, ...p]) => `${new Date(t * 1000).toISOString()},${p.map(v => v.toFixed(6))}`).join("\n")), nights);
      if (!part || part.night !== pair.night) continue;                                  // one that was too short or lay still
      const mine = compare(part, (await ask(source, sha, toInputs(part.known, [world]))).maps), theirs = first.map(i, 0);
      off.push(Math.abs(mine.miss - km(middle(theirs), first.truthAt(i, 0))) + Math.abs(mine.stayed - Math.hypot(...first.truthAt(i, 0))));
      verdict.push(mine.inside === first.swept[0][i] <= first.area90[0][i]);
    }
    off.sort((a, b) => a - b);
    return { cases: off.length, typical: off[off.length >> 1], most: off[Math.floor(off.length * 0.95)], same: verdict.filter(Boolean).length / verdict.length };
  });
  console.log("track with a hidden day against record:", JSON.stringify(result));
  assert.ok(result.cases >= 20 && result.typical < 0.6 && result.most < 4 && result.same >= 0.95, JSON.stringify(result));
  assert.deepEqual(problems, []);
  await close();
});

for (const phone of [false, true]) test(`${phone ? "phone" : "desktop"}: one button hides the last day, shows where the tracker was, and leads back`, async () => {
  const { page, problems, close } = await open("find", phone), press = id => page.locator(id)[phone ? "tap" : "click"]();
  await press("#example");
  await answered(page);
  const said = await page.textContent("#tool-text"), place = await page.textContent("#facts dd");
  assert.equal(await page.textContent("#test"), "Test it: hide the last day of this track");
  await press("#test");
  await page.waitForFunction(() => /^The last \d+ hours of this track are hidden/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
  assert.match(await page.textContent("#tool-text"), / Really it was [\d.]+ km from the middle of the map, (in|out)side the 90% area\.$/);
  assert.equal(await page.locator("#tool-chart .found").count(), 1);
  assert.match(await page.textContent("#elapsed-label"), /^Example, a real buoy: 2[1-7] hours after the last ping that the file saw, /);
  const rows = await page.locator("#tested-rows tr").allTextContents();
  assert.ok(rows.length >= 1 && rows.every(r => /^\d+ hours hidden([\d.]+ km){3}(yes|no)$/.test(r)), rows.join("|"));
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "wider than the screen");
  await press("#test");
  assert.equal(await page.textContent("#tool-text"), said);
  assert.equal(await page.textContent("#facts dd"), place);
  assert.equal(await page.locator("#tool-chart .found").count(), 0);
  assert.equal(await page.locator("#tested").isVisible(), false);
  await press("#test");                                                       // and once more, and then another track in the middle of it
  await page.waitForSelector("#tested-rows tr");
  await page.setInputFiles("#file", { name: "short.csv", mimeType: "text/csv", buffer: Buffer.from((await drifting(page, 40, -30, 0.01, 0.01)).buffer.toString().split("\n").filter((_, k) => !k || k > 20).join("\n")) });
  await answered(page);
  assert.equal(await page.locator("#tested").isVisible(), false, "old marks");
  assert.equal(await page.locator("#test").isVisible(), false, "40 hours of track are too short to hide a day");
  if (await page.locator("#loose-list button").count()) {
    await press("#loose-list button >> nth=0");
    await page.waitForFunction(() => /^Buoy /.test(document.querySelector("#tool-text").textContent));
    assert.equal(await page.locator("#test").isVisible(), false, "the record marks its own maps");
  }
  assert.deepEqual(problems, []);
  await close();
});

test("land is left out of the search area", async () => {
  const { page, problems, close } = await open("find", false);
  const areas = await page.evaluate(async () => {
    const [{ field, atSea }, { onLand }] = await Promise.all(["area", "seachart"].map(m => import(`./js/${m}.js`)));
    const f = field([[1, 0, 0, 10, 10, 0]]), box = (a, b) => new Path2D(`M${a} -9999H${b}V9999H${a}Z`);
    return [f, atSea(f, onLand(box(0, 9999), f)), atSea(f, onLand(box(-9999, 9999), f))].map(v => v.areas);
  });
  const [whole, half, all] = areas;                           // land east of the last ping: the same rings, half of the water
  half.forEach((v, k) => assert.ok(Math.abs(v / whole[k] - 0.5) < 0.02, `${v} ${whole[k]}`));
  assert.deepEqual(all, whole);                               // nothing but land: then the simplified coast is wrong, not the object

  await page.setInputFiles("#file", await drifting(page, 34.08, 138.26, 0.008, 0.001));                    // towards the coast of Japan
  await answered(page);
  await page.locator("#elapsed").fill("72");
  const order = await page.evaluate(() => document.querySelector("#tool-chart .tints").compareDocumentPosition(document.querySelector("#tool-chart .land")));
  assert.ok(order & 4, "the land must be drawn over the search area");
  assert.deepEqual(problems, []);
  await close();
});

test("every chart has the coast of its own place, all over the world", async () => {
  const { page, problems, close } = await open("find", false);
  const wrong = await page.evaluate(async () => {
    const { coastline, loadLand } = await import("./js/seachart.js"), land = await loadLand("data/land-50m.json"), g = document.createElement("canvas").getContext("2d");
    const places = {                                                   // the place, a point on land, a point at sea
      Lisbon: [[38.7, -9.2], [39.2, -8.7], [38.7, -10]], Porto: [[41.15, -8.7], [41.2, -8], [41.1, -9.4]], Brest: [[48.4, -4.6], [48.2, -3.5], [48.4, -5.7]],
      Casablanca: [[33.7, -7.7], [33.2, -7.4], [34, -8.2]], Dakar: [[14.7, -17.6], [14.8, -16.5], [14.7, -18.3]], Accra: [[5.5, -0.2], [6.1, -0.3], [4.9, -0.2]],
      Malaga: [[36.6, -4.4], [37.1, -4.5], [36.2, -4.4]], Barcelona: [[41.3, 2.3], [41.7, 1.7], [41.1, 3]], Lagos: [[6.3, 3.4], [7, 3.4], [5.7, 3.4]],
      "Chukotka, east of the date line": [[66, -169], [66.3, -172], [67.5, -170]], "Chukotka, west of the date line": [[69.9, 179.5], [68.5, 179], [70.4, -179.5]],
      "Chukotka, seen across the date line": [[69.8, 179.9], [67.5, -179], [70.3, 179]], "Fiji, west": [[-18.2, 178.6], [-17.8, 178], [-18.9, 178.6]],
      "Fiji, at the date line": [[-16.5, -179.8], [-16.6, 179.2], [-16.2, -179.2]], Sydney: [[-33.9, 151.4], [-33.8, 150.6], [-34, 152.2]],
      "New York": [[40.4, -73.8], [41, -74.6], [40, -73]], "San Francisco": [[37.8, -122.7], [37.7, -121.5], [37.7, -123.4]], "Cape Town": [[-33.9, 18.3], [-33.7, 19.1], [-34, 17.6]],
      Honolulu: [[21.2, -157.9], [21.5, -158], [20.9, -158.6]], Tokyo: [[35, 140], [35.9, 139.5], [34.6, 141]], Reykjavik: [[64.2, -22.3], [64.4, -20.5], [63.8, -24]],
      "Antarctica, west of the date line": [[-70, 179.9], [-73, 165], [-68, 176]], "Antarctica, across the date line": [[-76, 179.9], [-77.5, -156], [-73, -179]],
      "Antarctica, south of Africa": [[-69, 0], [-73, 1], [-67, -1]] };
    return Object.entries(places).flatMap(([name, [[lat, lon], ...points]]) => {
      const coast = new Path2D(coastline(land, lat, lon));
      return points.flatMap(([a, b], sea) => g.isPointInPath(coast, ((b - lon + 540) % 360 - 180) * 111.195 * Math.cos(lat * Math.PI / 180), (lat - a) * 111.195) === !sea ? [] : [`${name}: ${sea ? "land at sea" : "sea on land"}`]);
    });
  });
  assert.deepEqual(wrong, []);

  assert.deepEqual(problems, []);
  await close();
});

test("off Casablanca the land is on the chart, and nobody is sent there", async () => {
  const { page, problems, close } = await open("find", false);
  const ask = async track => {
    await page.evaluate(() => { document.querySelector("#tool-text").textContent = ""; });
    await page.setInputFiles("#file", track);
    await answered(page);
    await page.locator("#elapsed").fill("72");
    return page.evaluate(async () => {
      const [{ coastline, loadLand }, d] = [await import("./js/seachart.js"), document.querySelector("#facts dd").textContent], land = await loadLand("data/land-50m.json");
      const [lat, lon] = [...d.matchAll(/(\d+)°([\d.]+)′([NSEW])/g)].map(([, a, b, c]) => (+a + b / 60) * (/[SW]/.test(c) ? -1 : 1));
      const g = document.createElement("canvas").getContext("2d"), coast = new Path2D(coastline(land, lat, lon));
      const ashore = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]].every(p => g.isPointInPath(coast, ...p));          // the first water beside the coast is no more exact than a cell of the map
      return { ashore, facts: document.querySelector("#facts").textContent, said: document.querySelector("#tool-text").textContent };
    });
  };
  const along = await ask(await drifting(page, 33.9, -8, -0.004, -0.006)), in_ = await ask(await drifting(page, 33.73, -7.76, -0.003, 0.004));
  for (const one of [along, in_]) {
    assert.equal(one.ashore, false, one.facts);
    assert.doesNotMatch(one.said, /on land/);
  }
  assert.match(in_.facts, /km² of water.*Or ashore\d+% of the map lies on land/);
  const wrong = await ask(await drifting(page, 33.2, -7.4, -0.003, 0.004));            // by this coarse coast the thing is 40 km inland: then the coast is wrong, not the thing
  assert.match(wrong.said, /By our simplified coastline the last ping lies on land/);
  assert.doesNotMatch(wrong.facts, /of water|ashore/);
  assert.equal(await page.locator("#tool-chart .tint").count(), 4);
  assert.deepEqual(problems, []);
  await close();
});

test("the open model of the story can really be downloaded", async () => {
  const { page, close } = await open("how", false), link = await page.locator("#best-file").getAttribute("href");
  const [status, size] = await page.evaluate(async url => { const r = await fetch(url); return [r.status, (await r.arrayBuffer()).byteLength]; }, link);
  assert.equal(status, 200, link);
  assert.ok(size > 1e5 && size <= 3 * 2 ** 20, `${size}`);
  await close();
});

test("on a small phone a track of one's own brings the chart into view, and nothing old stays there", async () => {
  const { page, problems, close } = await open("find", true, undefined, 664);
  const seen = id => page.waitForFunction(id => { const { top, bottom } = document.querySelector(id).getBoundingClientRect(); return top >= 0 && bottom <= innerHeight + 1; }, id, { timeout: 5000 });
  const nothing = async () => {
    assert.equal(await page.locator("#tool-out").isVisible(), false, "old numbers");
    assert.equal(await page.locator("#tool-chart .tint").count(), 0, "an old chart");
  };
  await page.waitForSelector("#tool-chart .tint");
  const free = await hold(page, "**/world.bin");
  await page.locator("#example").tap();
  await page.waitForFunction(() => document.querySelector("#tool-text").textContent.startsWith("Fetching the winds"));
  await nothing();
  await seen("#tool-text");
  await seen("#tool-chart");
  await free();
  await answered(page);
  await seen("#tool-chart");
  await seen("#tool-text");
  assert.equal(await page.locator("#tool-chart .tint").count(), 4);
  assert.equal(await page.locator("#tool-out").isVisible(), true);
  await page.evaluate(() => document.querySelector("#silent").scrollIntoView({ behavior: "instant" }));
  await page.setInputFiles("#file", { name: "a.csv", mimeType: "text/csv", buffer: Buffer.from("time,lat,lon\nyesterday,40,-30\ntoday,41,-30") });
  await page.waitForFunction(() => document.querySelector("#tool-text.bad"));
  await nothing();
  await seen("#tool-text");
  await page.setInputFiles("#file", await drifting(page, 40, -30, 0.01, 0.01));
  await answered(page);
  await seen("#tool-chart");
  assert.equal(await page.locator("#tool-chart .tint").count(), 4);
  assert.deepEqual(problems, []);
  await close();
});

test("a wrong file gets a clear sentence", async () => {
  const { page, problems, close } = await open("find", false);
  const give = async (name, text) => {
    await page.locator("#file").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(text) });
    await page.waitForFunction(() => document.querySelector("#tool-text.bad"));
    return page.textContent("#tool-text");
  };
  const hours = (n, step, move) => Array.from({ length: n }, (_, k) => `2026-12-${String(20 + Math.floor(k * step / 24)).padStart(2, "0")} ${String(Math.floor(k * step % 24)).padStart(2, "0")}:00,40,${(-30 + k * move).toFixed(3)}`).join("\n");
  assert.match(await give("a.csv", ""), /empty/);
  assert.match(await give("b.csv", "hello,world,foo\n1,2,3"), /^I cannot read these lines\. .* If your table has more columns, name them in the first line: time, latitude, longitude\.$/);
  assert.match(await give("c.csv", "time,lat,lon\nyesterday,40,-30\ntoday,41,-30"), /not clear/);
  assert.match(await give("d.csv", "time,lat,lon\n" + hours(10, 1, 0.02)), /at least one day/);
  assert.match(await give("h.csv", "date,lat,lon\n" + hours(60, 1, 0.02).replace(/ \d\d:00/g, "")), /have no hour/);
  assert.match(await give("d.csv", "date,lat,lon\n2026-12-20,1,1\n2026-12-21,1.1,1.1\n2026-12-22,1.2,1.2\n2026-12-23,1.3,1.3"), /have no hour/);      // one line a day: up to a day wrong
  assert.match(await give("i.csv", "time,lat,lon\n" + hours(60, 1, 0.18)), /faster than anything drifts/);
  assert.match(await give("e.csv", "time,lat,lon\n" + hours(60, 1, 0)), /hardly moves/);
  assert.match(await give("f.csv", "time,lat,lon\n2020-01-01 00:00,40,-30\n2020-01-01 12:00,40,-30.1\n2020-01-02 00:00,40,-30.2\n2020-01-02 12:00,40,-30.3"), /too old/);
  assert.match(await give("g.gpx", "<gpx><trk></trk></gpx>"), /no points/);
  assert.match(await give("j.csv", "time,lat,lon\n" + hours(60, 1, 0.02).replaceAll("2026-", "2036-")), /^This track ends in the future\. Please check the dates/);
  assert.match(await give("k.csv", "time,lat,lon\n" + hours(60, 1, 0.02).replaceAll(",40,", ",N 40 6.9,")), /^Line 2 has no position that I can read\. Write latitude and longitude as decimal numbers, like 44\.115 and -67\.472\.$/);
  assert.match(await give("l.csv", "time,lat,lon\n" + hours(60, 1, 0.8)), /faster than anything drifts\. Was it on board a ship\?/);          // every step looks like a wrong position, and all of them are thrown away
  await page.clock.setFixedTime(new Date("2036-12-23T00:00:00Z"));                                                                           // as if the server had written nothing for years
  assert.match(await give("m.csv", "time,lat,lon\n" + hours(60, 1, 0.02).replaceAll("2026-", "2036-")), /^The newest wind and current maps are from \d+ \w+, and this track ends later\. Try again after 07:00 UTC, when the next maps are in\.$/);
  assert.deepEqual(problems, []);
  await close();
});

test("a place far from every sea is not answered with a map, and one lost on the coast is", async () => {
  const { page, problems, close } = await open("find", false);
  await page.setInputFiles("#file", await drifting(page, 48.2, 16.4, 0.004, 0.006));                                                          // Vienna
  await answered(page);
  assert.match(await page.textContent("#tool-text.bad"), /^By our coastline this last position lies more than 50 km from the sea\. Are latitude and longitude in the right order\?$/);
  assert.equal(await page.locator("#tool-out").isVisible(), false);
  assert.deepEqual(problems, []);
  await close();
});

test("lines that are pasted are read like a file, and lines that are typed as soon as the field is left", async () => {
  const { page, problems, close } = await open("find", true);
  const track = (await drifting(page, 40, -30, 0.01, 0.01)).buffer.toString(), field = page.locator("#paste");
  await page.locator("#example").tap();                                      // a last ping that is certainly another one
  await answered(page);
  await field.tap();
  await page.evaluate(text => { document.querySelector("#tool-text").textContent = ""; document.execCommand("insertText", false, text); }, "nonsense");
  assert.deepEqual([await page.textContent("#tool-text"), await page.locator("#tool-out").isVisible(), await page.locator("#tool-chart .tint").count()], ["When all lines are in, click beside the box.", false, 0]);          // nobody is told off while typing, and no old answer stays
  await page.locator("h1").first().evaluate(() => document.activeElement.blur());
  await page.waitForFunction(() => document.querySelector("#tool-text.bad"));
  await field.fill("");
  await field.evaluate((e, text) => { e.value = text; e.dispatchEvent(new InputEvent("input", { inputType: "insertFromPaste", bubbles: true })); }, track);
  await page.waitForFunction(() => / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
  assert.match(await page.textContent("#elapsed-label"), /^Your track: /);
  assert.match(await page.textContent("#facts"), /^Look here first(39°5\d|40°0\d)\.\d′N (29°5\d|30°0\d)\.\d′W/);
  assert.equal(await page.locator("#tool-chart .tint").count(), 4);
  assert.deepEqual(problems, []);
  await close();
});

test("a table is read the way people write it", async () => {
  const { page, problems, close } = await open("find", false);
  const seen = await page.evaluate(async () => {
    const { parseTrack, toCase } = await import("./js/track.js"), { cutAtDateLine } = await import("./js/geo.js"), { km2 } = await import("./js/area.js");
    const two = k => String(k).padStart(2, "0"), day = k => `2026-12-${20 + Math.floor(k / 24)}`, hour = k => `${two(k % 24)}:00`;
    const table = (head, row, step = 1) => [head, ...Array.from({ length: Math.floor(72 / step) + 1 }, (_, k) => row(k * step))].join("\n");
    const line = table("time,lat,lon", k => `${day(k)} ${hour(k)},40,${(-30 + k * 0.01).toFixed(3)}`);
    const cases = {
      line, columns: table("Date;Time;Latitude;Longitude", k => `${day(k)};${hour(k)};40,0;${(-30 + k * 0.01).toFixed(3).replace(".", ",")}`),
      stamp: table("date,time,lat,lon", k => `${day(k)},${Date.parse(`${day(k)}T${hour(k)}:00Z`) / 1000},40,${(-30 + k * 0.01).toFixed(3)}`),
      daily: table("time,lat,lon", k => `${day(k)} ${two(k % 24)}:0${k % 7},40,${(-30 + k * 0.01).toFixed(3)}`, 24),
      odd: table("time,lat,lon", k => `${day(k)} ${hour(k)},40,${(-30 + k * 0.01).toFixed(3)}`, 7),
      quoted: table("time,lat,lon", k => `${day(k)} ${hour(k)},"40,0","${(-30 + k * 0.01).toFixed(3).replace(".", ",")}"`),
      dotted: table("Date;Time;Lat;Lon", k => `${20 + Math.floor(k / 24)}.12.2026;${hour(k)};40,0;${(-30 + k * 0.01).toFixed(3).replace(".", ",")}`),
      noaa: table("platform_code,time,latitude,longitude\n,UTC,degrees_north,degrees_east", k => `4401,${day(k)}T${hour(k)}:00Z,40,${(-30 + k * 0.01).toFixed(3)}`) };
    const read = Object.fromEntries(Object.entries(cases).map(([k, v]) => { const c = toCase(parseTrack(v)); return [k, [new Date(c.time * 1000).toISOString(), c.every, c.ok.flatMap((v, h) => v ? [h] : []), c.track[24].map(v => Math.round(v))]]; }));
    return { read, areas: [96, 104, 1996, 12340, 99600].map(km2),
      cut: cutAtDateLine([[[179, 0], [182, 0], [182, 1], [179, 1], [179, 0]]]), whole: cutAtDateLine([[[1, 0], [2, 0], [2, 1], [1, 0]]]).length };
  });
  const { line, daily, odd, ...same } = seen.read;
  for (const [name, got] of Object.entries(same)) assert.deepEqual(got, line, name);
  assert.deepEqual(line, ["2026-12-23T00:00:00.000Z", 1, Array.from({ length: 73 }, (_, k) => k), [-20, 0]]);
  assert.deepEqual(daily.slice(2, 3), [[0, 24, 48, 72]]);
  assert.ok(Math.abs(daily[1] - 24) < 0.1);
  assert.deepEqual(odd.slice(1, 3), [7, [0, 7, 14, 21, 28, 35, 42, 49, 56, 63, 70]]);
  assert.deepEqual(seen.areas, ["96", "105", "2,000", "12,000", "100,000"]);
  assert.deepEqual(seen.cut, [[[[179, 0], [180, 0], [180, 1], [179, 1], [179, 0]]], [[[-180, 0], [-178, 0], [-178, 1], [-180, 1], [-180, 0]]]]);
  assert.equal(seen.whole, 1);
  assert.deepEqual(problems, []);
  await close();
});

test("the browser asks a public node what stands on the chain, and says so when none answers", async t => {
  const { page, problems, close } = await open("check", false);
  const live = await page.evaluate(async () => { const { RECORD, Source } = await import("./js/data.js"); return (await Source.open(RECORD)).index; });
  if (!live.last_payment) { assert.equal(await page.locator("#chain-run").isHidden(), true); await close(); return t.skip("this record has paid nobody yet"); }
  const nodes = url => NODES[live.network].includes(url.origin), ask = async () => {
    await page.locator("#chain-run").click();
    await page.waitForSelector("#chain-out .good[role=status], #chain-out .bad[role=status]");
    return page.textContent("#chain-out [role=status]");
  };
  const answer = change => page.route(nodes, r => r.fulfill({ json: reply(chainOf(live, change), r.request().postDataJSON()) }));
  await answer({});
  assert.match(await ask(), /^Your browser asked test\.finney\.opentensor\.ai, a public node of the Bittensor testnet, which stands at block [\d,]+\. The record says what the chain says\.$/);
  assert.deepEqual(await page.locator("#chain-out td.n").allTextContents(), ["the same", "the same"]);
  assert.deepEqual(await page.locator("#chain-out td.n").evaluateAll(all => all.map(td => td.dataset.name)), ["The record says", "The record says"]);                   // a phone has no room for the head of the table
  const link = await page.locator("#chain-out a").first().getAttribute("href");
  assert.ok(link.endsWith(`#/explorer/query/${live.last_payment.extrinsic.split("-")[0]}`), link);
  await page.unroute(nodes);
  await answer({ [key("Weights", live.netuid, 0)]: weights([[0, 1], [7, 65534]]) });
  assert.match(await ask(), /Something in the record is not what the chain says\.$/);
  assert.deepEqual(await page.locator("#chain-out td.n").allTextContents(), ["something else", "the same"]);
  assert.match(await page.textContent("#chain-out .bad td"), /100% to number 7, a miner/);
  assert.deepEqual(problems, []);
  await page.unroute(nodes);
  await page.route(nodes, r => r.abort());
  assert.equal(await ask(), "This did not work here: no public node of the network answers right now.");
  assert.equal(await page.locator("#chain-run").isEnabled(), true);
  await close();
});
test("the browser works out who gets in, and notices a verdict that does not follow from the scores", async () => {
  const { page, problems, close } = await open("check", false);
  const found = await page.evaluate(async () => {
    const { recount } = await import("./js/check.js"), { shares } = await import("./js/pay.js"), { Source, RECORD } = await import("./js/data.js");
    const { index } = await Source.open(RECORD + "rehearsal/");
    const lie = change => {                                                         // the payments fit the lie, as in the record of a validator that wants to be believed
      const line = index.line.map(e => ({ ...e })), first = status => line.find(e => e.status === status);
      change(first);
      const paid = shares({ ...index, line });
      return recount({ ...index, line: line.map(e => ({ ...e, share: paid[e.key] ?? 0 })) });
    };
    return {
      truth: recount(index),
      friend: lie(first => { const e = first("waiting"); Object.assign(e, { status: "champion", days: e.days.slice(0, 5) }); }),
      rival: lie(first => { first("champion").status = "waiting"; }),
      later: lie(first => { const e = first("champion"); e.days = [...e.days.slice(1), e.days.at(-1)]; }),
      better: lie(first => { first("champion").ratio -= 0.05; }),
      unpaid: recount({ ...index, line: index.line.map(e => ({ ...e, share: 0 })) }),
    };
  });
  assert.deepEqual(found.truth, { entry: true, fair: true });
  for (const lie of ["friend", "rival", "later", "better"]) assert.equal(found[lie].entry, false, lie);
  assert.deepEqual(found.unpaid, { entry: true, fair: false });
  assert.deepEqual(problems, []);
  await close();
});

test("the browser recomputes a whole night and notices a changed score", { skip: online }, async () => {
  const { page, problems, close } = await open("check", false), missing = [];
  page.on("response", r => r.status() >= 400 && missing.push(r.url()));
  const [closed, why, live] = await page.evaluate(async () => {
    const { CLOSED, WHY_CLOSED, RECORD, Source } = await import("./js/data.js");
    return [CLOSED, WHY_CLOSED, (await Source.open(RECORD))?.nights(n => n.known.every(k => k !== null)).length > 0];         // then the button takes a live night, which this file never answered
  });
  await assert.rejects(readFile(path.join(record, "rehearsal/files", `${closed}.onnx`)), "this file is public now, so the page must not call it closed any more");
  await page.goto(at("champions"));
  await page.waitForFunction(READY.champions);
  assert.equal((await page.textContent("#lines")).split(why).length, 2);
  await page.goto(at("check"));
  await page.waitForFunction(READY.check);
  await page.locator("#check-run").click();
  await page.waitForSelector("#check-out .good, #check-out .bad[role=status]", { timeout: 170000 });
  assert.match((await page.textContent("#check-out p")).replace("“Currents around” did not run, because it is not public yet: only its published answers were scored again. ", live ? "“Currents around”?" : ""),
    /^[\d,]+ questions, \d+ files, [\d,]+ maps in \d+ seconds on this device\. Questions, answers and scores are the published ones\. The pay rule, run here over all finished nights, lets in the same files and pays the same shares\.$/);
  assert.ok(await page.locator("#check-out tbody tr").count() >= 3);
  assert.equal(await page.locator("#check-out tr.bad").count(), 0);
  assert.equal(await page.locator("#check-out td.n:not([data-name])").count(), 0);
  assert.equal((await page.textContent("#check-out table")).split(why).length, live ? 1 : 2);
  assert.match(await page.textContent("#check-out"), /[Ll]ower/);
  assert.deepEqual(missing, []);
  const [key] = await page.evaluate(async () => {
    const { check } = await import("./js/check.js"), { Source, RECORD } = await import("./js/data.js");
    window.lie = null;
    const real = window.fetch, source = await Source.open(RECORD + "rehearsal/"), key = source.index.line.find(e => e.base).key;
    const night = source.nights(n => n.known.every(k => k !== null)).at(-1).night;
    source.index.line = source.index.line.filter(e => e.key === key);
    window.fetch = async url => {
      const r = await real(url);
      if (!String(url).endsWith("scores.json")) return r;
      const s = await r.json();
      s[key].score += 0.01;
      return new Response(JSON.stringify(s));
    };
    const out = await check(source, night, () => {});
    window.fetch = real;
    source.index.scores[night][key][0] += 0.01;                                    // the number from which the page works out the shares
    const other = await check(source, night, () => {});
    return [[out, other].every(o => o.right === false && o.sealed && !o.rows[0].right && o.rows[0].same) ? "noticed" : JSON.stringify([out, other])];
  });
  assert.equal(key, "noticed");
  assert.deepEqual(problems, []);
  await close();
});

test("the browser does not judge a night or a payment that names other rules, and nothing sounds like a good result", { skip: online }, async () => {
  const asked = [], other = page => page.route("**/night.json", async route => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), rules: 2 } });
  });
  const { page, close } = await open("check", false, other);
  page.on("request", r => asked.push(r.url().split("/").at(-1)));
  await page.locator("#check-run").click();
  await page.waitForSelector("#check-out .bad[role=status]");
  const newer = what => `${what} was made with version 2 of the rules, and this page knows version 1. `
    + "Please load the page again. If that changes nothing, there is no version 2, and nobody can check this record.";
  const none = what => `${what} names a version of the rules that does not exist, so nobody can check this record.`;
  assert.equal(await page.textContent("#check-out .bad"), "This did not work here: " + newer("This night"));
  assert.deepEqual(asked, ["night.json"]);                                          // nothing else is downloaded for that
  assert.equal(await page.locator("#check-run").isEnabled(), true);
  await page.unroute("**/night.json");
  const say = (night, paid) => page.evaluate(async ([night, paid]) => {
    const { check } = await import("./js/check.js"), { Source, RECORD } = await import("./js/data.js"), real = window.fetch;
    const source = await Source.open(RECORD + "rehearsal/"), last = source.nights(n => n.known.every(k => k !== null)).at(-1).night;
    if (paid) source.index.last_payment = { ...source.index.last_payment, ...paid };
    window.fetch = async url => {
      const r = await real(url);
      return night && String(url).endsWith("night.json") ? new Response(JSON.stringify({ ...await r.json(), ...night })) : r;
    };
    try { return (await check(source, last, () => {})).right; } catch (e) { return e.message; } finally { window.fetch = real; }
  }, [night, paid]);
  for (const rules of [0, -1, 1.5, null, true, "1", "1 of the rules. All is right", [1], 1e300])
    assert.equal(await say({ rules }), none("This night"));
  assert.equal(await say(null, { rules: 2 }), newer("The newest payment"));
  assert.equal(await say(null, { rules: "2" }), none("The newest payment"));
  assert.equal(await say({ rules: 1 }, { rules: 1 }), true);                          // and what the validator writes now is checked as before
  await close();
});
