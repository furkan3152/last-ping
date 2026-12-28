// What to train next. First five networks that practise: they never see the nights of the home exam, so their mark is honest. Then the
// same five once more with all nights, for the file. After that the search goes on: other recipes, and a better team whenever there is one.
export const TEAM = 5;

// The ways of learning that a miner chooses from. `older` asks for all nights that there are, not only for the winter ones. `looks` is how long one network
// learns. With `line` a network learns only what the best straight line leaves open.
// What each of them has brought us stands in docs/evidence.md.
export const WAYS = {
  quick: { megabytes: 107, time: "about half an hour" },
  year: { older: true, looks: 12e6, megabytes: 218, time: "one to two hours" },
  physics: { older: true, looks: 12e6, line: true, megabytes: 218, time: "one to two hours" },
  slow: { older: true, looks: 24e6, megabytes: 218, time: "three to four hours" },
};
export const known = way => Object.hasOwn(WAYS, way ?? "") ? way : "quick";

export const RECIPE = { layers: [384, 384], pairs: 128, rate: 2e-3, decay: 0.3, drop: 0.02, looks: 4e6 };

// Has this way still to show what it can do? Not any more, once five of its networks have practised.
export const untried = (nets, way) => nets.filter(n => n.set === "practice" && known(n.way) === way).length < TEAM;

// `nets` are all networks so far, finished or not. `team` is the team that did best in practice, none at the start. The networks of another way stay,
// and the best five may come from several ways. But a new way first shows what it can do, with five networks of its own. `given` changes the recipe, for tests.
export function next(nets, id, team, given = {}, dice = random, way = "quick") {
  const fresh = untried(nets, way), practice = nets.filter(n => n.set === "practice" && known(n.way) === way), twins = new Set(nets.filter(n => n.set === "all").map(n => n.of));
  const lonely = !fresh && (team ?? practice.slice(0, TEAM)).find(n => !twins.has(n.id));
  if (lonely) return { ...lonely.recipe, recipe: lonely.recipe, way: known(lonely.way), id, of: lonely.id, set: "all", seed: seed(dice) };
  const recipe = fresh ? { ...RECIPE, looks: WAYS[way].looks ?? RECIPE.looks, ...given } : other(practice, dice);
  return { ...recipe, recipe, way, id, set: "practice", seed: seed(dice) };
}

const seed = dice => 1 + Math.floor(dice() * 0x7ffffffe);
const random = () => crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32;

// Around the recipe of a good network one thing changes a little.
function other(practice, dice) {
  const good = practice.filter(n => n.mark !== undefined).sort((a, b) => a.mark - b.mark), from = (good[Math.floor(dice() ** 2 * good.length)] ?? practice[0]).recipe;
  const what = ["rate", "decay", "drop", "looks"][Math.floor(dice() * 4)], by = Math.exp((dice() - 0.5) * 1.4);
  return { ...from, [what]: what === "drop" ? Math.min(0.5, from.drop * by) : from[what] * by };
}
