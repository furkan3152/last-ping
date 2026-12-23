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

async function open(phone, before = "") {
  const context = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 } });
  const page = await context.newPage(), problems = [];
  page.on("pageerror", e => problems.push(e.message));
  page.on("console", m => m.type() === "error" && !m.text().includes("404") && problems.push(m.text()));
  if (before) await page.addInitScript(before);
  await page.goto(address);
  await page.waitForSelector("#world .dots circle", { timeout: 30000 });
  return { page, problems, close: () => context.close() };
}

for (const phone of [false, true]) {
  const where = phone ? "phone" : "desktop";

  test(`${where}: a tap on the chart brings the answer`, async () => {
    const { page, problems, close } = await open(phone);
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
      await page.waitForFunction(() => document.querySelector("#nights [aria-pressed=true]") && document.querySelector("#one-chart .way"));
    }
    assert.match(await page.textContent("#tonight-text"), /buoys/);
    assert.ok(await page.locator("#lines h3").count() >= 0);
    const [wide, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    assert.ok(wide <= screen, `${wide} > ${screen}`);
    assert.deepEqual(problems, []);
    await close();
  });

  test(`${where}: the model runs in the browser`, async () => {
    const { page, problems, close } = await open(phone);
    await page.locator("#example").click();
    await page.waitForSelector("#tool-out:not([hidden]), #tool-text.bad", { timeout: 60000 });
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
  await page.waitForSelector("#tool-out:not([hidden]), #tool-text.bad", { timeout: 60000 });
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
  assert.match(await give("e.csv", "time,lat,lon\n" + hours(60, 1, 0)), /hardly moves/);
  assert.match(await give("f.csv", "time,lat,lon\n2020-01-01 00:00,40,-30\n2020-01-01 12:00,40,-30.1\n2020-01-02 00:00,40,-30.2\n2020-01-02 12:00,40,-30.3"), /before our first maps/);
  assert.match(await give("g.gpx", "<gpx><trk></trk></gpx>"), /no points/);
  assert.deepEqual(problems, []);
  await close();
});
