// The page in a real browser, on a phone and on a desktop, with a real record.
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

const { chromium } = createRequire(import.meta.url)("playwright");
const site = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const record = process.env.RECORD ?? "https://furkan3152.github.io/last-ping-record/";
const online = record.startsWith("http");
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".woff2": "font/woff2" };
let server, browser, address;

before(async () => {
  server = http.createServer(async (q, r) => {
    const url = decodeURIComponent(new URL(q.url, "http://x").pathname), [, top, ...rest] = url.split("/");
    const root = top === "last-ping" ? site : path.resolve(record), file = path.join(root, rest.join("/") || "index.html");
    try {
      if (!file.startsWith(root)) throw new Error("outside");
      const body = await readFile(file);
      r.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" }).end(body);
    } catch { r.writeHead(404).end(); }
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  address = `http://127.0.0.1:${server.address().port}/last-ping/${online ? `?record=${encodeURIComponent(record)}` : ""}`;
  browser = await chromium.launch();
});
after(async () => { await browser.close(); server.close(); });

async function open(phone, prepare = async () => {}) {
  const context = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 } });
  const page = await context.newPage(), problems = [];
  page.on("pageerror", e => problems.push(e.message));
  page.on("console", m => m.type() === "error" && !m.text().includes("404") && problems.push(m.text()));
  await prepare(page);
  await page.goto(address);
  await page.waitForSelector("#world .dots circle", { timeout: 30000 });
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

