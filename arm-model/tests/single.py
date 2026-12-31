#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the model with Unicorn's Cortex-M33 on random instructions in random states.

    [CPU=m33] single.py [SEED] [COUNT] [KIND]

CPU is m0, m3, m4, m7 or m33.
KIND is narrow, wide, block (an IT block of one or two instructions), even (as many of each wide
instruction), float or all. A test is left out where
the model promises nothing, or asks for a value that the architecture leaves open.
"""
import collections, json, os, random, struct, subprocess, sys, pathlib
from unicorn import *
from unicorn.arm_const import *

HERE = pathlib.Path(__file__).resolve().parent
CODE, DATA, SIZE, FLOAT = 0x10000, 0x20000000, 0x1000, 0x30000000
PUT_FLOATS = bytes.fromhex('90ec200ad0f88010e1ee101a')  # vldm r0, {s0-s31}; ldr r1, [r0, #128]; vmsr fpscr, r1
GET_FLOATS = bytes.fromhex('80ec200af1ee101ac0f88010')  # vstm r0, {s0-s31}; vmrs r1, fpscr; str r1, [r0, #128]
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
count = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
kind = sys.argv[3] if len(sys.argv) > 3 else 'all'
rnd = random.Random(seed)
CPU = os.environ.get('CPU', 'm33')
MODEL = dict(m0=UC_CPU_ARM_CORTEX_M0, m3=UC_CPU_ARM_CORTEX_M3, m4=UC_CPU_ARM_CORTEX_M4, m7=UC_CPU_ARM_CORTEX_M7, m33=UC_CPU_ARM_CORTEX_M33)[CPU]
EDGES = [0, 1, 2, 0x7f, 0x80, 0xff, 0x7fff, 0x8000, 0xffff, 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff]
REGS = [getattr(sys.modules['unicorn.arm_const'], f'UC_ARM_REG_R{i}') for i in range(13)] + [
    UC_ARM_REG_SP, UC_ARM_REG_LR]


def value():
    k = rnd.random()
    if k < .45: return DATA + 0x400 + rnd.randrange(0x800) // rnd.choice([1, 4, 4, 4]) * rnd.choice([1, 1])
    if k < .6: return DATA + 0x400 + rnd.randrange(0x200) * 4
    if k < .8: return rnd.choice(EDGES)
    if k < .9: return rnd.randrange(256)
    return rnd.getrandbits(32)


def narrow():
    while True:
        w = rnd.randrange(0xe800)
        if w >> 8 != 0xbf or w & 15 == 0: return struct.pack('<H', w)  # IT is tested in `block`


def wide():
    # Fields are often registers, so bits come in groups that favour what decodes.
    a = rnd.randrange(0xe800, 0x10000); b = rnd.getrandbits(16)
    k = rnd.random()
    if a >> 8 in (0xfa, 0xfb) and k < .8: b |= 0xf000
    if a >> 8 in (0xfb,) and k < .5: b &= 0xff3f
    if a >> 9 == 0x7c and k < .6: b = b & 0xf03f if k < .3 else b | 0x0800
    if a >> 12 == 0xf and not a & 0x800 and k < .8: b &= 0x7fff
    return struct.pack('<HH', a, b)


def block():
    cond = rnd.randrange(15); two = rnd.random() < .5
    mask = (rnd.choice([0b0100, 0b1100]) if two else 0b1000)
    if cond == 14: mask = 0b1000 if not two else 0b0100
    body = b''.join(rnd.choice([narrow, narrow, wide])() for _ in range(1 + two))
    return struct.pack('<H', 0xbf00 | cond << 4 | mask) + body


def make():
    k = kind if kind != 'all' else rnd.choice(['narrow', 'wide', 'wide', 'block'])
    code = {'narrow': narrow, 'wide': wide, 'block': block, 'float': float_code}[k]()
    n = 1 if k != 'block' else (2 if code[0] & 7 == 0 else 3)
    regs = [value() for _ in range(15)]
    regs[13] = DATA + 0x400 + rnd.randrange(0x200) * 4
    more = {}
    if k == 'float':
        more = dict(floats=[number() for _ in range(32)], fpscr=rnd.getrandbits(5) << 22 | (rnd.getrandbits(4) << 28) | rnd.choice([0, 0x9f]))
        if rnd.random() < .3: more['floats'] = [rnd.choice(more['floats'][:4]) for _ in range(32)]
    return dict(**more, code=code.hex(), count=n, regs=regs, xpsr=rnd.getrandbits(5) << 27 | rnd.getrandbits(4) << 16 | 1 << 24,
                data=rnd.randbytes(SIZE).hex())


FLOATS = [0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000, 0x3f800000, 0xbf800000, 0x3f000000, 0x7f7fffff, 0xff7fffff,
          0x7f800000, 0xff800000, 0x7fc00000, 0x7fc12345, 0xffc00001, 0x7f800001, 0xffa00000, 0x4f000000, 0xcf000000, 0x4f800000,
          0x33000000, 0x33800000, 0x34000000, 0x38800000, 0x477fe000, 0x477ff000, 0x387fc000, 0x7e00, 0x7c01fc01, 0x03ff7bff, 0xfc007c00]


def number():
    k = rnd.random()
    if k < .3: return rnd.choice(FLOATS)
    if k < .5: return rnd.getrandbits(32)
    if k < .6: return rnd.getrandbits(1) << 31 | rnd.randrange(3) << 23 | rnd.getrandbits(23)  # near the smallest
    if k < .7: return struct.unpack('<I', struct.pack('<f', rnd.randrange(-40, 40) / 2))[0]
    return rnd.getrandbits(1) << 31 | rnd.randrange(110, 145) << 23 | rnd.getrandbits(23) & rnd.choice([0x7fffff, 0x7f0000, 0x700000])


def float_code():
    k = rnd.random(); b = rnd.getrandbits(12) & 0x0ff | 0xa00 | rnd.getrandbits(4) << 12
    if k < .7: a = rnd.choice([0xee00, 0xee00, 0xee00, 0xfe00]) | rnd.getrandbits(8); b &= ~0x10
    elif k < .8: a = 0xee00 | rnd.getrandbits(8); b |= 0x10; b &= 0xff90 if rnd.random() < .8 else 0xffff
    elif k < .85: a = rnd.choice([0xeee1, 0xeef1]); b = b & 0xf000 | 0xa10
    elif k < .9: a = 0xec40 | rnd.getrandbits(5); b = b & 0xff3f | 0x10
    else: a = 0xec00 | rnd.getrandbits(9)
    if k < .5 and a & 0xffb0 == 0xeeb0 and rnd.random() < .8: b |= 0x40
    if rnd.random() < .05 or k > .8 and rnd.random() < .3: b |= 0x100
    if CPU == 'm7' and rnd.random() < .5: b |= 0x100  # double precision
    return struct.pack('<HH', a, b)


def machine():
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.ctl_set_cpu_model(MODEL)
    u.mem_map(CODE, 0x1000); u.mem_map(DATA, SIZE); u.mem_map(FLOAT, 0x1000)
    return u


u = machine(); fresh = u.context_save()


def run(t):
    u.context_restore(fresh)
    u.mem_write(CODE, bytes(0x1000)); u.mem_write(CODE, bytes.fromhex(t['code'])); u.mem_write(DATA, bytes.fromhex(t['data']))
    u.ctl_remove_cache(CODE, CODE + 16)
    for r, v in zip(REGS, t['regs']): u.reg_write(r, v)
    u.reg_write(UC_ARM_REG_APSR_NZCVQG, t['xpsr'])
    if 'floats' in t:
        # Unicorn gives no access to these registers here, so code puts them in and takes them out.
        u.mem_write(FLOAT, struct.pack('<33I', *t['floats'], t['fpscr']) + PUT_FLOATS + GET_FLOATS)
        u.ctl_remove_cache(FLOAT, FLOAT + 256)
        u.reg_write(UC_ARM_REG_R0, FLOAT); u.emu_start(FLOAT + 132 | 1, FLOAT + 132 + len(PUT_FLOATS))
        u.reg_write(UC_ARM_REG_R0, t['regs'][0]); u.reg_write(UC_ARM_REG_R1, t['regs'][1])
    fault = None
    # It doesn't count IT, nor what a false condition skips, so a block also ends at its last byte.
    it = t['code'][2:4] == 'bf' and t['code'][1] != '0'
    try: u.emu_start(CODE | 1, CODE + len(t['code']) // 2 if it else 0xfffffff0, count=t['count'] - it)
    except UcError as e: fault = str(e)
    x = u.reg_read(UC_ARM_REG_XPSR)
    out = dict(fault=fault, floats=None, regs=[u.reg_read(r) for r in REGS] + [u.reg_read(UC_ARM_REG_PC)], xpsr=x,
               masks=[u.reg_read(r) for r in (UC_ARM_REG_PRIMASK, UC_ARM_REG_BASEPRI, UC_ARM_REG_FAULTMASK, UC_ARM_REG_CONTROL)],
               data=bytes(u.mem_read(DATA, SIZE)).hex())
    if 'floats' in t:
        at = FLOAT + 132 + len(PUT_FLOATS)
        u.reg_write(UC_ARM_REG_R0, FLOAT); u.emu_start(at | 1, at + len(GET_FLOATS))
        out['floats'] = list(struct.unpack('<33I', u.mem_read(FLOAT, 132)))
    return out


def even():
    """Wide encodings that mean something, as many of each instruction as there are."""
    words = [f'{a:04x}{b:04x}' for a, b in (struct.unpack('<HH', wide()) for _ in range(120000))]
    text = subprocess.run(['node', str(HERE / 'decoded.js')], input='\n'.join(words), capture_output=True, text=True).stdout
    groups = collections.defaultdict(list)
    for line in text.splitlines():
        w, meaning = line.split('\t')
        meaning = meaning.split('.')[-1] if '(' not in meaning else meaning
        name = ' '.join(meaning.replace('(', ' ').split()[:3 if 'lanes' in meaning or 'alu' in meaning else 2])
        if name.startswith('instruction'): groups[name].append(w)
    return groups


groups = even() if kind == 'even' else {}
tests = []
for g, l in groups.items():
    for _ in range(max(1, count // len(groups))):
        kind = 'wide'; t = make(); w = rnd.choice(l)
        t['code'] = struct.pack('<HH', int(w[:4], 16), int(w[4:], 16)).hex(); t['name'] = g; tests.append(t)
tests = tests or [make() for _ in range(count)]
model = subprocess.run(['node', '--stack-size=8000', str(HERE / 'single.js'), CPU], env=dict(os.environ, MODEL=f'../out/{CPU}.js'), input='\n'.join(map(json.dumps, tests)),
                       capture_output=True, text=True)
if model.returncode: sys.exit(model.stderr[-3000:])
ours = [json.loads(l) for l in model.stdout.splitlines()]
seen = collections.Counter(); by_name = collections.Counter(); bad = collections.defaultdict(list)
for t, a in zip(tests, ours):
    if a['stuck']: seen[a['stuck']] += 1; continue
    if a['any']: seen['open value'] += 1; continue
    b = run(t)
    # Unicorn already fetches at the target of a branch, where there may be nothing.
    if b['fault'] and not a['fault'] and b['regs'][15] == a['regs'][15] != CODE: b['fault'] = None
    # Its version of QEMU lets several words at once be unaligned. QEMU itself is asked about that.
    # Nor does it clear the low bits of SP.
    b['regs'][13] = b['regs'][13] // 4 * 4
    code = bytes.fromhex(t['code'])
    if b['regs'][15] and code[1] == 0xbf and code[0] & 15:  # look at the instruction in the block that faulted
        code = code[a['regs'][15] - CODE:] if a['fault'] else code[2:]
    first, second = struct.unpack('<HH', (code + b'\0\0\0\0')[:4])
    # From fixed point, the architecture rounds to the nearest, whatever FPSCR says. This Unicorn doesn't.
    if 'floats' in t and first & 0xffbe == 0xeeba and t['fpscr'] >> 22 & 3: seen['rounding from fixed point'] += 1; continue
    # Which instructions a processor lacks is compared with LLVM, in provided.py. Unicorn runs more.
    if CPU != 'm33' and a['fault'] and a['cfsr'] == 0x10000 and not b['fault']: seen['absent, which Unicorn runs'] += 1; continue
    if CPU == 'm7' and b['fault'] and 'INSN_INVALID' in b['fault'] and second & 0xf00 == 0xb00: seen['double precision, which Unicorn lacks'] += 1; continue
    if a['fault'] and a['cfsr'] == 0x80000 and first & 0xec00 == 0xec00 and first >> 8 & 3 != 3 and second >> 9 & 7 == 5: seen['no access to floats'] += 1; continue
    if first & 0xff90 in (0xf900, 0xf980) or first & 0xff1f == 0xf80f: seen['undefined stores'] += 1; continue
    if first & 0xffe0 == 0xe8c0 and second & 0x70 == 0x70: seen['exclusives of 64 bits'] += 1; continue
    if a['fault'] and a['cfsr'] == 0x1000000 and not b['fault']: seen['unaligned, not checked'] += 1; continue
    if a['fault'] or b['fault']:
        if bool(a['fault']) == bool(b['fault']): seen['both fault'] += 1; continue
        what = f"fault: model {hex(a['cfsr']) + ' ' + hex(a['hfsr']) if a['fault'] else 'no'}, Unicorn {b['fault']}"
    else:
        diff = [f'r{i}' for i in range(16) if a['regs'][i] != b['regs'][i]]
        if a['xpsr'] != b['xpsr']: diff.append('xpsr')
        if b['floats']: b['masks'][3] %= 4
        if a['masks'] != b['masks']: diff.append('masks')
        if a['data'] != b['data']: diff.append('memory')
        if b['floats'] and a['floats'] + [a['fpscr']] != b['floats']: diff.append('floats')
        if not diff: seen['same'] += 1; by_name[t.get('name')] += 1; continue
        what = 'differ'
    seen['different'] += 1
    bad[what].append((t, a, b))
print(dict(seen))
if groups: print({g.replace('instruction ', ''): by_name[g] for g in groups})
shown = 0
for what, l in sorted(bad.items(), key=lambda p: -len(p[1])):
    print(f'== {len(l)}: {what}')
    for t, a, b in l[:int(sys.argv[4]) if len(sys.argv) > 4 else 6]:
        c = bytes.fromhex(t['code'])
        dis = subprocess.run(['llvm-mc-18', '--disassemble', '--triple=thumbv8m.main', '--mattr=+dsp,+fp-armv8d16sp'],
                             input=' '.join(hex(x) for x in c), capture_output=True, text=True).stdout.replace('.text', '').split('\n')
        print('  ', t['code'], '; '.join(' '.join(x.split()) for x in dis if x.strip()))
        if what == 'differ':
            for i in range(16):
                if a['regs'][i] != b['regs'][i]: print(f"      r{i}: model {a['regs'][i]:#x} Unicorn {b['regs'][i]:#x}, was {t['regs'][i] if i < 15 else 0:#x}")
            if a['xpsr'] != b['xpsr']: print(f"      xpsr: model {a['xpsr']:#x} Unicorn {b['xpsr']:#x} was {t['xpsr']:#x}")
            if a['masks'] != b['masks']: print('      masks', a['masks'], b['masks'])
            if b['floats']:
                for i, (x, y) in enumerate(zip(a['floats'] + [a['fpscr']], b['floats'])):
                    if x != y: print(f"      s{i}: model {x:#x} Unicorn {y:#x} was {(t['floats'] + [t['fpscr']])[i]:#x}")
                print('      with', ' '.join(f's{i}={x:#x}' for i, x in enumerate(t['floats'] + [t['fpscr']]) if i == 32 or __import__('re').search(rf's{i}\b', ' '.join(dis))))
            if a['data'] != b['data']: print('      memory')
sys.exit(bool(bad))
