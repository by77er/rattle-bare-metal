// SPDX-License-Identifier: Apache-2.0
// Makes short programs without branches from random instructions, and computes on the model how each
// ends. Where the architecture allows several ends, all are listed.
//   node generate.js BLOCK.bin BASE SEED COUNT > cases.h
"use strict";
process.env.MODEL = process.env.MODEL || '../out/m33.js';
const { m, F, T, Z, word, Memory, Machine } = require('../machine.js');
const fs = require('fs');
const [, , blockFile, baseText, seedText, countText] = process.argv;
const BASE = Number(baseText), CASE = BASE + 0x200, DATA = BASE + 0x600, HOME = 0x0ffffff0;
const block = fs.readFileSync(blockFile);
let n = (Number(seedText) * 2654435761 >>> 0) || 1;
const next = () => { n ^= n << 13; n ^= n >>> 17; n ^= n << 5; return n >>> 0; };
const random = k => Math.floor(next() / 4294967296 * k);
const pick = l => l[random(l.length)];

const memory = new Memory(), area = memory.map(BASE, new Uint8Array(0x800)), stack = memory.map(0x08000000, new Uint8Array(0x400));
const view = new DataView(area.buffer);
const c = new Machine('m33', memory), fresh = c.core;
const general = Array.from({ length: 13 }, (_, i) => '_g' + i);
const boot = { ...fresh, _system: { ...fresh._system, _coprocessors: { _secure: 0xf00000, _nonsecure: 0xf00000 } } };
// As the harness calls the block: with a stack of its own and an address to come back to.
function called() {
  const r = boot._regs, core = { ...boot, _regs: { ...r, _lr: word(HOME + 1), _pc: word(BASE), _next: word(BASE), _masks: { ...r._masks, _secure: { ...r._masks._secure, _primask: T } },
    _stacks: { ...r._stacks, _secure: { ...r._stacks._secure, _main: word(0x08000400) } } } };
  core._before = core._regs; return core;
}
const xorshift = s => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return s >>> 0; };
const fill = s => { for (let i = 0; i < 512; i += 4) { s = xorshift(s); view.setUint32(0x600 + i, s, true); } };
const crc = () => { let x = 0xffffffff; for (let i = 0x600; i < 0x800; i++) { x ^= area[i]; for (let k = 0; k < 8; k++) x = x >>> 1 ^ (x & 1 ? 0xedb88320 : 0); } return ~x >>> 0; };
const FLOATS = [0, 0x80000000, 1, 0x007fffff, 0x00800000, 0x3f800000, 0xbf800000, 0x3f000000, 0x7f7fffff, 0x7f800000, 0xff800000, 0x7fc00000, 0x7f800001, 0x4f000000, 0xcf000000, 0x33800000, 0x477ff000, 0x7c01fc01];
const EDGES = [0, 1, 2, 0x7f, 0x80, 0xff, 0x7fff, 0x8000, 0xffff, 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff];

function before() {
  const r = Array.from({ length: 13 }, () => { const k = random(10); return k < 5 ? DATA + 32 + random(64) * 4 : k < 7 ? pick(EDGES) : k < 8 ? random(64) : next(); });
  r.push(DATA + 0x180 + random(16) * 8, next(), (next() & 0xf80f0000) >>> 0, (next() & 0xf7c0009f & (random(3) ? 0xf0000000 : -1)) >>> 0);
  for (let i = 0; i < 32; i++) { const k = random(10); r.push(k < 4 ? pick(FLOATS) : k < 8 ? ((random(2) << 31 | 110 + random(35) << 23 | next() & 0x7f0000) >>> 0) : next()); }
  return r;
}

function instruction() {
  const k = random(20), r = () => random(13);
  // Exclusives are rare among random words, and their stores may fail for reasons of the processor's own.
  if (!random(30)) { const o = random(4), n = r(), t = r(), d = r(); return random(2) ? [0xe850 | n, t << 12 | 0xf00 | o] : d === n || d === t ? [0xf3bf, 0x8f2f] : [0xe840 | n, t << 12 | d << 8 | o]; }
  if (k < 7) { const w = random(0xe800); return w >> 12 === 0xb && (w & 0xf00) !== 0xa00 && (w & 0xf00) !== 0 && (w & 0xf00) !== 0xf00 ? instruction() : w >> 12 === 0xd || w >> 10 === 0x11 && (w & 0x300) === 0x300 ? instruction() : [w]; }
  if (k < 14) {
    const a = 0xe800 + random(0x1800); let b = random(0x10000);
    if (a >> 9 === 0x7d && random(5)) b |= 0xf000;
    if (a >> 12 === 0xf && !(a & 0x800) && random(5)) b &= 0x7fff;
    // No access to special registers, no hints that wait, no branches, and nothing that asks about the chip.
    if ((a & 0xff00) === 0xf300 && (a & 0xc0) >= 0x80 || (a & 0xfff0) === 0xe840 || (a & 0xf800) === 0xf000 && b & 0x8000) return instruction();
    return [a, b];
  }
  const a = pick([0xee00, 0xee00, 0xee00, 0xfe00, 0xed00, 0xec00]) | random(256); let b = random(0x10000) & 0xf0ff | 0xa00;
  if (a < 0xee00 || a >= 0xfe00 || random(6)) { if (a >= 0xee00) b &= ~0x10; }
  return [a, b];
}

