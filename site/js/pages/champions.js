// Who is in the race, what it earns, who votes, and a place to try to cheat.
import { champions, voters, young } from "../champions.js";
import { cheat } from "../cheat.js";
import { $, openRecord } from "../page.js";

const { live, rehearsal, sources } = await openRecord();
if (sources.length) {
  young($("live"), live);
  champions($("lines"), live, rehearsal);
  voters($("voters"), live);
  cheat($("cheat"), $("to-cheat"), rehearsal);
}
