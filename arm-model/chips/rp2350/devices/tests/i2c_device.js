// SPDX-License-Identifier: Apache-2.0
// A device on the bus that knows only the two lines. It answers to the addresses in `own`, and tells what it heard.
"use strict";
const assert = require('assert');
module.exports = class Device {
  constructor(random, own, { back = [], accepts = 99, stretch = false, wide = false } = {}) { Object.assign(this, { random, own, back: back.slice(), accepts, stretch, wide, heard: [], out: 3, k: -1, hold: 0 }); this.was = 3; }
  sees(l) { // the levels; `out` is what it lets through
    const w = this.was, c = l & 1, d = l >> 1; this.was = l;
    if (this.hold && --this.hold === 0) this.out |= 1;
    if (c && w & 1) { if (d < w >> 1) { this.heard.push('S'); this.k = 0; this.v = 0; this.first = true; this.out = 3; } else if (d > w >> 1) { this.heard.push('P'); this.k = -1; } return; }
    if (this.k < 0) return;
    if (c) { if (this.k < 8) this.v = this.v * 2 + d; else { this.ok = !d; if (!this.gives || this.first) assert(!d === !!this.mine); this.heard.push((this.gives && !this.first ? '<' : '') + this.v.toString(16) + (d ? '-' : '')); } this.k++; }
    else if (w & 1) {
      this.out |= 2; if (this.stretch && this.random(3) === 0) { this.out &= 2; this.hold = 1 + this.random(40); }
      const data = this.gives && !this.first;
      if (this.k === 9) {
        if (this.first) { this.gives = this.mine && this.v & 1; if (!this.mine) { this.k = -1; return; } this.first = false; } else if (this.gives ? !this.ok : !this.mine) { this.k = -1; return; }
        this.k = 0; this.v = 0; if (this.gives) this.byte = this.back.length ? this.back.shift() : 0xff;
      }
      if (this.k === 8) { this.mine = this.first ? this.own.includes(this.v) : this.accepts-- > 0; if (!(data) && this.mine) this.out &= 1; }
      else if (this.gives && !this.first) { if (!(this.byte >> 7 - this.k & 1)) this.out &= 1; }
    }
  }
};
