// Two ways to check us from the browser: recompute a night, or ask the chain.
import { NODES, chainAsker } from "../chain.js";
import { checker } from "../check.js";
import { date } from "../words.js";
import { $, finished, openRecord } from "../page.js";

const { live, sources } = await openRecord(), from = sources.find(s => s.nights(finished).length), night = from?.nights(finished).at(-1).night;
if (sources.length) $("check-night").textContent = (sources[0].nights(finished).at(-1) ?? sources[0].nights().at(-1))?.night ?? "all";
if (night) {
  $("check-run").textContent = `Recompute ${date(night)} here`;
  $("check-run").hidden = false;
  $("check-which").hidden = !from.index.replay;
  checker($("check-run"), $("check-out"), from, night);
}
if (live?.index.last_payment && NODES[live.index.network]) {
  $("chain-run").hidden = false;
  chainAsker($("chain-run"), $("chain-out"), live);
}
for (const [run, out, other] of [["check-run", "check-out", "chain-out"], ["chain-run", "chain-out", "check-out"]]) $(run).addEventListener("click", () => $(other).before($(out)));      // the newest answer stands first
