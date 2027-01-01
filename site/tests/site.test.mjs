// What all pages of the site have in common: the head and the foot, links that lead somewhere, and a layout that fits every screen.
//
//   node --test site/tests/site.test.mjs
//
// The second half needs Playwright with Chromium. The public record stays closed here, so this says the same every day.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const site = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), SITE = "https://lastping.org/", DOCS = "https://github.com/furkan3152/last-ping/blob/main/";
const PAGES = ["", "how", "nights", "find", "champions", "check", "mine", "build", "feedback", "video"], file = name => `${name || "index"}.html`, html = Object.fromEntries(PAGES.map(p => [p, readFileSync(path.join(site, file(p)), "utf8")]));
const lost = readFileSync(path.join(site, "404.html"), "utf8"), between = (text, from, to) => text.slice(text.indexOf(from), text.indexOf(to) + to.length), ids = text => [...text.matchAll(/ id="([^"]+)"/g)].map(m => m[1]);

test("the head and the foot are the same on every page, and the menu marks the page that is open", () => {
  const text = p => html[p] ?? lost, head = p => between(text(p), '<header class="head">', "</header>"), foot = p => between(text(p), "<footer>", "</footer>"), plain = text => text.replace(' aria-current="page"', "");
  assert.ok([...head("").matchAll(/<a /g)].length > 7 && [...foot("").matchAll(/<a /g)].length > 15);
  for (const p of [...PAGES, "404"]) {
    assert.equal(plain(head(p)), plain(head("")), file(p));
    assert.equal(foot(p), foot(""), file(p));
    const marked = [...head(p).matchAll(/<a[^>]* href="([^"]+)" aria-current="page"/g)].map(m => m[1]);
    assert.deepEqual(marked, html[p] && !["", "build", "feedback"].includes(p) ? [p] : [], file(p));                  // these two stand in the foot only
  }
});

test("every page has a title, a description and an address of its own, one main heading and no missing level below it", () => {
  const one = (p, what) => html[p].match(what)?.[1], seen = new Set();
  for (const p of PAGES) {
    for (const what of [/<title>([^<]+)<\/title>/, /<meta name="description" content="([^"]+)"/]) { const v = one(p, what); assert.ok(v && !seen.has(v), `${file(p)}: ${v}`); seen.add(v); }
    assert.equal(one(p, /<link rel="canonical" href="([^"]+)"/), SITE + p);
    assert.equal(one(p, /<meta property="og:url" content="([^"]+)"/), SITE + p);
    const levels = [...html[p].matchAll(/<h([1-6])/g)].map(m => +m[1]);
    assert.equal(levels.filter(v => v === 1).length, 1, file(p));
    levels.reduce((a, b) => { assert.ok(b <= a + 1, `${file(p)}: a heading ${b} after a heading ${a}`); return b; });
    assert.equal(new Set(ids(html[p])).size, ids(html[p]).length, `${file(p)}: a name is given twice`);
  }
});

test("no file has a name that a blocker of hidden coin miners stops", () => {                                  // Opera and AdBlock use the list NoCoin, and it closes every address with "/miner.js" in it
  const names = readdirSync(site, { recursive: true }).map(f => `/${f.replaceAll("\\", "/")}`);
  assert.ok(names.includes("/js/mine/work.js"));
  assert.deepEqual(names.filter(f => /miner[^/]*\.js$|coin[^/]*\.js$|\/(c|cn|hash|helper|nano|crn|bootstrap|cryptonight)\.wasm$/i.test(f)), []);
});

