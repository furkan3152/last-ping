// "Try to cheat": the visitor enters our rehearsal with a trick, and the rules of the exam say what it gets. Nothing is prepared.
// Every number is worked out from the scores in the record at the moment in which a trick is picked.
import { decide } from "./line.js";
import { FULL_PAY, PAY_DAYS, shares } from "./pay.js";
import { date } from "./words.js";

const CHEATS = ["exact-copy", "nearly-a-copy", "same-recipe", "average", "bluff"];                       // files of the rehearsal, as in tools/cheats.py
const REAL = { change: ["nearly-a-copy"], join: ["average"], smaller: ["bluff"], all: CHEATS };           // these tricks were really played, so they have scores of their own
const ACCOUNTS = 60, BLOCK = 12;
const sum = list => list.reduce((s, v) => s + v, 0);
const node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
export const percent = v => `${(100 * v).toFixed(1).replace(/^(0|100)\.0$/, "$1")}%`;

// The visitor against our three honest files. The cheats that were not picked stay out, or their part of the second bar would be neither honest nor the visitor's.
// `less` is for a better file: so much less sea than the best one, on every night. Rounded up in the ninth digit, so that exactly 2% is enough.
export function play({ line, scores, best }, trick, less = 0) {
  const real = REAL[trick] ?? [], first = line.find(e => e.key === best), step = Math.ceil(-Math.log(1 - less) * 1e9) / 1e9;
  const made = real.length ? [] : Array.from({ length: trick === "crowd" ? ACCOUNTS : 1 }, (_, i) => ({ key: `you-${i}`, hotkey: `you-${i}`, base: false, locked_at: first.locked_at + BLOCK, status: "waiting" }));
  const mine = made.length ? made : line.filter(e => real.includes(e.hotkey)), field = line.filter(e => !CHEATS.includes(e.hotkey) || mine.includes(e)).flatMap(e => e === first ? [e, ...made] : [e]);
  const table = Object.fromEntries(Object.entries(scores).map(([night, s]) => [night, first.key in s ? { ...s, ...Object.fromEntries(made.map(e => [e.key, [s[first.key][0] - step]])) } : s]));
  const parts = paid => { const you = sum(mine.map(e => paid[e.key] ?? 0)), honest = sum(Object.values(paid)) - you; return { honest, you, burned: Math.max(0, 1 - honest - you) }; };
  const after = last => {
    const seen = { line: field, scores: Object.fromEntries(Object.entries(table).filter(([night]) => night <= last)) }, verdicts = decide(seen);
    return { verdict: verdicts.get(mine[0].key), ours: parts(shares({ ...seen, line: field.map(e => ({ ...e, ...verdicts.get(e.key) })) })) };
  };
  const last = Object.keys(scores).sort().at(-1), end = after(last), { status, days } = end.verdict;
  return { ...end, last, file: mine[0], other: parts(forQuality(field, table)), start: status === "champion" ? after(days.at(-1)).ours : null };
}

// The other rule, `shares` without `steps` in tools/cheats.py: whoever is no worse than the best file before it gets in, and is paid for all the sea that it
// saves against our own files, no matter who saved it first.
function forQuality(line, scores) {
  const verdicts = decide({ line, scores }, 0), on = line.filter(e => verdicts.get(e.key).status === "champion"), base = line.filter(e => e.base);
  const newest = 1000 * Math.max(...on.map(e => e.locked_at)), nights = Object.keys(scores).sort().filter(d => Date.parse(d) > newest).slice(-PAY_DAYS);
  const mean = k => sum(nights.map(d => (scores[d][k] ?? scores[d][base[0].key])[0])) / nights.length, start = Math.min(...base.map(e => mean(e.key)));
  const worth = on.map(e => [e.key, Math.max(0, start - mean(e.key)) / FULL_PAY]), all = Math.max(1, sum(worth.map(([, w]) => w)));
  return Object.fromEntries(worth.map(([k, w]) => [k, w / all]));
}

