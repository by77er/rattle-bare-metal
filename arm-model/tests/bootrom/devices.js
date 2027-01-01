// SPDX-License-Identifier: Apache-2.0
"use strict";
// Stand-ins for the devices that the boot ROM meets on its way to an image: registers that keep what is
// written, with the aliases that flip, set and clear bits, and the few that do more. They are no model
// of the devices, which is what ../../chips/rp2350/devices is for.
const SHARES = []; // the fractions of the cube roots of the first 64 primes
for (let n = 2n; SHARES.length < 64; n++) {
  let prime = true; for (let i = 2n; i * i <= n; i++) if (n % i === 0n) { prime = false; break; }
  if (!prime) continue;
  let low = 0n, high = 1n << 40n;
  while (low < high) { const m = (low + high + 1n) >> 1n; if (m * m * m <= n << 96n) low = m; else high = m - 1n; }
  SHARES.push(Number(BigInt.asUintN(32, low)));
}
const START = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
const ror = (x, n) => (x >>> n | x << 32 - n) >>> 0;
const swap = v => ((v & 255) << 24 | (v >>> 8 & 255) << 16 | (v >>> 16 & 255) << 8 | v >>> 24) >>> 0;

// One block of SHA-256 (FIPS 180-4).
function digest(state, words) {
  const w = words.slice();
  for (let i = 16; i < 64; i++) {
    const a = w[i - 15], b = w[i - 2];
    w[i] = (w[i - 16] + (ror(a, 7) ^ ror(a, 18) ^ a >>> 3) + w[i - 7] + (ror(b, 17) ^ ror(b, 19) ^ b >>> 10)) >>> 0;
  }
  let [a, b, c, d, e, f, g, h] = state;
  for (let i = 0; i < 64; i++) {
    const t = (h + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + (e & f ^ ~e & g) + SHARES[i] + w[i]) >>> 0;
    const u = ((ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + (a & b ^ a & c ^ b & c)) >>> 0;
    h = g; g = f; f = e; e = (d + t) >>> 0; d = c; c = b; b = a; a = (t + u) >>> 0;
  }
  return [a, b, c, d, e, f, g, h].map((x, i) => (x + state[i]) >>> 0);
}

// `fuses` maps a row of the one-time memory to its 24 bits. `first` holds registers that don't start at 0.
function make(seed, first, fuses) {
  const kept = new Map(Object.entries(first).map(([a, v]) => [Number(a), v])); const get = a => kept.get(a) || 0;
  const row = n => fuses[n] || 0;
  let state = START, words = [], bytes = [], swaps = true, noise = seed, replies = [];
  const SHA = 0x400f8000, TRNG = 0x400f0000, QMI = 0x400d0000, OTP = 0x40130000;
  const aliased = w => w >= 0x40000000 && w < 0x50000000 && !(w >= 0x400e0000 && w < 0x400e1000) && !(w >= OTP && w < OTP + 0x10000);
  const shown = w => {
    if (w === SHA) return (get(w) & ~1 | 6) >>> 0;                          // ready, and the sum is valid
    if (w >= SHA + 8 && w < SHA + 40) return state[(w - SHA - 8) / 4];
    if (w === TRNG + 0x1b8 || w === TRNG + 0x140) return 0;                 // not busy, and its reset is over
    if (w === TRNG + 0x104) return 1;                                       // random bits are there
    if (w >= TRNG + 0x114 && w <= TRNG + 0x128) return noise = (Math.imul(noise, 1103515245) + 12345) >>> 0;
    if (w === 0x40020008) return ~get(0x40020000) >>> 0;                    // what is out of reset
    if (w === QMI) return (get(w) & 0x7fc000ff | 0x800 | (replies.length ? 0 : 0x10000)) >>> 0;
    if (w === QMI + 8) return replies.shift() || 0;
    if (w >= OTP && w < OTP + 0x10000) {                                    // two rows a word, or one raw
      const n = (w - OTP) % 0x4000 / 4;
      return w & 0x4000 ? row(n) : row(2 * n) % 0x10000 + row(2 * n + 1) % 0x10000 * 0x10000;
    }
    return get(w);
  };
  // What writes do beyond keeping the value.
  const takes = (w, size, v, next) => {
    if (w === SHA) { if (next & 1) { state = START; words = []; bytes = []; } swaps = (next & 0x1000) !== 0; }
    if (w === SHA + 4) {
      for (let i = 0; i < size; i++) bytes.push(v >>> 8 * i & 255);
      if (bytes.length === 4) {
        const x = bytes.reduceRight((s, b) => s * 256 + b, 0); bytes = []; words.push(swaps ? swap(x) : x);
        if (words.length === 16) { state = digest(state, words); words = []; }
      }
    }
    if (w === QMI + 4 && !(v & 0x100000)) replies.push(0xff);               // the flash chip says nothing
  };
  const split = a => { const w = a - a % 4; return aliased(w) ? [w - w % 0x4000 + w % 0x1000, (w >>> 12) % 4] : [w, 0]; };
  return {
    read(a, size) { return Math.floor(shown(split(a)[0]) / 2 ** (8 * (a % 4))) % 2 ** (8 * size); },
    write(a, size, v) {
      const [w, way] = split(a), old = get(w), shift = BigInt(8 * (a % 4)), mask = (1n << BigInt(8 * size)) - 1n << shift;
      const next = way === 1 ? (old ^ v) >>> 0 : way === 2 ? (old | v) >>> 0 : way === 3 ? (old & ~v) >>> 0
        : Number(BigInt(old) & ~mask | BigInt(v) << shift & mask);
      takes(w, size, v, next); kept.set(w, next);
    },
  };
}
module.exports = { make };
