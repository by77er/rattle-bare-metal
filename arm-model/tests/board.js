// SPDX-License-Identifier: Apache-2.0
// Runs programs on both processors of the modelled chip, in random orders that a seed picks.
//   node board.js IMAGE.bin SYMBOLS SEED MOVES
"use strict";
process.env.MODEL = process.env.MODEL || '../out/board.js';
const { m, F, T, Z, bool, list, NONE, nil } = require('./machine.js');
const fs = require('fs');

// Finish what is new in a value, so that no old state stays alive. What is finished is remembered.
const seen = new WeakSet();
function finish(x) {
  x = F(x);
  if (x === null || typeof x !== 'object') return x;
  const todo = [x];
  while (todo.length) {
    const y = todo.pop(); if (seen.has(y)) continue; seen.add(y);
    const keys = y.n !== undefined && y.name !== undefined ? Array.from({ length: y.n }, (_, i) => 'a' + i) : Object.keys(y);
    for (const k of keys) { let v = y[k]; if (typeof v !== 'object' || v === null) { continue; } v = F(v); y[k] = v; if (v !== null && typeof v === 'object' && !seen.has(v)) todo.push(v); }
  }
  return x;
}
const make = (name, ...a) => { let g = F(F(m.G['Tests.Board.chip']())['_' + name]); for (const x of a) g = F(g(x)); return g; };
class Board {
  constructor(seed) { this.e = F(m.G['Tests.Board.chip']()); this.n = seed >>> 0 || 1; }
  random(k) { this.n ^= this.n << 13; this.n ^= this.n >>> 17; this.n ^= this.n << 5; return (this.n >>> 0) % k; }
  call(f, ...a) { let g = F(f); for (const x of a) g = F(g(x)); return finish(g); }
  tree(bytes, base) {
    let t = this.e._blank;
    for (let i = 0; i < bytes.length; i += 4) { let v = 0; for (let k = 3; k >= 0; k--) v = v * 256 + (bytes[i + k] || 0); if (v) t = this.call(this.e._load, t, base + i, v); }
    return t;
  }
  power_on(rom) { this.state = this.call(this.e._power_on, this.tree(rom, 0), this.e._blank, this.e._blank); }
  start_at(at, flash) { this.state = this.call(this.e._start_at, at, this.e._blank, this.tree(flash, 0), this.e._blank); }
  move(c) { this.state = this.call(this.e._move, c, this.state); }
  word(a) { return Number(F(F(F(F(this.e._read)(F(F(this.state)._world)._sram))(a))(4))); }
  processors() { return list(F(this.state)._processors); }
  describe() {
    return this.processors().map(p => {
      const r = F(p._running); const c = r.a0 !== undefined && typeof F(r.a0) === 'object' && F(r.a0)._regs ? F(r.a0) : null;
      return r.name + (c ? ' pc 0x' + Number(F(F(F(c)._regs)._pc)._val).toString(16) + ' ' + F(F(c)._activity).name + ' exc ' + F(F(c)._regs)._exception : r.name === 'stopped' ? ' ' + F(r.a0).name : '');
    }).join(' | ');
  }
}
module.exports = { Board, make };

if (require.main === module) {
  const [, , image, symbols, seed, limit] = process.argv;
  const names = JSON.parse(symbols), b = new Board(+seed);
  b.power_on(fs.readFileSync(image));
  let i = 0; const max = +limit || 60000;
  for (; i < max; i++) {
    const k = b.random(1000);
    b.move(k < 850 ? make('run', b.random(16) < (+seed % 13) + 2 ? 0 : 1, b.random(65536)) : k < 960 ? make('inspect', b.random(4), b.random(65536)) : k < 990 ? make('tick', b.random(2), T) : k < 995 ? make('event', b.random(2)) : make('lose', b.random(2)));
    if (i % 500 === 0 && b.word(names.done) && b.word(names.done + 4)) break;
    if (i % 500 === 0 && process.env.VERBOSE) console.log(i, b.describe());
  }
  const got = names.fields.map((n, k) => n + '=' + b.word(names.out + 4 * k).toString(16));
  console.log(`seed ${seed} moves ${i}: ${got.join(' ')} ; ${b.describe()}`);
}
