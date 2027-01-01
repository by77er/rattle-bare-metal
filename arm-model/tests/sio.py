#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the SIO's interpolators and TMDS encoder on the modelled chip with the values that the
datasheet prints for its examples, and then with a second description of them on random accesses.

    sio.py [SEED [ACCESSES]]
"""
import json, pathlib, random, struct, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
SIO, M = 0xd0000000, 2 ** 32 - 1
ACCUM, BASE, POP, PEEK, CTRL, ADD, BASE01 = 0x00, 0x08, 0x14, 0x20, 0x2c, 0x34, 0x3c


def signed(x, bits=32): x &= 2 ** bits - 1; return x - 2 ** bits if x >> bits - 1 else x


class Interp:
    def __init__(self, first): self.first, self.accum, self.base, self.ctrl = first, [0, 0], [0, 0, 0], [0, 0]

    def masked(self, n):
        c = self.ctrl[n]; x = self.accum[n ^ (c >> 16 & 1)]; s, low, high = c & 31, c >> 5 & 31, c >> 10 & 31
        x = (x | x << 32) >> s & M
        m = sum(1 << k for k in range(low, high + 1))
        v = x & m
        return v | M & -(1 << high) if c >> 15 & 1 and v >> high & 1 else v

    def results(self):
        raw = [self.masked(0), self.masked(1)]; lane = []
        for n in (0, 1):
            c = self.ctrl[n]
            lane.append(self.base[n] + (self.accum[n ^ (c >> 16 & 1)] if c >> 18 & 1 else raw[n]) & M)
        full = self.base[2] + raw[0] + raw[1]
        if self.ctrl[0] >> 21 & 1:
            part = raw[1] & 255; a, b = self.base[:2]
            if self.ctrl[1] >> 15 & 1: a, b = signed(a), signed(b)
            lane = [part, a + ((b - a) * part >> 8) & M]; full = self.base[2] + raw[0]
        if self.ctrl[0] >> 22 & 1:
            f = signed if self.ctrl[0] >> 15 & 1 else lambda x: x
            lane[0] = self.base[0] if f(raw[0]) < f(self.base[0]) else self.base[1] if f(raw[0]) > f(self.base[1]) else raw[0]
        return raw, lane, full & M

    def read(self, o):
        raw, lane, full = self.results(); k = o // 4
        if k < 5: return (self.accum + self.base)[k]
        if k in (5, 6, 7, 8, 9, 10):
            n = (k - 5) % 3; v = full if n == 2 else lane[n] | (self.ctrl[n] >> 19 & 3) << 28
            if k < 8: self.accum = [lane[n ^ (self.ctrl[n] >> 17 & 1)] for n in (0, 1)]
            return v
        if k in (11, 12):
            if k == 12: return self.ctrl[1]
            over = [((self.accum[n] | self.accum[n] << 32) >> (self.ctrl[n] & 31) & M) >> (self.ctrl[n] >> 10 & 31) + 1 != 0 for n in (0, 1)]
            return self.ctrl[0] | over[0] << 23 | over[1] << 24 | any(over) << 25
        return raw[k - 13]

    def write(self, o, v):
        k = o // 4
        if k < 2: self.accum[k] = v
        elif k < 5: self.base[k - 2] = v
        elif k == 11: self.ctrl[0] = v & (0x3fffff if self.first else 0x5fffff)
        elif k == 12: self.ctrl[1] = v & 0x1fffff
        elif k in (13, 14): self.accum[k - 13] = self.accum[k - 13] + v & M
        elif k == 15:
            blend = self.ctrl[0] >> 21 & 1
            for n in (0, 1):
                h = v >> 16 * n & 0xffff
                self.base[n] = signed(h, 16) & M if self.ctrl[1 if blend else n] >> 15 & 1 else h


class Tmds:
    """After the flow chart of the DVI specification, 1.0, with lists of bits."""
    def __init__(self): self.ctrl, self.data, self.count = 0, 0, [0, 0, 0]

    def encode(self, lane, x):
        d = [x >> k & 1 for k in range(8)]; q = [d[0]]
        other = sum(d) > 4 or sum(d) == 4 and not d[0]
        for k in range(1, 8): q.append(1 - (q[-1] ^ d[k]) if other else q[-1] ^ d[k])
        q.append(0 if other else 1)
        n1 = sum(q[:8]); n0 = 8 - n1; c = self.count[lane]
        if c == 0 or n1 == n0:
            out = [b if q[8] else 1 - b for b in q[:8]] + [q[8], 1 - q[8]]
            c += n1 - n0 if q[8] else n0 - n1
        elif c > 0 and n1 > n0 or c < 0 and n0 > n1:
            out = [1 - b for b in q[:8]] + [q[8], 1]; c += 2 * q[8] + n0 - n1
        else:
            out = q[:8] + [q[8], 0]; c += n1 - n0 - 2 * (1 - q[8])
        self.count[lane] = c; word = sum(b << k for k, b in enumerate(out))
        # The way back gives the colour again, and the count is that of the ones sent.
        p = [b ^ out[9] for b in out[:8]]; r = p[0] | sum((p[k] ^ p[k - 1] ^ (1 - out[8])) << k for k in range(1, 8))
        assert r == x and abs(c) <= 10
        return word

    def colour(self, lane, data):
        h = data & 0xffff; t = self.ctrl >> 4 * lane & 15; n = (self.ctrl >> 12 + 3 * lane & 7) + 1
        return ((h | h << 16) >> t & 255) & ~(2 ** (8 - n) - 1)

    def read(self, k):
        if k == 0: return self.ctrl
        shift = [0, 1, 2, 4, 8, 16][self.ctrl >> 24 & 7]; fixed = self.ctrl >> 27 & 1; double = k >= 4
        if double:
            n = (k - 4) // 2
            v = self.encode(n, self.colour(n, self.data)) | self.encode(n, self.colour(n, self.data if fixed else self.data >> shift)) << 10
        else:
            s = [self.encode(n, self.colour(n, self.data)) for n in range(3)]
            v = sum((s[n] >> 2 * j & 3) << 6 * j + 2 * n for j in range(5) for n in range(3)) if self.ctrl >> 23 & 1 else s[0] | s[1] << 10 | s[2] << 20
        if k & 1: shift *= 2 if double and not fixed else 1; self.data = self.data if shift == 32 else self.data >> shift
        return v

    def write(self, k, v):
        if k == 0:
            self.ctrl = v & 0x0f9fffff
            if v >> 28 & 1: self.count = [0, 0, 0]
        if k == 1: self.data = v


def config(shift=0, low=0, high=31, sign=0, cross_in=0, cross_out=0, raw=0, blend=0, clamp=0):
    return shift | low << 5 | high << 10 | sign << 15 | cross_in << 16 | cross_out << 17 | raw << 18 | blend << 21 | clamp << 22


def printed():
    """The datasheet's examples: accesses, and the values printed with them."""
    steps, want = [], []
    def w(o, v, unit=0): steps.append((SIO + 0x80 + 0x40 * unit + o | 1, v & M)); want.append(None)
    def r(o, v, unit=0): steps.append((SIO + 0x80 + 0x40 * unit + o, 0)); want.append(v & M)
    w(CTRL, config()); w(ACCUM, 0); w(BASE, 9)
    for k in range(1, 11): r(POP, 9 * k)
    w(ACCUM, 0x1234abcd)
    for sign, row in (0, (0xd, 0xc0, 0xb00, 0xa000, 0x40000, 0x300000, 0x2000000, 0x10000000)), \
                     (1, (0xfffffffd, 0xffffffc0, 0xfffffb00, 0xffffa000, 0x40000, 0x300000, 0x2000000, 0x10000000)):
        for k, v in enumerate(row): w(CTRL, config(low=4 * k, high=4 * k + 3, sign=sign)); r(ADD, v)
    w(CTRL, config(cross_out=1)); w(CTRL + 4, config(cross_out=1)); w(ACCUM, 123); w(ACCUM + 4, 456); w(BASE, 1); w(BASE + 4, 0)
    for a, b in (124, 456), (457, 124), (125, 457), (458, 125), (126, 458), (459, 126), (127, 459), (460, 127), (128, 460), (461, 128): r(PEEK, a); r(POP + 4, b)
    w(CTRL, config(blend=1)); w(CTRL + 4, config()); w(BASE, 500); w(BASE + 4, 1000)
    for k, v in enumerate((500, 582, 666, 748, 832, 914, 998)): w(ACCUM + 4, 255 * k // 6); r(PEEK + 4, v)
    w(BASE, -1000); w(BASE + 4, 1000)
    for sign, row in (1, (-1000, -672, -336, -8, 328, 656, 992)), (0, (0xfffffc18, 0xd5fffd60, 0xaafffeb0, 0x80fffff8, 0x56000148, 0x2c000290, 0x010003e0)):
        w(CTRL + 4, config(sign=sign))
        for k, v in enumerate(row): w(ACCUM + 4, 255 * k // 6); r(PEEK + 4, v)
    w(CTRL + 4, config()); w(ACCUM + 4, 128)
    w(BASE01, 0x30005000); r(PEEK + 4, 0x4000); w(BASE01, 0xe000f000); r(PEEK + 4, 0xe800)
    w(CTRL + 4, config(sign=1)); w(BASE01, 0xe000f000); r(PEEK + 4, 0xffffe800)
    w(CTRL, config(shift=2, high=29, sign=1, clamp=1), 1); w(BASE, 0, 1); w(BASE + 4, 255, 1)
    for x, v in zip(range(-1024, 1025, 256), (0, 0, 0, 0, 0, 64, 128, 192, 255)): w(ACCUM, x, 1); r(PEEK, v, 1)
    w(CTRL, config(shift=11, low=1, high=20, blend=1)); w(CTRL + 4, config(shift=4, sign=1, cross_in=1)); w(ACCUM, 0); w(BASE + 8, 0x100)
    samples = (0, 10, -20, -1000, 500)
    for k, v in enumerate((0, 2, 5, 7, 10, 2, -5, -13, -20, -265, -510, -755, -1000, -625, -250, 125)):
        r(PEEK + 8, 0x100 + 2 * (k // 4)); w(BASE, samples[k // 4]); w(BASE + 4, samples[k // 4 + 1]); r(PEEK + 4, v); w(ADD, 1024)
    w(CTRL, config(raw=1, shift=16, high=1)); w(CTRL + 4, config(raw=1, shift=14, low=2, high=3)); w(BASE + 8, 0x100)
    w(ACCUM, 0); w(ACCUM + 4, 0); w(BASE, 32768); w(BASE + 4, 21845)
    for v in (0x00, 0x00, 0x01, 0x01, 0x12, 0x12, 0x13, 0x23, 0x20, 0x20, 0x31, 0x31): r(POP + 8, 0x100 + (v & 3) + (v >> 4) * 4)
    return steps, want


def chance(rnd, count):
    """Random accesses, and what the second description gives for them."""
    interps, tmds = [Interp(True), Interp(False)], Tmds()
    steps, want = [], []
    word = lambda: rnd.choice([rnd.getrandbits(32), rnd.getrandbits(8), M & -rnd.getrandbits(10), 2 ** 31, 2 ** 31 - 1, M, 0])
    # Writes at odd moments leave all else alone, and everything has a value first.
    while len(steps) < count:
        if rnd.random() < .3:
            k = rnd.choice([0, 1, 1, 2, 3, 3, 3, 4, 5, 6, 7, 8, 9]); at = SIO + 0x1c0 + 4 * k
            if k < 2 and rnd.random() < .8:
                v = word() if k else rnd.getrandbits(24) | rnd.randrange(6) << 24 | (rnd.random() < .2) << 27 | (rnd.random() < .1) << 28
                steps.append((at | 1, v)); want.append(None); tmds.write(k, v)
            elif k != 1: steps.append((at, 0)); want.append(tmds.read(k))
            continue
        n = rnd.randrange(2); u = interps[n]; o = 4 * rnd.randrange(16); at = SIO + 0x80 + 0x40 * n + o
        if rnd.random() < .5:
            v = word()
            if o in (CTRL, CTRL + 4):
                low = rnd.choice([0, rnd.randrange(32)]); v = v & ~0x7fe0 | low << 5 | rnd.choice([31, rnd.randrange(low, 32)]) << 10
            if o in (ADD, ADD + 4): v &= 2 ** 24 - 1
            steps.append((at | 1, v)); want.append(None); u.write(o, v)
        elif o != BASE01 and not (o == CTRL and (u.ctrl[0] | u.ctrl[1]) >> 16 & 1):
            steps.append((at, 0)); want.append(u.read(o))
    return steps, want


def others():
    """Who may use which, and the registers of the timer."""
    steps, want = [], []
    def w(a, v, bad=False): steps.append((a | 1, v)); want.append(0xdeadbeef if bad else None)
    def r(a, v): steps.append((a, 0)); want.append(v)
    bad, other = 0xdeadbeef, SIO + 0x20000
    for a, bit in (0x80, 0), (0xc0, 1), (0x1c0, 5):
        w(SIO + a, 7); r(other + a, bad); w(other + a, 1, True); w(SIO + 0x190, 1 << bit); r(SIO + 0x190, 1 << bit)
        r(SIO + a, bad); r(other + a, 7); w(SIO + 0x190, 0); r(SIO + a, 7)
    r(SIO + 0x1a4, 13); w(SIO + 0x1a4, 0); r(SIO + 0x1b0, 0); r(SIO + 0x1b4, 0); r(SIO + 0x1b8, M); r(SIO + 0x1bc, M)
    w(SIO + 0x1b4, 5); w(SIO + 0x1b0, 6); w(SIO + 0x1bc, 7); w(SIO + 0x1b8, 8)
    r(SIO + 0x1b0, 6); r(SIO + 0x1b4, 5); r(SIO + 0x1b8, 8); r(SIO + 0x1bc, 7)
    w(SIO + 0x1a0, 3); r(SIO + 0x1a0, 0x303); w(SIO + 0x1a0, 0x100); r(SIO + 0x1a0, 0x202); w(SIO + 0x1a0, 0x201); r(SIO + 0x1a0, 0x101)
    w(SIO + 0x1b4, 0); w(SIO + 0x1b0, 0); w(SIO + 0x1bc, 0); w(SIO + 0x1b8, 20); r(0xe000e200, 0)
    w(SIO + 0x1a4, 3)  # interrupt 29 comes after 20 cycles
    for _ in range(30): w(SIO + 0x1a0, 0)
    w(SIO + 0x1a4, 0); r(0xe000e200, 1 << 29); w(SIO + 0x1b8, M); w(0xe000e280, 1 << 29); r(0xe000e200, 0)
    return steps, want


def main():
    seed, count = (int(x) for x in (sys.argv[1:] + ['1', '8000'][len(sys.argv) - 1:])[:2])
    sets = [printed(), others()] + [chance(random.Random(seed * 100 + k), count // 4) for k in range(4)]
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d)
        subprocess.run(['arm-none-eabi-gcc', '-mcpu=cortex-m33+nofp', '-nostdlib', '-T', HERE / 'programs/rom.ld', HERE / 'programs/sio.S', '-o', out / 'sio.elf'], check=True)
        subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', out / 'sio.elf', out / 'sio.bin'], check=True)
        runs = []
        for k, (steps, want) in enumerate(sets):
            f = out / f'steps{k}'; f.write_bytes(struct.pack('<I', len(steps)) + b''.join(struct.pack('<II', *s) for s in steps))
            runs.append(subprocess.Popen(['node', '--stack-size=8000', HERE / 'sio.js', out / 'sio.bin', f, str(len(steps))], stdout=subprocess.PIPE, text=True))
        bad = total = 0
        for (steps, want), r in zip(sets, runs):
            got = json.loads(r.communicate()[0]); first = True
            if got['end'] != 1: print('ended', got['end'], got['state']); bad += 1
            for k, ((a, v), x, y) in enumerate(zip(steps, want, got['results'])):
                total += x is not None
                if y != (x or 0):
                    bad += 1
                    if first: print(f'access {k} at {a:x} ({v:x}): {y:x}, not {x or 0:x}'); first = False
    print(f'{total} values, {bad} different')
    sys.exit(bad > 0)


if __name__ == '__main__': main()
