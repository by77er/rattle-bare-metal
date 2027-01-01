// SPDX-License-Identifier: Apache-2.0
// Runs the modelled DMA controller beside a memory and compares what it does with what 12.6 of the
// datasheet says, for several orders of its moves.
//   node dma.js [SEEDS]
"use strict";
const m = require('../out/dma.js'), F = m.F, assert = require('assert');
const seen = new WeakSet();
function finish(x) { // Finish what is new in a value, so that no old state stays alive.
  x = F(x); if (x === null || typeof x !== 'object') return x;
  const todo = [x];
  while (todo.length) {
    const y = todo.pop(); if (seen.has(y)) continue; seen.add(y);
    for (const k of y.n !== undefined && y.name !== undefined ? Array.from({ length: y.n }, (_, i) => 'a' + i) : Object.keys(y)) {
      let v = y[k]; if (typeof v !== 'object' || v === null) continue;
      v = F(v); y[k] = v; if (v !== null && typeof v === 'object' && !seen.has(v)) todo.push(v);
    }
  }
  return x;
}
const call = (f, ...a) => { let g = F(f); for (const x of a) g = F(g(x)); return finish(g); };
const e = F(m.G['DeviceTests.Dma.entry']()), STOP = 2 ** 32, FAULT = STOP + 1;
const pair = r => { const k = Object.keys(r); return [Number(F(r[k[0]])), F(r[k[1]])]; };

