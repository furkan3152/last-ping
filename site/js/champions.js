// The line of champions: how much sea each file still needs, who earns, who does not.
import { HOURS, short } from "./data.js";
import { el, widthOf } from "./seachart.js";
import { km2 } from "./area.js";
import { blockNamed } from "./chain.js";
import { cell, node } from "./dom.js";
import { KNOWN } from "./mine/nights.js";
import { date, inTheRace, inWords, noChampion, plainly, reason, tie, whoseAnswers } from "./words.js";

const percent = (v, d = 1) => `${(100 * v).toFixed(d)}%`;

export function champions(box, live, rehearsal) {
  const done = s => s && Object.keys(s.index.scores).length > 0;
  const parts = [];
  if (done(live)) parts.push(line(live));
  if (done(rehearsal)) parts.push(done(live) ? node("details", {}, node("summary", {}, "Our rehearsal on past nights"), line(rehearsal)) : line(rehearsal));
  box.replaceChildren(...parts);
}

// The live race for as long as nobody has got in: why nobody is paid. Who takes part stands here until the first night is finished, and after that below the circles.
export function young(box, live) {
  const x = live?.index;
  if (!x?.nights.length || x.reached) return;
  box.replaceChildren(node("p", { className: "wide" }, tie(noChampion(x))), ...x.line.some(e => !e.base) && !Object.keys(x.scores).length ? [table(x, namesOf(live))] : []);
}

const namesOf = source => Object.fromEntries(source.index.line.map(e => [e.key, source.name(e.key)]));

// The chain's own list of who votes. Empty until the subnet is open.
export function voters(box, live) {
  const x = live?.index.validators;
  box.hidden = !x?.rows.length;
  if (box.hidden) return;
  const rows = [...x.rows].sort((a, b) => b.stake - a.stake || a.uid - b.uid), alone = rows.find(r => r.stake > 0.5), nameOf = r => r.label.name ?? short(r.hotkey), { network, burned } = live.index;
  // A record of its own lies on GitHub. Its address there is made from the one that programs read.
  const own = r => r.label.record?.match(/^https:\/\/raw\.githubusercontent\.com\/([^/]+\/[^/]+)\/(.+)$/), its = r => own(r) ? [", ", node("a", { href: `https://github.com/${own(r)[1]}/tree/${own(r)[2]}` }, "its own record")] : [];
  const body = rows.map(r => node("tr", {}, node("th", { scope: "row" }, nameOf(r), node("small", {}, `${r.label.ours ? "Last Ping, " : ""}validator ${r.uid}`, ...its(r))),
    cell("Share of the vote", percent(r.stake)), cell("Trust that the chain gives it", percent(r.trust, 0)), cell("Newest fingerprint:", whoseAnswers(r))));
  box.replaceChildren(node("h2", {}, "Who votes"),
    node("p", { className: "wide" }, "Validators are the referees. They score the files and vote on who is paid, and the more coins stand behind a validator, the more its vote counts. Every night each of them writes a fingerprint of its answers to the public Bittensor chain, "
      + `hours before anybody can know where the buoys went. So nobody can change an answer afterwards. This is what the chain showed after `, blockNamed(network, x.block), "."),
    node("p", { className: "wide" }, `${rows.every(r => r.label.ours) ? "So far all of them are ours. " : ""}${alone ? `“${nameOf(alone)}” holds more than half of the votes, so ${rows.length > 1 ? "it decides alone until others validate with more coins" : "it decides alone"}. ` : ""}`
      + (burned === 1 ? "Nobody has earned anything yet, so the miners' pay is burned. That validators agree on this proves little so far. " : "") + (rows.some(r => !r.trust) ? "A validator that has just joined has no trust yet, and one that votes against the others can lose it." : "")),
    node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["Validator", "Share of the vote", "Trust that the chain gives it", "Newest fingerprint"].map(t => node("th", { scope: "col" }, t)))), node("tbody", {}, ...body))),
    node("p", { className: "note" }, "A fingerprint proves that a validator had answers in time. It does not prove that it worked them out itself, because our answers are public on the same morning and anybody can copy them."));
}

