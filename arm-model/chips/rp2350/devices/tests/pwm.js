// SPDX-License-Identifier: Apache-2.0
// Runs slices of the modelled PWM through their registers and compares them, cycle by cycle, with what
// 12.5.2 of the datasheet says. What it leaves open is picked at random.
//   node pwm.js [SEEDS]
"use strict";
const m = require('../out/pwm.js'), F = m.F, assert = require('assert');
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
const e = F(m.G['DeviceTests.Pwm.entry']()), STOP = 2 ** 32;
const pair = r => { const k = Object.keys(r); return [Number(F(r[k[0]])), F(r[k[1]])]; };
const CSR = 0, DIV = 4, CTR = 8, CC = 12, TOP = 16, EN = 0xf0, INTR = 0xf4, INTE0 = 0xf8, INTF1 = 0x108, INTS0 = 0x100, INTS1 = 0x10c;
const ON = 1, BOTH = 2, INVERT_A = 4, INVERT_B = 8, LEVEL = 16, RISE = 32, FALL = 48, RETARD = 64, ADVANCE = 128, FLIP = 0x1000, SET = 0x2000, CLEAR = 0x3000;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); this.high = 0; }
  get noise() { let x = 0n; for (let i = 0; i < 12; i++) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; x = x << 32n | BigInt(this.n); } return x; }
  // The outputs of slice k in each of n cycles: A is 1 and B 2.
  cycles(n, k = 0) { const out = []; while (n-- > 0) { this.s = call(e._cycle, this.noise, this.high, this.s); out.push(Number(call(e._output, k, this.s))); } return out; }
  read(o) { const [v, s] = pair(call(e._read, this.noise, o, this.s)); this.s = s; return v; }
  write(o, v) { const [r, s] = pair(call(e._write, this.noise, o, v >>> 0, this.s)); this.s = s; return r !== STOP; }
  set(k, o, v) { assert(this.write(0x14 * k + o, v)); return this; }
  lines() { return Number(call(e._lines, this.s)); }
  wraps() { return Number(call(e._wraps, this.s)); }
}
// A slice that counts at full speed, from a wrap on. A counter at its last value wraps whatever the limit.
const begun = (b, top, a, c, more = 0, k = 0) => {
  b.set(k, TOP, top).set(k, CC, c * 65536 + a).set(k, CSR, more).set(k, CTR, 0xffff).set(k, CSR, ON | more).cycles(1, k);
  assert(b.wraps() >> k & 1); return b;
};
const text = l => l.map(x => x & 1).join('');
const cases = {
  'the example of 12.5.2.1: a period of 4, with 1 and 3 of them high'(b) {
    begun(b, 3, 1, 3); const l = b.cycles(8); assert.deepStrictEqual(l, [2, 2, 0, 3, 2, 2, 0, 3]);
  },
  'up and down, it stays at either end for two counts'(b) {
    begun(b, 3, 2, 0).set(0, CSR, BOTH).set(0, CTR, 1).set(0, CSR, ON | BOTH);
    b.cycles(1); for (let i = 0; !b.wraps(); i++) { assert(i < 9); b.cycles(1); } // it goes up or down first
    assert.strictEqual(text(b.cycles(16)), '1000011110000111');
  },
  'levels of 0 and of more than the limit never toggle'(b) { begun(b, 9, 0, 10); assert(b.cycles(50).every(x => x === 2)); },
  'inverted outputs'(b) { begun(b, 3, 1, 3, INVERT_A | INVERT_B); assert.deepStrictEqual(b.cycles(4), [1, 1, 3, 0]); },
  'a divider of 2.5 counts four times in 10 cycles'(b) {
    b.set(0, DIV, 2 << 4 | 8).set(0, CSR, ON); b.cycles(20); const from = b.read(CTR); b.cycles(1000); assert.strictEqual(b.read(CTR) - from, 400);
  },
  'a divider of 0 is one of 256, without a fraction'(b) {
    assert(!b.write(DIV, 8)); b.set(0, DIV, 0); assert.strictEqual(b.read(DIV), 0); b.set(0, CSR, ON); b.cycles(3); const from = b.read(CTR); b.cycles(2560); assert.strictEqual(b.read(CTR) - from, 10);
  },
  'new levels wait for the next wrap'(b) {
    begun(b, 7, 2, 0); b.cycles(1); b.set(0, CC, 6); assert.strictEqual(b.read(CC), 6);
    assert.strictEqual(text(b.cycles(6)), '000000'); assert.strictEqual(text(b.cycles(8)), '11111100');
  },
  'an input opens the divider, as a level or by its edges'(b) {
    for (const [mode, want] of [[LEVEL, 30], [RISE, 3], [FALL, 3]]) {
      b.set(0, CSR, 0).set(0, CTR, 0).set(0, CSR, mode); b.high = 0; b.cycles(2); b.set(0, CSR, ON | mode);
      assert.strictEqual(b.cycles(1)[0] & 4, 4);
      for (let i = 0; i < 3; i++) { b.high = 1; b.cycles(10); b.high = 0; b.cycles(5); } assert.strictEqual(b.read(CTR), want);
    }
  },
  'the phase moves by one count each way, and the bit clears itself'(b) {
    b.set(0, DIV, 4 << 4).set(0, CSR, ON); b.cycles(16); const at = b.read(CTR);
    b.set(0, CSR, ON | ADVANCE); b.cycles(4); assert.strictEqual(b.read(CTR), at + 2); assert.strictEqual(b.read(CSR), ON);
    b.set(0, CSR, ON | RETARD); b.cycles(4); assert.strictEqual(b.read(CTR), at + 2); assert.strictEqual(b.read(CSR), ON);
  },
  'no advance at full speed, and no shift of a slice that is off'(b) {
    assert(!b.write(CSR, ON | ADVANCE)); assert(!b.write(CSR, RETARD)); assert(b.write(CSR, ON | RETARD));
  },
  'EN starts slices together'(b) {
    for (const k of [1, 4, 11]) b.set(k, CTR, 100); assert(b.write(EN, 1 << 1 | 1 << 4 | 1 << 11)); b.cycles(50);
    for (const k of [1, 4, 11]) { assert.strictEqual(b.read(0x14 * k + CTR), 150); assert.strictEqual(b.read(0x14 * k), ON); }
    assert(b.write(EN + CLEAR, 1 << 4)); assert.strictEqual(b.read(EN), 1 << 1 | 1 << 11); b.cycles(1); assert.strictEqual(b.read(0x14 * 4 + CTR), 150);
  },
  'a wrap interrupts until it is acknowledged'(b) {
    assert(b.write(INTE0, 1 << 2)); begun(b, 9, 0, 0, 0, 2); assert.strictEqual(b.read(INTR), 4); assert.strictEqual(b.lines(), 1); assert.strictEqual(b.read(INTS0), 4);
    assert(b.write(INTR, 4)); assert.strictEqual(b.lines(), 0); b.cycles(9); assert.strictEqual(b.lines(), 0); b.cycles(1); assert.strictEqual(b.lines(), 1);
    assert(b.write(INTF1, 1)); assert.strictEqual(b.lines(), 3); assert.strictEqual(b.read(INTS1), 1); assert(!b.write(INTR + SET, 4));
  },
  'the registers read as after a reset, and take the other ways to write'(b) {
    assert.deepStrictEqual([CSR, DIV, CTR, CC, TOP].map(o => b.read(0x14 * 7 + o)), [0, 16, 0, 0, 0xffff]);
    assert(b.write(0x14 * 7 + CC + SET, 0x12340000)); assert(b.write(0x14 * 7 + CC + FLIP, 0x10001)); assert.strictEqual(b.read(0x14 * 7 + CC), 0x12350001);
    assert.strictEqual(b.read(0x110), STOP);
  },
  'another way to count only while the slice is off'(b) { b.set(0, CSR, ON); assert(!b.write(CSR, ON | BOTH)); assert(b.write(CSR, BOTH)); assert.strictEqual(b.read(CSR), BOTH); },
};
const seeds = +process.argv[2] || 5; let bad = 0;
for (const [name, run] of Object.entries(cases)) {
  try { for (let s = 1; s <= seeds; s++) run(new Board(s)); console.log('ok   ' + name); } catch (x) { bad++; console.log('BAD  ' + name + '\n' + x.stack.split('\n').slice(0, 9).join('\n')); }
}
console.log(Object.keys(cases).length - bad + ' of ' + Object.keys(cases).length + ' pass'); process.exit(bad ? 1 : 0);
