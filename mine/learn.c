// One small network learns here: three layers, cells that multiply, dropout, the loss of the exam, AdamW. No library. The same file is built for WebAssembly and for this machine.
#ifdef __wasm__
#include <wasm_simd128.h>
#define EXPORT(name) __attribute__((export_name(#name), used)) name
#define VL 4
#define MR 4
#define NV 2
#else
#include <math.h>
#define size_ fabsf
#define EXPORT(name) name
#if defined(__AVX512F__)
#define VL 16
#define MR 12
#define NV 2
#else
#define VL 8
#define MR 6
#define NV 2
#endif
#endif
typedef float f;
typedef unsigned u;
typedef f V __attribute__((vector_size(VL * 4)));
typedef f VU __attribute__((vector_size(VL * 4), aligned(4)));
typedef u W __attribute__((vector_size(VL * 4)));
#define load(p) (*(const VU *)(p))
#define store(p, v) (*(VU *)(p) = (v))
#define splat(x) ((V){} + (x))
#if defined(__wasm_relaxed_simd__)
#define MADD(a, b, c) ((V)wasm_f32x4_relaxed_madd((v128_t)(a), (v128_t)(b), (v128_t)(c)))
#elif defined(__wasm__)
#define MADD(a, b, c) ((a) * (b) + (c))
#else
#define MADD(a, b, c) __builtin_elementwise_fma(a, b, c)
#endif
#define NR (VL * NV)
#define KC 256
#define MC (MR * 24)

