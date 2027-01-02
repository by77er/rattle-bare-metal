// SPDX-License-Identifier: Apache-2.0
// Runs the modelled always-on timer, cycle by cycle, against what 12.10 says of it, and its registers
// in the power manager's block against 6.4. The orders go straight into the machine; the registers sit
// beside it and are read and written at their own offsets.
//   node alwayson.js [SEEDS]
"use strict";
const assert = require('assert'), model = require('./model.js');
const { finish, call, pair, e, STOP } = model('alwayson', 'DeviceTests.AlwaysOn.entry');
// The sources, the orders, and what `look` can be asked for.
const SLOW = 0, REF = 1, PIN = 2;
const RUN = 0, CLEAR = 1, WRITE_TIME = 2, WRITE_ALARM = 3, ARM = 4, FORGET = 5, DIVIDE = 6;
const CHOOSE = 7, CORRECT = 8;
const TIME = 0, LEFT = 1, RANG = 2, RUNNING = 3, SOURCE = 4, ARMED = 5, ASKED = 6, START = 7,
  ALARM = 8, LEVEL = 9, SLOW_DIVISOR = 10, REF_DIVISOR = 11, CLEARING = 12;
// One cycle in 65536ths, and the two periods after a reset: 32.768 and 12000.0 cycles.
const ONE = 0x10000, SLOW_PERIOD = 32 * ONE + 50332, REF_PERIOD = 12000 * ONE;
// What `look` gives of the registers beside the machine.
const CHOSEN = 16, NONSEC = 17, WAKES = 18, ENABLED = 19, FORCED = 20;
// The offsets in the power manager (6.4), the ways to write, and the key that a protected one wants.
const EXT_TIME_REF = 0x04c, LPOSC_INT = 0x050, LPOSC_FRAC = 0x054, XOSC_INT = 0x058;
const XOSC_FRAC = 0x05c, SET_TIME = 0x060, UPPER = 0x070, LOWER = 0x074, ALARM_TIME = 0x078;
const TIMER = 0x088, INTR = 0x0e0, INTE = 0x0e4, INTF = 0x0e8, INTS = 0x0ec;
const XOR = 0x1000, SET = 0x2000, CLR = 0x3000, KEY = 0x5afe0000;
// TIMER's bits.
const T_NONSEC = 1, T_RUN = 2, T_CLEAR = 4, T_ARM = 0x10, T_WAKE = 0x20, T_ALARM = 0x40;
const T_LPOSC = 0x100, T_XOSC = 0x200, T_GPIO = 0x400, T_1HZ = 0x2000;
const T_ON_XOSC = 0x10000, T_ON_LPOSC = 0x20000, T_ON_GPIO = 0x40000, T_ON_1HZ = 0x80000;
// The bit of the registers' own noise that has TIMER's bit 13 clear itself, as 12.10.6 reads it.
const KEEPS = 0x100;

