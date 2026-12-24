// The pay rule once more, for the browser. The same as `pay` in src/lastping/line.py, with the numbers of src/lastping/config.py.
const FULL_PAY = Math.log(4 / 3), HALF_LIFE_DAYS = 30, PAY_DAYS = 14;

// Only the step below the best earlier file is paid, on the latest 14 nights after the newest champion's lock. And every bit of the way
// has a meter that runs on the days on which a file on the line holds it, and is never set back.
export function shares({ line, scores }) {
  const nights = Object.keys(scores).sort(), out = {};
  const held = last => {
    const on = line.filter(e => e.base || e.status === "champion" && e.days.at(-1) <= last), stretches = [];
    const newest = Math.max(...on.filter(e => !e.base).map(e => e.locked_at * 1000));
    const window = nights.filter(n => n <= last && Date.parse(n) > newest).slice(-PAY_DAYS);
    const mean = e => window.reduce((s, n) => s + (scores[n][e.key] ?? scores[n][on[0].key])[0], 0) / window.length;
    const ours = Math.min(...on.filter(e => e.base).map(mean));
    let best = ours;
    for (const e of on) if (!e.base && mean(e) < best) { stretches.push([e.key, ours - best, ours - mean(e)]); best = mean(e); }
    return stretches;
  };
  if (!nights.length) return out;
  const paid = nights.slice(1).map((next, i) => [Math.max(0, ...held(nights[i]).map(([, , to]) => to)), (Date.parse(next) - Date.parse(nights[i])) / 864e5]);
  for (const [key, low, high] of held(nights.at(-1))) {
    const cuts = [low, ...new Set(paid.map(([lead]) => lead).filter(v => low < v && v < high)), high].sort((a, b) => a - b);
    out[key] = cuts.slice(1).reduce((sum, to, i) => {
      const days = paid.reduce((s, [lead, n]) => s + (lead >= to ? n : 0), 0);
      return sum + (to - cuts[i]) / FULL_PAY * 0.5 ** (days / HALF_LIFE_DAYS);
    }, 0);
  }
  const total = Object.values(out).reduce((s, v) => s + v, 0);
  for (const k in out) out[k] /= Math.max(1, total);
  return out;
}
