// SPDX-License-Identifier: Apache-2.0
// Runs the accesses of sio.py on the modelled chip, and prints what they gave.
//   node sio.js IMAGE ACCESSES COUNT
"use strict";
const { Board, make } = require('./board.js');
const fs = require('fs');
const { F } = require('./machine.js');
const [, , image, accesses, count] = process.argv;
const b = new Board(1);
b.state = b.call(b.e._power_on, b.tree(fs.readFileSync(image), 0), b.tree(fs.readFileSync(accesses), 0), b.e._blank);
const sram = a => Number(F(F(F(F(b.e._read)(F(F(b.state)._world)._sram))(a))(4)));
let i = 0;
for (; i < 60 * count + 200; i++) {
  b.move(i % 8 ? make('run', 0, b.random(65536)) : make('advance', 0));  // a cycle of the system's clock
  if (i % 100 === 0 && sram(0x20000000)) break;
}
const results = Array.from({ length: +count }, (_, k) => sram(0x20000010 + 4 * k));
console.log(JSON.stringify({ end: sram(0x20000000), state: b.describe(), results }));
