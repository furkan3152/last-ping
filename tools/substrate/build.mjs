// Makes site/vendor/substrate.min.mjs, the parts of other people's libraries with which site/js/mine makes keys and transactions.
// package-lock.json pins every package by its hash, so that anybody can build the same bytes again and see no difference here:
//
//   cd tools/substrate && npm ci --ignore-scripts && node build.mjs && git diff --stat ../../site/vendor
import { build } from "esbuild";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const { dependencies: { esbuild, ...parts } } = JSON.parse(await readFile(new URL("package.json", import.meta.url)));
const contents = `
  export { getPublicKey, secretFromSeed, sign, verify } from "@scure/sr25519";
  export { entropyToMnemonic } from "@scure/bip39";
  export { wordlist } from "@scure/bip39/wordlists/english.js";
  export { createBase58check } from "@scure/base";
  export { pbkdf2 } from "@noble/hashes/pbkdf2.js";
  export { sha256, sha512 } from "@noble/hashes/sha2.js";
  export { AccountId, Blake2256, Vector, compact, decAnyMetadata, getSs58AddressInfo, u32, unifyMetadata } from "@polkadot-api/substrate-bindings";
  export { getDynamicBuilder, getLookupFn } from "@polkadot-api/metadata-builders";
  export { fromHex, mergeUint8, toHex } from "@polkadot-api/utils";`;
const from = Object.entries(parts).map(([name, version]) => `${name} ${version}`).join(", ");
await build({
  stdin: { contents, resolveDir: import.meta.dirname }, outfile: fileURLToPath(new URL("../../site/vendor/substrate.min.mjs", import.meta.url)),
  bundle: true, minify: true, format: "esm", platform: "neutral", target: "es2022",
  banner: { js: `// Built by tools/substrate/build.mjs from ${from} and what they need. Licences: LICENSES.txt` },
});
