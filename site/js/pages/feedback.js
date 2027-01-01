// What the miners say, straight from the chain.
import { blockNamed } from "../chain.js";
import { short } from "../data.js";
import { node } from "../dom.js";
import { readSaid } from "../said.js";
import { date } from "../words.js";
import { $, number, openRecord } from "../page.js";

const { live } = await openRecord(), { network, netuid } = live?.index.netuid ? live.index : { network: "test", netuid: +document.documentElement.dataset.subnet };
try {
  const { said, times, node: where, block } = await readSaid({ network, netuid });
  const draw = () => $("said").replaceChildren(...said.map(v => {
    const label = live?.index.line.find(e => e.hotkey === v.hotkey)?.label, time = v.at && new Date(v.at).toISOString();
    return node("li", {}, node("blockquote", { dir: "auto" }, v.text), node("p", {}, node("strong", { title: v.hotkey }, label?.name ?? short(v.hotkey)), label?.name ? ` (${short(v.hotkey)})` : v.name ? `, calls itself ${v.name}` : "", label?.ours ? ", our own team" : "", ". Signed in ",
      blockNamed(network, v.block), time ? ` on ${date(time.slice(0, 10))} at ${time.slice(11, 16)} UTC` : ""));
  }));
  draw();
  $("said-state").textContent = said.length ? `Your browser has just read this from ${new URL(where).host}, a public node, at block ${number(block)}.`
    : `Nobody has written anything yet. Your browser has just asked ${new URL(where).host}, a public node, at block ${number(block)}.`;
  times(draw).catch(e => console.info(e));                                // the time is an extra: without it the number of the block still stands there
} catch (e) {
  console.info(e);
  $("said-state").textContent = `The chain could not be asked here: ${e.message}. Please load the page again in a minute.`;
  $("said-state").className = "bad";
}
