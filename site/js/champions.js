// The line of champions: how much sea each file still needs, who earns, who does not.
import { CLOSED, HOURS, WHY_CLOSED } from "./data.js";
import { el, widthOf } from "./seachart.js";
import { km2 } from "./area.js";
import { cell, node } from "./dom.js";
import { inTheRace, whoseAnswers } from "./words.js";

const percent = (v, d = 1) => `${(100 * v).toFixed(d)}%`;
const date = d => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
const short = h => h.length > 14 ? `${h.slice(0, 5)}…${h.slice(-4)}` : h;
const NO_SUBNET = "The subnet itself is not open yet, so the nightly exam runs without a chain and nobody is paid.";

export function champions(box, live, rehearsal) {
  const done = s => s && Object.keys(s.index.scores).length > 0;
  const parts = [];
  if (done(live)) parts.push(line(live));
  else if (live) {
    const first = live.index.nights[0]?.night;
    parts.push(node("p", { className: "wide" }, `${live.index.netuid === null ? NO_SUBNET + " " : ""}The live record began on ${date(first)}. A night is finished when we know where its buoys were 72 hours later, so the first live scores come after three days.`));
  }
  if (done(rehearsal)) parts.push(done(live) ? node("details", {}, node("summary", {}, "Our rehearsal on past nights"), line(rehearsal)) : line(rehearsal));
  box.replaceChildren(...parts);
}

// The chain's own list of who votes. Empty until the subnet is open.
export function voters(box, live) {
  const x = live?.index.validators;
  box.hidden = !x?.rows.length;
  if (box.hidden) return;
  const body = x.rows.toSorted((a, b) => a.uid - b.uid).map(r => node("tr", {}, node("th", { scope: "row" }, r.label.name ?? short(r.hotkey), node("small", {}, `${r.label.ours ? "Last Ping, " : ""}validator ${r.uid}`)),
    cell("Share of the vote", percent(r.stake)), cell("Agrees with the others", percent(r.trust, 0)), cell("Newest fingerprint:", whoseAnswers(r))));
  box.replaceChildren(node("h3", {}, "Who votes"),
    node("p", { className: "wide" }, "Validators are the referees. They score the files and vote on who is paid, and the more coins stand behind a validator, the more its vote counts. Every night each of them writes a fingerprint of its answers to the public Bittensor chain, "
      + `hours before anybody can know where the buoys went. So nobody can change an answer afterwards. ${x.rows.every(r => r.label.ours) ? "So far all of them are ours. " : ""}This is what the chain showed after block ${x.block.toLocaleString("en-GB")}.`),
    node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["Validator", "Share of the vote", "Agrees with the others", "Newest fingerprint"].map(t => node("th", { scope: "col" }, t)))), node("tbody", {}, ...body))),
    node("p", { className: "note" }, "A fingerprint proves that a validator had answers in time. It does not prove that it worked them out itself, because our answers are public on the same morning and anybody can copy them."));
}

function line(source) {
  const x = source.index, nights = Object.keys(x.scores).sort(), box = node("div", { className: "line" }), paid = x.replay || x.netuid !== null;
  const names = Object.fromEntries(x.line.map(e => [e.key, e.base || e.label.name ? source.name(e.key) : short(e.hotkey)]));
  box.append(node("h3", {}, x.replay ? `Rehearsal, ${date(x.nights[0].night)} to ${date(nights.at(-1))}` : x.netuid ? `Live on testnet, subnet ${x.netuid}` : "Live"));
  if (x.replay) {
    const open = x.nights.filter(n => n.valid && n.night > nights.at(-1)).length;
    box.append(node("p", { className: "wide" }, "Before going live we ran the same code over past nights. These files had learned only from nights before 22 November. Everything in this part is a replay: real buoys, real maps, no real chain."
      + (open ? ` ${["One more night was", "Two more nights were", "Three more nights were"][open - 1] ?? `${open} more nights were`} asked, but the replay ended before ${open === 1 ? "it was" : "they were"} finished.` : "")));
  }
  if (!paid) box.append(node("p", { className: "wide" }, NO_SUBNET));
  let h = 1;
  const figure = node("figure", { className: "sizes" }), pick = node("div", { className: "choice" });
  HOURS.forEach((v, j) => pick.append(node("button", { type: "button", textContent: `${v} h`, onclick: () => { h = j; draw(); } })));
  const draw = () => {
    [...pick.children].forEach((b, j) => b.setAttribute("aria-pressed", j === h));             // older browsers know the attribute only, not the property
    figure.replaceChildren(...sizes(x, nights, names, h), pick);
  };
  draw();
  box.append(figure, ...paid ? [pay(x, names)] : [], table(x, names, nights));
  return box;
}

