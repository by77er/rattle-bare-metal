// SPDX-License-Identifier: Apache-2.0
// Runs the modelled SPI block through its registers and its wires, against a partner that is written
// here from 12.3.4 of the datasheet, and against a second block.
//   node spi.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('spi', 'DeviceTests.Spi.entry');
const CR0 = 0, CR1 = 4, DR = 8, SR = 12, CPSR = 16, IMSC = 20, RIS = 24, MIS = 28, ICR = 32, DMACR = 36;
const LOOP = 1, ON = 2, SLAVE = 4, MUTE = 8, EMPTY = 1, ROOM = 2, SOME = 4, FULL = 8, BUSY = 16, FREE = 2, UNSURE = 3;
const HIGH = 0x40, LATE = 0x80, TI = 0x10, MICROWIRE = 0x20;

class Block {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  cycle(wires = 0) { const [r, s] = pair(call(e._cycle, this.random(2 ** 30), wires, this.s)); this.s = s; return r !== STOP; }
  read(o) { const [v, s] = pair(call(e._read, this.random(2 ** 30), o, this.s)); this.s = s; return v; }
  write(o, v) { const [r, s] = pair(call(e._write, this.random(2 ** 30), o, v, this.s)); this.s = s; return r !== STOP; }
  get asks() { return Number(call(e._asks, this.s)); }
  get wires() { return [0, 1, 2].map(k => Number(call(e._wire, k, this.s))); } // clock, select, data
  level(x) { return x < FREE ? x : this.random(2); }
  // `size` bits, in a format, with a clock of `half` cycles each way.
  begin(size, format = 0, half = 1, switches = 0) {
    const even = half <= 127 ? [2 * half, 0] : [254, half / 127 - 1];
    assert(this.write(CPSR, even[0]) && this.write(CR0, even[1] << 8 | format | size - 1) && this.write(CR1, switches | ON)); return this;
  }
  give(...words) { for (const w of words) assert(this.write(DR, w)); return this; }
  take() { const l = []; while (this.read(SR) & SOME) l.push(this.read(DR)); return l; }
}
// The far side of a master: it takes what the data line shows at the edges that the format names, and
// answers with its own words in the same way. It knows nothing of how the model counts.
class Partner {
  constructor(size, format, answers) { Object.assign(this, { size, format, answers: answers.slice(), heard: [], bits: '', k: 0, out: undefined, frames: 0, was: undefined, edges: [], t: 0 }); }
  bit(j) { const w = this.word; return w === undefined ? undefined : w >> this.size - 1 - j & 1; }
  sees([clock, select, data]) {
    this.t++; const f = this.format, was = this.was; this.was = [clock, select]; if (!was) return;
    const rise = clock > was[0], fall = clock < was[0], high = f & HIGH ? 1 : 0;
    const take = () => { assert(data < FREE, 'the line has to show a bit'); this.bits += data; };
    const done = n => { if (this.bits.length === n) { this.heard.push(parseInt(this.bits, 2)); this.bits = ''; return true; } };
    if (rise || fall) this.edges.push(this.t);
    if (f & TI) {
      if (fall) { if (this.on) { take(); if (done(this.size)) this.on = false; } if (select) { this.on = true; this.k = 0; this.word = this.answers.shift(); this.frames++; } }
      if (rise && this.on) this.out = this.bit(this.k++);
    } else if (f & MICROWIRE) {
      if (select < was[1]) { this.frames++; this.k = 0; }
      if (select) { assert(!rise && !fall); return; }
      if (rise) { this.k++; if (this.k <= 8) { take(); done(8); if (this.k === 8) this.word = this.answers.shift(); } }
      if (fall) { this.out = this.k === 8 ? 0 : this.k > 8 && this.k < 9 + this.size ? this.bit(this.k - 9) : undefined; if (this.k === 9 + this.size) this.k = 0; }
    } else {
      if (select < was[1]) { assert.strictEqual(clock, high); this.frames++; this.k = 0; this.bits = ''; if (!(f & LATE)) { this.word = this.answers.shift(); this.out = this.bit(0); } }
      if (select > was[1]) { assert.strictEqual(this.bits, ''); this.out = undefined; }
      const leading = high ? fall : rise, trailing = high ? rise : fall;
      if (leading || trailing) assert(!select);
      if (f & LATE ? leading : trailing) { this.out = this.bit(f & LATE ? this.k % this.size : this.k + 1); if (f & LATE) { if (this.k % this.size === 0) { this.word = this.answers.shift(); this.out = this.bit(0); } } this.k++; }
      if (f & LATE ? trailing : leading) { take(); done(this.size); }
    }
  }
}
const talk = (b, p, until, limit = 20000) => { for (let i = 0; !until(); i++) { assert(i < limit, 'it takes too long'); p.sees(b.wires); const out = p.out; assert(b.cycle((out === undefined ? b.random(2) : out) * 4)); } };
// Two blocks, of which the first is the master.
const together = (a, b, n) => {
  for (let i = 0; i < n; i++) {
    const [c, s, d] = a.wires, [x, y, r] = b.wires; assert(x === FREE && y === FREE);
    const wires = a.level(c) + 2 * a.level(s); assert(a.cycle(wires + 4 * a.level(r)), 'the master stops'); assert(b.cycle(wires + 4 * b.level(d)), 'the slave stops');
  }
};
const modes = [0, HIGH, LATE, HIGH | LATE, TI];
const exchange = (format, half) => b => {
  const size = 4 + b.random(13), n = 1 + b.random(8), top = 2 ** size, out = [], back = [];
  for (let i = 0; i < n; i++) { out.push(b.random(65536)); back.push(b.random(top)); }
  b.give(...out).begin(size, format, half); const p = new Partner(size, format, back);
  talk(b, p, () => !(b.read(SR) & BUSY)); const sent = format & MICROWIRE ? 256 : top;
  assert.deepStrictEqual(p.heard, out.map(w => w % sent)); assert.deepStrictEqual(b.take(), back);
  if (n > 1 || p.edges.length) for (let i = 1; i < p.edges.length; i++) { const d = p.edges[i] - p.edges[i - 1]; assert(d === half || format % 256 === 0 && d > half || format === HIGH && d > half || d > 2 * half && d % half >= 0); }
};
const cases = {
  'SPI, mode 0, as fast as it goes': exchange(0, 1),
  'SPI, mode 0': exchange(0, 3),
  'SPI, mode 1': exchange(LATE, 2),
  'SPI, mode 2': exchange(HIGH, 1),
  'SPI, mode 3': exchange(HIGH | LATE, 1),
  "Texas Instruments' format": exchange(TI, 2),
  'Microwire': exchange(MICROWIRE, 2),
  'words that are there in time follow without a pause, where the format lets them'(b) {
    for (const [format, pauses] of [[0, true], [LATE, false], [TI, false], [MICROWIRE, false]]) {
      const b2 = new Block(b.random(2 ** 30) + 1).give(1, 2, 3); for (let i = 0; i < 200; i++) b2.cycle();
      b2.begin(8, format, 1); const p = new Partner(8, format, [4, 5, 6]); talk(b2, p, () => !(b2.read(SR) & BUSY));
      const gaps = p.edges.slice(1).map((t, i) => t - p.edges[i]).filter(d => d > 1).length; assert.strictEqual(gaps, pauses ? 2 : 0, 'format ' + format); assert.deepStrictEqual(p.heard, [1, 2, 3]);
    }
  },
  'two blocks, master and slave'(b) {
    for (const format of modes) try {
      const a = new Block(b.random(2 ** 30) + 1), c = new Block(b.random(2 ** 30) + 1), size = 4 + b.random(13), n = 1 + b.random(4);
      const list = () => Array.from({ length: n }, () => b.random(2 ** size)), there = list(), back = list();
      c.give(...back); for (let i = 0; i < 40; i++) c.cycle(2 + (format & HIGH ? 1 : 0)); c.begin(size, format, 6, SLAVE);
      for (let i = 0; i < 400; i++) c.cycle((format & TI ? 0 : 2) + (format & HIGH ? 1 : 0)); a.begin(size, format, 6 + b.random(4)).give(...there);
      for (let i = 0; a.read(SR) & BUSY; i++) { assert(i < 200); together(a, c, 100); } together(a, c, 20);
      assert.deepStrictEqual(c.take(), there, 'there, in format ' + format); assert.deepStrictEqual(a.take(), back, 'back, in format ' + format);
    } catch (x) { console.log(format); throw x; }
  },
  'it hears itself in a loop'(b) { for (const f of modes) { const c = new Block(b.random(2 ** 30) + 1).begin(9, f, 1, LOOP).give(1, 0x1ff, 0xaa); for (let i = 0; c.read(SR) & BUSY; i++) { assert(i < 2000); c.cycle(); } assert.deepStrictEqual(c.take(), [1, 0x1ff, 0xaa]); } },
  'the ninth word is lost, and the overrun tells'(b) {
    b.begin(4, 0, 1, LOOP); for (let i = 0; i < 9; i++) { b.give(i); while (b.read(SR) & BUSY) b.cycle(); }
    assert.strictEqual(b.read(SR), EMPTY | ROOM | SOME | FULL); assert.strictEqual(b.read(RIS) & 1, 1); assert(b.write(IMSC, 1)); assert.strictEqual(b.asks, 1);
    assert(b.write(ICR, 1)); assert.strictEqual(b.asks, 0); assert.deepStrictEqual(b.take(), [0, 1, 2, 3, 4, 5, 6, 7]);
  },
  'interrupts at half full and half empty, and the timeout'(b) {
    b.begin(4, 0, 1, LOOP); assert.strictEqual(b.read(RIS), 8); b.give(1, 2, 3, 4, 5); assert.strictEqual(b.read(RIS), 0); while (b.read(SR) & BUSY) b.cycle();
    assert.strictEqual(b.read(RIS) & 12, 12); for (let i = 0; !(b.read(RIS) & 2); i++) { assert(i < 100); b.cycle(); } b.read(DR); b.read(DR); assert.strictEqual(b.read(RIS) & 4, 0); assert(b.write(ICR, 2)); assert.strictEqual(b.read(MIS), 0);
  },
  'what has no meaning stops'(b) {
    assert.strictEqual(b.read(DR), STOP); assert(!new Block(1).write(CR1, ON)); for (let i = 0; i < 8; i++) b.give(i); assert(!b.write(DR, 8));
    b.write(CPSR, 2); for (const c of [2, 0x37]) { assert(b.write(CR0, c)); assert(!b.write(CR1, ON)); } assert(b.write(CR0, 7)); assert(b.write(CR1, ON)); assert(!b.write(CR0, 8)); assert(b.write(CR0, 7)); assert(!b.write(CR1, ON | SLAVE));
    while (!b.wires.includes(0) || b.wires[1]) b.cycle(); assert(!b.write(CR1, 0));
  },
  'the registers read as after a reset'(b) { assert.deepStrictEqual([CR0, CR1, SR, CPSR, IMSC, RIS, MIS, DMACR, 0xfe0, 0xfe4, 0xfe8, 0xffc].map(o => b.read(o)), [0, 0, 3, 0, 0, 8, 0, 0, 0x22, 0x10, 0x34, 0xb1]); },
};
model.run(cases, s => new Block(s), +process.argv[2] || 5);
