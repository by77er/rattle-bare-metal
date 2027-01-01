// SPDX-License-Identifier: Apache-2.0
// Runs the modelled always-on timer's machine, cycle by cycle, against what 12.10 says of it. It has
// no registers yet, so the orders go straight in.
//   node alwayson.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, e } = model('alwayson', 'DeviceTests.AlwaysOn.entry');
// The sources, the orders, and what `look` can be asked for.
const SLOW = 0, REF = 1, PIN = 2;
const RUN = 0, CLEAR = 1, WRITE_TIME = 2, WRITE_ALARM = 3, ARM = 4, FORGET = 5, DIVIDE = 6;
const CHOOSE = 7, CORRECT = 8;
const TIME = 0, LEFT = 1, RANG = 2, RUNNING = 3, SOURCE = 4, ARMED = 5, ASKED = 6, START = 7,
  ALARM = 8, LEVEL = 9, SLOW_DIVISOR = 10, REF_DIVISOR = 11, CLEARING = 12;
// One cycle in 65536ths, and the two periods after a reset: 32.768 and 12000.0 cycles.
const ONE = 0x10000, SLOW_PERIOD = 32 * ONE + 50332, REF_PERIOD = 12000 * ONE;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  // A cycle of the clock that drives it, with what the chosen pin shows. Bit 1 of the noise is the
  // millisecond that taking a pin over may cost, and its low two bits how late a new source begins.
  cycle(level = 0, noise = 0) { this.s = call(e._passes, noise, level, this.s); return this; }
  cycles(n, level = 0, noise = 0) { while (n-- > 0) this.cycle(level, noise); return this; }
  order(what, a = 0, b = 0, noise = 0) { this.s = call(e._order, noise, what, a, b, this.s); return this; }
  look(which) { return Number(call(e._look, which, this.s)); }
  get known() { return Number(call(e._known, this.s)) === 1; }
  get time() { return this.look(TIME); }
  // Whether what it does stops the model, leaving the timer as it was.
  stops(f) { const keep = this.s; f(this); const dead = !this.known; this.s = keep; return dead; }
  // Cycles until the millisecond changes, and how many it took; 0 if it didn't.
  beat(limit, level = 0, noise = 0) {
    const was = this.time;
    for (let i = 1; i <= limit; i++) { this.cycle(level, noise); if (this.time !== was) return i; }
    return 0;
  }
  start(at = 0) { return this.order(WRITE_TIME, at).order(RUN, 1); }
  // Two cycles a millisecond, the count just short of a second, and the correction on. The chosen
  // pin idles high, so one cycle showing it low is the pulse.
  second(noise = 0, at = 990) {
    return this.order(DIVIDE, SLOW, 2 * ONE).start(at).order(CORRECT, 1).cycles(40, 1, noise);
  }
}

