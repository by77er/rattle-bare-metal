// SPDX-License-Identifier: Apache-2.0
// Runs small PIO programs on the modelled blocks and compares what they do, cycle by cycle, with what
// chapter 11 of the datasheet says.
//   node pio.js
"use strict";
const m = require('../out/pio.js'), F = m.F, assert = require('assert');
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
const e = F(m.G['DeviceTests.Pio.entry']()), STOP = 2 ** 32;
const pair = r => { const k = Object.keys(r); return [Number(F(r[k[0]])), F(r[k[1]])]; };

// The encodings of 11.4, with the delay and side-set field as `d`.
const at = (k, a, b, d = 0) => k << 13 | d << 8 | a << 5 | b;
const jmp = (c, to, d) => at(0, ['', '!x', 'x--', '!y', 'y--', 'x!=y', 'pin', '!osre'].indexOf(c), to, d);
const wait = (p, s, i, d) => at(1, p << 2 | ['gpio', 'pin', 'irq', 'jmppin'].indexOf(s), i, d);
const IN = ['pins', 'x', 'y', 'null', , , 'isr', 'osr'], OUT = ['pins', 'x', 'y', 'null', 'pindirs', 'pc', 'isr', 'exec'];
const inp = (s, n, d) => at(2, IN.indexOf(s), n % 32, d), out = (t, n, d) => at(3, OUT.indexOf(t), n % 32, d);
const push = (c = 0, b = 1, d) => at(4, c << 1 | b, 0, d), pull = (c = 0, b = 1, d) => at(4, 4 | c << 1 | b, 0, d);
const put = (i, d) => at(4, 0, i === 'y' ? 16 : 24 | i, d), get = (i, d) => at(4, 4, i === 'y' ? 16 : 24 | i, d);
const mov = (t, s, op = 0, d) => at(5, ['pins', 'x', 'y', 'pindirs', 'exec', 'pc', 'isr', 'osr'].indexOf(t), op << 3 | ['pins', 'x', 'y', 'null', , 'status', 'isr', 'osr'].indexOf(s), d);
const irq = (i, how = '', d) => at(6, how === 'clear' ? 2 : how === 'wait' ? 1 : 0, i, d);
const set = (t, v, d) => at(7, ['pins', 'x', 'y', , 'pindirs'].indexOf(t), v, d);

