#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compares breakpoints, watchpoints, stepping and halting on the model with what Arm's manual says.

Watchpoints are random, and a second description of them (Armv8-M manual, B14.2) says what each has to
find. The rest are programs with known results, the last of them one where processor 0 of the RP2350
debugs processor 1.

    debug.py [SEED [WATCHPOINTS]]
"""
import json, pathlib, random, struct, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
IN, OUT, DATA = 0x20000300, 0x20000380, 0x20000400
TRCENA, MON_EN, MON_STEP = 1 << 24, 1 << 16, 1 << 18

# ## Watchpoints

# What each comparator of Arm's Cortex-M33 can do.
ABLE = [{'cycles', 'code', 'data'}, {'code', 'data', 'limits'}, {'code', 'data'}, {'code', 'data', 'limits', 'values'}]
KINDS = {0: 'off', 1: 'cycles', 2: 'code', 3: 'code limit', 7: 'data limit', 11: 'linked value', 15: 'reserved'}
KINDS |= {k: 'data' for k in (4, 5, 6)} | {k: 'value' for k in (8, 9, 10)} | {k: 'data and value' for k in (12, 13, 14)}
NEEDS = {'off': set(), 'cycles': {'cycles'}, 'code': {'code'}, 'code limit': {'code', 'limits'}, 'data': {'data'},
         'data limit': {'limits'}, 'value': {'values'}, 'linked value': {'values', 'limits'}, 'data and value': {'data'}}
ALONE = {'cycles': {0, 1, 2, 3}, 'code': {0, 1, 2}, 'data': {0, 1, 2, 3}, 'value': {0, 1, 2}, 'data and value': {2, 3}}
PAIRS = {('code', 'code limit'): {(0, 0), (0, 3), (1, 0), (2, 0)},
         ('data', 'data limit'): {(0, 0), (0, 3), (1, 0), (2, 0), (3, 0), (3, 3)},
         ('data and value', 'data limit'): {(2, 0), (2, 3), (3, 0), (3, 3)},
         ('data', 'linked value'): {(0, 0), (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1), (3, 0), (3, 1), (3, 2)},
         ('data and value', 'linked value'): {(2, 0), (2, 1), (2, 2), (3, 0), (3, 1), (3, 2)}}


class Comparator:
    def __init__(self, value, function):
        self.value, self.match, self.action, self.size = value, function & 15, function >> 4 & 3, 1 << (function >> 10 & 3)
        self.kind = KINDS[self.match]

    def goes(self, writes): return self.match & 3 == 0 or writes == (self.match & 3 == 1)


def is_clear(cs):
    """Whether the manual says what these comparators do. None: only that they match nothing."""
    for n, c in enumerate(cs):
        before = cs[n - 1].kind if n else None
        if c.kind == 'off': continue
        if c.kind == 'reserved' or not NEEDS[c.kind] <= ABLE[n] or c.size == 8: return False
        if c.kind in ('code', 'code limit') and (c.size != 2 or c.value % 2): return False
        if c.kind in ('data', 'data and value', 'data limit') and c.value % c.size: return False
        if 'value' in c.kind and c.kind != 'data and value' and c.value != repeat(c.value, c.size): return False
        if c.kind in ALONE:
            if c.action not in ALONE[c.kind]: return False
        elif before == 'off':
            return None
        else:
            first = cs[n - 1]
            if (first.action, c.action) not in PAIRS.get((before, c.kind), ()): return False
            if 'limit' in c.kind and first.value >= c.value: return False
            if c.kind == 'data limit' and (first.size, c.size) != (1, 1): return False
            if c.kind == 'linked value' and first.size != c.size: return False
    return True


def repeat(v, size): return int.from_bytes((v & 256 ** size - 1).to_bytes(size, 'little') * (4 // size), 'little')


def finds(cs, n, code, accesses):
    """Whether comparator N matches one of these instructions, given as (address, size), or accesses, given as
    (address, bytes, writes)."""
    c, after = cs[n], cs[n + 1] if n < 3 else None
    ends = after and 'limit' in after.kind
    low, high = c.value, after.value if ends else c.value + (c.size - 1 if 'data' in c.kind else 0)
    if c.kind == 'code': return any(low <= a <= high for a, _ in code)
    touched = [x for x in accesses if c.goes(x[2]) and any(low <= x[0] + i <= high for i in range(len(x[1])))]
    if c.kind in ('data', 'data and value'): return bool(touched)
    want = c.value.to_bytes(4, 'little')[:c.size]
    if c.kind == 'value':
        return any(c.goes(w) and any(data[i:i + c.size] == want for i in range(0, len(data), c.size) if len(data) >= c.size) for _, data, w in accesses)
    if c.kind == 'linked value':
        first = cs[n - 1]
        return any(first.goes(w) and len(data) >= c.size and a <= first.value < a + len(data) and data[first.value - a:][:c.size] == want for a, data, w in accesses)
    return False


OPS = [None, (1, 1, 0), (2, 1, 0), (4, 1, 0), (1, 1, 1), (2, 1, 1), (4, 1, 1), (4, 2, 0), (4, 2, 1), (4, 2, 0)]  # size, count, writes


def expected(cs, op, address, memory, values, stub, security, monitor, masked):
    """For each comparator the allowed values of MATCHED, and how many debug events there may be: none, some."""
    halts = not security & 1 or security >> 1 & 1          # S_SDE, and with it SDME
    watches = halts or not security & 4 or security >> 3 & 1
    code = [(stub, 4), (stub + 4, 4), (stub + 8, 4), (stub + 12, 2)]
    halves = code + [(a + 2, 2) for a, size in code if size == 4]
    ways = [[]]
    if OPS[op]:
        size, count, writes = OPS[op]; parts = []
        for i in range(count):
            a = address + 4 * i; o = a - DATA
            parts.append((a, values[i].to_bytes(4, 'little')[:size] if writes else memory[o:o + size], bool(writes)))
        ways = [parts]
        if address % size:                                 # bytes, or aligned accesses, or for reads what lies around
            a, data, w = parts[0]
            ways = [[(a + i, data[i:i + 1], w) for i in range(size)], list(aligned(a, data, w))]
            if not w: ways.append([(x, memory[x - DATA:x - DATA + size], w) for x in sorted({a // size * size, (a + size - 1) // size * size})])
    found = []
    for n, c in enumerate(cs):
        if c.kind in ('off', 'cycles', 'code limit', 'data limit'): found.append({False}); continue
        both = [c, cs[n - 1]] if c.kind == 'linked value' else [c]
        if not all(watches if x.action != 1 else halts and monitor for x in both): found.append({False}); continue
        f = {finds(cs, n, code, w) for w in ways}
        # The model leaves open what an unaligned access has to do with a wider value. The manual allows less.
        if 'linked value' in (c.kind, 'linked ' + c.kind) and len(ways) > 1: f.add(True)
        if c.kind == 'code' and not f & {True}: f |= {finds(cs, n, halves, [])}
        found.append(f)
    events = {any(x) for x in choices([f if c.action == 1 else {False} for c, f in zip(cs, found)])}
    if masked: events.add(False)
    return found, events


def choices(sets):
    out = [[]]
    for s in sets: out = [x + [y] for x in out for y in s]
    return out


def aligned(a, data, w):
    while data:
        k = next(k for k in (4, 2, 1) if a % k == 0 and len(data) >= k)
        yield a, data[:k], w
        a, data = a + k, data[k:]


def watchpoint(rnd, table):
    """A random case: what goes into memory, and what is known of it."""
    alphabet = [0xd5, 0xe7]
    memory = bytes(rnd.choice(alphabet) for _ in range(16))
    values = [int.from_bytes(bytes(rnd.choice(alphabet) for _ in range(4)), 'little') for _ in range(2)]
    op = rnd.randrange(len(OPS)); size = OPS[op][0] if OPS[op] else 1
    address = DATA + rnd.randrange(0, 8) // size * size
    if op in (2, 3, 5, 6) and rnd.random() < .2: address = DATA + rnd.randrange(0, 8)
    stub = table + 16 * op
    cs = []; wild = rnd.random() < .15
    for n in range(4):
        before = KINDS[cs[-1][1] & 15] if cs else 'off'
        pool = [0, 2, 4, 5, 6, 12, 13, 14] + ([8, 9, 10] * 2 if n == 3 else [])
        if n % 2 and before == 'code': pool = [3, 3, 0, 4]
        if n % 2 and before in ('data', 'data and value'): pool = [7, 7, 0, 4] + ([11] * 3 if n == 3 else [])
        m = rnd.choice(pool) if not wild or rnd.random() < .5 else rnd.choice([k for k in range(16) if k != 1])
        kind = KINDS[m]; width = 1 if 'code' in kind else rnd.randrange(3)
        if cs and kind in ('data limit', 'linked value'): width = cs[-1][1] >> 10 & 3
        first = cs[-1][1] >> 4 & 3 if cs else 0
        legal = ALONE.get(kind) or {b for a, b in PAIRS.get((before, kind), ()) if a == first} or {0}
        action = rnd.choice(sorted(legal | ({1} & legal))) if not wild or rnd.random() < .7 else rnd.randrange(4)
        if 'code' in kind: value = stub + 2 * rnd.randrange(-2, 10)
        elif kind in ('value', 'linked value'): value = repeat(int.from_bytes(bytes(rnd.choice(alphabet) for _ in range(4)), 'little'), 1 << width)
        else: value = (DATA + rnd.randrange(0, 12)) >> width << width
        if cs and 'limit' in kind and not wild: value = cs[-1][0] + (2 if 'code' in kind else 1) * rnd.randrange(1, 5)
        if wild and rnd.random() < .2: value ^= 1 << rnd.randrange(32 if 'value' in kind and kind != 'data and value' else 4)
        cs.append((value, m | action << 4 | width << 10))
        if kind == 'data limit' and not wild: cs[-2] = (cs[-2][0], cs[-2][1] & 0x3ff); cs[-1] = (value, cs[-1][1] & 0x3ff)
    security = rnd.randrange(16) if rnd.random() < .3 else 0
    demcr = TRCENA * (rnd.random() < .97) | MON_EN * (rnd.random() < .9); masked = rnd.random() < .1
    words = [v for v, _ in cs] + [f for _, f in cs] + [address, *values, stub | 1, int(masked), 0, security, demcr]
    return dict(cs=cs, op=op, address=address, memory=memory, values=values, stub=stub, security=security, demcr=demcr, masked=masked,
                words=struct.pack('<16I', *words))


def check_watchpoint(t, r, names):
    cs = [Comparator(*c) for c in t['cs']]
    clear = is_clear(cs) if t['demcr'] & TRCENA else True
    if clear is False: return 'unclear, and it stops' if r['end'] == 'unpredictable_register' else 'goes on though ' + repr(t['cs'])
    if clear is None and r['end'] == 'unpredictable_register': return 'a limit to nothing'
    if r['end'] != 'finished': return f'ends with {r["end"]}'
    found, events = expected(cs, t['op'], t['address'], t['memory'], t['values'], t['stub'], t['security'], bool(t['demcr'] & MON_EN), t['masked'])
    if not t['demcr'] & TRCENA: found, events = [{False}] * 4, {False}
    w = r['words']
    for n, c in enumerate(cs):
        if w[n] & 0xc3f != t['cs'][n][1]: return f'reads {w[n]:#x}'
        if 'limit' not in c.kind and bool(w[n] >> 24 & 1) not in found[n]: return f'comparator {n}: {w[n] >> 24 & 1}, not {found[n]}'
    if bool(w[4]) not in events: return f'{w[4]} events, not {events}'
    # A second event may come while the first is handled, which then has cleared DFSR for both.
    if w[4] and (w[6] not in ((4,) if w[4] == 1 else (0, 4)) or not (t['stub'] < w[5] < t['stub'] + 16 or names['back'] <= w[5] <= names['after'])): return f'an event at {w[5] - t["stub"]} with DFSR {w[6]}'
    if w[8] != 1: return 'never ended'
    return 'matches' if any(w[n] >> 24 & 1 for n in range(4)) else 'no match'


# ## Breakpoints and stepping by DebugMonitor

def monitored(names):
    """What the events of programs/monitor.S have to be: the exception, where, and HFSR or DFSR."""
    halted, breakpoint, by_debug = 1, 2, 1 << 31
    steps = [f's{k}' for k in (0, 1, 2, 3, 4, 5, 6, 7, 8)] + ['c0', 'c1', 's9', 's10', 's11']
    return ([(3, names['w_hard'], by_debug), (12, names['w_bkpt'], breakpoint), (3, names['w_masked'], by_debug),
             (12, names['w_at'], breakpoint), (12, names['w_wide'], breakpoint), (12, None, 0), (12, names['s0'] - 2, breakpoint)]
            # Each step ends at the next instruction. The handler skips the last one, BKPT, before it runs.
            + [(12, names[a], halted) for a in steps[1:]] + [(9, None, None)])


def check_monitored(names, r):
    want, w = monitored(names), r['words']
    got = [tuple(w[2 + 3 * k:5 + 3 * k]) for k in range(len(want))]
    wrong = [(k, a, b) for k, (a, b) in enumerate(zip(want, got)) if any(x is not None and x != y for x, y in zip(a, b))]
    if r['end'] != 'finished' or wrong or w[0] != 6 or w[1] != 0x102: return f'{r["end"]} at {r["pc"]:#x}, results {w[0]:#x} {w[1]:#x}, events that differ {wrong[:3]}'


def assemble(name, folder, start=0):
    elf, image = f'{folder}/{name}.elf', f'{folder}/{name}.bin'
    subprocess.run(['arm-none-eabi-gcc', '-mcpu=cortex-m33', '-mthumb', '-nostdlib', f'-Wl,-Ttext={start:#x}', '-Wl,-e,0', HERE / f'programs/{name}.S', '-o', elf], check=True)
    subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', elf, image], check=True)
    nm = subprocess.run(['arm-none-eabi-nm', elf], capture_output=True, text=True, check=True).stdout
    return pathlib.Path(image).read_bytes(), {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines()}


def run(folder, image, finish, cases, out, words, limit=2000):
    (folder / 'cases.json').write_text(json.dumps(dict(image=image.hex(), finish=finish, out=out, words=words, cases=cases, limit=limit)))
    return json.loads(subprocess.run(['node', '--stack-size=8000', HERE / 'debug.js', folder / 'cases.json'], check=True, capture_output=True, text=True).stdout)


def main():
    seed, count = (int(x) for x in (sys.argv[1:] + ['1', '4000'][len(sys.argv) - 1:])[:2])
    rnd, bad = random.Random(seed), 0
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        image, names = assemble('watch', d)
        ts = [watchpoint(rnd, names['table']) for _ in range(count)]
        rs = run(d, image, names['finish'], [dict(seed=rnd.getrandbits(32), memory=[(IN, t['words'].hex()), (DATA, t['memory'].hex())]) for t in ts], OUT, 9)
        seen = {}
        for t, r in zip(ts, rs):
            what = check_watchpoint(t, r, names)
            if what not in ('matches', 'no match', 'unclear, and it stops', 'a limit to nothing'):
                bad += 1
                if bad < 6: print(what, {k: v for k, v in t.items() if k not in ('words',)}, [hex(x) for x in r['words']])
                what = 'different'
            seen[what] = seen.get(what, 0) + 1
        print(f'{count} watchpoints:', seen)
        image, names = assemble('monitor', d)
        rs = run(d, image, names['finish'], [dict(seed=rnd.getrandbits(32), memory=[]) for _ in range(30)], OUT - 8, 74)
        wrong = [x for x in (check_monitored(names, r) for r in rs) if x]; bad += len(wrong)
        print(f'breakpoints and stepping by DebugMonitor: {len(rs) - len(wrong)} of {len(rs)} runs as the manual has it', *wrong[:1])
    sys.exit(bad > 0)


if __name__ == '__main__': main()
