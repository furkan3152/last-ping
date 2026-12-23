// The line of champions: how much sea each file still needs, who earns, who does not.
import { HOURS } from "./data.js";
import { el } from "./seachart.js";
import { km2 } from "./area.js";

const node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const percent = (v, d = 1) => `${(100 * v).toFixed(d)}%`;
const date = d => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
const short = h => h.length > 14 ? `${h.slice(0, 5)}…${h.slice(-4)}` : h;

export function champions(box, sources) {
  const shown = sources.filter(s => Object.keys(s.index.scores).length || !s.index.replay);
  box.replaceChildren(...shown.map(s => line(s)));
}

function line(source) {
  const x = source.index, nights = Object.keys(x.scores).sort(), box = node("div", { className: "line" });
  const names = Object.fromEntries(x.line.map(e => [e.key, e.label.name ?? { starter: "Starter network", plain: "Plain formula", strong: "Strong formula" }[e.key] ?? short(e.hotkey)]));
  box.append(node("h3", {}, x.replay ? `Rehearsal, ${date(x.nights[0].night)} to ${date(nights.at(-1))}` : x.netuid ? `Live on testnet, subnet ${x.netuid}` : "Live"));
  if (x.replay) box.append(node("p", { className: "wide" }, "Before going live we ran the same code over past nights. These files had learned only from nights before 22 November. Everything in this part is a replay: real buoys, real maps, no real chain."));
  if (!nights.length) {
    box.append(node("p", { className: "wide" }, `${x.nights.length === 1 ? "One night has" : `${x.nights.length} nights have`} been asked. A night is finished when its 72 hour truth is in, so the first scores appear three days after the first night.`));
  } else {
    let h = 0;
    const figure = node("figure", { className: "sizes" }), pick = node("div", { className: "choice" });
    HOURS.forEach((v, j) => pick.append(node("button", { type: "button", textContent: `${v} h`, ariaPressed: String(j === 0), onclick: e => {
      h = j; for (const b of pick.children) b.ariaPressed = String(b === e.target); draw();
    } })));
    const draw = () => figure.replaceChildren(...sizes(x, nights, names, h), pick);
    draw();
    box.append(figure, pay(x, names));
  }
  box.append(table(x, names, nights));
  return box;
}

// Circles with the true ratio of the areas, standing on one line.
function sizes(x, nights, names, h) {
  const on = x.line.filter(e => e.status === "base" || e.status === "champion").map(e => e.key);
  const window = nights.filter(n => on.every(k => x.scores[n][k])).slice(-14);
  const rows = on.map(k => ({ k, area: window.reduce((s, n) => s + x.scores[n][k][1 + h], 0) / window.length })).sort((a, b) => b.area - a.area);
  const W = 560, H = 330, R = 150, k = R / Math.sqrt(rows[0].area), base = H - 14, cx = R + 10;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": rows.map(r => `${names[r.k]}: ${km2(r.area)} square kilometres`).join(", ") });
  let label = 0;
  rows.forEach((r, i) => {
    const q = k * Math.sqrt(r.area), top = base - 2 * q, y = Math.max(top, label + 26, 16), best = i === rows.length - 1;
    label = y;
    svg.append(el("circle", { cx, cy: base - q, r: q, class: best ? "best" : "ring" }),
      el("path", { d: `M${cx} ${top}L${cx + R + 6} ${y}H${cx + R + 22}`, class: "leader" }),
      el("text", { x: cx + R + 28, y: y + 5, class: best ? "best" : "" }, `${names[r.k]}, ${km2(r.area)} km²`));
  });
  return [svg, node("figcaption", {}, `Typical area to search until the buoy is found, ${HOURS[h]} hours after its last ping, drawn to scale. Average of ${window.length} nights, ${date(window[0])} to ${date(window.at(-1))}.`)];
}

function pay(x, names) {
  const figure = node("figure", { className: "pay" }), bar = node("div", { className: "bar" }), list = node("ul");
  const parts = [...x.line.filter(e => e.share > 0).map(e => [names[e.key], e.share, "earned"]), ["Burned, nobody made that progress", x.burned, "burned"]];
  parts.forEach(([name, share, kind], i) => {
    bar.append(node("i", { className: `${kind} n${i}`, style: `flex-grow:${share}`, title: `${name}: ${percent(share)}` }));
    list.append(node("li", {}, node("i", { className: `${kind} n${i}` }), `${name} `, node("b", {}, percent(share))));
  });
  figure.append(bar, list, node("figcaption", {}, x.replay ? "How the miners' reward would have been shared on the last rehearsal day." : "How the miners' reward is shared now."));
  return figure;
}

function table(x, names, nights) {
  const body = x.line.map(e => {
    const how = e.status === "base" ? "Published before the start, never paid"
      : e.status === "champion" ? `Champion. ${percent(1 - e.ratio)} less sea than ${names[e.against]}`
      : e.status === "waiting" ? `In its exam, ${e.days.length} of 5 nights known`
      : e.status === "failed" ? (e.ratio ? `Not enough: ${e.ratio >= 0.9995 ? "no" : percent(1 - e.ratio)} less sea than ${names[e.against]}` : `Failed: ${e.why}`)
      : e.status === "new" ? `Waiting for its file. ${e.note ?? ""}` : `Void: ${e.note}`;
    const who = e.base ? "Last Ping" : e.label.ours ? "Last Ping, labelled" : short(e.hotkey);
    return node("tr", {}, node("th", { scope: "row" }, names[e.key], ...(e.label.about ? [node("small", {}, e.label.about)] : [])), node("td", {}, who), node("td", {}, how),
      node("td", { className: "n" }, e.base ? "–" : percent(e.share)));
  });
  return node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["File", "Made by", "Exam", "Earns"].map(t => node("th", { scope: "col" }, t)))), node("tbody", {}, ...body)));
}
