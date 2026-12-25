// What stands behind an address on the web. Under Node it may also be a file on this computer.
export async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw Object.assign(new Error(`${r.status} ${url}`), { status: r.status });
  return r;
}

export async function bytes(url) {
  if (!`${url}`.startsWith("file:")) return (await get(url)).arrayBuffer();
  const { buffer, byteOffset, byteLength } = await (await import("node:fs/promises")).readFile(new URL(url));
  return buffer.slice(byteOffset, byteOffset + byteLength);
}