// What happened, and which rule did it.
export function answer(trick, less, { verdict: { status, days, ratio, against }, ours }, name) {
  if (status === "champion") return `Your file gets in after ${days.length === 5 ? "five" : days.length} nights and earns ${percent(ours.you)} of the miners' pay. `
    + (full(ours) ? "All steps together are worth more than the whole pay, so every share is cut alike." : "The honest files keep theirs, because yours comes out of what was burned before.");
  const far = ratio && `${percent(Math.abs(ratio - 1))} ${ratio > 1 ? "more" : "less"} sea than ${name(against)}`;
  return `${{
    copy: "Your copy saves no sea that nobody saved before, and only that is paid.",
    crowd: "Sixty copies save no more sea than one, and the same step is never paid twice.",
    change: `It is no exact copy any more, but it needs ${far}, the file it came from. The rules ask for 2% less.`,
    join: `Together they need ${far}, the best of them. That is really better, but the rules ask for 2%.`,
    smaller: `Smaller areas look better until a buoy is outside them. Over ${days.length} nights your file needs ${far}, the same file with honest areas.`,
    better: less ? `${Math.round(100 * less)}% less sea is too little. It could be luck, so the rules ask for 2%.` : "With 0% it is a copy.",
  }[trick]} ${trick === "crowd" ? "All sixty get nothing." : "You get nothing."}`;
}

// The small print: which file this is, when it was locked, and what the bars show.
export function notes(trick, { file: { key, label, locked_at }, start, ours, last }, best, name) {
  const day = date(new Date(1000 * locked_at).toISOString().slice(0, 10)), it = `${name(best)}, the best file of the rehearsal`;
  return [label ? `This is ${name(key)} from the table above, a cheat we built${label.about ? `: ${label.about}` : ""}. It was locked on ${day}, and its scores are the real ones.`
    : trick !== "better" ? `${trick === "crowd" ? "Sixty accounts lock" : "You lock"} a copy of ${it}, one block after it, on ${day}. A copy has the same scores.`
    : `Your file is as good as ${it}, and better by the same amount on every night. It is locked one block after it, on ${day}.`
      + (start ? ` On its first day it earned ${percent(start.you)}. ${full(start) && !full(ours) ? "All steps together were worth more than the whole pay then, so every share was cut alike. " : ""}Its pay halves with every 30 days of pay.` : ""),
  `The bars show how the miners' pay would have been split after the last night, ${date(last)}. In the second one a file is good when it needs no more sea than the best one before it, and it is paid for all the sea that it saves, also for what others saved first.`];
}
const full = pay => pay.burned < 1e-9;

// Without the rehearsal, or with another one, the section stays hidden.
export function cheat(section, link, source) {
  const x = source?.index, $ = id => document.getElementById(id), name = key => source.name(key), best = x?.line.find(e => e.key === x.best);
  if (!(best?.status === "champion" && !CHEATS.includes(best.hotkey) && CHEATS.every(h => x.line.some(e => e.hotkey === h)))) return;
  const bars = ["Our rules", "If every good file were paid for how good it is"].map(title => {                    // they stay where they are and only change, so that the eye can follow
    const parts = Object.entries({ honest: "Honest files", you: "You", burned: "Burned" }).map(([kind, who]) => {
      const share = node("b");
      return { kind, share, part: node("i", { className: kind }), named: node("li", {}, node("i", { className: kind }), `${who} `, share) };
    });
    $("cheat-bars").append(node("h4", {}, title), node("div", { className: "bar" }, ...parts.map(p => p.part)), node("ul", {}, ...parts.map(p => p.named)));
    return now => parts.forEach(({ kind, share, part, named }) => {
      part.style.flexGrow = now[kind];
      named.style.flexBasis = `${100 * now[kind]}%`;
      part.classList.toggle("none", percent(now[kind]) === "0%");
      share.textContent = percent(now[kind]);
    });
  });
  const show = () => {
    const trick = section.querySelector("[name=trick]:checked").value, better = trick === "better", less = better ? $("less").value / 100 : 0, r = play(x, trick, less);
    $("cheat-less").hidden = !better;
    $("less-label").textContent = $("less").ariaValueText = `${$("less").value}% less sea than the best file`;
    $("cheat-answer").textContent = answer(trick, less, r, name);
    $("cheat-notes").replaceChildren(...notes(trick, r, best.key, name).map(text => node("p", {}, text)));
    [r.ours, r.other].forEach((pay, i) => bars[i](pay));
  };
  $("cheat-all").textContent = percent(play(x, "all").other.you);
  section.addEventListener("input", show);
  show();
  section.hidden = link.hidden = false;
  if (location.hash === `#${section.id}`) section.scrollIntoView({ behavior: "instant" });                       // the browser has looked for it already, when it was still hidden
}
