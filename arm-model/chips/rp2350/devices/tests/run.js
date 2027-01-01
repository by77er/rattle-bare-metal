// SPDX-License-Identifier: Apache-2.0
// Runs an image from flash on processor 0 of the modelled chip, while its devices move in an order
// that a seed picks, and listens to GPIO 0 and GPIO 25 from outside.
//   node run.js IMAGE.bin SEED CHARACTERS SWITCHES [ADDRESS=VALUE]
// With BY_CYCLE=1 each bit lasts for 16 cycles of clk_sys, in place of 16 steps of UART 0, and the run
// also tells for how many cycles GPIO 25 stayed at each level.
"use strict";
const m = require('../out/board.js'), F = m.F, fs = require('fs');
const seen = new WeakSet();
// Finish what is new in a value, so that no old state stays alive.
function finish(x) {
  x = F(x);
  if (x === null || typeof x !== 'object') return x;
  const todo = [x];
  while (todo.length) {
    const y = todo.pop(); if (seen.has(y)) continue; seen.add(y);
    for (const k of y.n !== undefined && y.name !== undefined ? Array.from({ length: y.n }, (_, i) => 'a' + i) : Object.keys(y)) {
      let v = y[k]; if (typeof v !== 'object' || v === null) continue;
      v = F(v); y[k] = v; if (v !== null && typeof v === 'object' && !seen.has(v)) todo.push(v);
    }
  }
  return x;
}
const call = (f, ...a) => { let g = F(f); for (const x of a) g = F(g(x)); return finish(g); };
const list = l => { const out = []; l = F(l); while (l.n === 2) { out.push(F(l.a0)); l = F(l.a1); } return out; };
const [, , image, seed, characters, switches, patch] = process.argv;
const e = F(m.G['DeviceTests.Board.chip']()), bytes = Buffer.from(fs.readFileSync(image));
if (patch) { const [a, v] = patch.split('=').map(Number); bytes.writeUInt32LE(v, a); }
let n = +seed >>> 0 || 1;
const random = k => { n ^= n << 13; n ^= n >>> 17; n ^= n << 5; return (n >>> 0) % k; };
let t = e._blank;
for (let i = 0; i < bytes.length; i += 4) t = call(e._load, t, i, bytes.readUInt32LE(i));
let s = call(e._start_at, 0x10000000, e._blank, t, e._blank);
const world = () => F(F(s)._world), devices = () => F(world()._devices);
const event = (k, a = 0) => call(e._advance, k + 16 * a);
const move = c => { s = call(e._move, c, s); };
const shows = k => call(e._shows, world(), k);
// The ear. Once the line is high for the first time, it wants each bit to hold for 16 steps, and a 1
// at the end.
let heard = '', at = -2, bits = [], garbled = false, lit = null, times = [], moves = 0;
const listen = v => {
  if (at === -2) { if (v === 1) at = -1; return; }
  if (at === -1) { if (v === 1) return; at = 0; bits = []; }
  if (at % 16 === 0) bits.push(v); else if (bits[bits.length - 1] !== v) garbled = true;
  if (++at === 160) { at = -1; if (bits[0] !== 0 || bits[9] !== 1) garbled = true; heard += String.fromCharCode(bits.slice(1, 9).reduce((a, b, i) => a + b * 2 ** i, 0)); }
};
const lengths = [], stays = v => { if (v !== level) { lengths.push(0); level = v; } lengths[lengths.length - 1]++; }; let level = null;
const by_cycle = process.env.BY_CYCLE === '1';
// What the DMA does takes time to work out, so only those who use it ask for it with DMA=1.
const with_dma = process.env.DMA === '1' ? 20 : 0;
const weights = [[30, () => move(call(e._run, 0, random(65536)))], [20, () => move(event(0))], [20, () => move(event(1))], [by_cycle ? 40 : random(6), () => { move(event(2)); if (by_cycle) { listen(shows(0)); stays(shows(25)); } }],
  [20, () => { const d = devices(), ready = F(F(F(d._uart0)._control)) % 2 === 1; move(event(3, 2 * random(2))); if (ready && !by_cycle) listen(shows(0)); }],
  [4, () => move(event(4, random(29)))], [1, () => move(event(5))], [1, () => move(event(6))], [1, () => move(event(7, random(4)))], [1, () => move(event(8, random(2)))],
  [1, () => move(event(9, random(8)))], [1, () => move(event(10, random(8) + 8 * random(600)))], [1, () => move(event(11, random(2)))], [1, () => move(event(12, random(1024)))], [1, () => move(event(13, random(2 ** 30)))],
  [with_dma, () => move(event(14, random(128)))], [with_dma, () => move(call(e._transfer, random(4)))]];
const total = weights.reduce((a, w) => a + w[0], 0);
const running = () => F(list(F(s)._processors)[0]._running).name;
while (moves < (+process.env.MOVES || 5e6) && (heard.length < +characters || times.length < +switches)) {
  let k = random(total), i = 0; while (k >= weights[i][0]) k -= weights[i++][0];
  weights[i][1](); moves++;
  const now = shows(25); if (lit !== null && now !== lit) times.push(Number(F(F(devices()._timer0)._time))); lit = now;
  if (running() === 'stopped' || F(F(F(list(F(s)._processors)[0]._running).a0)?._activity)?.name === 'locked_up') break;
}
if (process.env.SHOW) {
  const show = (v, d) => { v = F(v); if (typeof v !== 'object' || v === null) return String(v); if (d === 0) return '…';
    if (v.name !== undefined && v.n !== undefined) return v.name + '(' + Array.from({ length: v.n }, (_, i) => show(v['a' + i], d - 1)) + ')';
    return '{' + Object.keys(v).map(k => k.slice(1) + '=' + show(v[k], d - 1)).join(' ') + '}'; };
  const d = devices(); for (const k of Object.keys(d)) if (k !== '_pins') console.error(k, show(d[k], 4));
  console.error(show(list(F(s)._processors)[0], +process.env.SHOW));
}
console.log(JSON.stringify({ seed: +seed, moves, heard, garbled, times, led: lit, ...(by_cycle && { lengths: lengths.slice(0, -1) }), running: running() }));
