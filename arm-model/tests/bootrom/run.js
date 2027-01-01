// SPDX-License-Identifier: Apache-2.0
"use strict";
// Runs the boot ROM on the compiled model, with both processors in a random order, and prints how far it
// comes. Started by ../bootrom.py with a file that holds the scenario.
const fs = require('fs');
const scenario = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
process.env.MODEL = process.env.MODEL || __dirname + '/../../out/booting.js';
const { m, F, list, con } = require('../machine.js');
const devices = require('./devices.js').make(scenario.seed, scenario.registers, scenario.fuses);

// Work out a whole value, so that no chain of unfinished work grows.
const seen = new WeakSet();
function finish(x) {
  x = F(x); if (x === null || typeof x !== 'object') return x;
  const todo = [x];
  while (todo.length) {
    const y = todo.pop(); if (seen.has(y)) continue; seen.add(y); if (y.js) continue;
    const keys = y.n !== undefined && y.name !== undefined ? Array.from({ length: y.n }, (_, i) => 'a' + i) : Object.keys(y);
    for (const k of keys) {
      let v = y[k]; if (typeof v !== 'object' || v === null) continue;
      v = F(v); y[k] = v; if (v !== null && typeof v === 'object' && !seen.has(v)) todo.push(v);
    }
  }
  return x;
}
const call = (f, ...a) => { let g = F(f); for (const x of a) g = F(g(x)); return finish(g); };

const answers = v => new m.C['ArmM.World.Device.answers'](v), STATE = { js: true };
const where = x => { x = F(x); return [F(F(x._address)._val), F(x._size)]; };
const device = {
  _read: who => x => s => ({ _0: answers(devices.read(...where(x))), _1: s }),
  _write: who => x => v => s => { devices.write(...where(x), F(v)); return { _0: answers({}), _1: s }; },
  _lines: p => s => 0, _holds: p => s => con('false'), _advance: n => s => s, _wants: n => s => con('none'), _served: n => a => s => s,
  _inspects: n => s => con('none'), _inspected: n => a => s => s,
};
const e = F(m.G['Tests.Booting.chip']()(null)(device));
const tree = parts => {
  let t = e._blank;
  for (const [base, file] of parts) {
    const b = fs.readFileSync(file);
    for (let i = 0; i < b.length; i += 4) { const v = b.readUInt32LE(i); if (v) t = call(e._load, t, base + i, v); }
  }
  return t;
};
// The select line of the flash is high unless the button of the board pulls it down.
let state = call(e._power_on, tree([[0, scenario.rom]]), tree(scenario.flash), tree(scenario.sram), scenario.button ? 0 : 2 ** 59, STATE);
const processor = p => F(list(F(state)._processors)[p]._running);
const word = a => F(F(F(F(e._read)(F(F(state)._world)._sram))(a))(4));
let n = scenario.seed; const random = k => { n ^= n << 13; n ^= n >>> 17; n ^= n << 5; return (n >>> 0) % k; };
let moves = 0, end = 'no end'; const recent = [];
for (; moves < scenario.limit; moves++) {
  const p = random(scenario.share) ? 0 : 1, r = processor(p);
  if (r.name === 'stopped') { end = `the model stops processor ${p}: ${F(r.a0).name}`; break; }
  if (r.name === 'between') {
    const c = F(r.a0), pc = F(F(F(c._regs)._pc)._val);
    if (F(c._activity).name === 'locked_up') { end = `processor ${p} locks up`; break; }
    if (p === 0) {
      recent.push(pc.toString(16)); if (recent.length > 12) recent.shift();
      if (pc === scenario.usb) { end = 'usb'; break; }
      if (pc >= 0x10000000 && word(0x20000014)) { end = 'image'; break; }
    }
  }
  const pick = random(64), luck = random(65536) * 65536 + random(65536);
  const choice = pick === 0 ? F(F(e._advance)(random(1024))) : pick === 1 ? F(F(e._event)(p))
    : pick === 2 ? F(F(F(e._restart)(p))(luck)) : F(F(F(e._run)(p))(luck));
  state = call(e._move, choice, state);
}
console.log(JSON.stringify({ end, moves, recent, mail: Array.from({ length: 32 }, (_, k) => word(0x20000000 + 4 * k)) }));
