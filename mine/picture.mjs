// What the console shows. In a terminal one picture that is drawn again in its place, in a log file a line whenever something has happened.
import { steps } from "../site/js/mine/steps.js";
import { complaint, less, words as w } from "../site/js/mine/words.js";

const paint = (code, text) => `\x1b[${code}m${text}\x1b[0m`, bold = t => paint(1, t), soft = t => paint(2, t), blue = t => paint(34, t), pink = t => paint(35, t), red = t => paint(31, t);
const LEFT = 0.06, RIGHT = -0.2;                                         // the ends of the line on which the networks move

export function picture(out, { key, page }) {
  const live = out.isTTY;
  let lines = 0, gone = false;
  out.on("error", () => { gone = true; });                               // the window was closed

  // Cut into lines of at most `wide` letters. A word that is longer goes on in the next line.
  const wrap = (text, wide) => text.split(" ").flatMap(word => word.match(new RegExp(`.{1,${wide}}`, "g")) ?? []).reduce((all, word) => {
    const last = all.at(-1);
    if (last && `${last} ${word}`.length > wide) all.push(word); else all[all.length - 1] = last ? `${last} ${word}` : word;
    return all;
  }, [""]);

  // Here are no buttons, so the way to the coins is said in words.
  const way = v => Object.entries(steps(v)).map(([id, s]) => ({ ...s, name: w[id], ...s.ask && { text: v.coins > 0 ? s.text : w.coinsConsole, more: [v.coldkey, "https://taoswap.org/testnet-faucet"] } }));
  const handed = v => v.locks.some(l => l.sent);

  function draw(v) {
    const W = Math.max(40, Math.min(out.columns || 80, 92)), wide = W - 7;
    let rows = [], spare = 0;                                            // every line knows how easily it can be spared, for a window with few lines
    const put = (...x) => { for (const text of x) rows.push({ text, spare: text ? spare : 5 }); };
    put("", `  ${bold("Last Ping")}  ${soft(`${v.name ? `${v.name}, ` : ""}${v.chosen ? `${w.ways[v.chosen].name}, ` : ""}Bittensor testnet, subnet 775`)}`, "");
    way(v).forEach((s, i) => {
      put(`  ${s.state === 2 ? blue("✓") : s.state ? pink(String(i + 1)) : soft(String(i + 1))}  ${s.state ? bold(s.name) : soft(s.name)}`);
      spare = s.state ? 0 : 4;
      for (const line of wrap(s.text, wide)) put(`     ${s.state ? line : soft(line)}`);
      spare = 0;
      if (typeof s.bar === "number") { const n = Math.min(40, wide), full = Math.round(n * s.bar); put(`     ${blue("━".repeat(full))}${soft("━".repeat(n - full))}`); }
      for (const line of s.more || []) put(...wrap(line, wide).map(l => `     ${bold(l)}`));
      put("");
    });
    const all = [...v.nets.filter(n => n.set === "practice").map(n => ({ at: n.mark, done: true })), ...Object.values(v.glimpses).map(g => ({ at: g.mark }))].sort((a, b) => a.at - b.at).slice(0, 6), n = Math.max(20, Math.min(44, W - 50));
    if (all.length) {
      put(`  ${bold(w.nets)}`);
      spare = 4;
      put(...wrap(w.netsConsole, wide).map(l => `  ${soft(l)}`));
      spare = 3;
      const line = (at, sign) => { const x = Math.round((LEFT - Math.max(RIGHT, Math.min(LEFT, at))) / (LEFT - RIGHT) * n), zero = Math.round(LEFT / (LEFT - RIGHT) * n); return [...Array(n + 1)].map((_, i) => i === x ? sign : i === zero ? soft("│") : soft("·")).join(""); };
      for (const a of all) put(`     ${line(a.at, a.done ? blue("●") : blue("○"))}  ${less(a.at)}`);
      spare = 0;
      if (v.team) put(`     ${line(v.team.ahead, pink("◆"))}  ${bold(less(v.team.ahead))}  ${pink(w.team)}`);
      put("");
    }
    if (v.trouble) put(...wrap(complaint(v.trouble), wide).map(l => `  ${red(l)}`), "");
    [[v.rest ? w.rest(v.chosen) : w.closeConsole, 1], [w.keyConsole(key, page), 2], ...handed(v) ? [[w.leaveConsole, 1], [w.tellConsole, 3]] : []].forEach(([text, easily]) => { spare = easily; put(...wrap(text, wide).map(l => `  ${soft(l)}`)); });
    put("");
    for (let k = 5; k && rows.length >= (out.rows || Infinity); k--) rows = rows.filter(r => r.spare !== k);
    out.write(`${lines ? `\x1b[${lines}A` : ""}\x1b[?25l\x1b[?7l${rows.map(r => `\r${r.text}\x1b[K`).join("\n")}\x1b[J\n\x1b[?7h`);        // in a narrow window a line is cut and never becomes two
    lines = rows.length;
  }

  // For a log file: every sentence once, when it is a new one. Minutes and per cent do not count.
  const told = new Map();
  function tell(what, text) {
    const kind = text.replace(/[\d.,:%]+/g, "#");
    if (told.get(what) === kind) return;
    told.set(what, kind);
    if (text) out.write(`${new Date().toISOString().slice(0, 16)}  ${text}\n`);
  }
  function log(v) {
    if (v.coldkey) tell("key", w.keyConsole(key, page));
    for (const s of way(v)) if (s.state) tell(s.name, [`${s.name}: ${s.text}`, ...s.more || []].join(" "));
    tell("trouble", v.trouble ? complaint(v.trouble) : "");
    if (handed(v)) { tell("leave", w.leaveConsole); tell("form", w.tellConsole); }
  }

  return { show: v => { if (!gone) (live ? draw : log)(v); }, away: () => { gone = true; }, end: () => { if (live && !gone) out.write("\x1b[?25h"); } };
}