// The controller with a memory of bytes, whose moves come in an order that a seed picks.
const BASE = 0x50000000, CYCLE = 0, ISSUES = 1, ROOM = 2, HOLDS = 3, ENDS = 4, NO_READ = 5, NO_WRITE = 6, GIVES = 7, READ_FAILS = 8, WROTE = 9, WRITE_FAILS = 10;
class Board {
  constructor(seed) { this.s = finish(e._initial); this.n = seed * 7919 + 1; this.bytes = new Map(); this.offers = {}; this.log = []; this.stopped = false; }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n; return (n >>> 0) % k; }
  step(kind, k = 0, v = 0, noise = this.random(2 ** 30)) { const [r, s] = pair(call(e._step, kind, noise, k, v, this.s)); this.s = s; if (r) this.stopped = true; return r === 0; }
  write(a, v, level = 3, noise = this.random(2 ** 30)) { const [r, s] = pair(call(e._write, noise, level, a, v >>> 0, this.s)); this.s = s; return r; }
  read(o, level = 3) { const [v, s] = pair(call(e._read, this.random(2 ** 30), level, o, this.s)); this.s = s; return v; }
  put(o, v) { assert.equal(this.write(o, v), 0, 'write to ' + o.toString(16)); return this; }
  get lines() { return Number(call(e._lines, this.s)); }
  get(a, n) { let v = 0; for (let i = n; i-- > 0;) v = v * 256 + (this.bytes.get(a + i) || 0); return v; }
  set(a, n, v) { for (let i = 0; i < n; i++) { this.bytes.set(a + i, v % 256); v = Math.floor(v / 256); } }
  want(f, k) { const [n, r] = pair(call(f, k, this.s)), [a, w] = pair(r); return n && [a, n, Number(w)]; }
  // What the bus does with the read and the write that are next. `bad` addresses are errors.
  bus_read(k) { const w = this.want(e._reads, k); if (!w) return; if (this.bad && this.bad(w[0])) return this.step(READ_FAILS, k); this.log.push(['r', w[0]]); this.step(GIVES, k, this.from ? this.from(...w) : this.get(w[0], w[1])); }
  bus_write(k) {
    const w = this.want(e._writes, k); if (!w) return; const [a, n, v] = w;
    if (this.bad && this.bad(a)) return this.step(WRITE_FAILS, k);
    this.log.push(['w', a, v]);
    if (a >= BASE) { assert.equal(this.write(a - BASE, v), 0); } else if (this.to) this.to(a, n, v); else this.set(a, n, v);
    this.step(WROTE, k);
  }
  some(channels = 4) {
    const k = this.random(channels), o = this.offers[k];
    switch (this.random(7)) {
      case 0: case 1: this.step(ISSUES, k); break;
      case 2: this.bus_read(k); break;
      case 3: this.bus_write(k); break;
      case 4: this.step(ENDS, k); break;
      case 5: if (o) this.step(o.reads ? HOLDS : ROOM, k, o.amount()); this.step(CYCLE); break;
      case 6: this.step(this.random(2) ? NO_READ : NO_WRITE, k);
    }
  }
  run(until, limit = 20000) { while (!until()) { assert(limit-- > 0, 'it takes too long'); assert(!this.stopped, 'the model stops'); this.some(); } return this; }
  busy(k) { return !!(this.read(0x40 * k + 12) & 1 << 26); }
  rest(...ks) { return this.run(() => this.random(10) === 0 && !ks.some(k => this.busy(k))); }
}
const ctrl = (f = {}) => { const g = (x, d = 0) => f[x] === undefined ? d : f[x]; return (g('en', 1) | g('urgent') << 1 | g('size', 2) << 2 | g('from', 1) << 4 | g('to', 1) << 6 | g('ring') << 8 | g('ring_to') << 12 | g('chain') << 13 | g('treq', 63) << 17 | g('quiet') << 23 | g('swap') << 24 | g('sniff') << 25) >>> 0; };
const text = (b, a, s) => [...s].forEach((c, i) => b.set(a + i, 1, c.charCodeAt(0)));
const tests = {
  'a copy in memory': b => {
    for (let i = 0; i < 16; i++) b.set(0x1000 + 4 * i, 4, 0x01020304 * i);
    b.put(0, 0x1000).put(4, 0x2000).put(8, 16).put(0x404, 1).put(12, ctrl()).rest(0);
    for (let i = 0; i < 16; i++) assert.equal(b.get(0x2000 + 4 * i, 4), 0x01020304 * i);
    assert.deepEqual([b.read(0), b.read(4), b.read(8), b.read(0x804), b.read(0x400), b.lines], [0x1040, 0x2040, 0, 16, 1, 1]);
    b.put(0x40c, 1); assert.equal(b.lines, 0); assert.equal(b.read(0x480), 7);
  },
  'halves that are swapped, downwards, into every second place (table 1259)': b => {
    for (let i = 0; i < 4; i++) b.set(0x1000 + 2 * i, 2, 0x1122 * (i + 1));
    b.put(0, 0x1006).put(4, 0x2000).put(8, 4).put(12, ctrl({ size: 1, from: 3, to: 2, swap: 1 })).rest(0);
    for (let i = 0; i < 4; i++) { const v = 0x1122 * (4 - i); assert.equal(b.get(0x2000 + 4 * i, 2), (v & 255) << 8 | v >> 8); }
    assert.deepEqual([b.read(0), b.read(4)], [0xffe, 0x2010]);
  },
  'a ring of 8 bytes': b => {
    text(b, 0x1000, 'abcdefgh'); b.put(0, 0x1004).put(4, 0x2000).put(8, 20).put(12, ctrl({ size: 0, ring: 3 })).rest(0);
    assert.equal(Array.from({ length: 20 }, (_, i) => String.fromCharCode(b.get(0x2000 + i, 1))).join(''), 'efghabcdefghabcdefgh');
  },
  'one channel starts the next after its last write (12.6.3.2)': b => {
    b.set(0x1000, 4, 1); b.set(0x1004, 4, 2);
    b.put(0x40, 0x3000).put(0x44, 0x4000).put(0x48, 2).put(0x50, ctrl({ chain: 1 }));
    b.put(0, 0x1000).put(4, 0x3000).put(8, 2).put(12, ctrl({ chain: 1 })).run(() => b.read(0x400) === 3);
    assert.deepEqual([b.get(0x4000, 4), b.get(0x4004, 4)], [1, 2]);
  },
  'an endless ring, until it is stopped (12.6.2.2.1)': b => {
    b.put(0, 0x1000).put(4, 0x2000).put(8, 0xf0000001).put(12, ctrl({ ring: 4 })); for (let i = 0; i < 1500; i++) b.some();
    assert(b.log.length > 20); assert(b.busy(0)); assert.equal(b.read(8), 0xf0000001); assert.equal(b.read(0x400), 0);
    b.put(0x3010, 1).put(0x464, 1).run(() => b.read(0x464) === 0); assert(!b.busy(0)); const n = b.log.length; for (let i = 0; i < 200; i++) b.some(); assert.equal(b.log.length, n);
  },
  'a channel that starts itself again': b => {
    b.put(0, 0x1000).put(4, 0x2000).put(8, 0x10000003).put(12, ctrl()); let n = 0;
    b.run(() => { if (b.read(0x400)) { b.put(0x400, 1); n++; } return n === 4; }); assert(b.busy(0));
  },
  'null triggers (12.6.3.3)': b => {
    b.put(0x10, ctrl({ quiet: 1 })).put(0, 0x1000).put(4, 0x2000).put(0x1c, 2).rest(0); assert.equal(b.read(0x400), 0);
    b.put(0x3c, 0); assert.equal(b.read(0x400), 1); assert(!b.busy(0));
  },
  'control blocks (12.6.9.2)': b => {
    const words = ['one, ', 'two and ', 'three']; let a = 0x1000, t = 0x5000;
    for (const w of words) { text(b, a, w); b.set(t, 4, w.length); b.set(t + 4, 4, a); a += 0x20; t += 8; }
    b.set(t, 8, 0); let heard = ''; const old = b.set.bind(b); b.to = (a, n, v) => { assert.equal(a, 0x40); heard += String.fromCharCode(v); };
    b.put(0x40 + 0x10, ctrl({ size: 0, to: 0, chain: 0, quiet: 1 })).put(0x44, 0x40);
    b.put(0, 0x5000).put(4, BASE + 0x40 + 0x38).put(8, 2).put(12, ctrl({ ring: 3, ring_to: 1, chain: 0 }));
    b.run(() => b.read(0x400) & 2); assert.equal(heard, words.join(''));
  },
  'a device is never given more than it has room for (12.6.4.2)': b => {
    let level = 0, most = 0, sent = []; b.offers[0] = { reads: false, amount: () => 4 - level };
    b.to = (a, n, v) => { level++; most = Math.max(most, level); sent.push(v); };
    for (let i = 0; i < 40; i++) b.set(0x1000 + i, 1, i);
    b.put(0, 0x1000).put(4, 0x40).put(8, 40).put(12, ctrl({ size: 0, to: 0, treq: 28 }));
    b.run(() => { if (level && b.random(5) === 0) level--; return sent.length === 40; }); assert(most <= 4); assert.deepEqual(sent, Array.from({ length: 40 }, (_, i) => i));
  },
  'nor is more taken than there is': b => {
    let level = 0, next = 0; b.offers[0] = { reads: true, amount: () => level }; b.from = () => { assert(level > 0); level--; return next++; };
    b.put(0, 0x40).put(4, 0x2000).put(8, 30).put(12, ctrl({ size: 0, from: 0, treq: 29 }));
    b.run(() => { if (level < 8 && b.random(4) === 0) level++; return !b.busy(0); }); for (let i = 0; i < 30; i++) assert.equal(b.get(0x2000 + i, 1), i);
  },
  'a pacing timer of 3/10 (12.6.8.1)': b => {
    b.put(0x440, 3 << 16 | 10).put(0, 0x1000).put(4, 0x2000).put(8, 1000).put(12, ctrl({ treq: 59 }));
    for (let i = 0; i < 100; i++) { b.step(CYCLE); } const n = b.read(0x800); assert(n >= 29 && n <= 31, 'it gave ' + n);
  },
  'an error of the bus halts the channel (12.6.7)': b => {
    b.bad = a => a >= 0x1010 && a < 0x1100; b.put(0, 0x1000).put(4, 0x2000).put(8, 16).put(12, ctrl({ chain: 1 }));
    b.put(0x40, 0x3000).put(0x44, 0x4000).put(0x48, 2).put(0x50, ctrl({ chain: 1 })).rest(0);
    assert.equal((b.read(12) >>> 29), 6); assert.equal(b.read(0x400), 1); const r = b.read(0); assert(r >= 0x1010 && r <= 0x101c);
    const n = b.log.filter(x => x[0] === 'w').length; assert(n <= 4 && n >= 1); b.put(0x3c, 0x1000); assert(!b.busy(0)); // it takes no trigger
    b.bad = null; b.put(12, ctrl({ chain: 0 }) | 1 << 30 | 1 << 29); assert(b.busy(0)); b.rest(0); assert.equal(b.read(12) >>> 29, 0);
  },
  'so does one of a write': b => {
    b.bad = a => a === 0x2010; b.put(0, 0x1000).put(4, 0x2000).put(8, 16).put(12, ctrl()).rest(0);
    assert.equal(b.read(12) >>> 29, 5); const w = b.read(4); assert(w >= 0x2010 && w <= 0x202c); assert.equal(b.log.filter(x => x[0] === 'w').length, 4);
  },
  'checksums (12.6.8.2)': b => {
    text(b, 0x1000, '123456789'); const sum = (kind, seed, out = 0, size = 0, n = 9) => {
      b.put(0x454, 1 | kind << 5 | out).put(0x458, seed).put(0, 0x1000).put(4, 0x2000).put(8, n).put(12, ctrl({ size, sniff: 1 })).rest(0); return b.read(0x458); };
    assert.equal(sum(0, 0xffffffff, 1 << 11), 0xfc891918); assert.equal(sum(1, 0xffffffff, 3 << 10), 0xcbf43926); assert.equal(sum(2, 0xffff), 0x29b1);
    assert.equal(sum(15, 0, 0, 2, 2), (0x34333231 + 0x38373635) % 2 ** 32); assert.equal(sum(14, 0), 1 ^ 0 ^ [...'123456789'].reduce((a, c) => a ^ c.charCodeAt(0).toString(2).split('1').length - 1 & 1, 1));
  },
  'levels of security (12.6.6)': b => {
    assert.equal(b.write(0x480 + 4, 1), 0); assert.equal(b.write(0x40, 0x1000, 1), 0); assert.equal(b.read(0x484), 5); b.put(0x484, 3); assert.equal(b.read(0x484), 5);
    assert.equal(b.write(0, 0x1000, 2), FAULT); assert.equal(b.read(0, 2), FAULT); assert.equal(b.read(0x404, 2), FAULT); assert.equal(b.read(0x480, 0), 3);
    b.put(0x504, 0x3000).put(0x508, 0x3fe0 | 3 * 2 | 1).put(0x500, 0); // blocks for the highest level
    b.write(0x44, 0x3ff8, 1); b.write(0x48, 4, 1); b.write(0x4c, ctrl({ chain: 1 }), 1); b.rest(1);
    assert.equal(b.read(0x4c) >>> 29, 5); assert.equal(b.log.filter(x => x[0] === 'w').length, 0);
  },
  'no transfers, and a chain that may not follow (erratum E8)': b => {
    b.put(0x40, 0x3000).put(0x44, 0x4000).put(0x48, 1).put(0x50, ctrl({ chain: 1 })).put(0, 0x1000).put(4, 0x2000).put(8, 0).put(12, ctrl({ chain: 1 })).rest(0);
    for (let i = 0; i < 300; i++) b.some(); assert.equal(b.read(0x400), 1);
  },
  'an address that is no multiple of the size stops the model': b => { b.put(0, 0x1002).put(4, 0x2000).put(8, 1); assert.equal(b.write(12, ctrl()), STOP); },
};
let failed = 0;
for (const [name, test] of Object.entries(tests)) {
  try { for (let seed = 1; seed <= (+process.argv[2] || 5); seed++) test(new Board(seed)); console.log('ok', name); } catch (x) { failed++; console.log('FAILED', name, '\n ', String(x.stack).split('\n').slice(0, 6).join('\n  ')); }
}
process.exit(failed ? 1 : 0);
