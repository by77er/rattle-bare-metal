// SPDX-License-Identifier: Apache-2.0
// Runs a program of debug.py on one modelled processor, for each of many contents of its memory, until it
// reaches an address, and prints what it left.
//   node debug.js CASES.json
"use strict";
process.env.MODEL = process.env.MODEL || '../out/m33.js';
const { F, Memory, Machine } = require('./machine.js');
const t = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8')), image = Buffer.from(t.image, 'hex');
const results = t.cases.map(one => {
  const memory = new Memory(), ram = memory.map(0x20000000, new Uint8Array(0x4000));
  memory.map(0, new Uint8Array(0x4000), true).set(image);
  for (const [at, hex] of one.memory) ram.set(Buffer.from(hex, 'hex'), at - 0x20000000);
  let n = one.seed >>> 0 || 1;
  const c = new Machine('m33', memory);
  c.any = bound => { n ^= n << 13; n ^= n >>> 17; n ^= n << 5; return (n >>> 0) % (bound + 1); };
  c.start();
  let steps = 0, pc = 0;
  for (; steps < (t.limit || 2000); steps++) {
    pc = c.core._regs._pc._val;
    if (pc === t.finish && F(c.core._regs._exception) === 0) break;
    if (!c.step()) break;
    if (c.core._activity.name !== 'running') break;
  }
  return { end: c.stuck || (pc === t.finish ? 'finished' : c.core._activity.name), pc,
    words: Array.from({ length: t.words }, (_, k) => memory.read(t.out + 4 * k, 4)) };
});
console.log(JSON.stringify(results));
