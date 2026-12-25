// Numbers in 16 bits, as ONNX knows them. Few browsers can do this themselves.
const f = new Float32Array(1), i = new Uint32Array(f.buffer);

// The 16 bits of a number, rounded to the nearest one, to the even one in the middle.
export function bits(x) {
  f[0] = x;
  const v = i[0], sign = v >>> 16 & 0x8000, e = v >>> 23 & 255;
  let m = v & 0x7fffff;
  if (e === 255) return sign | (m ? 0x7e00 : 0x7c00);
  const k = e - 112;
  if (k >= 31) return sign | 0x7c00;
  if (k > 0) return sign + (k << 10) + (m >>> 13) + round(m & 0x1fff, 0x1000, m >>> 13 & 1);       // a carry goes on into the exponent, as it should
  if (k < -10) return sign;
  m |= 0x800000;
  const s = 14 - k;
  return sign + (m >>> s) + round(m & (1 << s) - 1, 1 << s - 1, m >>> s & 1);
}
const round = (rest, middle, odd) => rest > middle || rest === middle && odd ? 1 : 0;

export function number(h) {
  const s = h & 0x8000 ? -1 : 1, e = h >>> 10 & 31, m = h & 1023;
  return e === 31 ? (m ? NaN : s * Infinity) : e ? s * 2 ** (e - 25) * (1024 + m) : s * 2 ** -24 * m;
}

// Round a whole list in place.
export function half(list) { for (let k = 0; k < list.length; k++) list[k] = number(bits(list[k])); return list; }