#ifdef __wasm__
extern unsigned char __heap_base;
static u at = 0;
void *EXPORT(take)(u bytes) {                                            // memory is only ever added
  if (!at) at = (u)&__heap_base;
  u p = (at + 63) & ~63u;
  at = p + bytes;
  u have = __builtin_wasm_memory_size(0) << 16;
  if (at > have && __builtin_wasm_memory_grow(0, (at - have + 65535) >> 16) == (unsigned long)-1) return 0;
  return (void *)p;
}
void *memset(void *d, int c, unsigned long n) { char *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { char *p = d; const char *q = s; while (n--) *p++ = *q++; return d; }
static f root(f x) { return __builtin_sqrtf(x); }
static f size_(f x) { return __builtin_fabsf(x); }
// exp and log for the few numbers of the loss, good to the last digits of a float
static f exp_(f x) {
  f k = __builtin_floorf(x * 1.44269504088896341f + 0.5f);
  f r = x - k * 0.693359375f - k * -2.12194440e-4f, p = 1.9875691500e-4f;
  p = p * r + 1.3981999507e-3f; p = p * r + 8.3334519073e-3f; p = p * r + 4.1665795894e-2f; p = p * r + 1.6666665459e-1f; p = p * r + 5.0000001201e-1f;
  p = p * r * r + r + 1;
  union { int i; f f; } s = { ((int)k + 127) << 23 };
  return p * s.f;
}
static f log_(f x) {
  union { f f; int i; } s = { x };
  int e = (s.i >> 23) - 126;
  s.i = (s.i & 0x7fffff) | 0x3f000000;
  f m = s.f;
  if (m < 0.707106781186547524f) { e--; m += m; }
  m -= 1;
  f z = m * m, p = 7.0376836292e-2f;
  p = p * m - 1.1514610310e-1f; p = p * m + 1.1676998740e-1f; p = p * m - 1.2420140846e-1f; p = p * m + 1.4249322787e-1f; p = p * m - 1.6668057665e-1f;
  p = p * m + 2.0000714765e-1f; p = p * m - 2.4999993993e-1f; p = p * m + 3.3333331174e-1f;
  p = p * m * z + e * -2.12194440e-4f - 0.5f * z;
  return m + p + e * 0.693359375f;
}
#else
#include <stdlib.h>
#include <string.h>
void *take(unsigned long bytes) { void *p = 0; return posix_memalign(&p, 64, bytes) ? 0 : p; }
#define root sqrtf
#define exp_ expf
#define log_ logf
#endif

static f *pa, *pb;                                                       // packed pieces of the two factors

static void micro(int k, const f *a, const f *b, f *c, int rc, int mr, int nr) {
  V s[MR][NV];
  for (int i = 0; i < MR; i++) for (int j = 0; j < NV; j++) s[i][j] = splat(0.0f);
  for (int p = 0; p < k; p++, a += MR, b += NR) {
    V v[NV];
    for (int j = 0; j < NV; j++) v[j] = *(const V *)(b + j * VL);
    for (int i = 0; i < MR; i++) { V x = splat(a[i]); for (int j = 0; j < NV; j++) s[i][j] = MADD(x, v[j], s[i][j]); }
  }
  if (mr == MR && nr == NR) {
    for (int i = 0; i < MR; i++) for (int j = 0; j < NV; j++) { f *q = c + i * rc + j * VL; store(q, load(q) + s[i][j]); }
  } else {
    f t[MR * NR] __attribute__((aligned(64)));
    for (int i = 0; i < MR; i++) for (int j = 0; j < NV; j++) store(t + i * NR + j * VL, s[i][j]);
    for (int i = 0; i < mr; i++) for (int j = 0; j < nr; j++) c[i * rc + j] += t[i * NR + j];
  }
}

// C += A B. A has m rows and k columns, B has k rows and n columns. ar and ac: how far the next row and the next column are away.
static void mul(int m, int n, int k, const f *A, int ar, int ac, const f *B, int br, int bc, f *C, int cr) {
  for (int p = 0; p < k; p += KC) {
    int kc = k - p < KC ? k - p : KC;
    f *q = pb;
    for (int j = 0; j < n; j += NR) {
      int nr = n - j < NR ? n - j : NR;
      for (int l = 0; l < kc; l++, q += NR) {
        const f *s = B + (p + l) * br + j * bc;
        if (bc == 1 && nr == NR) for (int i = 0; i < NV; i++) *(V *)(q + i * VL) = load(s + i * VL);
        else { for (int i = 0; i < nr; i++) q[i] = s[i * bc]; for (int i = nr; i < NR; i++) q[i] = 0; }
      }
    }
    for (int i = 0; i < m; i += MC) {
      int mc = m - i < MC ? m - i : MC;
      f *r = pa;
      for (int g = 0; g < mc; g += MR) {
        int mr = mc - g < MR ? mc - g : MR;
        for (int l = 0; l < kc; l++, r += MR) {
          const f *s = A + (i + g) * ar + (p + l) * ac;
          for (int x = 0; x < mr; x++) r[x] = s[x * ar];
          for (int x = mr; x < MR; x++) r[x] = 0;
        }
      }
      for (int j = 0; j < n; j += NR) for (int g = 0; g < mc; g += MR)
        micro(kc, pa + g * kc, pb + j * kc, C + (i + g) * cr + j, cr, mc - g < MR ? mc - g : MR, n - j < NR ? n - j : NR);
    }
  }
}

// --- chance ---------------------------------------------------------------------------------
static u r4[4][VL];
static u one[4];
static u next(void) { u t = one[0] ^ (one[0] << 11); one[0] = one[1]; one[1] = one[2]; one[2] = one[3]; return one[3] = one[3] ^ (one[3] >> 19) ^ t ^ (t >> 8); }
static f even(void) { return (next() >> 8) * (1.0f / 16777216.0f); }
static f normal(void) { f a, b, q; do { a = 2 * even() - 1; b = 2 * even() - 1; q = a * a + b * b; } while (q >= 1 || q < 1e-12f); return a * root(-2 * log_(q) / q); }
static void seed(u s) {
  for (int i = 0; i < 4; i++) { s += 0x9e3779b9u; u z = s; z = (z ^ (z >> 16)) * 0x85ebca6bu; z = (z ^ (z >> 13)) * 0xc2b2ae35u; one[i] = (z ^ (z >> 16)) | (i == 0); }
  for (int i = 0; i < 40; i++) next();
  for (int k = 0; k < 4; k++) for (int i = 0; i < VL; i++) r4[k][i] = next() | (k == 0);
}

// --- the network ------------------------------------------------------------------------------
// The last 2 G cells of the first layer are pairs (z, v): the first of a pair becomes z tanh(v), so that one thing can be multiplied with another. All other
// cells, and the second of a pair, are zero below zero. The answer is five numbers for each of the three times: place, two sizes as logarithms, and a lean.
static int N, H1, H2, G, B, P, T;
#define K 5
#define OUT (3 * K)
#define LEAN 0.95f
static f *w, *g, *m1, *m2, *X, *A1, *A2, *O, *D0, *D1, *D2, *Z1, *TH, *KEPT, *FIRST;            // Z1: the first layer before anything is cut. TH: tanh(v). KEPT: what dropout left of the products
f *EXPORT(weights)(void) { return w; }
int EXPORT(size)(void) { return P; }

int EXPORT(net)(int n, int h1, int h2, int pairs, int batch, u s) {
  if (n != N || h1 != H1 || h2 != H2 || pairs != G || batch != B) {
    N = n; H1 = h1; H2 = h2; G = pairs; B = batch;
    P = n * h1 + h1 + h1 * h2 + h2 + h2 * OUT + OUT;
    int wide = (n > h1 ? n : h1) > h2 ? (n > h1 ? n : h1) : h2;
    pa = take(4 * KC * MC); pb = take(4 * KC * (wide + NR));
    w = take(4 * P + 64); g = take(4 * P + 64); m1 = take(4 * P + 64); m2 = take(4 * P + 64);
    X = take(4 * B * N); A1 = take(4 * B * H1 + 64); A2 = take(4 * B * H2 + 64); O = take(4 * B * OUT);
    D0 = take(4 * B * OUT); D1 = take(4 * B * H1 + 64); D2 = take(4 * B * H2 + 64);
    Z1 = take(4 * B * H1 + 64); TH = take(4 * B * G + 64); KEPT = take(4 * B * G + 64); FIRST = take(4 * B * G + 64);
    if (!FIRST) return 0;
  }
  seed(s);
  T = 0;
  f *p = w, a = 1 / root(n), b = 1 / root(h1);
  for (int i = 0; i < n * h1 + h1; i++) *p++ = a * (2 * even() - 1);
  for (int i = 0; i < h1 * h2 + h2; i++) *p++ = b * (2 * even() - 1);
  for (int i = 0; i < h2 * OUT; i++) *p++ = 0.01f * normal();
  for (int i = 0; i < OUT; i++) *p++ = 0;
  memset(m1, 0, 4 * P); memset(m2, 0, 4 * P);
  return 1;
}

static void gather(const void *x, int kind, f unit, const int *rows, int from, int n, f *to) {
  for (int i = 0; i < n; i++, to += N) {
    long r = (rows ? rows[i] : from + i);
    if (kind == 1) { const signed char *s = (const signed char *)x + r * N; for (int j = 0; j < N; j++) to[j] = s[j] * unit; }
    else if (kind == 2) { const short *s = (const short *)x + r * N; for (int j = 0; j < N; j++) to[j] = s[j] * unit; }
    else memcpy(to, (const f *)x + r * N, 4 * N);
  }
}

// One layer: Z = A M + bias, then only what is above zero stays. While learning, some of it is dropped and the rest made larger.
static void layer(const f *A, int a, int z, const f *M, f *Z, int n, f drop, f *raw) {
  const f *bias = M + a * z;
  for (int i = 0; i < n; i++) memcpy(Z + i * z, bias, 4 * z);
  mul(n, z, a, A, a, 1, M, z, 1, Z, z);
  if (raw) memcpy(raw, Z, 4 * n * z);
  if (drop > 0) {
    W x = *(W *)r4[0], y = *(W *)r4[1], c = *(W *)r4[2], d = *(W *)r4[3], line = (W){} + (u)(drop * 4294967295.0);
    V more = splat(1 / (1 - drop)), zero = splat(0.0f);
    for (int i = 0; i < n * z; i += VL) {
      W t = x ^ (x << 11); x = y; y = c; c = d; d = d ^ (d >> 19) ^ t ^ (t >> 8);
      V v = load(Z + i);
      store(Z + i, (V)((W)(v * more) & (W)(v > zero) & (W)(d > line)));
    }
    *(W *)r4[0] = x; *(W *)r4[1] = y; *(W *)r4[2] = c; *(W *)r4[3] = d;
  } else for (int i = 0; i < n * z; i += VL) { V v = load(Z + i); store(Z + i, (V)((W)v & (W)(v > splat(0.0f)))); }
}

static f tanh_(f x) { f e = exp_(2 * (x < -9 ? -9 : x > 9 ? 9 : x)); return (e - 1) / (e + 1); }

static void products(int n, f drop) {
  f more = 1 / (1 - drop);
  u line = (u)(drop * 4294967295.0);
  for (int i = 0; i < n; i++) for (int j = 0; j < G; j++) {
    const f *z = Z1 + i * H1 + H1 - 2 * G + j;
    f t = TH[i * G + j] = tanh_(z[G]), k = KEPT[i * G + j] = drop > 0 ? (next() > line ? more : 0) : 1;
    A1[i * H1 + H1 - 2 * G + j] = z[0] * t * k;
  }
}

static void forward(int n, f drop) {
  const f *w2 = w + N * H1 + H1, *w3 = w2 + H1 * H2 + H2;
  layer(X, N, H1, w, A1, n, drop, Z1);
  products(n, drop);
  layer(A1, H1, H2, w2, A2, n, drop, 0);
  for (int i = 0; i < n; i++) memcpy(O + i * OUT, w3 + H2 * OUT, 4 * OUT);
  mul(n, OUT, H2, A2, H2, 1, w3, OUT, 1, O, OUT);
}

// The loss of the exam for one ellipse, and which way it falls. The lean says how much a miss along the first axis goes with one along the second. y: true places in units of the network, NaN where nobody knows.
static f slope(const f *y, const f *days, const int *rows, const f *much, int n) {
  f sum = 0, known = 0;
  for (int i = 0; i < n; i++) for (int h = 0; h < 3; h++) {
    const f *t = y + rows[i] * 6 + h * 2, *o = O + i * OUT + h * K;
    f *d = D0 + i * OUT + h * K, k = much ? much[rows[i]] : 1;
    for (int j = 0; j < K; j++) d[j] = 0;
    if (!(t[0] == t[0]) || k == 0) continue;
    f a = o[2] < -4 ? -4 : o[2] > 4 ? 4 : o[2], b = o[3] < -4 ? -4 : o[3] > 4 ? 4 : o[3], p = exp_(-a), q = exp_(-b);
    f e = (t[0] - o[0]) * p, r = (t[1] - o[1]) * q, th = tanh_(o[4]), l = LEAN * th, s = 1 - l * l, m = e * e + r * r - 2 * l * e * r, z = 1 + m / s / 4, c = 1.5f / z;
    f x = (e - l * r) / s, v = (r - l * e) / s;
    sum += k * (a + b + 0.5f * log_(s) + 3 * log_(z) + 1.8378770664093453f + 2 * log_(10 * days[rows[i] * 3 + h]) + (a == o[2] ? 0 : size_(o[2]) - 4) + (b == o[3] ? 0 : size_(o[3]) - 4));
    known += k;
    d[0] = -k * c * p * x; d[1] = -k * c * q * v;
    d[2] = k * (a == o[2] ? 1 - c * e * x : a / 4); d[3] = k * (b == o[3] ? 1 - c * r * v : b / 4);
    d[4] = k * LEAN * (1 - th * th) * (c * (l * m / s - e * r) - l) / s;
  }
  f s = known > 0 ? 1 / known : 0;
  for (int i = 0; i < n * OUT; i++) D0[i] *= s;
  return sum * s;
}

static void back(const f *A, int a, int z, const f *D, f *G, int n) {                           // G = A' D, and the bias
  memset(G, 0, 4 * (a * z + z));
  mul(a, z, n, A, 1, a, D, z, 1, G, z);
  f *b = G + a * z;
  for (int i = 0; i < n; i++) for (int j = 0; j < z; j++) b[j] += D[i * z + j];
}

static void through(const f *D, int z, const f *M, int a, const f *A, f *E, int n, f more, f *first) {      // E = D M' where A is above zero
  memset(E, 0, 4 * n * a);
  mul(n, a, z, D, z, 1, M, 1, z, E, a);
  if (first) for (int i = 0; i < n; i++) memcpy(first + i * G, E + i * a + a - 2 * G, 4 * G);
  V k = splat(more), zero = splat(0.0f);
  for (int i = 0; i < n * a; i += VL) store(E + i, (V)((W)(load(E + i) * k) & (W)(load(A + i) > zero)));
}

// Back through the products: what falls on z tanh(v) goes to z and to v. FIRST has it as it was before `through` cut it where the cell is below zero.
static void factors(f *E, int n) {
  int s = H1 - 2 * G;
  for (int i = 0; i < n; i++) for (int j = 0; j < G; j++) {
    f t = TH[i * G + j], p = FIRST[i * G + j] * KEPT[i * G + j];
    E[i * H1 + s + j] = p * t;
    E[i * H1 + s + G + j] += p * Z1[i * H1 + s + j] * (1 - t * t);
  }
}

static void adam(f *p, f *q, f *a, f *b, int n, f lr, f decay) {
  f c1 = 1, c2 = 1, x = 0.9f, y = 0.999f;
  for (int t = T; t; t >>= 1, x *= x, y *= y) if (t & 1) { c1 *= x; c2 *= y; }
  V keep = splat(1 - lr * decay), step = splat(lr / (1 - c1)), wide = splat(1 / root(1 - c2)), eps = splat(1e-8f);
  int i = 0;
  for (; i + VL <= n; i += VL) {
    V s = load(q + i), m = load(a + i) * splat(0.9f) + s * splat(0.1f), v = load(b + i) * splat(0.999f) + s * s * splat(0.001f);
    store(a + i, m); store(b + i, v);
    store(p + i, load(p + i) * keep - step * m / (__builtin_elementwise_sqrt(v) * wide + eps));
  }
  for (; i < n; i++) {
    a[i] = a[i] * 0.9f + q[i] * 0.1f; b[i] = b[i] * 0.999f + q[i] * q[i] * 0.001f;
    p[i] = p[i] * (1 - lr * decay) - lr / (1 - c1) * a[i] / (root(b[i]) / root(1 - c2) + 1e-8f);
  }
}

// One step on B rows. Returns the loss before the step.
f EXPORT(step)(const void *x, int kind, f unit, const f *y, const f *days, const f *much, const int *rows, f lr, f decay, f drop) {
  gather(x, kind, unit, rows, 0, B, X);
  forward(B, drop);
  f v = slope(y, days, rows, much, B), more = 1 / (1 - drop);
  int a = N * H1, b = a + H1, c = b + H1 * H2, d = c + H2, e = d + H2 * OUT;
  back(A2, H2, OUT, D0, g + d, B);
  through(D0, OUT, w + d, H2, A2, D2, B, more, 0);
  back(A1, H1, H2, D2, g + b, B);
  through(D2, H2, w + b, H1, A1, D1, B, more, FIRST);
  factors(D1, B);
  back(X, N, H1, D1, g, B);
  T++;
  adam(w, g, m1, m2, a, lr, decay); adam(w + a, g + a, m1 + a, m2 + a, H1, lr, 0);
  adam(w + b, g + b, m1 + b, m2 + b, c - b, lr, decay); adam(w + c, g + c, m1 + c, m2 + c, H2, lr, 0);
  adam(w + d, g + d, m1 + d, m2 + d, e - d, lr, decay); adam(w + e, g + e, m1 + e, m2 + e, OUT, lr, 0);
  return v;
}

// The rows from .. from + n in a new order, by the chance of this network.
void EXPORT(shuffle)(int *rows, int n) { for (int i = n - 1; i > 0; i--) { int j = (int)(((unsigned long long)next() * (i + 1)) >> 32), t = rows[i]; rows[i] = rows[j]; rows[j] = t; } }

// Five numbers for every horizon of the rows from .. from + n.
void EXPORT(guess)(const void *x, int kind, f unit, int from, int n, f *to) {
  for (int i = 0; i < n; i += B) {
    int k = n - i < B ? n - i : B;
    gather(x, kind, unit, 0, from + i, k, X);
    forward(k, 0);
    memcpy(to + i * OUT, O, 4 * k * OUT);
  }
}
#ifndef __wasm__
f *gradient(void) { return g; }
#endif
