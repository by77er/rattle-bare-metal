// SPDX-License-Identifier: Apache-2.0
// Runs the modelled I2C block through its registers and its two lines, against partners that are written
// here from the rules of the bus (12.2.6), and against a second block.
//   node i2c.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const Device = require('./i2c_device.js');
const { finish, call, pair, e, STOP } = model('i2c', 'DeviceTests.I2c.entry');
const CON = 0, TAR = 4, SAR = 8, DATA = 0x10, FS_H = 0x1c, FS_L = 0x20, INTR = 0x2c, MASK = 0x30, RAW = 0x34, RX_TL = 0x38, TX_TL = 0x3c, CLR = 0x40, CLR_ABRT = 0x54,
  ENABLE = 0x6c, STATUS = 0x70, TXFLR = 0x74, RXFLR = 0x78, HOLD = 0x7c, CAUSE = 0x80, NACK = 0x84, SETUP = 0x94, ALL = 0x98, ENST = 0x9c, SPK = 0xa0;
const READ = 0x100, END = 0x200, AGAIN = 0x400, MASTER = 0x61, FAST = 4, WIDE = 0x10, WIDE_OWN = 8, LATE_EMPTY = 0x100, FULL_HOLD = 0x200;
const UNDER = 1, OVER = 2, FULL = 4, LOST = 8, EMPTY = 0x10, WANTED = 0x20, ABORT = 0x40, SENT = 0x80, ACTIVE = 0x100, STOPPED = 0x200, STARTED = 0x400, CALLED = 0x800, RESTARTED = 0x1000;

class Block {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  cycle(lines) { const [r, s] = pair(call(e._cycle, this.random(2 ** 30), lines, this.s)); this.s = s; assert(r !== STOP, 'the block stops'); }
  read(o) { const [v, s] = pair(call(e._read, this.random(2 ** 30), o, this.s)); this.s = s; return v; }
  write(o, v) { const [r, s] = pair(call(e._write, this.random(2 ** 30), o, v, this.s)); this.s = s; return r !== STOP; }
  get pulls() { return Number(call(e._pulls, this.s)); }
  get asks() { return Number(call(e._asks, this.s)); }
  set(...rows) { for (const [o, v] of rows) assert(this.write(o, v)); return this; }
  // The counts for a quick bus, which are still sound.
  master(target, more = 0) { return this.set([CON, MASTER | FAST | more], [TAR, target], [SPK, 1], [FS_H, this.h = 7 + this.random(6)], [FS_L, this.l = 9 + this.random(9)], [HOLD, this.hold = 1 + this.random(4)], [ENABLE, 1]); }
  slave(own, more = 0) { return this.set([CON, FAST | more], [SAR, own], [SPK, 1], [HOLD, 7], [SETUP, 2 + this.random(5)], [ENABLE, 1]); }
  give(...l) { for (const w of l) assert(this.write(DATA, w)); return this; }
  take() { const l = []; while (this.read(RXFLR)) l.push(this.read(DATA) & 0xff); return l; }
}
// All on one bus: everybody sees a cycle later what everybody pulls. `each` is called with the levels.
const bus = (blocks, devices, each) => { let l = 3; for (const b of blocks) l &= ~b.pulls; for (const d of devices) l &= d.out; for (const b of blocks) b.cycle(l); for (const d of devices) d.sees(l); if (each) each(l); };
const run = (blocks, devices, until, each, limit = 60000) => { for (let i = 0; !until(); i++) { assert(i < limit, 'it takes too long'); bus(blocks, devices, each); } };
const still = b => !(b.read(STATUS) & 1) && b.read(STATUS) & 4;
const settle = (b, d = []) => { for (let i = 0; i < 60; i++) bus([b].flat(), d); };
const bytes = (b, n) => Array.from({ length: n }, () => b.random(256)), hex = l => l.map(x => x.toString(16));
// How long the clock line is low and high within a byte, and how long the data line has been still before.
const times = () => { const t = { low: [], high: [] }; let was = 3, n = 0; t.see = l => { n++; if ((l ^ was) & 1) { (l & 1 ? t.low : t.high).push(n); n = 0; } was = l; }; return t; };

