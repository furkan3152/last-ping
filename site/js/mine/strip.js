// Every network as a dot on one line: how much less sea it needs than our best free file. While it learns it moves to the right.
import { el, widthOf } from "../seachart.js";
import { DOOR } from "./miner.js";

const LEFT = 0.06, RIGHT = -0.2, R = 6;

export function strip(box, { nets, glimpses, team }, words) {
  box.closest("figure").hidden = !Object.keys(glimpses).length && !nets.some(n => n.set === "practice");             // an axis without a dot looks broken
  const W = Math.max(300, box.clientWidth), small = W < 560, H = 168, base = H - 46, x = v => 10 + (LEFT - Math.max(RIGHT, Math.min(LEFT, v))) / (LEFT - RIGHT) * (W - 20);
  const dots = [...nets.filter(n => n.set === "practice").map(n => ({ id: n.id, at: n.mark, done: true })), ...Object.values(glimpses).map(g => ({ id: g.id, at: g.mark }))].sort((a, b) => a.at - b.at);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${words.nets}: ${dots.length}${team ? `. ${words.team}: ${words.less(team.ahead)}` : ""}` });
  svg.append(el("rect", { x: x(-DOOR), y: base - 4, width: W - 10 - x(-DOOR), height: 8, class: "good" }), el("path", { d: `M10 ${base}H${W - 10}`, class: "axis" }));
  for (const v of [0, -0.05, -0.1, -0.15, -0.2]) {
    const right = v === RIGHT, text = v ? `${Math.round(-100 * v)}%` : words.free;
    svg.append(el("path", { d: `M${x(v)} ${base - (v ? 6 : 78)}V${base + 6}`, class: v ? "tick" : "zero" }),
      el("text", { x: x(v), y: v ? base + 22 : base - 86, "text-anchor": right ? "end" : v ? "middle" : small ? "start" : "middle", class: v ? "" : "strong" }, text));
  }
  svg.append(el("text", { x: W - 10, y: base + 40, "text-anchor": "end", class: "slant" }, words.better));
  if (W > 420) svg.append(el("text", { x: x(-DOOR) + 2, y: base + 40, class: "slant" }, words.door));
  // Dots that would lie on each other stand on each other.
  const put = [];
  for (const d of dots) {
    let lane = 0;
    while (put.some(p => p.lane === lane && Math.abs(p.x - x(d.at)) < 2 * R + 1)) lane++;
    put.push({ lane, x: x(d.at) });
    if (lane < 5) svg.append(el("circle", { cx: x(d.at), cy: base - 13 - lane * (2 * R + 1), r: R - (d.done ? 0 : 1), class: !d.done ? "learning" : team?.members.includes(d.id) ? "chosen" : "done" }));
  }
  if (team) {
    const text = `${words.team}, ${words.less(team.ahead)}`, at = x(team.ahead), w = widthOf(text, "650 14px"), left = Math.min(Math.max(at, 10 + w / 2), W - 10 - w / 2);
    svg.append(el("path", { d: `M${at} ${base - 6}V26`, class: "lead" }), el("circle", { cx: at, cy: base, r: 7, class: "team" }), el("text", { x: left, y: 18, "text-anchor": "middle", class: "note" }, text));
  }
  box.replaceChildren(svg);
}
