// The home exam: how much sea a team of networks needs, on nights that none of them has seen, against the file to beat.
// The same numbers as in src/lastping/score.py and src/lastping/validator.py. A team is an average: every member draws its own ellipse.

const SPREAD = 0.01, UNIT = 10, ONE_QUESTION = 3, REACH = [24, 48, 72].map(h => 260 / 24 * (h + 3));
const LEAN = 0.95, WIDE = 5;                                             // as in learn.c: five numbers for one ellipse
const FLOOR = REACH.map(r => SPREAD / (Math.PI * r * r)), limit = x => Math.max(-4, Math.min(4, x));

// Probability per km2 that one network gave to the true place of every question, NaN where nobody knows the place.
export function densities(answers, y, days) {
  const out = new Float32Array(answers.length / WIDE);
  for (let i = 0; i < out.length; i++) {
    const o = i * WIDE, d = UNIT * days[i], [s, t, turn] = axes(answers, o, d), x = (y[i * 2] - answers[o]) * d, z = (y[i * 2 + 1] - answers[o + 1]) * d, c = Math.cos(turn), n = Math.sin(turn);
    const a = (x * c + z * n) / s, b = (z * c - x * n) / t;
    out[i] = (1 + (a * a + b * b) / 4) ** -3 / (2 * Math.PI * s * t);
  }
  return out;
}

// Two sizes and a lean become the longer axis, the shorter one, and the angle of the longer one. No size is below 1 km, as the validators count it.
function axes(answers, o, d) {
  const a = (Math.exp(limit(answers[o + 2])) * d) ** 2, b = (Math.exp(limit(answers[o + 3])) * d) ** 2, l = LEAN * Math.tanh(answers[o + 4]);
  const half = (a - b) / 2, side = l * Math.sqrt(a * b), long = (a + b) / 2 + Math.hypot(half, side);
  return [Math.max(Math.sqrt(long), 1), Math.max(Math.sqrt(a * b * (1 - l * l) / long), 1), Math.atan2(side, half) / 2];
}

// The ellipse that one network draws for question i, k = 0, 1, 2 for the three times: [weight, east km, north km, size 1, size 2, angle], as area.js wants it.
// The network sees every question turned and perhaps mirrored. `turn` says how, so that the answer can be turned back.
export function ellipse(answers, i, k, days, [u, v, flip]) {
  const o = (i * 3 + k) * WIDE, d = UNIT * days, x = answers[o] * d, y = answers[o + 1] * d * flip, [s, t, turn] = axes(answers, o, d);
  return [1, x * u - y * v, x * v + y * u, s, t, Math.atan2(v, u) + turn * flip];
}

// What an answer costs that gave the true place the density p, k = 0, 1, 2 for the three times.
export const loss = (p, k) => -Math.log((1 - SPREAD) * p + FLOOR[k]);

// Mean loss of a team on each night. `exam` has { night: which night every row belongs to, nights: how many, yard: the loss of the strong formula }.
export function marks(team, { night, nights, yard }) {
  const sum = new Float64Array(nights), n = new Float64Array(nights);
  for (let i = 0; i < yard.length; i++) {
    let p = 0;
    for (const d of team) p += d[i];
    if (p !== p) continue;
    const v = loss(p / team.length, i % 3), z = yard[i], k = night[i / 3 | 0];
    sum[k] += z + Math.max(-ONE_QUESTION, Math.min(ONE_QUESTION, v - z)); n[k]++;
  }
  return sum.map((s, k) => s / n[k]);
}

// Less sea than the file to beat, as a share: -0.16 is 16% less.
export function ahead(team, exam) {
  const m = marks(team, exam);
  return Math.exp(m.reduce((s, v, k) => s + v - exam.bar[k], 0) / m.length) - 1;
}

// The best team of so many: start with the best one, then always add the one that helps most, then swap as long as that helps.
export function choose(pool, exam, size) {
  const team = [], worth = list => ahead(list.map(i => pool[i]), exam);
  while (team.length < Math.min(size, pool.length)) team.push(best(pool.map((_, i) => i).filter(i => !team.includes(i)), i => worth([...team, i])).item);
  let now = worth(team);
  for (let k = 0, still = 0; still < team.length && k < 40; k++) {
    const place = k % team.length, other = best(pool.map((_, i) => i).filter(i => !team.includes(i)), i => worth(team.with(place, i)));
    if (other && other.value < now - 1e-6) { team[place] = other.item; now = other.value; still = 0; } else still++;
  }
  return { team, ahead: now };
}

function best(items, value) {
  let top = null;
  for (const item of items) { const v = value(item); if (!top || v < top.value) top = { item, value: v }; }
  return top;
}
