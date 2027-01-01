// SPDX-License-Identifier: Apache-2.0
"use strict";
// Runs the boot ROM on the compiled model, with both processors in a random order, and prints how far it
// comes. Started by ../bootrom.py with a file that holds the scenario.
//
// `progress` in the scenario, which PROGRESS=n sets, makes it report on stderr how long each stage of the
// setup took and, every n moves, where processor 0 is, how fast the run goes and how much heap it holds.
// The verdict on stdout comes only at the end, so those lines are the only thing a run that is stopped
// from outside leaves behind, and the only way to tell a slow run from one that hangs.
const fs = require('fs');
const scenario = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
process.env.MODEL = process.env.MODEL || __dirname + '/../../out/booting.js';

const progress = scenario.progress | 0;
const tag = scenario.name ? scenario.name + ': ' : '';
const begun = Date.now();
const since = () => ((Date.now() - begun) / 1000).toFixed(1) + 's';
const heap = () => (process.memoryUsage().heapUsed / 2 ** 20).toFixed(0) + ' MB';
const note = text => { if (progress) process.stderr.write(`${tag}[${since()}] ${text}\n`); };

note('loading the model');
const { m, F, list, con } = require('../machine.js');
const devices = require('./devices.js').make(scenario.seed, scenario.registers, scenario.fuses);

// The ROM's code symbols, sorted, so that an address can be named. ../bootrom.py writes them when it
// compiles the ROM itself; a ROM read from a chip comes without them.
const symbols = scenario.symbols ? JSON.parse(fs.readFileSync(scenario.symbols, 'utf8')) : [];
function named(pc) {
  let low = 0, high = symbols.length - 1, best = -1;
  while (low <= high) { const mid = low + high >> 1; if (symbols[mid][0] <= pc) { best = mid; low = mid + 1; } else high = mid - 1; }
  if (best < 0) return '';
  const [at, name] = symbols[best];
  return at === pc ? ` <${name}>` : ` <${name}+0x${(pc - at).toString(16)}>`;
}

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
note('loading the ROM');
const rom = tree([[0, scenario.rom]]);
note('loading the flash');
const flash = tree(scenario.flash);
note('loading the SRAM');
const sram = tree(scenario.sram);
note('powering on');
// The select line of the flash is high unless the button of the board pulls it down.
let state = call(e._power_on, rom, flash, sram, scenario.button ? 0 : 2 ** 59, STATE);
note(`ready, heap ${heap()}`);

const processor = p => F(list(F(state)._processors)[p]._running);
const word = a => F(F(F(F(e._read)(F(F(state)._world)._sram))(a))(4));
let n = scenario.seed; const random = k => { n ^= n << 13; n ^= n >>> 17; n ^= n << 5; return (n >>> 0) % k; };
let moves = 0, end = 'no end'; const recent = [];

// Where processor 0 has been since the last report: enough to tell a run that crawls forward from one
// that sits on the same few instructions for ever.
let places = new Set(), low = Infinity, high = -1, wasMoves = 0, wasTime = begun;
function tell() {
  let at = '', rate = 0;
  try {
    const r = processor(0);
    // `within` holds the state the step began in, and `held` the one before the reset, so all three
    // know where the processor is. A report lands in the middle of a step more often than not.
    const inside = { between: '', within: ' in a step', held: ' held in reset' };
    if (!(r.name in inside)) at = r.name === 'stopped' ? `stopped: ${F(r.a0).name}` : r.name;
    else {
      const c = F(r.a0), regs = F(c._regs), pc = F(F(regs._pc)._val), exception = F(regs._exception);
      at = `0x${pc.toString(16)}${named(pc)} ${F(regs._secure).name === 'true' ? 'S' : 'NS'}`
        + `${exception ? ` exception ${exception}` : ''}${F(c._activity).name === 'running' ? '' : ' ' + F(c._activity).name}`
        + inside[r.name];
    }
  } catch (err) { at = `(cannot be read: ${err.message})`; }
  const now = Date.now(), moved = moves - wasMoves, secs = (now - wasTime) / 1000;
  if (secs > 0) rate = moved / secs;
  process.stderr.write(`${tag}[${since()}] ${moves} moves`
    + `${moved ? `, ${rate.toFixed(0)}/s, ${places.size} place(s) in the last ${moved}` : ''}`
    + `${high >= 0 ? ` (0x${low.toString(16)} to 0x${high.toString(16)})` : ''}`
    + `, heap ${heap()}, p0 at ${at}\n`);
  wasMoves = moves; wasTime = now; places = new Set(); low = Infinity; high = -1;
}

for (; moves < scenario.limit; moves++) {
  if (progress && moves % progress === 0) tell();
  const p = random(scenario.share) ? 0 : 1, r = processor(p);
  if (r.name === 'stopped') { end = `the model stops processor ${p}: ${F(r.a0).name}`; break; }
  if (r.name === 'between') {
    const c = F(r.a0), pc = F(F(F(c._regs)._pc)._val);
    if (F(c._activity).name === 'locked_up') { end = `processor ${p} locks up`; break; }
    if (p === 0) {
      // Only a move to somewhere else, so that a wait shows as one place rather than filling the list.
      if (recent[recent.length - 1] !== pc.toString(16)) recent.push(pc.toString(16));
      if (recent.length > 32) recent.shift();
      if (progress) { places.add(pc); if (pc < low) low = pc; if (pc > high) high = pc; }
      if (pc === scenario.usb) { end = 'usb'; break; }
      if (pc >= 0x10000000 && word(0x20000014)) { end = 'image'; break; }
    }
  }
  const pick = random(64), luck = random(65536) * 65536 + random(65536);
  const choice = pick === 0 ? F(F(e._advance)(random(1024))) : pick === 1 ? F(F(e._event)(p))
    : pick === 2 ? F(F(F(e._restart)(p))(luck)) : F(F(F(e._run)(p))(luck));
  state = call(e._move, choice, state);
}
if (progress) { tell(); note(`${end} after ${moves} moves`); }
console.log(JSON.stringify({ end, moves, recent, mail: Array.from({ length: 32 }, (_, k) => word(0x20000000 + 4 * k)) }));