test("every link inside the site leads to a page and a part that exist, and every document we link to is there", () => {
  const slug = h => h.toLowerCase().replace(/`/g, "").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[^\p{L}\p{N}\s_-]/gu, "").trim().replace(/ /g, "-");
  for (const p of [...PAGES, "404"]) {
    const text = html[p] ?? lost;
    for (const [, to] of text.matchAll(/ (?:href|src|poster)="([^"]+)"/g)) {
      const [where, part] = to.split("#"), at = `${file(p)}: ${to}`;
      if (to.startsWith(DOCS)) {
        const doc = path.join(site, "..", where.slice(DOCS.length));
        assert.ok(existsSync(doc), at);
        if (part) assert.ok(readFileSync(doc, "utf8").split("\n").filter(l => /^#+ /.test(l)).map(l => slug(l.replace(/^#+ /, ""))).includes(part), at);
      } else if (to.startsWith(SITE)) {
        const rest = where.slice(SITE.length);
        assert.ok(PAGES.includes(rest) || existsSync(path.join(site, rest)), at);
      } else if (!/^https?:/.test(to)) {
        const name = where === "./" ? "" : where || p;
        assert.ok(PAGES.includes(name) || existsSync(path.join(site, name)), at);
        if (part) assert.ok(ids(html[name]).includes(part), at);
      }
    }
  }
});

test("our server gives every page under its short address, and nothing that it promises is missing", () => {
  const entry = readFileSync(path.join(site, "../deploy/site.yaml"), "utf8"), rules = [...entry.matchAll(/type: rewrite\n\s+source: (\S+)\n\s+destination: (\S+)/g)].map(m => m.slice(1));
  assert.deepEqual(rules.sort(), PAGES.filter(Boolean).map(p => [`/${p}`, `/${p}.html`]).sort());
  assert.match(entry, /staticPublishPath: \.\/site\n/);
  const pack = text => text.match(/tar -czf site\/mine\.tgz [\w*./ ]+/)[0].trim();                                                          // what the miner for a rented machine downloads, on both addresses the same
  assert.equal(pack(entry), pack(readFileSync(path.join(site, "../.github/workflows/page.yml"), "utf8")));
});

test("search engines are told about every page", () => {
  assert.deepEqual([...readFileSync(path.join(site, "sitemap.xml"), "utf8").matchAll(/<loc>([^<]*)</g)].map(m => m[1]), PAGES.map(p => SITE + p));
  assert.ok(readFileSync(path.join(site, "robots.txt"), "utf8").includes(`Sitemap: ${SITE}sitemap.xml`));
});

test("the pages ask for nothing that a browser from the spring of 2023 does not know", () => {
  const newer = /\.(toSorted|toReversed|toSpliced|with)\(|Object\.groupBy|Map\.groupBy|Promise\.(withResolvers|try)|Array\.fromAsync|\.intersection\(|URL\.(canParse|parse)\(/, seen = new Set();
  const read = name => {
    if (seen.has(name)) return;
    seen.add(name);
    const text = readFileSync(path.join(site, name), "utf8");
    assert.equal(text.match(newer)?.[0], undefined, name);
    for (const [, to] of text.matchAll(/(?:from|import) ?\(?"(\.[^"]+)"/g)) read(path.join(path.dirname(name), to));
  };
  for (const p of PAGES.filter(p => p !== "mine")) for (const [, script] of html[p].matchAll(/<script type="module" src="([^"]+)"/g)) read(script);              // the miner needs more, and its page says so
  assert.ok(seen.size > 20, [...seen].join());
});

let server, browser, address;
before(async () => {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".wasm": "application/wasm" };
  server = http.createServer((q, r) => {
    const whole = new URL(q.url, "http://x").pathname, url = whole.startsWith("/last-ping/") ? whole.slice(11) : whole.slice(1), name = path.extname(url) ? url : file(url);                    // under our two addresses the site lies in a folder and at the top
    if (!existsSync(path.join(site, name))) return r.writeHead(404, { "content-type": "text/html" }).end(lost);
    r.writeHead(200, { "content-type": types[path.extname(name)] ?? "application/octet-stream" }).end(readFileSync(path.join(site, name)));
  }).listen(0, "127.0.0.1");
  await new Promise(done => server.once("listening", done));
  address = `http://127.0.0.1:${server.address().port}/last-ping/`;
  browser = await chromium.launch();
});
after(async () => { await browser.close(); server.close(); });

async function open(options) {
  const context = await browser.newContext(options), page = await context.newPage();
  await context.route(url => url.origin !== new URL(address).origin, route => route.abort());
  return { page, close: () => context.close() };
}

test("no page is wider than the screen, on a small phone and with large letters too", async () => {
  const wrong = [];
  for (const [width, letters] of [[320, 100], [390, 100], [390, 200], [820, 100], [1100, 100]]) {
    const { page, close } = await open({ viewport: { width, height: 800 } });
    for (const p of [...PAGES, "404.html"]) {
      await page.goto(address + p);
      await page.addStyleTag({ content: `html { font-size: ${letters}%; }` });
      const over = await page.evaluate(() => [document.documentElement.scrollWidth - innerWidth, ...[...document.querySelectorAll("body *")].filter(e => e.getBoundingClientRect().right > innerWidth + 1 && !e.closest(".scroll, pre, svg, .nights"))
        .map(e => `${e.tagName} ${e.className} ${e.textContent.slice(0, 30)}`)]);
      if (over[0] || over.length > 1) wrong.push(`${p || "home"}, ${width} px, letters ${letters}%: ${over.slice(0, 6).join(" | ")}`);
    }
    await close();
  }
  assert.deepEqual(wrong, []);
});

test("on a phone the menu opens and closes with its button, closes with a tap beside it, and leads to a page", async () => {
  const { page, close } = await open({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }), menu = page.locator("#menu"), button = page.getByRole("button", { name: "Menu" });
  await page.goto(address);
  assert.equal(await menu.isVisible(), false);
  for (const shut of [() => button.tap(), () => page.touchscreen.tap(200, 800)]) {
    await button.tap();
    assert.equal(await menu.isVisible(), true);
    await shut();
    assert.equal(await menu.isVisible(), false);
  }
  await button.tap();
  await menu.getByRole("link", { name: "Nights" }).tap();
  await page.waitForURL("**/nights");
  assert.equal(await page.textContent("h1"), "Night by night");
  await close();
});

test("on a phone held sideways the whole menu is in view, and on a tablet every part of the home page begins at the same edge", async () => {
  const { page, close } = await open({ viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true });
  await page.goto(address);
  await page.getByRole("button", { name: "Menu" }).tap();
  assert.deepEqual(await page.locator("#menu a").evaluateAll(all => all.filter(a => { const b = a.getBoundingClientRect(); return b.top < 0 || b.bottom > innerHeight; }).map(a => a.textContent)), []);
  await page.keyboard.press("Escape");
  for (const width of [360, 600, 820]) {
    await page.setViewportSize({ width, height: 900 });
    assert.equal(await page.evaluate(() => new Set([..."title buoy-title guess-title how-title sea-title found-title who-title part-title".split(" ")].map(id => Math.round(document.getElementById(id).getBoundingClientRect().left))).size), 1, `${width} px`);
  }
  await close();
});

test("a wrong address gets a page that looks like the others and leads back, however deep it lies", async () => {
  const root = address.replace("last-ping/", "");
  for (const [at, first] of [[address + "nowhere", address], [address + "a/b/c.html", address], [root + "nowhere", root], [root + "a/b/c", root]]) {
    const { page, close } = await open({ viewport: { width: 1440, height: 900 } });
    await page.goto(at);
    assert.equal(await page.textContent("h1"), "Where is it now?");
    assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".head")).display), "flex", `${at} has the style of the other pages`);
    await page.getByRole("link", { name: "Go to the first page" }).click();
    await page.waitForURL(first);
    await close();
  }
});

test("a tablet that is turned while the menu is open keeps the menu in its place", async () => {
  const { page, close } = await open({ viewport: { width: 820, height: 1180 } }), place = () => page.evaluate(() => { const b = document.querySelector("#menu").getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom].map(Math.round); });
  await page.goto(address + "how");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.setViewportSize({ width: 1180, height: 820 });
  const open_ = await place();
  await page.keyboard.press("Escape");
  assert.deepEqual(open_, await place());
  await close();
});

test("old links to a part of the one page that we had until 25 December lead on to the page where that part is now", async () => {
  const { page, close } = await open({});
  for (const [old, now] of [["#tonight", "nights"], ["#silent", "find#loose"], ["#champions", "champions"], ["#cheat", "champions#cheat"], ["#check", "check"], ["?record=x#silent", "find?record=x#loose"], ["#how", "#how"], ["", ""]]) {
    await page.goto("about:blank");
    await page.goto(address + old);
    await page.waitForURL(address + now);
    assert.equal(page.url(), address + now);
  }
  await close();
});
