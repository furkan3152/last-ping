// Reads numpy's own files: a .npz is a zip of .npy.
import { bytes } from "./bytes.js";

const text = new TextEncoder();

export async function npz(url) {
  const buffer = await bytes(url), v = new DataView(buffer), out = {};
  let end = buffer.byteLength - 22;
  while (v.getUint32(end, true) !== 0x06054b50) end--;
  for (let n = v.getUint16(end + 10, true), at = v.getUint32(end + 16, true); n; n--) {
    const [size, start] = [v.getUint32(at + 20, true), v.getUint32(at + 42, true)], [a, b, c] = [28, 30, 32].map(k => v.getUint16(at + k, true));
    const name = new TextDecoder().decode(new Uint8Array(buffer, at + 46, a)), from = start + 30 + v.getUint16(start + 26, true) + v.getUint16(start + 28, true);
    const packed = new Blob([new Uint8Array(buffer, from, size)]);
    out[name.replace(".npy", "")] = npy(await (v.getUint16(at + 10, true) ? new Response(packed.stream().pipeThrough(new DecompressionStream("deflate-raw"))) : packed).arrayBuffer());
    at += 46 + a + b + c;
  }
  return out;
}

function npy(buffer) {
  const v = new DataView(buffer), from = v.getUint8(6) > 1 ? 12 : 10, n = from === 12 ? v.getUint32(8, true) : v.getUint16(8, true);
  const head = new TextDecoder().decode(new Uint8Array(buffer, from, n)), body = buffer.slice(from + n);
  const kind = /'descr': '([^']+)'/.exec(head)[1], shape = /'shape': \(([^)]*)\)/.exec(head)[1].split(",").filter(s => s.trim()).map(Number);
  if (kind[1] === "U") {
    const letters = new Uint32Array(body), size = +kind.slice(2);
    return { kind: "text", shape, values: Array.from({ length: letters.length / size }, (_, i) => String.fromCodePoint(...letters.subarray(i * size, (i + 1) * size)).replace(/\0+$/, "")) };
  }
  return { kind, shape, values: new ({ "<f4": Float32Array, "<f8": Float64Array, "<i8": BigInt64Array, "|i1": Int8Array }[kind])(body) };
}

// SHA-256 of names, types, shapes and values, as content_hash in src/lastping/geo.py
export async function contentHash(arrays) {
  const parts = Object.keys(arrays).sort().flatMap(name => {
    const { kind, shape, values } = arrays[name], body = kind === "text" ? text.encode(values.join("\0")) : new Uint8Array(values.buffer);
    return [text.encode(`${name}|${kind}|(${shape.join(", ")}${shape.length === 1 ? "," : ""})|${body.length}|`), body];
  });
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256", await new Blob(parts).arrayBuffer()))].map(b => b.toString(16).padStart(2, "0")).join("");
}
