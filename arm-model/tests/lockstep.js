// SPDX-License-Identifier: Apache-2.0
// Runs the model next to what QEMU did. Each line of standard input is a scenario from lockstep.py.
// One step of QEMU may be up to four of the model, such as a fault and the entry to its handler.
"use strict";
process.env.MODEL = process.env.MODEL || '../out/an505.js';
const { m, F, T, Z, word, bool, Memory, Machine } = require('./machine.js');
const show = process.argv[2];
const L = l => { const o = []; let x = F(l); while (x.n === 2) { o.push(F(x.a0)); x = F(x.a1); } return o; };
const b = (y, i) => (F(y).name === 'true' ? 2 ** i : 0);
const v = x => F(F(x)._val);

function state(c) {
  const q = c._regs, g = q._general, f = q._flags, st = q._stacks, k = q._control, a = q._masks;
  const own = q._secure.name === 'true' ? '_secure' : '_nonsecure';
  const sp = st[own][k[own]._spsel.name === 'true' && !q._exception ? '_process' : '_main']._val;
  const control = s => b(k[s]._npriv, 0) + b(k[s]._spsel, 1);
  return [...Array.from({ length: 13 }, (_, i) => v(g['_g' + i])), sp, v(q._lr), v(q._pc),
    b(f._n, 31) + b(f._z, 30) + b(f._c, 29) + b(f._v, 28) + b(f._q, 27) + v(f._ge) * 65536 + q._exception
      + (q._block % 4) * 2 ** 25 + Math.floor(q._block / 4) * 1024 + b(q._thumb, 24),
    v(st._nonsecure._main), v(st._secure._main), v(st._nonsecure._process), v(st._secure._process),
    b(a._nonsecure._primask, 0), b(a._secure._primask, 0),
    control('_nonsecure'), control('_secure') + b(q._fpca, 2) + b(q._sfpa, 3),
    a._nonsecure._basepri, a._secure._basepri, b(a._nonsecure._faultmask, 0), b(a._secure._faultmask, 0),
    v(st._nonsecure._main_limit), v(st._secure._main_limit), v(st._nonsecure._process_limit), v(st._secure._process_limit),
    ...(process.env.FLOATS ? [v(q._fpscr), ...L(q._floats).map(x => F(x._val))] : [])];
}
const names = [...Array.from({ length: 13 }, (_, i) => 'r' + i), 'sp', 'lr', 'pc', 'xpsr', 'msp_ns', 'msp_s', 'psp_ns', 'psp_s',
  'primask_ns', 'primask_s', 'control_ns', 'control_s', 'basepri_ns', 'basepri_s', 'faultmask_ns', 'faultmask_s',
  'msplim_ns', 'msplim_s', 'psplim_ns', 'psplim_s', ...(process.env.FLOATS ? ['fpscr', ...Array.from({ length: 32 }, (_, i) => 's' + i)] : [])];
const hex = x => '0x' + x.toString(16);
// QEMU carries bit 1 of a bad EXC_RETURN over to the next handler. The architecture has 0 there.
const lr = x => (x >= 0xffffff80 && x % 4 >= 2 ? x - 2 : x);
const same = (x, y) => x.every((n, i) => n === y[i] || (i === 14 && lr(n) === lr(y[i])));

