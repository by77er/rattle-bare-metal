// SPDX-License-Identifier: Apache-2.0
// Runs the modelled converter through its registers and compares it, cycle by cycle, with what 12.4 of
// the datasheet says.
//   node adc.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('adc', 'DeviceTests.Adc.entry');
const CS = 0, RESULT = 4, FCS = 8, FIFO = 12, DIV = 16, INTR = 0x14, INTE = 0x18, INTF = 0x1c, INTS = 0x20, SET = 0x2000, CLEAR = 0x3000;
const ON = 1, SENSOR = 2, ONCE = 4, MANY = 8, READY = 0x100, ERR = 0x200, STICKY = 0x400, KEEP = 1, SHORT = 2, MARK = 4, DREQ = 8, EMPTY = 0x100, FULL = 0x200, UNDER = 0x400, OVER = 0x800;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); this.inputs = Array.from({ length: 9 }, () => this.random(4096)); this.bad = 0; this.t = 0; }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  cycle() { let l = 0n; this.inputs.forEach((x, k) => { l |= BigInt(x + 4096 * (this.bad >> k & 1)) << BigInt(13 * k); }); this.s = call(e._cycle, this.random(2 ** 30), l, this.s); this.t++; return this; }
  cycles(n) { while (n-- > 0) this.cycle(); return this; }
  read(o) { const [v, s] = pair(call(e._read, this.random(2 ** 30), o, this.s)); this.s = s; return v; }
  write(o, v) { const [r, s] = pair(call(e._write, this.random(2 ** 30), o, v >>> 0, this.s)); this.s = s; return r !== STOP; }
  set(o, v) { assert(this.write(o, v)); return this; }
  get asks() { return Number(call(e._asks, this.s)); }
  get holds() { return Number(call(e._holds, this.s)); }
  get level() { return this.read(FCS) >> 16 & 15; }
  ready() { for (let i = 0; !(this.read(CS) & READY); i++) { assert(i < 200); this.cycle(); } return this; }
  on(more = 0) { return this.set(CS, ON | more).ready(); }
  // The cycles at which samples arrive in the queue, and the samples.
  samples(n, limit = 20000) { const times = [], got = []; while (got.length < n) { assert(limit-- > 0); this.cycle(); if (this.level) { times.push(this.t); got.push(this.read(FIFO)); } } return [times, got]; }
}
const gaps = l => l.slice(1).map((t, i) => t - l[i]);
const cases = {
  'one sample takes 96 cycles'(b) {
    const k = b.random(9); b.on(k << 12); assert.strictEqual(b.read(CS), ON | READY | k << 12); b.set(CS + SET, ONCE); assert(!(b.read(CS) & READY)); b.cycles(95); assert(!(b.read(CS) & READY)); b.cycle(); assert(b.read(CS) & READY);
    assert.strictEqual(b.read(RESULT), b.inputs[k]); assert.strictEqual(b.level, 0); b.cycles(300); assert(b.read(CS) & READY);
  },
  'many samples follow each other every 96 cycles'(b) {
    b.on().set(FCS, KEEP).set(CS + SET, MANY); const [t, l] = b.samples(10); assert(gaps(t).every(x => x === 96)); assert(l.every(x => x === b.inputs[0])); b.set(CS + CLEAR, MANY); b.cycles(97); assert(b.read(CS) & READY); b.read(FIFO); b.cycles(300); assert.strictEqual(b.level, 0);
  },
  'a divider paces them, with its fraction on average'(b) {
    const whole = 96 + b.random(60), part = b.random(256); b.on().set(FCS, KEEP).set(DIV, whole << 8 | part).set(CS + SET, MANY); const [t] = b.samples(65), d = gaps(t); assert(d.every(x => x === whole + 1 || x === whole + 2)); const sum = d.reduce((a, x) => a + x, 0);
    assert(Math.abs(sum - 64 * (whole + 1 + part / 256)) <= 1, [whole, part, sum].join());
  },
  'a period that is too short skips turns'(b) { b.on().set(FCS, KEEP).set(DIV, 49 << 8).set(CS + SET, MANY); assert(gaps(b.samples(6)[0]).every(x => x === 100)); },
  'the example of 12.4.3.3: inputs take turns'(b) {
    b.on().set(FCS, KEEP).set(CS, ON | MANY | 6 << 16); assert.deepStrictEqual(b.samples(7)[1], [0, 1, 2, 1, 2, 1, 2].map(k => b.inputs[k])); b.set(CS, ON | 0x1ff << 16 | 7 << 12).cycles(97); while (b.level) b.read(FIFO); const from = b.read(CS) >> 12 & 15;
    b.set(CS + SET, MANY); assert.deepStrictEqual(b.samples(12)[1], Array.from({ length: 12 }, (_, i) => b.inputs[(from + i) % 9]));
  },
  'eight samples fit, and more are lost'(b) {
    b.on().set(FCS, KEEP | 3 << 24).set(INTE, 1).set(CS + SET, MANY); const seen = []; for (let i = 0; i < 10; i++) { b.inputs[0] = i; const was = b.level; while (b.level === was && !(b.read(FCS) & OVER)) b.cycle(); if (b.read(FCS) & OVER) break; assert.strictEqual(b.asks, i >= 2 ? 1 : 0); }
    assert.strictEqual(b.level, 8); assert(b.read(FCS) & FULL); for (let i = 0; i < 8; i++) assert.strictEqual(b.read(FIFO), i); assert(b.read(FCS) & EMPTY); b.read(FIFO); assert(b.read(FCS) & UNDER); b.set(FCS, KEEP | UNDER); assert(!(b.read(FCS) & UNDER)); assert(b.read(FCS) & OVER); b.set(FCS + SET, OVER); assert(!(b.read(FCS) & OVER));
  },
  'errors, and samples of eight bits'(b) {
    b.bad = 1; b.on().set(FCS, KEEP | SHORT | MARK).set(CS + SET, ONCE).cycles(96); assert.strictEqual(b.read(FIFO), 0x8000 | b.inputs[0] >> 4); assert(b.read(CS) & ERR && b.read(CS) & STICKY); b.bad = 0; b.set(FCS, KEEP).set(CS + SET, ONCE).cycles(96); assert.strictEqual(b.read(FIFO), b.inputs[0]);
    assert(!(b.read(CS) & ERR)); b.set(CS + SET, STICKY); assert(!(b.read(CS) & STICKY));
  },
  'requests to the DMA'(b) { b.on().set(FCS, KEEP | 1 << 24).set(CS + SET, MANY); b.cycles(300); assert.strictEqual(b.holds, 0); b.set(FCS + SET, DREQ); assert.strictEqual(b.holds, 3); b.read(FIFO); assert.strictEqual(b.holds, 2); b.set(FCS, KEEP | DREQ | 3 << 24); assert.strictEqual(b.holds, 0); },
  'off in the middle'(b) { b.on().set(FCS, KEEP).set(CS + SET, MANY).cycles(50).set(CS, 0).cycles(200); assert.strictEqual(b.level, 0); assert.strictEqual(b.read(CS) & (ON | READY), 0); b.on(); },
  'what has no meaning stops'(b) { assert(!b.write(CS + SET, ONCE)); b.on().set(CS + SET, ONCE); assert(!b.write(CS + SET, ONCE)); b.cycles(96); b.set(CS + SET, MANY); b.set(CS + SET, ONCE); assert(!b.write(CS + CLEAR, ONCE)); },
  'registers'(b) {
    assert.deepStrictEqual([CS, RESULT, DIV, INTE, INTF].map(o => b.read(o)), [0, 0, 0, 0, 0]); assert.strictEqual(b.read(FCS), EMPTY); assert.strictEqual(b.read(INTR), 1); assert.strictEqual(b.read(INTS), 0); b.set(INTF, 1); assert.strictEqual(b.read(INTS), 1); assert.strictEqual(b.asks, 1);
    b.set(DIV, 0xffffffff); assert.strictEqual(b.read(DIV), 0xffffff); b.set(CS, SENSOR); assert.strictEqual(b.read(CS), SENSOR); b.set(FCS, 0xf00000f); assert.strictEqual(b.read(FCS), 0xf00010f);
  },
};
model.run(cases, s => new Board(s), +process.argv[2] || 5);