const cases = {
  'the state after a reset'(b) {
    assert.strictEqual(b.look(RUNNING), 0); assert.strictEqual(b.time, 0);
    assert.strictEqual(b.look(SOURCE), SLOW); assert.strictEqual(b.look(ASKED), SLOW);
    assert.strictEqual(b.look(LEFT), SLOW_PERIOD);
    assert.strictEqual(b.look(SLOW_DIVISOR), SLOW_PERIOD);
    assert.strictEqual(b.look(REF_DIVISOR), REF_PERIOD);
    assert.strictEqual(b.look(ARMED), 0); assert.strictEqual(b.look(RANG), 0); assert(b.known);
  },
  'it counts nothing while it is off, but still watches the pin'(b) {
    b.cycles(100).cycles(1, 1);
    assert.strictEqual(b.time, 0); assert.strictEqual(b.look(LEFT), SLOW_PERIOD);
    assert.strictEqual(b.look(LEVEL), 1); assert(b.known);
  },
  'starting loads the time that was written, and starting again loads nothing'(b) {
    const at = b.random(1000000);
    b.start(at); assert.strictEqual(b.time, at); assert.strictEqual(b.look(RUNNING), 1);
    assert.strictEqual(b.look(LEFT), SLOW_PERIOD); assert.strictEqual(b.look(SOURCE), SLOW);
    b.beat(40); assert.strictEqual(b.time, at + 1);
    b.order(RUN, 1); assert.strictEqual(b.time, at + 1);  // not back to `at`
    b.order(RUN, 0); assert.strictEqual(b.look(RUNNING), 0); assert(b.known);
  },
  'a millisecond of the oscillator is 32 cycles or 33, and 32.768 on the average'(b) {
    b.start();
    const first = b.beat(40); assert.strictEqual(first, 33);
    let cycles = first;
    for (let k = 0; k < 20 + b.random(40); k++) {
      const gap = b.beat(40); assert(gap === 32 || gap === 33); cycles += gap;
    }
    // `Pace.steady` in numbers: the ticks and the cycles never part by a whole period.
    const ticks = b.time;
    assert(ticks * SLOW_PERIOD < ONE * cycles + SLOW_PERIOD);
    assert(ONE * cycles < ticks * SLOW_PERIOD + SLOW_PERIOD);
  },
  'a fraction of a cycle is never rounded away'(b) {
    // Ten cycles and a half to the millisecond, so the gaps have to alternate.
    b.order(DIVIDE, SLOW, 10 * ONE + ONE / 2).start();
    const gaps = [];
    for (let k = 0; k < 8; k++) gaps.push(b.beat(20));
    assert.deepStrictEqual(gaps, [11, 11, 10, 11, 10, 11, 10, 11]);
  },
  'another source takes over with a tick of the old one'(b) {
    b.order(DIVIDE, REF, 10 * ONE).start();
    b.cycles(20 + b.random(10));  // in the middle of a period
    b.order(CHOOSE, REF); assert.strictEqual(b.look(ASKED), REF);
    assert.strictEqual(b.look(SOURCE), SLOW);
    const was = b.time;
    while (b.look(SOURCE) === SLOW) { assert(b.known); b.cycle(); }
    assert.strictEqual(b.time, was + 1);  // it took over with a tick
    assert.strictEqual(b.look(LEFT), 10 * ONE);
  },
  'the first tick of a new source comes up to two of its cycles late'(b) {
    const late = b.random(3);
    b.order(DIVIDE, REF, 10 * ONE).start().order(CHOOSE, REF);
    while (b.look(SOURCE) === SLOW) b.cycle(0, late);
    assert.strictEqual(b.beat(20), 11 + late);
    assert.strictEqual(b.beat(20), 10);  // and then its own period
  },
  'a pin takes over at once, and may cost a millisecond'(b) {
    const costs = b.random(2);
    b.start().order(CHOOSE, PIN); assert.strictEqual(b.look(ASKED), PIN);
    const was = b.time;
    b.cycle(1, costs ? 2 : 0);  // not a tick of the oscillator, this early in its period
    assert.strictEqual(b.look(SOURCE), PIN); assert.strictEqual(b.time, was + costs);
    assert(b.known);
  },
  'on the pin a falling edge is a millisecond, and nothing else is'(b) {
    b.start().order(CHOOSE, PIN).cycle(1);
    const was = b.time;
    b.cycle(1); assert.strictEqual(b.time, was);  // held high
    b.cycle(0); assert.strictEqual(b.time, was + 1);  // fell
    b.cycles(5, 0); assert.strictEqual(b.time, was + 1);  // held low
    b.cycle(1); assert.strictEqual(b.time, was + 1);  // rose
    b.cycle(1).cycle(0); assert.strictEqual(b.time, was + 2);
    assert.strictEqual(b.look(LEFT), SLOW_PERIOD);  // nothing divides on the pin
    assert(b.known);
  },
  'a clear loads the time that was written with the next cycle of either clock'(b) {
    const at = b.random(1000000);
    b.start(at).cycles(100);
    assert(b.time > at);
    b.order(CLEAR); assert.strictEqual(b.look(CLEARING), 1); assert(b.time > at);
    b.cycle();
    assert.strictEqual(b.time, at); assert.strictEqual(b.look(CLEARING), 0);
    assert.strictEqual(b.look(LEFT), SLOW_PERIOD);
    b.order(RUN, 0).order(CLEAR).cycle();  // it clears one that is off, too
    assert.strictEqual(b.time, at); assert(b.known);
  },
  'the alarm rings with the tick that reaches its time, and not before'(b) {
    const at = 2 + b.random(20);
    b.order(WRITE_ALARM, at).order(ARM, 1).start();
    assert.strictEqual(b.look(ARMED), 1); assert.strictEqual(b.look(RANG), 0);
    for (let k = 0; k < at; k++) { assert.strictEqual(b.look(RANG), 0); b.beat(40); }
    assert.strictEqual(b.time, at); assert.strictEqual(b.look(RANG), 1);
    b.order(FORGET); assert.strictEqual(b.look(RANG), 0);
    b.beat(40); assert.strictEqual(b.look(RANG), 1);  // its time is past, so it rings again
    b.order(ARM, 0).order(FORGET); b.beat(40); assert.strictEqual(b.look(RANG), 0);
  },
  'an alarm set on a time that has gone by may ring at any moment'(b) {
    b.start(100).order(ARM, 0).order(WRITE_ALARM, 50);
    b.order(ARM, 1, 0, 0); assert.strictEqual(b.look(RANG), 0);
    b.order(ARM, 0).order(ARM, 1, 0, 1); assert.strictEqual(b.look(RANG), 1);
    assert(b.known);
  },
  'with the correction on, the count waits at a second for its pulse'(b) {
    b.second();
    assert.strictEqual(b.time, 999);  // one short of the step, where this reading of it waits
    b.cycles(30 + b.random(50), 1); assert.strictEqual(b.time, 999);  // and there it stays
    b.cycle(0); assert.strictEqual(b.time, 1000);  // the pulse lets it take the step
    b.cycles(4, 1); assert.strictEqual(b.time, 1002); assert(b.known);
  },
  'which side of the step it waits on is open'(b) {
    b.second(4);  // the other reading: bit 2 of the noise has it wait on the step itself
    assert.strictEqual(b.time, 1000);
    b.cycles(30 + b.random(50), 1, 4); assert.strictEqual(b.time, 1000);
    b.cycle(0, 4); assert.strictEqual(b.time, 1001);
    b.cycles(4, 1, 4); assert.strictEqual(b.time, 1003); assert(b.known);
  },
  'a pulse that comes early drives the count up to the step'(b) {
    const short = 1 + b.random(300);
    b.order(DIVIDE, SLOW, 2 * ONE).start(1000 - short).order(CORRECT, 1).cycles(2, 1);
    assert(b.time < 1000);
    b.cycle(0);  // the pulse counts off all that the second still owes
    assert.strictEqual(b.time, 1000); assert(b.known);
  },
  'between one pulse and the next the count advances by exactly a thousand'(b) {
    b.second().cycle(0);
    assert.strictEqual(b.time, 1000);
    b.cycles(2100, 1); assert.strictEqual(b.time, 1999);  // held one short again
    b.cycle(0); assert.strictEqual(b.time, 2000);
    b.cycles(2100, 1); b.cycle(0); assert.strictEqual(b.time, 3000); assert(b.known);
  },
  'an alarm on a millisecond that a pulse counts off still rings'(b) {
    const on = 1000 - 1 - b.random(8);  // a millisecond inside the stretch it will count off
    b.order(WRITE_ALARM, on).order(ARM, 1);
    b.order(DIVIDE, SLOW, 2 * ONE).start(990 - b.random(5)).order(CORRECT, 1).cycles(2, 1);
    assert.strictEqual(b.look(RANG), 0);  // not yet: the count is still short of it
    b.cycle(0);
    assert.strictEqual(b.time, 1000); assert.strictEqual(b.look(RANG), 1); assert(b.known);
  },
  'the time, the alarm and the start are 64 bits'(b) {
    b.order(WRITE_TIME, 2n ** 64n + 5n); assert.strictEqual(b.look(START), 5);
    b.order(WRITE_ALARM, 2n ** 64n - 1n);
    assert.strictEqual(BigInt(call(e._look, ALARM, b.s)), 2n ** 64n - 1n);
    assert(b.known);
  },
  'what has no meaning stops the model'(b) {
    b.start(7);
    assert(b.stops(x => x.order(WRITE_TIME, 9)));  // what it counts from, while it counts
    assert(b.stops(x => x.order(DIVIDE, SLOW, 20 * ONE)));  // the period it runs on
    assert(b.stops(x => x.order(DIVIDE, REF, ONE)));  // under two cycles
    // A pin that drives it and corrects it at once is nowhere described.
    assert(b.stops(x => x.order(CORRECT, 1).order(CHOOSE, PIN).cycle()));
    assert(b.stops(x => x.order(CHOOSE, PIN).cycle().order(CORRECT, 1).cycle(1)));
    b.order(ARM, 1);
    assert(b.stops(x => x.order(WRITE_ALARM, 9)));  // the alarm's time, while it is on
    b.order(DIVIDE, REF, 20 * ONE);  // one it doesn't run on is free
    assert.strictEqual(b.look(REF_DIVISOR), 20 * ONE); assert(b.known);
  },
};
model.run(cases, s => new Board(s), +process.argv[2] || 5);
