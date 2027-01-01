// SPDX-License-Identifier: Apache-2.0
// Runs the reset controller's three registers, against what 7.5 says of them, and above all the
// blocks that a watchdog which fires would reset as well (RESETS.WDSEL, offset 4).
//   node resets.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('resets', 'DeviceTests.Resets.entry');
const RESET = 0, WDSEL = 4, DONE = 8;
const XOR = 0x1000, SET = 0x2000, CLEAR = 0x3000;
const ALL = 0x1fffffff;
// The blocks that have one: the numbers of `Resets.Name`, which are 0 to 27 with gaps.
const SOME = [0, 2, 4, 5, 6, 9, 11, 12, 13, 14, 15, 16, 18, 19, 23, 24, 26, 27];

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  read(o) { const [v, s] = pair(call(e._read, o, this.s)); this.s = s; return Number(v); }
  // `armed` is whether the watchdog could still fire.
  write(a, v, armed = 0) {
    const [r, s] = pair(call(e._write, armed, a, v >>> 0, this.s)); this.s = s; return r !== STOP;
  }
  set(a, v, armed = 0) { assert(this.write(a, v, armed)); return this; }
  release(n) { this.s = call(e._release, n, this.s); return this; }
  get held() { return Number(call(e._held, this.s)); }
  get watched() { return Number(call(e._watched, this.s)); }
  get ready() { return Number(call(e._ready, this.s)); }
  // Lets every block go and waits for each to come up.
  start() { this.set(RESET, 0); for (const n of SOME) this.release(n); return this; }
}

const cases = {
  'after a reset every block is held, none is ready, and none is watched'(b) {
    assert.strictEqual(b.read(RESET), ALL);
    assert.strictEqual(b.read(WDSEL), 0);
    assert.strictEqual(b.read(DONE), 0);
  },
  'a block is ready only once it has been let go and has come up'(b) {
    const n = SOME[b.random(SOME.length)];
    b.release(n);
    assert.strictEqual(b.ready, 0);  // still held, so coming up does nothing
    b.set(CLEAR + RESET, 1 << n);
    assert.strictEqual(b.ready, 0);  // let go, but not up yet
    b.release(n);
    assert.strictEqual(b.ready, 1 << n);
  },
  'holding a block again takes it from those that are ready'(b) {
    b.start();
    const n = SOME[b.random(SOME.length)];
    assert.strictEqual(b.ready, (b.ready | (1 << n)) >>> 0);
    b.set(SET + RESET, 1 << n);
    assert.strictEqual(b.ready & (1 << n), 0);
    assert.strictEqual(b.held, 1 << n);
  },
  'the ways work on what is held, and the third register is read only'(b) {
    b.set(RESET, 0).set(SET + RESET, 0x21).set(XOR + RESET, 0x20);
    assert.strictEqual(b.read(RESET), 1);
    b.set(CLEAR + RESET, ALL);
    assert.strictEqual(b.read(RESET), 0);
    b.set(DONE, 0x1234);  // a write is taken and changes nothing
    assert.strictEqual(b.read(DONE), b.ready);
  },
  'blocks are selected for the watchdog while it cannot fire'(b) {
    const mask = 1 + b.random(ALL);
    assert(b.write(WDSEL, mask));
    assert.strictEqual(b.read(WDSEL), mask & ALL);
    assert.strictEqual(b.watched, mask & ALL);
  },
  'selecting one while it could fire stops the model'(b) {
    assert(!b.write(WDSEL, 1 + b.random(ALL), 1));
    assert.strictEqual(b.read(WDSEL), 0);  // and the state is as it was
    assert(b.write(WDSEL, 0, 1));  // selecting none is no selection at all
    assert(b.write(SET + WDSEL, 0, 1));
  },
  'a selection can always be taken back, whatever the watchdog is doing'(b) {
    const mask = 1 + b.random(ALL);
    b.set(WDSEL, mask);
    assert(!b.write(SET + WDSEL, 1 + b.random(ALL), 1));  // no more while it could fire
    assert(b.write(CLEAR + WDSEL, ALL, 1));
    assert.strictEqual(b.watched, 0);
  },
  'what is past the three registers stops the model'(b) {
    assert.strictEqual(b.read(12), STOP);
    assert(!b.write(12, 0));
    assert.strictEqual(b.read(2), STOP);  // and nothing between them
  },
};

let seeds = Number(process.argv[2]) || 1, bad = 0, n = 0;
for (const [name, body] of Object.entries(cases)) {
  n++;
  let failed = null;
  for (let seed = 1; seed <= seeds && !failed; seed++) {
    try { body(new Board(seed)); } catch (x) { failed = `seed ${seed}: ${x.message}`; }
  }
  if (failed) { bad++; console.log(`not ok ${name}\n     ${failed}`); } else console.log(`ok   ${name}`);
}
console.log(`${n - bad} of ${n} pass`);
process.exit(bad ? 1 : 0);
