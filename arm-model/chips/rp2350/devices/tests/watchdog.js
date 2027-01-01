// SPDX-License-Identifier: Apache-2.0
// Runs the modelled watchdog through its registers and compares it, tick by tick, with what 12.9 of
// the datasheet says.
//   node watchdog.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('watchdog', 'DeviceTests.Watchdog.entry');
const CTRL = 0, LOAD = 4, REASON = 8, SCRATCH = 12, XOR = 0x1000, SET = 0x2000, CLEAR = 0x3000;
const TRIGGER = 0x80000000, ON = 0x40000000, PAUSES = 0x07000000, TIME = 0xffffff;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  // `lost` is the bit of noise by which a tick goes missing while a debugger could have halted a processor.
  tick(lost = 0) { this.s = call(e._tick, lost, this.s); return this; }
  ticks(n, lost = 0) { while (n-- > 0) this.tick(lost); return this; }
  read(o) { const [v, s] = pair(call(e._read, o, this.s)); this.s = s; return v; }
  write(o, v, selected = 0) { const [r, s] = pair(call(e._write, selected, o, v >>> 0, this.s)); this.s = s; return r !== STOP; }
  set(o, v) { assert(this.write(o, v)); return this; }
  get known() { return Number(call(e._known, this.s)) === 1; }
  get left() { return this.read(CTRL) & TIME; }
  get on() { return (this.read(CTRL) & ON) !== 0; }
  // Loads `n` ticks and switches it on, keeping the bits that pause it.
  start(n) { return this.set(LOAD, n).set(CTRL + SET, ON); }
}
const cases = {
  'the registers after a reset'(b) {
    assert.strictEqual(b.read(CTRL), PAUSES); assert.strictEqual(b.read(REASON), 0);
    for (let k = 0; k < 8; k++) assert.strictEqual(b.read(SCRATCH + 4 * k), 0);
    assert.strictEqual(b.read(LOAD), STOP); assert(b.known);
  },
  'it counts one tick at a time, and the time left is read only'(b) {
    const n = 2 + b.random(200); b.start(n); assert.strictEqual(b.read(CTRL), ON | PAUSES | n);
    for (let i = n; i > 1; i--) { assert.strictEqual(b.left, i); b.tick(); }
    assert.strictEqual(b.left, 1); b.set(CTRL + SET, 0); assert.strictEqual(b.left, 1);
    assert(b.on && b.known);
  },
  'it fires with the tick that was loaded, and not before'(b) {
    const n = 1 + b.random(300); b.start(n).ticks(n - 1); assert(b.known && b.on);
    b.tick(); assert(!b.known); assert.strictEqual(b.read(CTRL), STOP); assert(!b.write(LOAD, 1));
  },
  'a watchdog that is off never fires'(b) {
    b.set(LOAD, 1 + b.random(4)).ticks(500); assert(b.known && !b.on);
    assert.strictEqual(b.left, b.read(CTRL) & TIME);
  },
  'loading it again and again keeps it alive'(b) {
    let left = 0;
    for (let round = 0; round < 20; round++) {
      const n = 1 + b.random(40); b.set(LOAD, n); if (round === 0) b.set(CTRL + SET, ON);
      left = n; const ticks = b.random(n); b.ticks(ticks); left -= ticks;
      assert.strictEqual(b.left, left); assert(b.known);
    }
    b.ticks(left); assert(!b.known);
  },
  'while a pause bit is set a tick may be lost'(b) {
    const n = 20 + b.random(20); b.start(n); b.ticks(5, 1); assert.strictEqual(b.left, n);
    b.ticks(5); assert.strictEqual(b.left, n - 5);
    b.set(CTRL + CLEAR, PAUSES); assert.strictEqual(b.read(CTRL), ON | (n - 5));
    b.ticks(5, 1); assert.strictEqual(b.left, n - 10); assert(b.on);
    b.set(CTRL + SET, 1 << (24 + b.random(3))); b.ticks(3, 1); assert.strictEqual(b.left, n - 10);
  },
  'the trigger fires it at once, and reads as 0'(b) {
    b.start(1 + b.random(100)); assert.strictEqual(b.read(CTRL) & TRIGGER, 0);
    assert(b.write(CTRL + SET, TRIGGER)); assert(!b.known);
  },
  'a trigger on one that is off fires it too'(b) {
    assert(b.write(CTRL, TRIGGER)); assert(!b.known);
  },
  'what a trigger means in a write that clears or flips bits is not said'(b) {
    b.start(1 + b.random(100)); assert(!b.write(CTRL + XOR, TRIGGER));
    assert(!b.write(CTRL + CLEAR, TRIGGER)); assert(b.known && b.on);
  },
  'the eight scratch words keep what is written'(b) {
    const words = Array.from({ length: 8 }, () => b.random(2 ** 30) * 4 + b.random(4));
    words.forEach((x, k) => b.set(SCRATCH + 4 * k, x));
    words.forEach((x, k) => assert.strictEqual(b.read(SCRATCH + 4 * k), x >>> 0));
    b.set(SCRATCH + SET, 0xf0f0f0f0); assert.strictEqual(b.read(SCRATCH), (words[0] | 0xf0f0f0f0) >>> 0);
    b.set(SCRATCH + 4 + CLEAR, 0xffff); assert.strictEqual(b.read(SCRATCH + 4), (words[1] & ~0xffff) >>> 0);
    b.set(SCRATCH + 8 + XOR, 0xaaaaaaaa); assert.strictEqual(b.read(SCRATCH + 8), (words[2] ^ 0xaaaaaaaa) >>> 0);
  },
  'what is read only or write only'(b) {
    b.set(REASON, 3); assert.strictEqual(b.read(REASON), 0); assert.strictEqual(b.read(LOAD), STOP);
    b.set(LOAD, 0x1ffffff); assert.strictEqual(b.left, TIME);  // only 24 bits of it
    assert(!b.write(LOAD + SET, 1)); assert(!b.write(LOAD + XOR, 1));
  },
  'what has no meaning stops'(b) {
    assert(!b.write(CTRL + SET, ON));  // nothing loaded
    b.start(1 + b.random(10)); assert(!b.write(LOAD, 0));  // nothing left, while it is on
    b.set(CTRL + CLEAR, ON); b.set(LOAD, 0); assert(!b.write(CTRL + SET, ON));
  },
  'a watchdog that could reset a block stops the model'(b) {
    const n = 1 + b.random(100);
    assert(b.write(LOAD, n, 1)); assert(!b.write(CTRL + SET, ON, 1));
    assert(!b.write(CTRL, TRIGGER, 1)); b.set(CTRL + SET, ON);
    assert(!b.write(CTRL + SET, 0, 1)); assert(b.write(SCRATCH, 1, 1));
  },
};
model.run(cases, s => new Board(s), +process.argv[2] || 5);
