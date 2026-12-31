// SPDX-License-Identifier: Apache-2.0
// Runs the compiled model with a plain memory: numbers and bytes in, numbers and bytes out.
"use strict";
const m = require(process.env.MODEL || '../out/run.js');
const F = m.F;
const T = new m.C['std.Bool.true'](), Z = new m.C['std.Bool.false']();
const nil = new m.C['std.List.Defs.[]']();
const bool = b => (b ? T : Z);
const is = b => F(b).name === 'true';
const con = (n, ...a) => { const k = Object.keys(m.C).filter(x => x.endsWith('.' + n)); if (k.length !== 1) throw new Error(n + ': ' + k); return new m.C[k[0]](...a); };
const word = n => ({ _val: n, _bound: 0 });
const NONE = con('none'), some = x => new m.C[Object.keys(m.C).find(k => k.endsWith('.some'))](x);
const list = l => { let out = []; l = F(l); while (l.n === 2) { out.push(F(l.a0)); l = F(l.a1); } return out; };

// Compute all of a value, so that nothing is left to do that would keep old states alive.
function deep(x) {
  x = F(x);
  if (x !== null && typeof x === 'object' && typeof x !== 'bigint') {
    if (x.n !== undefined && x.name !== undefined) { for (let i = 0; i < x.n; i++) x['a' + i] = deep(x['a' + i]); }
    else for (const k of Object.keys(x)) { const v = x[k]; if (typeof v !== 'number') x[k] = deep(v); }
  }
  return x;
}

class Memory {
  constructor() { this.maps = []; this.marks = new Map(); }
  map(base, bytes, rom = false) { this.maps.push({ base, bytes, rom }); return bytes; }
  find(a, n) { return this.maps.find(r => a >= r.base && a + n <= r.base + r.bytes.length); }
  read(a, n) {
    const r = this.find(a, n); if (!r) return null;
    let v = 0; for (let i = n - 1; i >= 0; i--) v = v * 256 + r.bytes[a - r.base + i];
    return v;
  }
  write(a, n, v) {
    const r = this.find(a, n); if (!r) return false;
    if (!r.rom) for (let i = 0; i < n; i++) { r.bytes[a - r.base + i] = v % 256; v = Math.floor(v / 256); }
    return true;
  }
}

class Machine {
  constructor(entry, memory) {
    this.e = F(m.G['Tests.Running.' + entry]()); this.memory = memory;
    this.core = deep(this.e._initial); this.any = b => 0; this.unknown = this.unknown_float = (register, usual) => usual; this.log = null; this.stuck = null; this.asks = 0;
  }
  answer(q) {
    const a = q.n && q.a0 !== undefined ? F(q.a0) : null;
    this.asks++;
    switch (q.name) {
      case 'read': case 'read_exclusive': {
        const v = this.device && this.device.read(F(F(a._address)._val), F(a._size), is(a._to_secure)) ;
        const w = this.device && v !== undefined ? v : this.memory.read(F(F(a._address)._val), F(a._size));
        return w === null ? NONE : some(w);
      }
      case 'write': case 'write_exclusive': {
        const at = F(F(a._address)._val), n = F(a._size), v = F(q.a1);
        const done = this.device && this.device.write(at, n, v, is(a._to_secure));
        const ok = done || this.memory.write(at, n, v);
        if (this.log) this.log.push([at, n, v]);
        return q.name === 'write' ? bool(ok) : ok ? some(T) : NONE;
      }
      case 'unknown': return this.unknown(F(q.a0).name, F(F(q.a1)._val));
      case 'unknown_float': return this.unknown_float(F(q.a0), F(F(q.a1)._val));
      case 'any': return this.any(F(q.a0));
      case 'coprocessor': case 'to_coprocessor': return Z;
      case 'from_coprocessor': return NONE;
      default: return 0;
    }
  }
  run(f) {
    let p = F(f(this.core));
    while (p.name === 'ask') { const q = F(p.a0); const a = this.answer(q); p = F(F(p.a1)(a)); }
    if (p.name === 'done') { const pair = F(p.a0); this.core = deep(pair._1 !== undefined ? pair._1 : pair.a1); return true; }
    this.stuck = F(F(p.a0).a0).name; return false;
  }
  start() { return this.run(F(this.e._start)); }
  step() { return this.run(F(this.e._step)); }
}
module.exports = { m, F, T, Z, word, bool, is, con, list, deep, Memory, Machine, nil, NONE, some };