const inside = (a, k) => a >= DATA && a + k <= BASE + 0x800;
let asked = 0, outside = false, answers = [];
c.any = bound => { const v = (answers[asked] || 0) % (bound + 1); asked++; return v; };
c.unknown = c.unknown_float = (r, usual) => { outside = true; return usual; };
const check = (a, k) => { if (!(a >= BASE && a < BASE + 0x400) && !inside(a, k)) outside = true; };
const sane = (x, pc) => {
  const r = x._regs, k = r._control._secure, f = x._system._faults._secure, b = boot._system;
  return !outside && !c.stuck && f._pending === 0 && x._activity.name === 'running' && r._pc._val === pc && r._exception === 0 && k._spsel.name === 'false' && k._npriv.name === 'false'
    && r._masks._secure._primask.name === 'true' && r._masks._secure._basepri === 0 && r._masks._secure._faultmask.name === 'false' && r._thumb.name === 'true' && r._secure.name === 'true'
    && x._system._coprocessors._secure === 0xf00000 && r._stacks._secure._main._val >= DATA + 0x100 && r._stacks._secure._main._val <= BASE + 0x800;
};

function whole() {  // the block from its first instruction until it returns
  c.core = called(); c.stuck = null; c.device = null;
  for (let i = 0; i < 300; i++) { if (c.core._regs._pc._val === HOME) return true; if (!c.step() || c.core._system._faults._secure._pending) return false; }
  return false;
}
const words = (at, k) => Array.from({ length: k }, (_, i) => view.getUint32(at + 4 * i, true));

function make() {
  const state = before(), seed = next() || 1, code = [];
  area.fill(0); area.set(block, 0); fill(seed); state.forEach((x, i) => view.setUint32(0x400 + 4 * i, x, true));
  // Get to the case, and then try one instruction after another.
  c.core = called(); c.stuck = null; c.device = null; answers = [];
  for (let i = 0; i < 40 && c.core._regs._pc._val !== CASE; i++) c.step();
  c.device = { read: (a, k) => (check(a, k), undefined), write: (a, k) => (check(a, k), false) };
  const length = 4 + random(12);
  let at = CASE, tries = 0;
  while ((code.length < length || c.core._regs._block) && code.length < 90) {
    if (++tries > 4000) return null;
    const w = instruction(), core = c.core, saved = area.slice();
    w.forEach((h, i) => view.setUint16(at - BASE + 2 * i, h, true));
    outside = false; asked = 0; c.stuck = null;
    c.step();
    // An instruction that does nothing but leave the state alone isn't worth keeping.
    if (sane(c.core, at + 2 * w.length) && asked < 3) { code.push(...w); at += 2 * w.length; if (asked) code.open = true; } else { c.core = core; area.set(saved); }
  }
  if (c.core._regs._block) return null;
  // A jump to `after`.
  const delta = BASE + AFTER - (at + 4), s = delta < 0 ? 1 : 0, u = delta >>> 0;
  const j1 = (~(u >>> 23 & 1) ^ s) & 1, j2 = (~(u >>> 22 & 1) ^ s) & 1;
  code.push(0xf000 | s << 10 | u >>> 12 & 0x3ff, 0x9000 | j1 << 13 | j2 << 11 | u >>> 1 & 0x7ff);
  const outcomes = new Map();
  for (let k = 0; k < (code.open ? 8 : 1); k++) {
    answers = [k & 1, k >> 1 & 1, k >> 2 & 1]; asked = 0; outside = false;
    area.fill(0); area.set(block, 0); fill(seed); state.forEach((x, i) => view.setUint32(0x400 + 4 * i, x, true));
    code.forEach((h, i) => view.setUint16(0x200 + 2 * i, h, true));
    if (!whole() || outside) return null;
    const end = [...words(0x500, 49), crc()]; outcomes.set(end.join(), end);
  }
  return outcomes.size > 4 ? null : { state, seed, code, outcomes: [...outcomes.values()] };
}
const AFTER = Number(process.env.AFTER);

const cases = []; while (cases.length < Number(countText)) { const t = make(); if (t) cases.push(t); }
const h = x => '0x' + (x >>> 0).toString(16);
console.log(`// Made by generate.js from the model, for a block at ${h(BASE)}, with seed ${seedText}. Each end is R0 to R12, SP, LR, APSR,
// FPSCR, S0 to S31, and a checksum of the memory.
#define BLOCK_BASE ${h(BASE)}u
static const uint8_t block[] = {${[...block].join(',')}};
struct one { uint16_t length, ends; const uint16_t *code; uint32_t seed; const uint32_t *before, *after; };`);
cases.forEach((t, i) => console.log(`static const uint16_t c${i}[] = {${t.code.map(h)}}; static const uint32_t b${i}[] = {${t.state.map(h)}}, a${i}[] = {${t.outcomes.flat().map(h)}};`));
console.log(`static const struct one cases[] = {\n${cases.map((t, i) => `  {${t.code.length}, ${t.outcomes.length}, c${i}, ${h(t.seed)}, b${i}, a${i}},`).join('\n')}\n};`);
process.stderr.write(`${cases.length} cases, ${cases.filter(t => t.outcomes.length > 1).length} with several ends, ${cases.reduce((k, t) => k + t.code.length - 2, 0)} halfwords of code\n`);
