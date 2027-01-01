// SPDX-License-Identifier: Apache-2.0
// What the tests share: how to call a part of the model that `build.sh` has compiled.
"use strict";
module.exports = (name, entry) => {
  const m = require(`../out/${name}.js`), F = m.F, seen = new WeakSet();
  const finish = x => { // Finish what is new in a value, so that no old state stays alive.
    x = F(x); if (x === null || typeof x !== 'object') return x;
    const todo = [x];
    while (todo.length) {
      const y = todo.pop(); if (seen.has(y)) continue; seen.add(y);
      for (const k of y.n !== undefined && y.name !== undefined ? Array.from({ length: y.n }, (_, i) => 'a' + i) : Object.keys(y)) {
        let v = y[k]; if (typeof v !== 'object' || v === null) continue;
        v = F(v); y[k] = v; if (v !== null && typeof v === 'object' && !seen.has(v)) todo.push(v);
      }
    }
    return x;
  };
  const call = (f, ...a) => { let g = F(f); for (const x of a) g = F(g(x)); return finish(g); };
  const pair = r => { const k = Object.keys(r); return [Number(F(r[k[0]])), F(r[k[1]])]; };
  return { F, finish, call, pair, e: F(m.G[entry]()), STOP: 2 ** 32 };
};
// Runs every case with every seed.
module.exports.run = (cases, board, seeds) => {
  let bad = 0; const names = Object.keys(cases);
  for (const name of names) {
    try { for (let s = 1; s <= seeds; s++) cases[name](board(s)); console.log('ok   ' + name); }
    catch (x) { bad++; console.log('BAD  ' + name + '\n' + x.stack.split('\n').slice(0, 9).join('\n')); }
  }
  console.log(names.length - bad + ' of ' + names.length + ' pass'); process.exit(bad ? 1 : 0);
};