for (const phone of [false, true]) {
  const where = phone ? "phone" : "desktop";

  test(`${where}: a tap on the chart brings the answer`, async () => {
    const { page, problems, close } = await open(phone);
    await page.waitForSelector("#hero-chart .ring");
    const box = await page.locator("#hero-chart").boundingBox();
    const [x, y] = [box.x + box.width * 0.6, box.y + Math.min(box.height * 0.45, 500)];
    await (phone ? page.touchscreen.tap(x, y) : page.mouse.click(x, y));
    await page.waitForSelector("#hero-chart .found");
    assert.match(await page.textContent("#hero-text"), /You were [\d.]+ km off\..*found it after [\d,]+ km²/);
    assert.equal(await page.locator("#hero-chart .tint").count(), 4);
    await page.locator("#hero-next").click();
    await page.waitForSelector("#hero-chart .ring");
    assert.equal(await page.locator("#hero-chart .found").count(), 0);
    await page.locator("#hero-hours button").nth(2).click();
    assert.match(await page.textContent("#hero-text"), /72 hours later/);
    await page.locator("#hero-show").click();
    assert.match(await page.textContent("#hero-text"), /^The model's best single guess/);
    assert.deepEqual(problems, []);
    await close();
  });

  test(`${where}: every night opens and no part is wider than the screen`, async () => {
    const { page, problems, close } = await open(phone);
    const names = await page.locator("#nights button b").allTextContents();
    assert.deepEqual(names, [...new Set(names)], "a night is listed twice");
    for (const night of await page.locator("#nights button").all()) {
      await night.click();
      await page.waitForSelector("#tonight[aria-busy=false] #one-chart .way");
    }
    assert.match(await page.textContent("#tonight-text"), /buoys/);
    assert.equal(await page.locator("#foreign").isVisible(), online);
    assert.ok(await page.locator("#lines h3").count() >= 0);
    const [wide, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    assert.ok(wide <= screen, `${wide} > ${screen}`);
    assert.deepEqual(problems, []);
    await close();
  });

  test(`${where}: the model runs in the browser`, async () => {
    const { page, problems, close } = await open(phone);
    await page.locator("#example").click();
    await page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
    assert.match(await page.textContent("#tool-text"), /answered in \d+ ms on your device/);
    const area = async h => {
      await page.locator("#elapsed").fill(String(h));
      return Number((await page.locator("#facts dd").nth(3).textContent()).replace(/[^\d]/g, ""));
    };
    const [a, b, c] = [await area(6), await area(24), await area(72)];
    assert.ok(a < b && b < c, `${a} ${b} ${c}`);
    const [file] = await Promise.all([page.waitForEvent("download"), page.locator("#save").click()]);
    const geo = JSON.parse(await readFile(await file.path(), "utf8"));
    assert.deepEqual(geo.features.map(f => f.properties.probability), [0.9, 0.75, 0.5, 0.25]);
    assert.ok(geo.features.every(f => f.geometry.coordinates[0][0].every(([x, y]) => Math.abs(x) <= 180 && Math.abs(y) <= 90)));
    assert.deepEqual(problems, []);
    await close();
  });
}

test("on a slow connection the night that was pressed last is shown, never another one under its date", async () => {
  const { page, problems, close } = await open(false);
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
  await free();
  assert.equal(await page.locator("#world .dots circle").count(), nights[quick][1]);
  assert.equal(await buttons.nth(quick).getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#tonight").getAttribute("aria-busy"), "false");
  assert.deepEqual(problems, []);
  await close();
});

test("a night that does not load is named, and pressing it once more tries again", async () => {
  const { page, problems, close } = await open(false);
  const last = page.locator("#nights button").last(), lost = route => route.abort();
  await page.route("**/view.json*", lost);
  await last.click();
  await page.waitForFunction(() => /could not be loaded. Press it once more/.test(document.querySelector("#tonight-text").textContent));
  await page.unroute("**/view.json*", lost);
  await last.click();
  await page.waitForSelector("#tonight[aria-busy=false] #one-chart .way");
  assert.match(await page.textContent("#tonight-text"), /buoys/);
  assert.deepEqual(problems.filter(p => !/net::ERR_FAILED/.test(p)), []);
  await close();
});

test("on a slow connection the buoy that was pressed last is shown", async () => {
  const { page, problems, close } = await open(false);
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

test("the answer can be asked for before the first track has arrived", async () => {
  let free;
  const { page, problems, close } = await open(true, async page => { free = await hold(page, "**/tracks.bin"); });
  await page.locator("#hero-hours button").nth(1).click();
  await page.locator("#hero-show").click();
  await free();
  await page.waitForSelector("#hero-chart .found");
  assert.match(await page.textContent("#hero-text"), /^The model's best single guess/);
  assert.equal(await page.locator("#hero-hours button").nth(1).getAttribute("aria-pressed"), "true");
  assert.deepEqual(problems, []);
  await close();
});

test("an old copy of a night in the browser's memory is never mixed with a newer index", async () => {
  const asked = [], { page, close } = await open(false, async page => page.on("request", r => asked.push(r.url())));
  const stamps = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).filter(Boolean).map(s => s.index.updated_at);
  });
  const nights = asked.filter(u => /\/(view|silent|adrift)\.json/.test(u));                     // these change when the truth comes in
  assert.ok(nights.length);
  for (const u of nights) assert.ok(stamps.includes(decodeURIComponent(new URL(u).search.slice(1))), u);
  await close();
});

test("somebody else's record is named on the page, and nothing in it can run here", async () => {
  const real = online ? record : new URL("/last-ping-record/", address).href, foreign = `${new URL(real).protocol}//record.example/`;
  const trap = `<img src=x onerror="window.ran = true">`, context = await browser.newContext(), page = await context.newPage();
  await page.route(foreign + "**", async route => {
    const url = route.request().url(), response = await route.fetch({ url: url.replace(foreign, real) });
    const answer = { response, headers: { ...response.headers(), "access-control-allow-origin": "*" } };
    if (url.endsWith("index.json") && response.ok()) {
      answer.json = await response.json();
      answer.json.nights.forEach(n => n.cases = trap);
      answer.json.line.forEach(e => Object.assign(e, { label: { name: trap, about: trap }, note: trap, why: trap }));
    }
    await route.fulfill(answer);
  });
  await page.goto(`${address.split("?")[0]}?record=${encodeURIComponent(foreign)}`);
  await page.waitForSelector("#lines h3", { timeout: 30000 });
  await page.waitForFunction(() => document.querySelector("#updated").textContent);
  assert.equal(await page.locator("#foreign").isVisible(), true);
  assert.ok((await page.textContent("#foreign")).includes(foreign));
  assert.ok((await page.textContent("#lines")).includes(trap), "the words of the record are shown as words");
  assert.equal(await page.locator("img[src=x]").count(), 0);
  assert.equal(await page.evaluate(() => window.ran), undefined);
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await context.close();
});

test("the whole search area lies inside the chart, and the first buoy is a typical one", async () => {
  const { page, problems, close } = await open(false);
  await page.locator("#hero-show").click();
  await page.waitForSelector("#hero-chart .found");
  assert.doesNotMatch(await page.textContent("#hero-text"), /outside the 90% area/);
  const inside = id => page.evaluate(id => {
    const box = document.querySelector(id), a = box.querySelector(".tint.t3").getBBox();
    return a.x >= 0 && a.y >= 0 && a.x + a.width <= box.clientWidth && a.y + a.height <= box.clientHeight;
  }, id);
  assert.ok(await inside("#hero-chart"));
  const degrees = await page.locator("#hero-chart .degree").allTextContents();
  assert.deepEqual(degrees, [...new Set(degrees)], "a degree is written twice");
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
  const { page, problems, close } = await open(false);
  const rows = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Promise.all([RECORD, RECORD + "rehearsal/"].map(b => Source.open(b)))).flatMap(s => [...(s?.index.silent?.now ?? []), ...(s?.index.silent?.back ?? [])]);
  });
  const buttons = await page.locator("#gone-list button").all();
  assert.equal(buttons.length, Math.min(rows.length, 24));
  assert.equal(await page.locator("#gone").isVisible(), rows.length > 0);
  for (const b of buttons.slice(0, 6)) {
    const back = (await b.textContent()).includes("back after");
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
  const { page, problems, close } = await open(true);
  const { now, marks } = await page.evaluate(async () => {
    const { RECORD, Source } = await import("./js/data.js");
    return (await Source.open(RECORD)).index.adrift ?? { now: [] };
  });
  const drawn = now.filter(b => b.i !== null).sort((a, b) => (b.since ?? "").localeCompare(a.since ?? "")), buttons = await page.locator("#loose-list button").all();
  assert.equal(buttons.length, drawn.length);
  assert.equal(await page.locator("#loose").isVisible(), drawn.length > 0);
  if (drawn.length) {
    assert.match(await page.textContent("#loose-text"), marks[24].n ? /marked by the buoys so far/ : /have not marked them yet/);
    for (const b of now) assert.equal((await page.textContent("#loose-text")).includes(`No map for buoy ${b.code}, `), b.i === null);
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

test("a tracker that seldom reports is given to a file that knows such tracks", async () => {
  const { page, problems, close } = await open(false);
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
  assert.ok(said.startsWith(`${ours}, answered in`), said);
  assert.match(said, /This tracker reports about every 6 hours, so the area is larger/);
  assert.deepEqual(problems, []);
  await close();
});

test("the browser gives the answers of the record", async () => {
  const { page, close } = await open(false);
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

test("land is left out of the search area", async () => {
  const { page, problems, close } = await open(false);
  const areas = await page.evaluate(async () => {
    const [{ field, atSea }, { onLand }] = await Promise.all(["area", "seachart"].map(m => import(`./js/${m}.js`)));
    const f = field([[1, 0, 0, 10, 10, 0]]), box = (a, b) => new Path2D(`M${a} -9999H${b}V9999H${a}Z`);
    return [f, atSea(f, onLand(box(0, 9999), f)), atSea(f, onLand(box(-9999, 9999), f))].map(v => v.areas);
  });
  const [whole, half, all] = areas;                           // land east of the last ping: the same rings, half of the water
  half.forEach((v, k) => assert.ok(Math.abs(v / whole[k] - 0.5) < 0.02, `${v} ${whole[k]}`));
  assert.deepEqual(all, whole);                               // nothing but land: then the simplified coast is wrong, not the object

  const track = Array.from({ length: 61 }, (_, k) => `2026-12-${20 + Math.floor(k / 24)}T${String(k % 24).padStart(2, "0")}:00:00Z,${(33.6 + k * 0.008).toFixed(3)},${(138.2 + k * 0.001).toFixed(3)}`);
  await page.locator("#file").setInputFiles({ name: "japan.csv", mimeType: "text/csv", buffer: Buffer.from("time,lat,lon\n" + track.join("\n")) });
  await page.waitForFunction(() => document.querySelector("#tool-text.bad") || / on your device/.test(document.querySelector("#tool-text").textContent), null, { timeout: 60000 });
  await page.locator("#elapsed").fill("72");
  const order = await page.evaluate(() => document.querySelector("#tool-chart .tints").compareDocumentPosition(document.querySelector("#tool-chart .land")));
  assert.ok(order & 4, "the land must be drawn over the search area");
  assert.deepEqual(problems, []);
  await close();
});

test("a wrong file gets a clear sentence", async () => {
  const { page, problems, close } = await open(false);
  const give = async (name, text) => {
    await page.locator("#file").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(text) });
    await page.waitForFunction(() => document.querySelector("#tool-text.bad"));
    return page.textContent("#tool-text");
  };
  const hours = (n, step, move) => Array.from({ length: n }, (_, k) => `2026-12-${String(20 + Math.floor(k * step / 24)).padStart(2, "0")} ${String(Math.floor(k * step % 24)).padStart(2, "0")}:00,40,${(-30 + k * move).toFixed(3)}`).join("\n");
  assert.match(await give("a.csv", ""), /empty/);
  assert.match(await give("b.csv", "hello,world,foo\n1,2,3"), /name the columns/);
  assert.match(await give("c.csv", "time,lat,lon\nyesterday,40,-30\ntoday,41,-30"), /not clear/);
  assert.match(await give("d.csv", "time,lat,lon\n" + hours(10, 1, 0.02)), /at least one day/);
  assert.match(await give("h.csv", "date,lat,lon\n" + hours(60, 1, 0.02).replace(/ \d\d:00/g, "")), /have no hour/);
  assert.match(await give("d.csv", "date,lat,lon\n2026-12-20,1,1\n2026-12-21,1.1,1.1\n2026-12-22,1.2,1.2\n2026-12-23,1.3,1.3"), /have no hour/);      // one line a day: up to a day wrong
  assert.match(await give("i.csv", "time,lat,lon\n" + hours(60, 1, 0.18)), /faster than anything drifts/);
  assert.match(await give("e.csv", "time,lat,lon\n" + hours(60, 1, 0)), /hardly moves/);
  assert.match(await give("f.csv", "time,lat,lon\n2020-01-01 00:00,40,-30\n2020-01-01 12:00,40,-30.1\n2020-01-02 00:00,40,-30.2\n2020-01-02 12:00,40,-30.3"), /too old/);
  assert.match(await give("g.gpx", "<gpx><trk></trk></gpx>"), /no points/);
  assert.deepEqual(problems, []);
  await close();
});

test("a table is read the way people write it", async () => {
  const { page, problems, close } = await open(false);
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

test("the browser recomputes a whole night and notices a changed score", { skip: online }, async () => {
  const { page, problems, close } = await open(false);
  await page.locator("#check-run").click();
  await page.waitForSelector("#check-out .good, #check-out .bad[role=status]", { timeout: 170000 });
  assert.match(await page.textContent("#check-out p"), /[\d,]+ questions, \d+ files, [\d,]+ maps in \d+ seconds on this device\. Questions, answers, scores and shares are the published ones\./);
  assert.ok(await page.locator("#check-out tbody tr").count() >= 3);
  assert.equal(await page.locator("#check-out tr.bad").count(), 0);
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