// A board with the blocks alone. Pins that no block drives show `outside`.
class Board {
  constructor() { this.s = finish(e._initial); this.outside = 0; this.stage = 0; this.seen = 0; this.noise = 0n; this.lost = false; this.trace = []; }
  get now() {
    const p = Object.keys(this.s).map(k => F(this.s[k])).find(p => Number(F(p._directions))) || F(this.s._pio0);
    const d = Number(F(p._directions)), l = Number(F(p._levels)); return ((l & d) | (this.outside & ~d)) >>> 0;
  }
  around() { return [this.now, this.seen, Number(this.noise)]; }
  cycle(n = 1) {
    while (n-- > 0) { const now = this.now; const [r, s] = pair(call(e._cycle, ...this.around(), this.s)); if (r) { this.lost = true; return this; } this.s = s; this.seen = this.stage; this.stage = now; this.trace.push(this.now); }
    return this;
  }
  read(o, u = 0) { if (this.lost) return STOP; const [v, s] = pair(call(e._read, ...this.around(), u, o, this.s)); this.s = s; return v; }
  write(o, v, u = 0) { const [r, s] = pair(call(e._write, ...this.around(), u, o, v >>> 0, this.s)); this.s = s; return r === 0; }
  load(program, first = 0, u = 0) { program.forEach((w, i) => assert(this.write(0x48 + 4 * (first + i), w, u))); return this; }
  // Settings of state machine k by the fields' names.
  settle(k, f, u = 0) {
    const g = (x, d = 0) => f[x] === undefined ? d : f[x], base = 0xc8 + 0x18 * k;
    assert(this.write(base, g('div', 1) * 256 << 8, u));
    assert(this.write(base + 4, (g('side_en') << 30 | g('side_pindir') << 29 | g('jmp_pin') << 24 | g('en_sel') << 19 | g('inline') << 18 | g('sticky') << 17 | g('top', 31) << 12 | g('bottom') << 7 | g('status') << 5 | g('n')), u));
    assert(this.write(base + 8, (g('join_rx') << 31 | g('join_tx') << 30 | g('pull_at') % 32 << 25 | g('push_at') % 32 << 20 | g('out_right', 1) << 19 | g('in_right', 1) << 18 | g('autopull') << 17 | g('autopush') << 16 | g('put') << 15 | g('get') << 14 | g('in_count') % 32), u));
    assert(this.write(base + 20, (g('side_count') << 29 | g('set_count', 5) << 26 | g('out_count') << 20 | g('in_base') << 15 | g('side_base') << 10 | g('set_base') << 5 | g('out_base')), u));
    return this;
  }
  start(mask = 1, u = 0) { assert(this.write(0, mask, u)); return this; }
  wave(pin, from = 0) { return this.trace.slice(from).map(v => v >>> pin & 1).join(''); }
}
const tests = {
  'a square wave of 4 cycles (11.2.2)': () => {
    const b = new Board().load([set('pindirs', 1), set('pins', 1, 1), set('pins', 0), jmp('', 1)]).settle(0, { set_count: 1 }).start().cycle(17);
    assert.equal(b.wave(0), '0' + '1100'.repeat(4));
  },
  'the same with wrapping, at full speed (11.5.2)': () => {
    const b = new Board().load([set('pindirs', 1), set('pins', 1), set('pins', 0)]).settle(0, { set_count: 1, bottom: 1, top: 2 }).start().cycle(9);
    assert.equal(b.wave(0), '010101010');
  },
  'a divider of 2.5 makes that wave 5 cycles long (11.5.5)': () => {
    const b = new Board().load([set('pindirs', 1), set('pins', 1), set('pins', 0)]).settle(0, { set_count: 1, bottom: 1, top: 2, div: 2.5 }).start().cycle(40);
    const w = b.wave(0).slice(3); assert.match(w, /^(1{2,3}0{2,3})+1*$/);
    assert.equal(w.slice(0, 35), (w.slice(0, 5)).repeat(7));
  },
  'bits with a clock beside them, as in figure 52': () => { // manual_pull: OUT on pin 0, side-set on pin 1
    const side = (v, d = 0) => 16 | v << 3 | d; // one optional side-set bit
    const b = new Board().load([set('x', 2), pull(0, 1, side(1, 1)), out('pins', 1, side(0, 1)), jmp('x--', 2, side(1, 1)), out('pins', 1, side(0))])
      .settle(0, { side_count: 2, side_en: 1, side_base: 1, out_count: 1, top: 4 });
    assert(b.write(0xd8, set('pindirs', 3)));
    b.write(0x10, 0b1011); b.write(0x10, 0b0110); b.start().cycle(33);
    // SET, PULL of 2, then OUT of 2 and JMP of 2 three times, and the last OUT. 16 cycles for 4 bits.
    assert.equal(b.wave(1, 1).slice(0, 32), '1100110011001100'.repeat(2));
    assert.equal([3, 7, 11, 15].map(i => b.wave(0)[i]).join(''), '1101'); assert.equal([19, 23, 27, 31].map(i => b.wave(0)[i]).join(''), '0110');
    // Out of data, it stalls with the clock high.
    b.cycle(20); assert.equal(b.wave(1).slice(-16), '1'.repeat(16)); assert.equal(b.read(8), 1 << 24); assert.equal(b.read(0xd4), 1);
  },
  'words through both shift registers, one in two cycles (figure 53)': () => {
    const b = new Board().load([out('x', 32), inp('x', 32)]).settle(0, { autopush: 1, autopull: 1, top: 1 }).start().cycle(3);
    for (let i = 1; i <= 4; i++) assert(b.write(0x10, i));
    const levels = []; for (let i = 0; i < 10; i++) { b.cycle(); levels.push(b.read(0xc)); }
    // The first cycle only fills the register. From then on a word comes out every other cycle.
    assert.deepEqual(levels.map(v => v >> 4), [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]); assert.deepEqual(levels.map(v => v & 15), [3, 2, 2, 1, 1, 0, 0, 0, 0, 0]);
    assert.deepEqual([0, 1, 2, 3].map(() => b.read(0x20)), [1, 2, 3, 4]);
    for (let i = 0; i < 5; i++) assert(b.write(0x10, i) || true); b.cycle(40);
  },
  'instructions from the processor and from the queue (11.5.7)': () => {
    const b = new Board().load([jmp('', 0), out('exec', 32), jmp('', 1)]).settle(0, { autopull: 1 }).start().cycle(5);
    assert.equal(b.read(0xd4), 0); assert(b.write(0xd8, jmp('', 1)));
    for (const w of [out('x', 32), 12345678, inp('x', 32), push()]) assert(b.write(0x10, w));
    b.cycle(30); assert.equal(b.read(0x20), 12345678); assert(!b.lost);
    assert(!b.write(0xd8, mov('exec', 'x')), 'the model stops at an instruction from the processor that runs another');
  },
  'sums by counting down (jmp x-- and y--)': () => {
    const b = new Board().load([pull(), mov('x', 'osr', 1), pull(), mov('y', 'osr'), jmp('', 6), jmp('x--', 6), jmp('y--', 5), mov('isr', 'x', 1), push()]).settle(0, { top: 8 }).start();
    b.write(0x10, 1234); b.write(0x10, 17); b.cycle(60); assert.equal(b.read(0x20), 1251);
  },
  'a serial line from one state machine to another': () => {
    const send = [pull(0, 1, 8 | 16 | 7), set('x', 7, 16 | 7), out('pins', 1), jmp('x--', 2, 6)];
    const listen = [wait(0, 'pin', 0), set('x', 7, 10), inp('pins', 1), jmp('x--', 6, 6)];
    const b = new Board().load(send).load(listen, 4)
      .settle(0, { side_count: 2, side_en: 1, out_count: 1, set_count: 1, top: 3 }).settle(1, { bottom: 4, top: 7, in_right: 1, autopush: 1, push_at: 8, in_count: 1, join_rx: 1 });
    b.write(0xd8, set('pins', 1)); b.write(0xd8, set('pindirs', 1)); b.write(0xf0, jmp('', 4));
    const text = [0x48, 0x00, 0xff, 0xa5]; for (const c of text) b.write(0x10, c);
    b.cycle(3).start(3).cycle(8 * 45); // the synchronisers see the idle line first
    assert.deepEqual(text.map(() => b.read(0x24) / 2 ** 24), text); assert(!b.lost);
    assert.equal(b.wave(0, 3).slice(0, 88), '1'.repeat(8) + '0'.repeat(8) + [0, 0, 0, 1, 0, 0, 1, 0].map(x => String(x).repeat(8)).join('') + '1'.repeat(8));
  },
  'an input is seen after two cycles, or at once without its synchroniser (11.5.6.3)': () => {
    for (const bypass of [0, 1]) {
      const b = new Board().load([wait(1, 'gpio', 0), set('pins', 1), jmp('', 2)]).settle(0, { set_base: 1, set_count: 1 });
      b.write(0xd8, set('pindirs', 1)); b.write(0x38, bypass); b.start().cycle(6); b.outside = 1; b.cycle(6);
      assert.equal(b.wave(1, 6), bypass ? '011111' : '000111');
    }
  },
  'flags between state machines and blocks (11.2.7, 11.4.11)': () => {
    const b = new Board();
    b.load([irq(0x10, 'wait'), set('pins', 1), jmp('', 2)]).settle(2, { set_count: 1 }); // relative: flag 2
    b.write(0xd8 + 48, set('pindirs', 1)); b.write(0xd8 + 48, jmp('', 0)); b.start(4).cycle(5);
    assert.equal(b.read(0x30), 4); assert.equal(b.read(0x16c), 0xf0 | 4 << 8); assert.equal(b.wave(0), '00000');
    b.write(0x30, 4); b.cycle(2); assert.equal(b.wave(0), '0000001');
    b.load([wait(1, 'irq', 8 | 3), set('x', 9), jmp('', 2)], 0, 1).settle(0, {}, 1); // flag 3 of the block before
    b.start(1, 1).cycle(4); assert.equal(b.read(0xd4, 1), 0);
    b.write(0x34, 8); b.cycle(1); assert.equal(b.read(0x30), 0); assert.equal(b.read(0xd4, 1), 1);
    b.load([irq(0x18 | 5)], 8, 1); b.write(0xd8, irq(0x18 | 5), 1); b.cycle(); assert.equal(b.read(0x30, 2), 32); // the block after
  },
  'the highest state machine wins a pin, and a side-set wins over set (11.2.6)': () => {
    const b = new Board().load([set('pins', 0), set('pins', 1), set('pins', 0, 16)]);
    for (const k of [0, 1, 2]) b.settle(k, { set_count: 1, bottom: k, top: k, side_count: k === 2 ? 1 : 0 }), b.write(0xd8 + 24 * k, jmp('', k));
    b.write(0xd8, set('pindirs', 1)); b.start(3).cycle(2); assert.equal(b.wave(0), '11'); b.start(7).cycle(2); assert.equal(b.wave(0), '1111'); b.start(1).cycle(1); assert.equal(b.wave(0), '11110');
  },
  'the receiving queue as registers (11.4.8, 11.4.9)': () => {
    let b = new Board().load([mov('isr', 'x', 1), put(2), set('y', 1), put('y'), jmp('', 4)]).settle(0, { put: 1 }).start().cycle(6);
    assert.equal(b.read(0x128 + 8), 2 ** 32 - 1); assert.equal(b.read(0x128 + 4), 2 ** 32 - 1); assert(!b.write(0x128, 1));
    b = new Board().load([get(3), mov('x', 'osr'), jmp('', 2)]).settle(0, { get: 1 }); assert(b.write(0x128 + 12, 77)); b.start().cycle(4); assert.equal(b.read(0x128 + 12), STOP);
    assert(b.write(0xd8, mov('isr', 'x'))); assert.equal(Number(F(F(F(b.s._pio0)._m0)._x)), 77);
  },
  'the model stops where the datasheet does': () => {
    for (const [w, f] of [[put(0), {}], [get(0), {}], [push(), { put: 1 }], [at(2, 4, 1), {}], [at(5, 1, 0x19), {}], [at(7, 3, 0), {}], [mov('x', 'osr'), { autopull: 1 }], [at(6, 4, 0), {}], [wait(1, 'jmppin', 4), {}]]) {
      const b = new Board().load([w]).settle(0, f).start().cycle(1); assert(b.lost, w.toString(16)); assert.equal(b.read(4), STOP);
    }
  },
  'queues of eight, and words that are lost (11.5.3)': () => {
    const b = new Board().load([jmp('', 0)]).settle(0, { join_tx: 1 }); for (let i = 0; i < 9; i++) b.write(0x10, i);
    assert.equal(b.read(0xc), 8); assert.equal(b.read(8), 1 << 16); assert.equal(b.read(4), 0x0f000f00 - (1 << 24) + (1 << 16) + 1);
    b.settle(0, {}); assert.equal(b.read(0xc), 0);
  },
};
let failed = 0;
for (const [name, t] of Object.entries(tests)) { try { t(); console.log('ok    ' + name); } catch (x) { failed++; console.log('FAILS ' + name + '\n' + (x.message || x) + '\n' + String(x.stack).split('\n').filter(l => /pio.js:\d/.test(l)).slice(0, 2).join('\n')); } }
process.exit(failed ? 1 : 0);
