// What to train next. First five networks that practise: they never see the nights of the home exam, so their mark is honest. Then the
// same five once more with all nights, for the file. After that the search goes on: other recipes, and a better team whenever there is one.
export const TEAM = 5;
export const RECIPE = { layers: [384, 384], rate: 2e-3, decay: 0.3, drop: 0.05, looks: 4e6 };

// `nets` are all networks so far, finished or not. `team` is the team that did best in practice, none at the start.
export function next(nets, id, team, first = RECIPE, dice = random) {
  const practice = nets.filter(n => n.set === "practice"), twins = new Set(nets.filter(n => n.set === "all").map(n => n.of));
  const lonely = practice.length >= TEAM && (team ?? practice.slice(0, TEAM)).find(n => !twins.has(n.id));
  if (lonely) return { ...lonely.recipe, recipe: lonely.recipe, id, of: lonely.id, set: "all", seed: seed(dice) };
  const recipe = practice.length < TEAM ? first : other(practice, dice);
  return { ...recipe, recipe, id, set: "practice", seed: seed(dice) };
}

const seed = dice => 1 + Math.floor(dice() * 0x7ffffffe);
const random = () => crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32;

// Around the recipe of a good network one thing changes a little.
function other(practice, dice) {
  const good = practice.filter(n => n.mark !== undefined).sort((a, b) => a.mark - b.mark), from = (good[Math.floor(dice() ** 2 * good.length)] ?? practice[0]).recipe;
  const what = ["rate", "decay", "drop", "looks"][Math.floor(dice() * 4)], by = Math.exp((dice() - 0.5) * 1.4);
  return { ...from, [what]: what === "drop" ? Math.min(0.5, from.drop * by) : from[what] * by };
}