function scenario(t) {
  const memory = new Memory();
  // 4 MiB that answer at two addresses. Half belongs to each state. Secure code gets an error from the
  // other half, and Non-secure code reads zeros and writes nothing.
  const ram = memory.map(0x10000000, new Uint8Array(0x400000));
  const at = a => [ram, a % 0x10000000];
  const inside = a => a < 0x20000000 && a % 0x10000000 < 0x800000;  // twice each
  const theirs = (a, secure) => (a % 0x400000 < 0x200000) !== secure;
  // The board has more memory and devices, which are left out here.
  const beyond = a => { if ((a >= 0x80000000 && a < 0x81000000) || (a >= 0x28000000 && a < 0x60000000) || a >= 0xf0000000 && a < 0xffff0000) c.left = true; };
  const device = {
    read: (a, n, secure) => (beyond(a), inside(a) ? (theirs(a, secure) ? (secure ? null : 0) : memory.read(0x10000000 + a % 0x400000, n)) : null),
    write: (a, n, x, secure) => (beyond(a), inside(a)) && (theirs(a, secure) ? !secure : memory.write(0x10000000 + a % 0x400000, n, x)),
  };
  for (const [a, h] of t.memory) { const [r, i] = at(a); r.set(Buffer.from(h, 'hex'), i); }
  const c = new Machine('an505', memory), s0 = t.states[0], r = c.core._regs;
  const general = {}; for (let i = 0; i < 13; i++) general['_g' + i] = word(s0[i]);
  c.device = device;
  c.core._regs = { ...r, _general: general, _lr: word(s0[14]), _pc: word(s0[15]), _next: word(s0[15]),
    _flags: { _n: bool(s0[16] >>> 31), _z: bool(s0[16] >>> 30 & 1), _c: bool(s0[16] >>> 29 & 1), _v: bool(s0[16] >>> 28 & 1), _q: Z, _ge: word(0) },
    _stacks: { ...r._stacks, _secure: { ...r._stacks._secure, _main: word(s0[13]) } } };
  if (!same(state(c.core), s0)) return { what: 'start', t, i: 0, got: state(c.core), want: s0 };
  // Where the architecture leaves a register open, the model accepts what QEMU has in it.
  c.unknown = (register, usual) => (register === 'pc' ? c.goal[16] : register === 'r12' ? c.goal[12] : c.goal[+register.slice(1)]);
  let open_float = false;
  c.unknown_float = k => { open_float = true; return c.goal[k === 32 ? 33 : 34 + k]; };
  const events = new Set();
  const past = [];
  for (let i = 1; i < t.states.length; i++) {
    c.goal = t.states[i];
    let ok = false, got; open_float = false; const before = c.core, trail = [];
    for (let k = 0; k < 5 && !ok; k++) {
      if (!c.step()) return { end: c.stuck, i, events };
      got = state(c.core);
      // Armv8-M ignores a write that sets FAULTMASK at a negative priority. QEMU obeys it.
      const only = x => names.filter((_, j) => x[j] !== t.states[i][j]).join();
      if (/^faultmask_n?s$/.test(only(got))) return { end: 'FAULTMASK at a negative priority', i, events };
      // QEMU ranks SecureFault with the Non-secure exceptions, which PRIS makes less urgent.
      if (F(c.core._system._prioritize_secure).name === 'true' && got[16] % 512 === 7 && t.states[i][16] % 512 === 3)
        return { end: 'SecureFault with PRIS', i, events };
      if (c.core._activity.name === 'locked_up') return { what: 'lockup alone', got: trail.map(g => names.filter((_, j) => g[j] !== t.states[i][j]).map(n => n + '=' + hex(g[names.indexOf(n)]) + '/' + hex(t.states[i][names.indexOf(n)])).join(' ')).join('\n  '), want: '', c, i, events };
      if (c.core._activity.name === 'sleeping') return { end: 'sleep', i, events };
      trail.push(got);
      ok = same(got, t.states[i]);
      if (!ok && same(got, t.states[i - 1])) { /* a fault that is only pending so far */ }
    }
    events.add(c.core._regs._exception);
    const usage = x => (F(x._system._fault_status._secure) | F(x._system._fault_status._nonsecure)) >> 24 & 1;
    if (!ok && usage(c.core) && !usage(before)) return { end: 'unaligned to a device, which QEMU lets pass', i, events };
    // The instruction itself used a float that is open. What QEMU had in it can't be seen afterwards.
    const parts = x => names.filter((_, j) => x[j] !== t.states[i][j]);
    if (!ok && open_float && trail.some(g => parts(g).every(n => n === 'fpscr' || /^s\d+$/.test(n)))) return { end: 'a float that was open is used', i, events };
    // QEMU lets the software trigger register pend a Secure interrupt through the Non-secure alias.
    const taken = t.states[i][16] % 512 - 16;
    if (!ok && taken >= 0 && !(F(c.core._system._interrupts._nonsecure) / 2 ** taken & 1) && t.states.slice(0, i).some(s => s.slice(0, 13).includes(0xe002ef00)))
      return { end: 'STIR reaches a Secure interrupt', i, events };
    if (!ok && c.left) return { end: 'beyond the memory in this test', i, events };
    if (!ok) return { what: 'differ', i, before, got: trail, want: t.states[i], last: t.states[i - 1], events, c };
    past.push(got[15]);
  }
  if (t.lockup) {
    for (let k = 0; k < 4; k++) { if (!c.step()) return { end: c.stuck, i: t.states.length, events }; if (c.core._activity.name === 'locked_up') return { end: 'locked up, as in QEMU', i: t.states.length, events }; }
    return { what: 'no lockup', i: t.states.length, got: '', want: 'lockup' };
  }
  if (t.end) for (const [a, h] of t.end) {
    const [r, i] = at(a), ours = Buffer.from(r.subarray(i, i + h.length / 2)).toString('hex');
    if (h.includes('E') || /^0*$/.test(h)) continue;  // the debugger could not read there
    if (ours !== h) { let j = 0; while (ours[j] === h[j]) j++; return { what: 'memory', i: t.states.length, at: hex(a + (j >> 3) * 4), got: ours.substr(j & ~7, 8), want: h.substr(j & ~7, 8), events }; }
  }
  return { end: 'same', i: t.states.length - 1, events };
}