function line(source) {
  const x = source.index, nights = Object.keys(x.scores).sort(), box = node("div", { className: "line" });
  const names = namesOf(source);
  box.append(node("h2", {}, x.replay ? `Rehearsal, ${date(x.nights[0].night)} to ${date(nights.at(-1))}` : x.netuid ? `Live on testnet, subnet ${x.netuid}` : "Live"));
  if (x.replay) {
    const open = x.nights.filter(n => n.valid && n.night > nights.at(-1)).length;
    box.append(node("p", { className: "wide" }, "Before going live we ran the same code over past nights. These files are all ours, and they had learned only from nights before 22 November. Everything in this part is a replay: real buoys, real maps, no real chain."
      + (open ? ` ${["One more night was", "Two more nights were", "Three more nights were"][open - 1] ?? `${open} more nights were`} asked, but the replay ended before ${open === 1 ? "it was" : "they were"} finished.` : "")));
  }
  let h = 1;
  const figure = node("figure", { className: "sizes" }), pick = node("div", { className: "choice" });
  HOURS.forEach((v, j) => pick.append(node("button", { type: "button", textContent: `${v} hours`, onclick: e => { h = j; draw(); e.currentTarget.focus({ preventScroll: true }); } })));
  const draw = () => {
    [...pick.children].forEach((b, j) => b.setAttribute("aria-pressed", j === h));             // older browsers know the attribute only, not the property
    figure.replaceChildren(...sizes(x, nights, names, h), pick);
  };
  draw();
  box.append(figure, ...x.reached ? [pay(x, names)] : [], table(x, names));
  return box;
}

// Circles with the true ratio of the areas, standing on one line.
function sizes(x, nights, names, h) {
  const on = x.line.filter(e => e.status === "base" || e.status === "champion").map(e => e.key);
  const window = nights.filter(n => on.every(k => x.scores[n][k])).slice(-14);
  const rows = on.map(k => ({ k, area: window.reduce((s, n) => s + x.scores[n][k][1 + h], 0) / window.length })).sort((a, b) => b.area - a.area);
  const sizeOf = k => rows.find(r => r.k === k)?.area, small = innerWidth < 600, R = small ? 72 : 150, H = 2 * R + 30, k = R / Math.sqrt(rows[0].area), base = H - 14, cx = R + 10, from = cx + R + 28;
  const behind = x.line.find(e => e.status === "champion" && x.line.some(b => b.key === e.against) && sizeOf(e.key) >= sizeOf(e.against));       // it got in by the later maps
  const most = small ? 18 : 32, brief = name => {                                              // a long name would make all letters small. In full it stands in the table
    const [, its, nth = ""] = name.match(/^(.*?)(, file \d+)?$/), room = most - nth.length;
    return `${its.length > room ? `${its.slice(0, room - 1).replace(/[\s,]+$/, "")}…` : its}${nth}`;
  };
  const said = r => `${brief(names[r.k])}, ${Math.round(r.area).toLocaleString("en-US")} km²`, W = Math.max(small ? 360 : 560, from + 4 + Math.max(...rows.map(r => widthOf(said(r), "680 15px"))));
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": rows.map(r => `${names[r.k]}: ${km2(r.area)} square kilometres`).join(", ") });
  let label = 0;
  rows.forEach((r, i) => {
    const q = k * Math.sqrt(r.area), top = base - 2 * q, y = Math.max(top, label + 26, 16), best = i === rows.length - 1;
    label = y;
    svg.append(el("circle", { cx, cy: base - q, r: q, class: best ? "best" : "ring" }),
      el("path", { d: `M${cx} ${top}L${cx + R + 6} ${y}H${cx + R + 22}`, class: "leader" }),
      el("text", { x: from, y: y + 5, class: best ? "best" : "" }, said(r)));
  });
  svg.setAttribute("viewBox", `0 0 ${W} ${Math.max(H, label + 14)}`);                         // many names need more room than the circles
  return [svg, node("figcaption", {}, tie(`Typical area to search until the buoy is found, ${HOURS[h]} hours after its last ping, drawn to scale. ${window.length > 1 ? `Average of ${inWords(window.length)} nights, ${date(window[0])} to ${date(window.at(-1))}` : `One night so far, ${date(window[0])}`}. The exam below counts every buoy and all three maps together, so its percentages differ from what these circles show for the typical buoy. `
    + `${behind ? `After ${HOURS[h]} hours “${names[behind.key]}” is no better than “${names[behind.against]}” for the typical buoy, and got in because everything counts. ` : ""}For comparison, Manhattan is 59 km².`))];
}

