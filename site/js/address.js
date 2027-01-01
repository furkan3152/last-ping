// The address of an account, made from its 32 bytes. The last two bytes of an address guard against typing errors, and they are the beginning of a BLAKE2b hash (RFC 7693).
const LETTERS = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz", NETWORK = 42, FULL = (1n << 64n) - 1n;
const START = ["6a09e667f3bcc908", "bb67ae8584caa73b", "3c6ef372fe94f82b", "a54ff53a5f1d36f1", "510e527fade682d1", "9b05688c2b3e6c1f", "1f83d9abfb41bd6b", "5be0cd19137e2179"].map(v => BigInt("0x" + v));
const ORDER = ["0123456789abcdef", "ea489fd61c02b753", "b8c052fdae367194", "7931dcbe265a40f8", "905724afe1bc683d", "2c6a0b834d75fe19", "c51fed4a0763928b", "db7ec13950f4862a", "6fe9b308c2d714a5", "a2847615fb9e3cd0"];
const WAYS = [[0, 4, 8, 12], [1, 5, 9, 13], [2, 6, 10, 14], [3, 7, 11, 15], [0, 5, 10, 15], [1, 6, 11, 12], [2, 7, 8, 13], [3, 4, 9, 14]];

// BLAKE2b with 64 bytes, for at most 128 bytes: more is never needed here. Gives the first of its eight numbers.
function begin(data) {
  const m = Array.from({ length: 16 }, (_, i) => Array.from({ length: 8 }, (_, k) => BigInt(data[i * 8 + k] ?? 0) << BigInt(8 * k)).reduce((a, b) => a | b)), first = START[0] ^ 0x01010040n;
  const v = [first, ...START.slice(1), ...START], turn = (x, n) => (x >> n | x << 64n - n) & FULL;
  v[12] ^= BigInt(data.length);
  v[14] ^= FULL;
  for (let r = 0; r < 12; r++) WAYS.forEach(([a, b, c, d], i) => {
    for (const [k, x, y] of [[0, 32n, 24n], [1, 16n, 63n]]) {
      v[a] = v[a] + v[b] + m[parseInt(ORDER[r % 10][2 * i + k], 16)] & FULL;
      v[d] = turn(v[d] ^ v[a], x);
      v[c] = v[c] + v[d] & FULL;
      v[b] = turn(v[b] ^ v[c], y);
    }
  });
  return first ^ v[0] ^ v[8];
}

export function addressOf(raw) {
  const body = [NETWORK, ...raw.match(/../g).map(v => parseInt(v, 16))], check = begin([...new TextEncoder().encode("SS58PRE"), ...body]);
  let n = [...body, Number(check & 255n), Number(check >> 8n & 255n)].reduce((a, b) => a * 256n + BigInt(b), 0n), address = "";
  for (; n; n /= 58n) address = LETTERS[n % 58n] + address;
  return address;
}
