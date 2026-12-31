// SPDX-License-Identifier: Apache-2.0
// Runs a program on one modelled processor until it reaches an address, and prints the text it left.
// Used by one.py: node one.js PROCESSOR IMAGE.json
"use strict";
const { m, F, Memory, Machine } = require('./machine.js');
const [, , entry, file] = process.argv;
const t = JSON.parse(require('fs').readFileSync(file, 'utf8'));
const memory = new Memory();
for (const [base, size, hex] of t.memory) memory.map(base, new Uint8Array(size)).set(Buffer.from(hex, 'hex'));
const c = new Machine(entry, memory);
c.core._system._vectors = { _secure: { _val: t.vectors, _bound: 0 }, _nonsecure: { _val: t.vectors, _bound: 0 } };
c.start();
let n = 0, pc = 0;
for (; n < 3e6; n++) {
  pc = c.core._regs._pc._val;
  if (pc === t.finish) break;
  if (!c.step()) break;
  if (c.core._activity.name !== 'running') break;
}
if (pc !== t.finish) { console.log(`stopped after ${n} steps at 0x${pc.toString(16)}: ${c.stuck || c.core._activity.name}`); process.exit(1); }
let s = ''; for (let i = t.text, b; (b = memory.read(i, 1)); i++) s += String.fromCharCode(b);
process.stdout.write(s);
process.stderr.write(`${n} steps\n`);
