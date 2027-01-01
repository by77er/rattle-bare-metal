// SPDX-License-Identifier: Apache-2.0
// Runs the cases of dcp.py on the modelled chip, and prints the results.
//   node dcp.js IMAGE CASES SEED COUNT
"use strict";
const { Board, make } = require('./board.js');
const fs = require('fs');
const { F, T } = require('./machine.js');
const [, , image, cases, seed, count] = process.argv;
const b = new Board(+seed);
b.state = b.call(b.e._power_on, b.tree(fs.readFileSync(image), 0), b.tree(fs.readFileSync(cases), 0), b.e._blank);
const big = () => BigInt(b.random(2 ** 31)) * 2n ** 62n + BigInt(b.random(2 ** 31)) * 2n ** 31n + BigInt(b.random(2 ** 31));
const world = () => F(b.state)._world, sram = a => Number(F(F(F(F(b.e._read)(F(world())._sram))(a))(4)));
let i = 0;
for (; i < 8000 * count + 20000; i++) {
  b.move(b.random(8) ? make('run', 0, big()) : make('tick', 0, T));
  if (i % 400 === 0 && sram(0x20000000)) break;
}
const results = Array.from({ length: +count }, (_, k) => [sram(0x20000010 + 8 * k), sram(0x20000014 + 8 * k)]);
console.log(JSON.stringify({ end: sram(0x20000000), moves: i, interrupts: sram(0x20000004), state: b.describe(), results }));