const cases = {
  'it writes'(b) {
    const l = bytes(b, 1 + b.random(12)), d = new Device(k => b.random(k), [0x55 * 2]), t = times(); b.master(0x55); settle(b, [d]);
    b.give(...l.map((x, i) => x | (i === l.length - 1 ? END : 0))); run([b], [d], () => still(b), t.see); settle(b, [d]);
    assert.deepStrictEqual(d.heard, ['S', 'aa', ...hex(l), 'P']); assert.strictEqual(b.read(RAW) & 0xfff, EMPTY | ACTIVE | STOPPED | STARTED); assert.strictEqual(b.read(CAUSE), 0);
    // Figure 94, as the lines here have no slope.
    for (const x of t.high.slice(1, -1)) assert.strictEqual(x, b.h + 1 + 7); for (const x of t.low.slice(1, -1)) assert.strictEqual(x, b.l + 1);
  },
  'it reads'(b) {
    const l = bytes(b, 1 + b.random(12)), d = new Device(k => b.random(k), [0x21 * 2 + 1], { back: l }); b.master(0x21); settle(b, [d]);
    b.give(...l.map((x, i) => READ | (i === l.length - 1 ? END : 0))); run([b], [d], () => still(b)); settle(b, [d]);
    assert.deepStrictEqual(d.heard, ['S', '43', ...hex(l).map((x, i) => '<' + x + (i === l.length - 1 ? '-' : '')), 'P']); assert.deepStrictEqual(b.take(), l);
  },
  'it writes, then reads after a second START, while the device holds the clock line'(b) {
    const d = new Device(k => b.random(k), [0xa0, 0xa1], { back: [1, 2, 0xfe], stretch: true }); b.master(0x50); settle(b, [d]);
    b.give(0x12, 0x34, READ, READ, READ | END); run([b], [d], () => still(b)); settle(b, [d]);
    assert.deepStrictEqual(d.heard, ['S', 'a0', '12', '34', 'S', 'a1', '<1', '<2', '<fe-', 'P']); assert.strictEqual(b.read(DATA), 0x801); assert.deepStrictEqual(b.take(), [2, 0xfe]);
  },
  'without second STARTs it begins anew'(b) {
    const d = new Device(k => b.random(k), [0xa0, 0xa1], { back: [7] }); b.master(0x50); b.set([ENABLE, 0], [CON, FAST | 0x41], [ENABLE, 1]); settle(b, [d]);
    b.give(0x12, 0x34 | AGAIN, READ | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', 'a0', '12', 'P', 'S', 'a0', '34', 'P', 'S', 'a1', '<7-', 'P']);
  },
  'without a command it holds the clock line, and a read waits before its answer'(b) {
    const d = new Device(k => b.random(k), [0xa0, 0xa1], { back: [7, 9] }); b.master(0x50); settle(b, [d]); b.give(5); for (let i = 0; i < 3000; i++) bus([b], [d]);
    assert.strictEqual(b.pulls & 1, 1); assert.deepStrictEqual(d.heard, ['S', 'a0', '5']); b.give(6); for (let i = 0; i < 3000; i++) bus([b], [d]); assert.deepStrictEqual(d.heard, ['S', 'a0', '5', '6']);
    b.give(READ); for (let i = 0; i < 3000; i++) bus([b], [d]); assert.deepStrictEqual(d.heard, ['S', 'a0', '5', '6', 'S', 'a1']); assert.strictEqual(b.pulls & 1, 1);
    b.give(READ | AGAIN | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', 'a0', '5', '6', 'S', 'a1', '<7-', 'S', 'a1', '<9-', 'P']); assert.deepStrictEqual(b.take(), [7, 9]);
  },
  'ten bits of address'(b) {
    const d = new Device(k => b.random(k), [0xf4, 0xf5], { back: [3] }); b.master(0x2c5, WIDE); settle(b, [d]);
    b.give(1, 2 | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', 'f4', 'c5', '1', '2', 'P']); d.heard = [];
    b.give(READ | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', 'f4', 'c5', 'S', 'f5', '<3-', 'P']);
  },
  'nobody answers an address, or a byte'(b) {
    const d = new Device(k => b.random(k), [0xa0], { accepts: 1 }); b.master(0x51, LATE_EMPTY); settle(b, [d]); b.give(1, 2, 3 | END); run([b], [d], () => b.read(RAW) & STOPPED); settle(b, [d]);
    assert.deepStrictEqual(d.heard, ['S', 'a2-', 'P']); assert.strictEqual(b.read(CAUSE), 1 + 3 * 2 ** 23); assert(b.read(RAW) & ABORT); assert.strictEqual(b.read(TXFLR), 0); b.give(9); assert.strictEqual(b.read(TXFLR), 0);
    b.read(CLR_ABRT); assert.strictEqual(b.read(CAUSE), 0); b.read(CLR); settle(b, [d]); b.set([ENABLE, 0], [TAR, 0x50], [ENABLE, 1]); d.heard = [];
    b.give(1, 2, 3 | END); run([b], [d], () => b.read(RAW) & STOPPED); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', 'a0', '1', '2-', 'P']); assert.strictEqual(b.read(CAUSE) % 2 ** 23, 8);
  },
  'a general call and the START byte'(b) {
    const d = new Device(k => b.random(k), [0, 0xa0]); b.master(0x50 | 0x800); settle(b, [d]); b.give(6 | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', '0', '6', 'P']); d.heard = [];
    b.give(READ | END); run([b], [d], () => b.read(RAW) & ABORT && still(b)); settle(b, [d]); assert.strictEqual(b.read(CAUSE) % 2 ** 23, 0x20); assert.deepStrictEqual(d.heard, ['S', '0', 'P']); d.heard = []; b.read(CLR);
    b.set([ENABLE, 0], [TAR, 0x50 | 0xc00], [ENABLE, 1]); b.give(6 | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard, ['S', '1-', 'S', 'a0', '6', 'P']);
    b.set([ENABLE, 0], [CON, FAST | 0x41], [ENABLE, 1]); b.give(6 | END); settle(b, [d]); assert.strictEqual(b.read(CAUSE) % 2 ** 23, 0x200);
  },
  'the program gives up'(b) {
    const d = new Device(k => b.random(k), [0xa0]); b.master(0x50); settle(b, [d]); b.give(1, 2, 3, 4); run([b], [d], () => d.heard.length > 2); assert(b.write(ENABLE, 3)); assert.strictEqual(b.read(ENABLE), 3);
    run([b], [d], () => still(b)); settle(b, [d]); assert.strictEqual(b.read(ENABLE), 1); assert.strictEqual(b.read(CAUSE) % 2 ** 23, 0x10000); assert.strictEqual(d.heard.pop(), 'P'); assert(d.heard.length <= 5);
  },
  'two masters at once: one of them loses'(b) {
    const a = new Block(b.random(2 ** 30) + 1), d = new Device(k => b.random(k), [0xa0]); b.master(0x50); a.master(0x50); a.h = b.h; const x = b.random(128), y = b.random(128); settle([a, b], [d]);
    a.give(x | END); b.give(y | END); run([a, b], [d], () => still(a) && still(b)); settle([a, b], [d]); const lost = [a, b].filter(z => z.read(RAW) & ABORT);
    const said = d.heard.filter(z => z !== 'P' && z !== 'S' && z !== 'a0');
    if (lost.length) { assert.strictEqual(lost.length, 1); assert.strictEqual(lost[0].read(CAUSE) % 2 ** 23, 0x1000); assert.deepStrictEqual(said, [(lost[0] === a ? y : x).toString(16)]); } else assert(x === y && said.length === 1 || said.length === 2);
  },
  'two blocks, master and slave'(b) {
    const s = new Block(b.random(2 ** 30) + 1), more = b.random(2) ? FULL_HOLD : 0, there = bytes(b, 1 + b.random(14)), back = bytes(b, 1 + b.random(5)); s.slave(0x3a, more); b.master(0x3a); b.set([ENABLE, 0], [FS_L, 20 + b.random(9)], [ENABLE, 1]); settle([b, s]);
    for (const [i, x] of there.entries()) b.give(x | (i ? 0 : 0)); run([b, s], [], () => s.read(RXFLR) === there.length); assert(s.read(RAW) & FULL); assert.deepStrictEqual(s.take(), there); assert(!(s.read(RAW) & RESTARTED)); s.give(0xee);
    for (let i = 0; i < back.length; i++) b.give(READ | (i === back.length - 1 ? END : 0)); run([b, s], [], () => s.read(RAW) & WANTED); assert(s.read(RAW) & ABORT && s.read(RAW) & RESTARTED); assert.strictEqual(s.read(CAUSE), 0x2000 + 2 ** 23); s.read(CLR);
    for (let i = 0; i < 500; i++) bus([b, s], []); const extra = b.random(2); s.give(...back); if (extra) s.give(1); run([b, s], [], () => still(b)); settle([b, s]); assert.deepStrictEqual(b.take(), back); assert(s.read(RAW) & SENT); assert(s.read(RAW) & STOPPED);
    assert.strictEqual(s.read(RAW) & ABORT, extra ? ABORT : 0);
  },
  'a slave is asked again for each byte that is missing'(b) {
    const s = new Block(b.random(2 ** 30) + 1).slave(0x3a), back = bytes(b, 4); b.master(0x3a); b.set([ENABLE, 0], [FS_L, 20], [ENABLE, 1]); settle([b, s]); b.give(READ, READ, READ, READ | END);
    for (const x of back) { run([b, s], [], () => s.read(RAW) & WANTED); s.read(0x50); for (let i = 0; i < b.random(300); i++) bus([b, s], []); s.give(x); } run([b, s], [], () => still(b)); settle([b, s]); assert.deepStrictEqual(b.take(), back);
  },
  'a slave with ten bits, and a general call'(b) {
    const s = new Block(b.random(2 ** 30) + 1).slave(0x13a, WIDE_OWN); b.master(0x13a, WIDE); b.set([ENABLE, 0], [FS_L, 20], [ENABLE, 1]); settle([b, s]); b.give(1, 2, READ | END); run([b, s], [], () => s.read(RAW) & WANTED); assert.deepStrictEqual(s.take(), [1, 2]);
    s.give(0x77); run([b, s], [], () => still(b)); settle([b, s]); assert.deepStrictEqual(b.take(), [0x77]); b.set([ENABLE, 0], [TAR, 0x800], [ENABLE, 1]); b.give(9 | END); run([b, s], [], () => still(b)); settle([b, s]); assert.deepStrictEqual(s.take(), [9]); assert(s.read(RAW) & CALLED);
    s.set([ENABLE, 0], [ALL, 0], [ENABLE, 1]); b.give(9 | END); run([b, s], [], () => still(b)); settle([b, s]); assert.strictEqual(b.read(CAUSE) % 2 ** 23, 0x10);
  },
  'a full queue loses bytes, or holds the bus'(b) {
    for (const more of [0, FULL_HOLD]) {
      const s = new Block(b.random(2 ** 30) + 1).slave(0x3a, more); const m = new Block(b.random(2 ** 30) + 1).master(0x3a); m.set([ENABLE, 0], [FS_L, 20], [ENABLE, 1]); settle([m, s]);
      let n = 0, got = []; run([m, s], [], () => n === 18, () => { if (n < 18 && m.read(TXFLR) < 16) m.give(n++ | (n === 18 ? END : 0)); }); for (let i = 0; i < 9000; i++) bus([m, s], []);
      assert.strictEqual(s.read(RXFLR), 16); assert.strictEqual(s.read(RAW) & OVER, more ? 0 : OVER); while (s.read(RXFLR) || m.read(STATUS) & 1) { got.push(...s.take()); for (let i = 0; i < 3000; i++) bus([m, s], []); }
      assert.deepStrictEqual(got, Array.from({ length: more ? 18 : 16 }, (_, i) => i));
    }
  },
  'a slave that refuses data, and one that is switched off'(b) {
    const s = new Block(b.random(2 ** 30) + 1).slave(0x3a); s.set([ENABLE, 0], [NACK, 1], [ENABLE, 1]); b.master(0x3a); b.set([ENABLE, 0], [FS_L, 20], [ENABLE, 1]); settle([b, s]); b.give(1, 2 | END); run([b, s], [], () => still(b)); settle([b, s]);
    assert.strictEqual(b.read(CAUSE) % 2 ** 23, 8); assert.strictEqual(s.read(RXFLR), 0); b.read(CLR); settle([b, s]); s.set([ENABLE, 0], [NACK, 0], [ENABLE, 1]); b.give(1, 2, 3 | END); run([b, s], [], () => s.read(RXFLR)); s.set([ENABLE, 0]); assert.strictEqual(s.read(ENST) & 1, 1);
    run([b, s], [], () => !(s.read(ENST) & 1) && still(b)); assert.strictEqual(s.read(ENST), 6); assert(b.read(RAW) & ABORT); assert.strictEqual(s.read(RAW), 0);
  },
  'switching a master off'(b) {
    const d = new Device(k => b.random(k), [0xa0]); b.master(0x50); settle(b, [d]); b.give(1 | END, 2 | END); run([b], [d], () => d.heard.length); b.set([ENABLE, 0]); assert.strictEqual(b.read(ENST) & 1, 1); run([b], [d], () => !(b.read(ENST) & 1)); settle(b, [d]);
    assert.deepStrictEqual(d.heard, ['S', 'a0', '1', 'P']); assert.strictEqual(b.read(RAW), 0); b.set([ENABLE, 1]).give(3 | END); run([b], [d], () => still(b)); settle(b, [d]); assert.deepStrictEqual(d.heard.slice(4), ['S', 'a0', '3', 'P']);
  },
  'queues, thresholds and interrupts'(b) {
    b.master(0x50); assert.strictEqual(b.read(RAW), EMPTY); assert.strictEqual(b.asks, 1); assert(b.write(ENABLE, 5)); b.set([TX_TL, 3], [MASK, 0x10]); b.give(1, 2, 3); assert.strictEqual(b.asks, 1); b.give(4); assert.strictEqual(b.asks, 0);
    for (let i = 0; i < 12; i++) b.give(i); assert.strictEqual(b.read(STATUS), 0); b.give(0); assert(b.read(RAW) & LOST); assert.strictEqual(b.read(TXFLR), 16); settle(b); assert.strictEqual(b.pulls, 0); b.read(DATA); assert(b.read(RAW) & UNDER); b.read(0x44); assert(!(b.read(RAW) & UNDER));
  },
  'what has no meaning stops'(b) {
    assert(b.write(ENABLE, 1)); b.give(1); assert.throws(() => settle(b)); // the counts after a reset are too small for the spikes
    const c = new Block(2).set([CON, 0x21]); assert(!c.write(ENABLE, 1)); const d = new Block(3).master(1); assert(!d.write(ENABLE, 3)); assert(d.write(CON, 0)); assert.strictEqual(d.read(CON), 0x65);
  },
  'the registers read as after a reset'(b) {
    const rows = [[0, 0x65], [4, 0x55], [8, 0x55], [0x14, 0x28], [0x18, 0x2f], [0x1c, 6], [0x20, 13], [0x30, 0x8ff], [0x34, 0], [0x6c, 0], [0x70, 6], [0x7c, 1], [0x94, 0x64], [0x98, 1], [0x9c, 0], [0xa0, 7], [0xf8, 0x3230312a], [0xfc, 0x44570140]];
    for (const [o, v] of rows) assert.strictEqual(b.read(o), v, o.toString(16)); b.set([0x14, 1], [0x18, 1], [0xa0, 0], [CON, 0x67]); assert.deepStrictEqual([0x14, 0x18, 0xa0, CON].map(o => b.read(o)), [6, 8, 1, 0x65]);
  },
};
model.run(cases, s => new Block(s), +process.argv[2] || 5);