const dump = s => console.log(JSON.stringify(s, (k, x) => (typeof x === 'bigint' ? hex(x) : x && x.n === 2 ? L(x) : x && x.name ? x.name : x && x._bound !== undefined ? hex(F(x._val)) : k === '_priorities' ? x : typeof x === 'number' ? hex(x) : x)).replace(/"/g, '').replace(/_nonsecure/g, 'NS').replace(/_secure/g, 'S'));

const seen = {}, events = new Set(); let steps = 0, bad = 0;
for (const line of require('fs').readFileSync(0, 'utf8').split('\n')) {
  if (!line) continue;
  const t = JSON.parse(line); if (process.env.VERBOSE) console.error('seed', t.seed);
  const r = scenario(t);
  steps += r.i; for (const e of r.events || []) events.add(e);
  if (r.end) { seen[r.end] = (seen[r.end] || 0) + 1; continue; }
  bad++; seen.different = (seen.different || 0) + 1;
  if (r.what === 'differ') {
    const best = r.got.map(g => names.filter((_, i) => g[i] !== r.want[i])).sort((x, y) => x.length - y.length)[0];
    const g = r.got.find(g => names.filter((_, i) => g[i] !== r.want[i]).length === best.length);
    console.log(`seed ${t.seed} step ${r.i} pc ${hex(r.last[15])} -> ${hex(r.want[15])} exception ${r.last[16] % 512}:`,
      best.map(n => { const i = names.indexOf(n); return `${n} model ${hex(g[i])} QEMU ${hex(r.want[i])}`; }).join(', '));
    if (show) {
      console.log('trail pcs', r.got.map(g => hex(g[15]) + ':' + g[16] % 512).join(' '));
      console.log('before: ' + names.map((n, i) => n + '=' + hex(r.last[i])).join(' '));
      for (const x of r.got) console.log('  then ' + names.filter((_, i) => x[i] !== r.last[i]).map(n => n + '=' + hex(x[names.indexOf(n)])).join(' '));
      console.log('  QEMU ' + names.filter((_, i) => r.want[i] !== r.last[i]).map(n => n + '=' + hex(r.want[names.indexOf(n)])).join(' '));
      dump(r.c.core._system);
    }
  } else {
    if (show && r.c) dump(r.c.core._system);
    console.log(`seed ${t.seed} ${r.what} at ${r.at || ''}: model ${show ? r.got : String(r.got).slice(0, 200)} QEMU ${String(r.want).slice(0, 200)}`);
  }
}
console.log(JSON.stringify(seen), 'steps', steps, 'exceptions', [...events].sort((a, b) => a - b).join(' '));
process.exit(bad ? 1 : 0);