// Circles with the true ratio of the areas, standing on one line.
function sizes(x, nights, names, h) {
  const on = x.line.filter(e => e.status === "base" || e.status === "champion").map(e => e.key);
  const window = nights.filter(n => on.every(k => x.scores[n][k])).slice(-14);
  const rows = on.map(k => ({ k, area: window.reduce((s, n) => s + x.scores[n][k][1 + h], 0) / window.length })).sort((a, b) => b.area - a.area);
  const sizeOf = k => rows.find(r => r.k === k)?.area, small = innerWidth < 600, R = small ? 72 : 150, H = 2 * R + 30, k = R / Math.sqrt(rows[0].area), base = H - 14, cx = R + 10, from = cx + R + 28;
  const behind = x.line.find(e => e.status === "champion" && x.line.some(b => b.key === e.against) && sizeOf(e.key) >= sizeOf(e.against));       // it got in by the later maps
  const said = r => `${names[r.k]}, ${Math.round(r.area).toLocaleString("en-US")} km²`, W = Math.max(small ? 360 : 560, from + 4 + Math.max(...rows.map(r => widthOf(said(r), "680 15px"))));
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": rows.map(r => `${names[r.k]}: ${km2(r.area)} square kilometres`).join(", ") });
  let label = 0;
  rows.forEach((r, i) => {
    const q = k * Math.sqrt(r.area), top = base - 2 * q, y = Math.max(top, label + 26, 16), best = i === rows.length - 1;
    label = y;
    svg.append(el("circle", { cx, cy: base - q, r: q, class: best ? "best" : "ring" }),
      el("path", { d: `M${cx} ${top}L${cx + R + 6} ${y}H${cx + R + 22}`, class: "leader" }),
      el("text", { x: from, y: y + 5, class: best ? "best" : "" }, said(r)));
  });
  return [svg, node("figcaption", {}, `Typical area to search until the buoy is found, ${HOURS[h]} hours after its last ping, drawn to scale. ${window.length > 1 ? `Average of ${window.length} nights, ${date(window[0])} to ${date(window.at(-1))}` : `One night so far, ${date(window[0])}`}. The exam below counts every buoy and all three maps together, so its percentages differ from what these circles show for the typical buoy. `
    + `${behind ? `After ${HOURS[h]} hours “${names[behind.key]}” is no better than “${names[behind.against]}” for the typical buoy, and got in because everything counts. ` : ""}For comparison, Manhattan is 59 km².`)];
}

function pay(x, names) {
  const figure = node("figure", { className: "pay" }), bar = node("div", { className: "bar" }), list = node("ul");
  const parts = [...x.line.filter(e => e.share > 0).map(e => [names[e.key], e.share, "earned"]), ["Burned, because nobody has earned it yet", x.burned, "burned"]];
  parts.forEach(([name, share, kind], i) => {
    bar.append(node("i", { className: `${kind} n${i}`, style: `flex-grow:${share}`, title: `${name}: ${percent(share)}` }));
    list.append(node("li", {}, node("i", { className: `${kind} n${i}` }), `${name} `, node("b", {}, percent(share))));
  });
  figure.append(node("h4", {}, x.replay ? "What that would have earned" : "What that earns"), bar, list, node("figcaption", {}, x.replay
    ? "The miners' reward on the last day of the rehearsal. Rounded numbers can differ by 0.1."
    : "The miners' reward today. Rounded numbers can differ by 0.1."));
  return figure;
}

function table(x, names, nights) {
  const body = x.line.map(e => {
    const how = e.status === "base" ? "Published before the start, never paid."
      : e.status === "champion" ? `Champion since ${date(e.days.at(-1))}. It needs ${percent(1 - e.ratio)} less sea than “${names[e.against]}”. Its pay falls by half after every 30 paid days.`
      : e.status === "waiting" ? inTheRace(e, `“${names[e.against]}”`)
      : e.status === "failed" ? `Out: ${e.why}`
      : e.status === "new" ? `Waiting for its file. ${e.note ?? ""}` : `Void: ${e.note}`;
    const who = e.base ? "Last Ping" : e.label.ours ? "Last Ping, marked as ours" : short(e.hotkey);
    const more = [e.label.about && `${e.label.cheat ? "A cheat we built: " : ""}${e.label.about}`, e.sha256 === CLOSED && WHY_CLOSED].filter(Boolean);
    return node("tr", {}, node("th", { scope: "row" }, names[e.key], ...more.map(t => node("small", {}, t))), node("td", { className: "by" }, who), node("td", {}, how),
      cell("Earns", e.base ? "–" : percent(e.share)));
  });
  return node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["File", "Made by", "Result", "Earns"].map(t => node("th", { scope: "col" }, t)))), node("tbody", {}, ...body)));
}
