// SPDX-License-Identifier: Apache-2.0
// Runs the six tick generators through their registers, cycle of clk_ref by cycle, against what 8.5
// says of them. The numbers it counts are what `Ticks.steady` proves in general.
//   node ticks.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('ticks', 'DeviceTests.Ticks.entry');
// Each generator has three registers, 12 bytes apart: CTRL, CYCLES and COUNT.
const CTRL = 0, CYCLES = 4, COUNT = 8, EACH = 12, SIX = 72;
const SET = 0x2000, CLEAR = 0x3000, ENABLED = 1, RUNNING = 2;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  cycle() { this.s = call(e._cycle, this.s); return this; }
  settle(k, phase = 0) { this.s = call(e._settle, k, phase, this.s); return this; }
  read(o) { const [v, s] = pair(call(e._read, o, this.s)); this.s = s; return v; }
  write(a, v) { const [r, s] = pair(call(e._write, a, v >>> 0, this.s)); this.s = s; return r !== STOP; }
  set(a, v) { assert(this.write(a, v)); return this; }
  ticking(k) { return Number(call(e._ticking, k, this.s)) === 1; }
  left(k) { return Number(call(e._left, k, this.s)); }
  // Gives generator `k` a period, switches it on and lets it take that up.
  begin(k, cycles, phase = 0) {
    return this.set(EACH * k + CYCLES, cycles).set(EACH * k + CTRL, ENABLED).settle(k, phase);
  }
  // `n` cycles of clk_ref, and how many of them ticked: `made n g` itself.
  made(n, k) { let t = 0; while (n-- > 0) { if (this.ticking(k)) t++; this.cycle(); } return t; }
}
// How many of `n` cycles tick, for a generator that has `left` to go and a period of `cycles`.
const expected = (n, left, cycles) => n <= left ? 0 : Math.floor((n - left - 1) / cycles) + 1;

const cases = {
  'the registers after a reset'(b) {
    for (let k = 0; k < 6; k++) {
      assert.strictEqual(b.read(EACH * k + CTRL), 0);
      assert.strictEqual(b.read(EACH * k + CYCLES), 0);
      assert.strictEqual(b.read(EACH * k + COUNT), STOP);  // the count that is left isn't covered
    }
  },
  'a period of none is refused, and so is anything past the six'(b) {
    const k = b.random(6);
    assert(!b.write(EACH * k + CTRL, ENABLED));  // nothing to count
    assert(!b.write(EACH * k + CTRL + SET, ENABLED));
    b.set(EACH * k + CYCLES, 1 + b.random(511));
    b.set(EACH * k + CTRL + SET, ENABLED);  // now it has a period
    assert.strictEqual(b.read(EACH * k + CTRL), ENABLED);
    assert(!b.write(SIX, 1) && !b.write(SIX + CTRL, 0));
    assert.strictEqual(b.read(SIX + 4), STOP);
  },
  'it takes its period up at any point in it, and then ticks at its own pace'(b) {
    const k = b.random(6), cycles = 2 + b.random(30), phase = b.random(1000);
    b.begin(k, cycles, phase);
    assert.strictEqual(b.read(EACH * k + CTRL), ENABLED | RUNNING);
    const left = b.left(k);
    assert(left < cycles && left === phase % cycles);
    const n = 200 + b.random(300), ticks = b.made(n, k);
    assert.strictEqual(ticks, expected(n, left, cycles));
    // `Ticks.steady` in numbers: the ticks and the cycles never part by a whole period.
    assert(ticks * cycles < n + cycles); assert(n < ticks * cycles + cycles);
  },
  'the first tick comes with the cycle that the count runs out on'(b) {
    const k = b.random(6), cycles = 2 + b.random(20);
    b.begin(k, cycles, cycles - 1);  // the longest wait there is
    assert.strictEqual(b.made(cycles - 1, k), 0);
    assert(b.ticking(k)); assert.strictEqual(b.made(1, k), 1);
    assert.strictEqual(b.left(k), cycles - 1);  // and the period begins again
  },
  'another period while it runs is refused, and the same one again is taken'(b) {
    const k = b.random(6), cycles = 2 + b.random(30);
    b.begin(k, cycles, b.random(100));
    assert(!b.write(EACH * k + CYCLES, cycles + 1));
    assert(!b.write(EACH * k + CYCLES + SET, 0x100));
    b.set(EACH * k + CYCLES, cycles);  // the same number is no change at all
    assert.strictEqual(b.read(EACH * k + CYCLES), cycles);
  },
  'the count is read only, and only nine bits of the period are kept'(b) {
    const k = b.random(6);
    b.set(EACH * k + CYCLES, 0x3ff); assert.strictEqual(b.read(EACH * k + CYCLES), 0x1ff);
    b.set(EACH * k + CTRL, ENABLED).settle(k, 0);
    const left = b.left(k);
    b.set(EACH * k + COUNT, 5); assert.strictEqual(b.left(k), left);  // a write to it does nothing
    assert.strictEqual(b.read(EACH * k + COUNT), STOP);
  },
  'one that is switched off stops at the next settle, and holds its count'(b) {
    const k = b.random(6), cycles = 3 + b.random(20);
    b.begin(k, cycles, 1 + b.random(2));
    b.made(2, k);
    b.set(EACH * k + CTRL + CLEAR, ENABLED);
    assert.strictEqual(b.read(EACH * k + CTRL), RUNNING);  // still running, until it settles
    b.settle(k, 0); assert.strictEqual(b.read(EACH * k + CTRL), 0);
    const left = b.left(k);
    assert.strictEqual(b.made(50, k), 0); assert.strictEqual(b.left(k), left);
    b.set(EACH * k + CTRL + SET, ENABLED).settle(k, 0);
    assert.strictEqual(b.made(cycles, k), 1);  // and it goes again
  },
  'the six keep their own pace beside each other'(b) {
    const fast = b.random(6), slow = (fast + 1 + b.random(5)) % 6;
    const quick = 2 + b.random(5), long = 20 + b.random(40);
    b.begin(fast, quick, 0).begin(slow, long, 0);
    const n = 300 + b.random(200);
    let a = 0, c = 0;
    for (let i = 0; i < n; i++) { if (b.ticking(fast)) a++; if (b.ticking(slow)) c++; b.cycle(); }
    assert.strictEqual(a, expected(n, 0, quick));
    assert.strictEqual(c, expected(n, 0, long));
  },
};
model.run(cases, s => new Board(s), +process.argv[2] || 5);
