// What the miners say about Last Ping. They write it to the chain with the key of their miner, and every browser reads it there, from a public node. Nothing of ours is in between.
import { addressOf } from "./address.js";
import { reach, two } from "./chain.js";

export const SAY = { channel: 2, prefix: "lastping1:say:", most: 512 };                                     // the lock of a file stands in channel 1 of the same place (src/lastping/config.py)
export const room = text => SAY.most - new TextEncoder().encode(SAY.prefix + tidy(text)).length;            // so many bytes are left

// Without marks that nobody sees, which could turn the direction of a line around or hide something, and without towers of accents. The two that stay join letters and pictures.
export function tidy(text) {
  const clean = text.replace(/\r\n?/g, "\n").replace(/\t/g, " ").replace(/[^\P{C}\n\u200c\u200d]/gu, "").replace(/(\p{M}{4})\p{M}+/gu, "$1").replace(/\n{3,}/g, "\n\n").trim();
  return /[\p{L}\p{N}\p{P}\p{S}]/u.test(clean.replace(/[\u115f\u1160\u2800\u3164\uffa0]/g, "")) ? clean : "";
}

const LOCKS = "ca407206ec1ab726b2636c4b145ac2879c5c69a0275b3557148363741c6560ca", PAGE = 1000, AT_ONCE = 20;    // where the chain keeps Commitments.ChannelCommitmentOf
const bytesOf = hex => Uint8Array.from(hex.slice(2).match(/../g) ?? [], v => parseInt(v, 16)), little = b => b.reduceRight((n, v) => n * 256 + v, 0);

// The deposit (8 bytes), the block (4), how many fields there are (1), and the first field, if it is a plain text: kind 1 to 129 has 0 to 128 bytes, kind 136 has its length in front, in one, two or four bytes.
export function plain(hex) {
  const b = bytesOf(hex), kind = b[13], long = kind === 136, wide = [1, 2, 4][b[14] & 3], start = long ? 14 + wide : 14, size = long ? little(b.subarray(14, 14 + wide)) >>> 2 : kind - 1;
  if (!b[12] || !(long || kind >= 1 && kind <= 129) || start + size > b.length) return null;
  try { return { block: little(b.subarray(8, 12)), text: new TextDecoder("utf-8", { fatal: true }).decode(b.subarray(start, start + size)) }; } catch { return null; }
}

// The first transaction of every block sets its clock. A node that has forgotten the old state still has the block.
const clock = first => { const [, time] = first?.match(/^0x280[45]02000b([0-9a-f]{12})$/) ?? []; return time ? little(bytesOf("0x" + time)) : null; };

// [{ hotkey, name, text, block }], the newest first. `name` stands in the address of the file, and everybody can write there what they like. `times` adds `at` to them, which takes longer.
export async function readSaid({ network, netuid }) {
  const place = "0x" + LOCKS + two(netuid), { ask, node, answers: [head, first] } = await reach(network, [["chain_getHeader"], ["state_getKeysPaged", place, PAGE]]), keys = [...first];
  for (let more = first; more.length === PAGE;) { [more] = await ask(["state_getKeysPaged", place, PAGE, keys.at(-1)]); keys.push(...more); }
  const found = [];
  for (let i = 0; i < keys.length; i += PAGE) {
    const [[{ changes }]] = await ask(["state_queryStorageAt", keys.slice(i, i + PAGE)]);
    found.push(...changes.filter(([, v]) => v).map(([k, v]) => ({ account: k.slice(-66, -2), channel: parseInt(k.slice(-2), 16), ...plain(v) })));
  }
  const names = new Map(found.filter(v => v.channel === 1).map(v => [v.account, v.text?.match(/\/f\/([a-z0-9-]{2,24})\/[0-9a-f]{16}\.onnx$/)?.[1]]));
  const said = found.filter(v => v.channel === SAY.channel && v.text?.startsWith(SAY.prefix)).map(v => ({ hotkey: addressOf(v.account), block: v.block, text: tidy(v.text.slice(SAY.prefix.length)), name: names.get(v.account) }))
    .filter(v => v.text).sort((a, b) => b.block - a.block);
  async function times(change) {
    for (let i = 0; i < said.length; i += AT_ONCE) {
      const some = said.slice(i, i + AT_ONCE);
      const hashes = await ask(...some.map(v => ["chain_getBlockHash", v.block])), blocks = await ask(...hashes.map(h => ["chain_getBlock", h]));
      some.forEach((v, k) => { v.at = clock(blocks[k]?.block.extrinsics[0]); });
      change?.();
    }
  }
  return { said, times, node, block: parseInt(head.number, 16) };
}