function pay(x, names) {
  const figure = node("figure", { className: "pay" }), bar = node("div", { className: "bar" }), list = node("ul");
  const parts = [...x.line.filter(e => e.share > 0).map(e => [names[e.key], e.share, "earned"]), ["Burned, because nobody has earned it yet", x.burned, "burned"]];
  parts.forEach(([name, share, kind], i) => {
    const nth = `${kind} n${parts.length - 2 - i}`;                                          // the newest one is number 0
    bar.append(node("i", { className: nth, style: `flex-grow:${+share || 0}`, title: `${name}: ${percent(share)}` }));
    list.append(node("li", {}, node("i", { className: nth }), `${name} `, node("b", {}, percent(share))));
  });
  figure.append(node("h3", {}, x.replay ? "What that would have earned" : "What that earns"), bar, list, node("figcaption", {}, x.replay
    ? "The miners' pay on the last day of the rehearsal. Rounded numbers can differ by 0.1."
    : "The miners' pay today. Rounded numbers can differ by 0.1."));
  return figure;
}

// Whoever is in comes first, and of those whoever earns the most. Then who still races, our free files, and who is out.
const ORDER = ["champion", "waiting", "new", "base", "failed", "void"];
function table(x, names) {
  const earns = x.replay ? "Would have earned" : "Earns";
  const body = [...x.line].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || b.share - a.share).map(e => {
    const how = e.status === "base" ? "Published before the start, never paid."
      : e.status === "champion" ? `Champion since ${tie(date(new Date(Date.parse(e.days.at(-1)) + KNOWN).toISOString().slice(0, 10)))}, after ${inWords(e.days.length)} nights. It needs ${percent(1 - e.ratio)} less sea than “${names[e.against]}”. Its pay falls by half after every 30 paid days.`
      : e.status === "waiting" ? inTheRace(e, `“${names[e.against]}”`)
      : e.status === "failed" ? `Out: ${reason(e.why)}.`
      : e.status === "new" ? `Waiting for its file.${e.note ? ` The last try: ${plainly(e.note)}.` : ""}` : `Void: ${plainly(e.note)}. Its miner can lock it again.`;
    const who = e.base ? "Last Ping" : e.label.ours ? "Last Ping, marked as ours" : e.label.name ? short(e.hotkey) : "No name given";           // then the address stands as its name
    const more = e.label.about ? [`${e.label.cheat ? "A cheat we built: " : ""}${e.label.about}`] : [];
    return node("tr", {}, node("th", { scope: "row" }, names[e.key], ...more.map(t => node("small", {}, t))), node("td", { className: "by" }, who), node("td", {}, how),
      cell(earns, e.share ? percent(e.share) : "nothing"));
  });
  return node("div", { className: "scroll" }, node("table", {}, node("thead", {}, node("tr", {}, ...["File", "Made by", "Result", earns].map(t => node("th", { scope: "col" }, t)))), node("tbody", {}, ...body)));
}