class Board {
  constructor(seed) { this.n = seed * 2654435761 >>> 0 || 1; this.s = finish(e._initial); }
  random(k) { let n = this.n; n ^= n << 13; n ^= n >>> 17; n ^= n << 5; this.n = n >>> 0; return this.n % k; }
  // A cycle of the clock that drives it, with what the chosen pin shows. Bit 1 of the noise is the
  // millisecond that taking a pin over may cost, and its low two bits how late a new source begins.
  cycle(level = 0, noise = 0) { this.s = call(e._passes, noise, level, this.s); return this; }
  cycles(n, level = 0, noise = 0) { while (n-- > 0) this.cycle(level, noise); return this; }
  order(what, a = 0, b = 0, noise = 0) { this.s = call(e._order, noise, what, a, b, this.s); return this; }
  read(o, noise = 0) { const [v, s] = pair(call(e._read, noise, o, this.s)); this.s = s; return Number(v); }
  write(a, v, noise = 0) {
    const [r, s] = pair(call(e._write, noise, a, v >>> 0, this.s)); this.s = s; return Number(r) !== STOP;
  }
  // Every register up to 0xac wants the key in its top sixteen bits; the interrupts past it take none.
  keyed(a) { const o = a % 0x1000; return o >= 0x4c && o <= 0x88 ? KEY : 0; }
  set(a, v, noise = 0) { assert(this.write(a, this.keyed(a) + v, noise)); return this; }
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
    assert.strictEqual(b.look(REF_DIVISOR), 20 * ONE);
    // 6.4 lets the oscillator's frequency be written only while the timer is stopped or runs on
    // clk_ref, so while it runs on a pin it may not be written, though a pin needs no divider.
    b.order(CHOOSE, PIN).cycle(1).cycle(0);
    assert.strictEqual(b.look(SOURCE), PIN);
    assert(b.stops(x => x.order(DIVIDE, SLOW, 20 * ONE)));
    b.order(DIVIDE, REF, 30 * ONE);  // clk_ref's is free there
    assert.strictEqual(b.look(REF_DIVISOR), 30 * ONE); assert(b.known);
  },
  'the registers hold what 6.4 gives them after a reset'(b) {
    assert.strictEqual(b.read(LPOSC_INT), 32);
    assert.strictEqual(b.read(LPOSC_FRAC), 0xc49c);
    // The oscillator's frequency is that pair, 32 kHz and 50332 in 65536ths, and not 32.768 kHz.
    assert.strictEqual(32 * ONE + 0xc49c, SLOW_PERIOD);
    assert.strictEqual(b.read(XOSC_INT), 12000);
    assert.strictEqual(b.read(XOSC_FRAC), 0);
    assert.strictEqual(12000 * ONE, REF_PERIOD);
    assert.strictEqual(b.read(EXT_TIME_REF), 0); assert.strictEqual(b.look(CHOSEN), 12);
    assert.strictEqual(b.read(TIMER), 0);
    for (let k = 0; k < 4; k++) {
      assert.strictEqual(b.read(SET_TIME + 4 * k), 0);
      assert.strictEqual(b.read(ALARM_TIME + 4 * k), 0);
    }
    assert.strictEqual(b.read(UPPER), 0); assert.strictEqual(b.read(LOWER), 0);
    assert.strictEqual(b.read(INTR), 0); assert.strictEqual(b.read(INTE), 0);
    assert.strictEqual(b.read(INTF), 0); assert.strictEqual(b.read(INTS), 0);
    assert(b.known);
  },
  'a write without the key is ignored, and one past 0xac wants none'(b) {
    assert(b.write(LPOSC_INT, 5));  // taken, and ignored
    assert.strictEqual(b.read(LPOSC_INT), 32);
    assert(b.write(LPOSC_INT, 0x5aff0000 + 5));  // not the key either
    assert.strictEqual(b.read(LPOSC_INT), 32);
    b.set(LPOSC_INT, 5);
    assert.strictEqual(b.read(LPOSC_INT), 5);
    assert.strictEqual(b.look(SLOW_DIVISOR), 5 * ONE + 0xc49c);
    assert(b.write(INTE, 2));  // the four interrupt registers lie past 0xac
    assert.strictEqual(b.read(INTE), 2); assert(b.known);
  },
  'the time is set in four words and read back in two'(b) {
    const hi = b.random(0x10000), lo = b.random(0x10000);
    b.set(SET_TIME, hi).set(SET_TIME + 4, 0x1234).set(SET_TIME + 8, 0xabcd).set(SET_TIME + 12, lo);
    assert.strictEqual(b.read(SET_TIME), hi);
    assert.strictEqual(b.read(SET_TIME + 4), 0x1234);
    assert.strictEqual(b.read(SET_TIME + 8), 0xabcd);
    assert.strictEqual(b.read(SET_TIME + 12), lo);
    b.set(TIMER, T_RUN);
    assert.strictEqual(b.read(UPPER), hi * 0x10000 + 0x1234);
    assert.strictEqual(b.read(LOWER), 0xabcd * 0x10000 + lo);
    assert(b.known);
  },
  'the count can be torn between the two words that read it'(b) {
    b.set(SET_TIME + 8, 0xffff).set(SET_TIME + 12, 0xffff).set(LPOSC_INT, 2).set(LPOSC_FRAC, 0);
    b.set(TIMER, T_RUN);
    assert.strictEqual(b.read(UPPER), 0);  // step 1 of the procedure in 12.10.3
    assert(b.beat(5) > 0);  // the count rolls into the upper word between the two reads
    assert.strictEqual(b.read(LOWER), 0);  // step 2, which belongs to the time after the roll
    assert.strictEqual(b.read(UPPER), 1);  // step 3 differs from step 1, so the read goes again
    assert(b.known);
  },
  'a source is asked for by a bit that reads as nothing, and what is in use cannot be written'(b) {
    b.set(LPOSC_INT, 2).set(LPOSC_FRAC, 0).set(TIMER, T_RUN);
    assert.strictEqual(b.read(TIMER), T_RUN + T_ON_LPOSC);
    b.set(SET + TIMER, T_XOSC);  // ask for clk_ref, leaving the rest of the word alone
    assert.strictEqual(b.read(TIMER) & T_XOSC, 0);  // it has taken effect, so it reads as nothing
    assert.strictEqual(b.look(ASKED), REF);
    assert(b.beat(5) > 0);  // a tick of the old source hands it over
    assert.strictEqual(b.read(TIMER), T_RUN + T_ON_XOSC);
    // Bits 16 to 19 lie in the key's own field, so a word that sets one carries the wrong key.
    assert(b.write(TIMER, KEY + T_ON_LPOSC));
    assert.strictEqual(b.read(TIMER), T_RUN + T_ON_XOSC);
    assert(b.known);
  },
  'the alarm rings, shows in the interrupt, and is cleared by writing a one'(b) {
    b.set(LPOSC_INT, 2).set(LPOSC_FRAC, 0);
    b.set(ALARM_TIME + 12, 3).set(SET + TIMER, T_ARM).set(SET + TIMER, T_RUN);
    assert.strictEqual(b.read(TIMER) & T_ARM, T_ARM);
    while (b.time < 3) assert(b.beat(5) > 0);
    assert.strictEqual(b.read(TIMER) & T_ALARM, T_ALARM);
    assert.strictEqual(b.read(INTR), 2);
    assert.strictEqual(b.read(INTS), 0);  // nothing is let through yet
    b.set(INTE, 2);
    assert.strictEqual(b.read(INTS), 2);
    b.set(SET + TIMER, T_ALARM);  // a one written to the flag clears it
    assert.strictEqual(b.read(TIMER) & T_ALARM, 0);
    assert.strictEqual(b.read(INTR), 0); assert.strictEqual(b.read(INTS), 0);
    // The alarm was on already, so writing the word again is no switching on, and the flag stays
    // clear even where one switched on now could ring at once (bit 0 of the noise).
    b.set(SET + TIMER, T_ARM, 1);
    assert.strictEqual(b.read(TIMER) & T_ALARM, 0);
    b.set(CLR + TIMER, T_ARM);  // off, and on again on a time that has gone by
    b.set(SET + TIMER, T_ARM, 1);
    assert.strictEqual(b.read(TIMER) & T_ALARM, T_ALARM);
    assert(b.known);
  },
  'an interrupt can be forced without the alarm'(b) {
    b.set(INTF, 2);
    assert.strictEqual(b.read(INTS), 2); assert.strictEqual(b.read(INTR), 0);
    assert.strictEqual(b.look(FORCED), 2); assert(b.known);
  },
  'a clear shows until a cycle takes it over'(b) {
    b.set(LPOSC_INT, 2).set(LPOSC_FRAC, 0).set(SET_TIME + 12, 40).set(TIMER, T_RUN);
    assert(b.beat(5) > 0); assert.strictEqual(b.time, 41);
    b.set(SET + TIMER, T_CLEAR);
    assert.strictEqual(b.read(TIMER) & T_CLEAR, T_CLEAR);  // it shows while it waits for a cycle
    b.cycle();
    assert.strictEqual(b.read(TIMER) & T_CLEAR, 0);
    assert.strictEqual(b.time, 40); assert(b.known);
  },
  'which of the four pins serves as a time reference'(b) {
    const pins = [12, 20, 14, 22];
    for (let k = 0; k < 4; k++) {
      b.set(EXT_TIME_REF, k);
      assert.strictEqual(b.read(EXT_TIME_REF), k);
      assert.strictEqual(b.look(CHOSEN), pins[k]);
    }
    assert(b.known);
  },
  'how the bit that asks for the correction reads back is left open'(b) {
    b.set(SET + TIMER, T_1HZ);
    // 6.4 marks it as a bit that holds what is written; 12.10.6 has it clear itself.
    assert.strictEqual(b.read(TIMER) & T_1HZ, T_1HZ);
    assert.strictEqual(b.read(TIMER, KEEPS) & T_1HZ, 0);
    // Either way a read-only bit beside it shows that the correction is on.
    assert.strictEqual(b.read(TIMER) & T_ON_1HZ, T_ON_1HZ);
    assert.strictEqual(b.read(TIMER, KEEPS) & T_ON_1HZ, T_ON_1HZ);
    // Under the reading that has the bit clear itself, a program cannot take the correction back.
    b.set(CLR + TIMER, T_1HZ, KEEPS);
    assert.strictEqual(b.read(TIMER, KEEPS) & T_ON_1HZ, T_ON_1HZ);
    b.set(CLR + TIMER, T_1HZ);
    assert.strictEqual(b.read(TIMER) & T_ON_1HZ, 0); assert(b.known);
  },
  'the two bits that nothing in the model turns on are held all the same'(b) {
    b.set(SET + TIMER, T_NONSEC + T_WAKE);
    assert.strictEqual(b.read(TIMER), T_NONSEC + T_WAKE);
    assert.strictEqual(b.look(NONSEC), 1); assert.strictEqual(b.look(WAKES), 1);
    b.set(CLR + TIMER, T_NONSEC);
    assert.strictEqual(b.read(TIMER), T_WAKE); assert(b.known);
  },
  'the divisors are a whole number of kilohertz and a fraction in 65536ths'(b) {
    b.set(LPOSC_INT, 2).set(LPOSC_FRAC, ONE / 2);
    assert.strictEqual(b.look(SLOW_DIVISOR), 2 * ONE + ONE / 2);
    assert.strictEqual(b.read(LPOSC_INT), 2); assert.strictEqual(b.read(LPOSC_FRAC), ONE / 2);
    b.set(XOSC_INT, 0x1234).set(XOSC_FRAC, 0x5678);
    assert.strictEqual(b.look(REF_DIVISOR), 0x1234 * ONE + 0x5678);
    assert(b.known);
  },
  'what the registers refuse stops the model'(b) {
    // Nothing of the power manager but the timer's own registers is modelled.
    assert.strictEqual(b.read(0x000), STOP);
    assert.strictEqual(b.read(0x030), STOP);  // WDSEL, which a watchdog that fires would use
    assert.strictEqual(b.read(0x0a0), STOP);
    assert(!b.write(0x030, KEY + 1));
    assert.strictEqual(b.read(EXT_TIME_REF + 2), STOP);  // and nothing between the words
    assert(!b.write(EXT_TIME_REF + 2, 5));  // where even a word without the key is no answer
    // Bit 4 would drive the low-power clock from the pin, which is not modelled at all.
    assert(!b.write(EXT_TIME_REF, KEY + 0x10));
    assert(!b.write(LPOSC_INT, KEY + 1));  // under two kilohertz
    assert(!b.write(TIMER, KEY + T_LPOSC + T_XOSC));  // more than one source at once
    // A write that clears or flips bits, carrying a one in one that acts on it.
    assert(!b.write(CLR + TIMER, KEY + T_CLEAR));
    assert(!b.write(XOR + TIMER, KEY + T_ALARM));
    // The time a start loads, while it runs, and the alarm's time while the alarm is on.
    b.set(TIMER, T_RUN);
    assert(!b.write(SET_TIME + 12, KEY + 5));
    b.set(SET + TIMER, T_ARM);
    assert(!b.write(ALARM_TIME + 12, KEY + 5));
    assert(b.known);
  },
};
model.run(cases, s => new Board(s), +process.argv[2] || 5);
