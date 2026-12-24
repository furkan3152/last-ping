// The pay rule once more, for the browser. The same as `pay` in src/lastping/line.py, with the numbers of src/lastping/config.py.
const sum = list => list.reduce((s, v) => s + v, 0);
export const FULL_PAY = Math.log(4 / 3), HALF_LIFE_DAYS = 30, PAY_DAYS = 14;

// Only the step below the best earlier file is paid, on the latest 14 nights after the newest champion's lock. And every bit of the way
// has a meter that runs on the days on which a file on the line holds it, and is never set back. On a night without a valid answer a file adds
// nothing: it counts like the best file before it.
export function shares({ line, scores }) {
  const nights = Object.keys(scores).sort(), out = {};
  const held = last => {
    const on = line.filter(e => e.base || e.status === "champion" && e.days.at(-1) <= last), stretches = [];
    const newest = Math.max(...on.filter(e => !e.base).map(e => e.locked_at * 1000));
    const window = nights.filter(n => n <= last && Date.parse(n) > newest).slice(-PAY_DAYS);
    let ahead = on.filter(e => e.base).map(e => window.map(n => (scores[n][e.key] ?? scores[n][on[0].key])[0])).sort((a, b) => sum(a) - sum(b))[0];
    const ours = sum(ahead), lead = own => (ours - sum(own)) / window.length;
    for (const e of on) {
      const own = window.map((n, i) => scores[n][e.key]?.[0] ?? ahead[i]);
      if (sum(own) < sum(ahead)) { stretches.push([e.key, lead(ahead), lead(own)]); ahead = own; }
    }
    return stretches;
  };
  if (!nights.length) return out;
  const paid = nights.slice(1).map((next, i) => [Math.max(0, ...held(nights[i]).map(([, , to]) => to)), (Date.parse(next) - Date.parse(nights[i])) / 864e5]);
  for (const [key, low, high] of held(nights.at(-1))) {
    const cuts = [low, ...new Set(paid.map(([lead]) => lead).filter(v => low < v && v < high)), high].sort((a, b) => a - b);
    out[key] = sum(cuts.slice(1).map((to, i) => {
      const days = sum(paid.map(([lead, n]) => lead >= to ? n : 0));
      return (to - cuts[i]) / FULL_PAY * 0.5 ** (days / HALF_LIFE_DAYS);
    }));
  }
  const total = sum(Object.values(out));
  for (const k in out) out[k] /= Math.max(1, total);
  return out;
}
