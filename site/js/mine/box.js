// The miner's side of the box, box/worker.js: where a file will stand, and how it gets there. Runs in a page and in Node.
const PATIENCE = 120;                                                   // seconds, for handing the file over and once more for seeing it there. Later no new try begins
const SLOWEST = 300;                                                    // seconds that one try may take: 3 MB are a lot for a slow line, or for one that three computers share
const KNOCK = 20;                                                       // seconds for the question whether anybody is there

// The address that goes into the lock, before the file is anywhere. `box` is a host, such as "lastping.pages.dev".
export const address = ({ box, name, seal }) => `https://${box}/f/${name}/${seal.slice(0, 16)}.onnx`;

const PLAIN = { ı: "i", ß: "ss", æ: "ae", œ: "oe", ø: "o", đ: "d", ł: "l" };             // the letters that do not fall apart into a plain one and a mark
// What a miner wants to be called, as it can stand in the address: 2 to 24 of a-z, 0-9 and -. Or null, if too little is left of it.
export function cleanName(text) {
  const letters = `${text ?? ""}`.toLowerCase().replace(/[ıßæœøđł]/g, c => PLAIN[c]).normalize("NFD").replace(/\p{M}/gu, "");
  const name = letters.replace(/[^a-z0-9]+/g, "-").replace(/^-/, "").slice(0, 24).replace(/-$/, "");
  return name.length > 1 ? name : null;
}

// The first of these hosts at which the box itself answers. Some providers close an address because of what others keep under the same name, so a box can have several.
export function reach(doors) {
  const knock = async host => {
    const { error } = await (await fetch(`https://${host}/`, { cache: "no-store", signal: AbortSignal.timeout(1000 * KNOCK) })).json();
    if (!/Last Ping/.test(error)) throw new Error("This is not the box.");                 // a provider may put a page of its own there
    return host;
  };
  return Promise.any(doors.map(knock)).catch(() => { throw Object.assign(new Error(`The box cannot be reached at ${doors.join(", ")}.`), { where: "closed" }); });
}

// Hands the file over, fetches it back and compares every byte. The lock has to be on its way to the chain already. Throws with a reason that can be shown.
// It goes through the host `door`, and its address stays the one in the lock.
// `onState` hears { step: "send" }, { step: "check" }, and between two tries { step: "wait", why, seconds }.
export async function put({ box, door = box, name, hotkey, seal, body, onState = () => {} }) {
  const url = address({ box, name, seal }), way = address({ box: door, name, seal }), bytes = new Uint8Array(body).slice();          // a copy of its own: a browser does not send memory that threads share
  await tries("send", [409, 429], onState, signal => fetch(way, { method: "PUT", headers: { "x-hotkey": hotkey }, body: bytes, signal }));
  const back = await tries("check", [404, 429], onState, async signal => {
    const r = await fetch(way, { cache: "no-store", signal });
    return r.ok ? { ok: true, bytes: new Uint8Array(await r.arrayBuffer()) } : r;
  });
  if (back.bytes.length !== bytes.length || back.bytes.some((v, i) => v !== bytes[i])) throw new Error(`The box gives back another file than the one it got. Do not rely on ${url}.`);
  return { url };
}

// Asks until the answer is a good one. What can change by itself is asked again: the numbers in `later`, trouble in the server, and no answer at all.
async function tries(step, later, onState, ask) {
  for (const end = Date.now() + 1000 * PATIENCE; ;) {
    onState({ step });
    const r = await ask(AbortSignal.timeout(1000 * SLOWEST)).catch(() => null);
    if (r?.ok) return r;
    const why = r ? (await r.json().catch(() => null))?.error ?? `The box answers with error ${r.status}.` : "The box does not answer.";
    if (r && r.status < 500 && !later.includes(r.status)) throw new Error(why);
    const seconds = Math.min(30, Math.max(2, +r?.headers.get("retry-after") || 5));         // as the box wishes, within reason
    if (Date.now() + 1000 * seconds > end) throw new Error(`${why} We have tried for two minutes. Trying again later does no harm.`);
    onState({ step: "wait", why, seconds });
    await new Promise(go => setTimeout(go, 1000 * seconds));
  }
}
