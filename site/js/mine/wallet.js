// The keys of a miner. They are made here, on the miner's own computer, and nothing in this file sends anything anywhere.
// There are two, as everywhere on Bittensor: the coldkey pays and signs, the hotkey is the name of the miner in the subnet. Each one comes from its own twelve
// words, in the way of Substrate and btcli, so the words open the same accounts there.
import {
  AccountId, createBase58check, entropyToMnemonic, getPublicKey, getSs58AddressInfo, pbkdf2, secretFromSeed, sha256, sha512, sign, wordlist,
} from "../../vendor/substrate.min.mjs";

const NETWORK = 42, SIZE = 16;                                          // the number in front of every address, and the bytes behind twelve words
const coder = createBase58check(sha256), address = AccountId(NETWORK);

// Substrate stretches the bytes behind the words and not, as other wallets do, the words themselves.
const keyOf = entropy => secretFromSeed(pbkdf2(sha512, entropy, new TextEncoder().encode("mnemonic"), { c: 2048, dkLen: 64 }).subarray(0, 32));

function walletOf(bytes) {
  const [cold, hot] = [bytes.subarray(0, SIZE), bytes.subarray(SIZE)], name = entropy => address.dec(getPublicKey(keyOf(entropy)));
  return {
    secret: coder.encode(bytes), coldkey: name(cold), hotkey: name(hot),
    words: { coldkey: entropyToMnemonic(cold, wordlist), hotkey: entropyToMnemonic(hot, wordlist) },
  };
}

function bytesOf(secret) {
  try {
    const bytes = coder.decode(String(secret).replace(/\s/g, ""));
    if (bytes.length === 2 * SIZE) return bytes;
  } catch { /* a letter that cannot be there, or the checksum at the end does not fit */ }
  throw new Error("This key is damaged: a letter is wrong or missing. Copy it again from your backup, from the first letter to the last.");
}

export async function newWallet() { return walletOf(crypto.getRandomValues(new Uint8Array(2 * SIZE))); }

export async function openWallet(secret) { return walletOf(bytesOf(secret)); }

export function addressOk(text) {
  const { isValid, ss58Format, publicKey } = typeof text === "string" ? getSs58AddressInfo(text) : {};
  return !!isValid && ss58Format === NETWORK && publicKey.length === 32;
}

// What signs the transactions of a wallet.
export function coldkeyOf({ secret }) {
  const key = keyOf(bytesOf(secret).subarray(0, SIZE));
  return { address: address.dec(getPublicKey(key)), sign: message => sign(key, message) };
}
