// SPDX-License-Identifier: Apache-2.0
// Runs short pieces of code on the model, one test on each line of standard input as JSON, and prints
// the state after each. Used by single.py.
"use strict";
const { F, T, Z, word, bool, is, list, deep, Memory, Machine } = require('./machine.js');
const CODE = 0x10000, DATA = 0x20000000;
const names = Array.from({ length: 13 }, (_, i) => '_g' + i);
const out = [];
const current = q => { const k = q._secure.name === 'true' ? '_secure' : '_nonsecure'; return q._stacks[k][q._control[k]._spsel.name === 'true' && !q._exception ? '_process' : '_main']._val; };
const memory = new Memory();
const code = memory.map(CODE, new Uint8Array(4096)), data = memory.map(DATA, new Uint8Array(4096));
const machine = new Machine(process.argv[2] || 'm33', memory);
const fresh = machine.core;
const own = fresh._regs._secure.name === 'true' ? '_secure' : '_nonsecure';
const floats = l => list(l).map(x => F(x._val));
const mk = Object.getPrototypeOf(F(fresh._regs._floats)).constructor;

const { nil } = require('./machine.js');
const listOf = xs => xs.reduceRight((l, x) => new mk(word(x), l), nil);

for (const line of require('fs').readFileSync(0, 'utf8').split('\n')) {
  if (!line) continue;
  const t = JSON.parse(line);
  code.fill(0); code.set(Buffer.from(t.code, 'hex')); data.set(Buffer.from(t.data, 'hex'));
  const general = {}; names.forEach((n, i) => { general[n] = word(t.regs[i]); });
  const r = fresh._regs, x = t.xpsr;
  const bit = i => bool(Math.floor(x / 2 ** i) % 2);
  const stacks = { ...r._stacks, [own]: { ...r._stacks[own], _main: word(t.regs[13]) } };
  machine.core = {
    ...fresh,
    _regs: {
      ...r, _general: general, _lr: word(t.regs[14]), _pc: word(CODE), _next: word(CODE), _stacks: stacks,
      _flags: { _n: bit(31), _z: bit(30), _c: bit(29), _v: bit(28), _q: bit(27), _ge: word(Math.floor(x / 65536) % 16) },
      ...(t.floats ? { _floats: listOf(t.floats), _fpscr: word(t.fpscr), _fpca: T, _sfpa: bool(own === '_secure') } : {}),
    },
  };
  machine.core._before = machine.core._regs;
  if (t.floats) machine.core._system = { ...fresh._system, _coprocessors: { _secure: 0xf00000, _nonsecure: 0xf00000 } };
  machine.stuck = null; let anys = 0; machine.any = () => { anys++; return 0; }; machine.unknown = machine.unknown_float = (r, x) => { anys++; return x; };
  let fault = false;
  for (let i = 0; i < t.count && !fault; i++) {
    if (!machine.step()) break;
    const s = machine.core._system;
    fault = !!(s._faults._secure._pending || s._faults._nonsecure._pending || machine.core._activity.name === 'locked_up');
    if (machine.core._activity.name === 'sleeping') anys++;
  }
  const c = machine.core, q = c._regs, f = q._flags;
  const b = (y, i) => (y.name === 'true' ? 2 ** i : 0);
  const res = {
    stuck: machine.stuck, fault, any: anys, cfsr: c._system._fault_status[own] + c._system._bus_status * 256, hfsr: c._system._hard_status,
    regs: [...names.map(n => q._general[n]._val), current(q), q._lr._val, q._pc._val],
    xpsr: b(f._n, 31) + b(f._z, 30) + b(f._c, 29) + b(f._v, 28) + b(f._q, 27) + f._ge._val * 65536 + q._exception
      + (q._block % 4) * 2 ** 25 + Math.floor(q._block / 4) * 1024 + b(q._thumb, 24),
    masks: [b(q._masks[own]._primask, 0), q._masks[own]._basepri, b(q._masks[own]._faultmask, 0),
      b(q._control[own]._npriv, 0) + b(q._control[own]._spsel, 1) + (t.floats ? 0 : b(q._fpca, 2) + b(q._sfpa, 3))],
    data: Buffer.from(data).toString('hex'),
  };
  if (t.floats) { res.floats = floats(q._floats); res.fpscr = q._fpscr._val; }
  out.push(JSON.stringify(res));
}
process.stdout.write(out.join('\n') + '\n');
