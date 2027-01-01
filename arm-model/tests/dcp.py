#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the Pico SDK's routines for the double-precision coprocessor on the modelled chip, and compare
the results with exact arithmetic. An interrupt uses the coprocessor at random moments meanwhile.

    PICO_SDK_PATH=/path/to/pico-sdk dcp.py [SEED [CASES]]

The values that the model leaves open are random, so a routine that used one would give a wrong result.
"""
import json, math, os, pathlib, random, struct, subprocess, sys, tempfile
from fractions import Fraction

HERE = pathlib.Path(__file__).parent
SDK = pathlib.Path(os.environ.get('PICO_SDK_PATH', '/nowhere')) / 'src/rp2_common'
NAMES = '''dadd dsub dmul ddiv ddiv_fast dsqrt dsqrt_fast fma dclassify d2f i2d ui2d double2int double2int_r double2uint_r d2iz d2uiz
dcmpun dcmpeq dcmplt dcmple dcmpge dcmpgt fadd fsub fmul fdiv fdiv_fast fsqrt fsqrt_fast fclassify f2d i2f ui2f f2iz f2uiz fcmpun fcmpeq fcmplt mla'''.split()
NAN = 'nan'


class Num:
    """A float: kind is zero, finite, inf or nan."""
    def __init__(self, negative, kind, value=Fraction(0)): self.negative, self.kind, self.value = negative, kind, value


def read(x, double):
    e_bits, places = (11, 52) if double else (8, 23)
    s, e, f = x >> (e_bits + places) & 1, x >> places & (2 ** e_bits - 1), x & (2 ** places - 1)
    if e == 0: return Num(s, 'zero')  # denormal numbers count as zero
    if e == 2 ** e_bits - 1: return Num(s, 'nan' if f else 'inf')
    v = Fraction(2 ** places + f) * Fraction(2) ** (e - 2 ** (e_bits - 1) + 1 - places)
    return Num(s, 'finite', -v if s else v)


def write(negative, v, double):
    """Round a value to the nearest, ties to even. Too small is zero."""
    e_bits, places = (11, 52) if double else (8, 23)
    sign = negative << (e_bits + places); v = abs(v)
    if v == 0: return sign
    e = v.numerator.bit_length() - v.denominator.bit_length()
    if v < Fraction(2) ** e: e -= 1
    q = round(v / Fraction(2) ** (e - places))  # Python rounds ties to even
    if q == 2 ** (places + 1): q //= 2; e += 1
    b = e + 2 ** (e_bits - 1) - 1
    if b <= 0: return sign
    if b >= 2 ** e_bits - 1: return sign | (2 ** e_bits - 1) << places
    return sign | b << places | q - 2 ** places


def inf(negative, double): return (negative << 63 | 2047 << 52) if double else (negative << 31 | 255 << 23)


def add(x, y, double, flip=0):
    yn = y.negative ^ flip
    if 'nan' in (x.kind, y.kind) or x.kind == y.kind == 'inf' and x.negative != yn: return NAN
    if x.kind == 'inf': return inf(x.negative, double)
    if y.kind == 'inf': return inf(yn, double)
    v = x.value + (-y.value if flip else y.value)
    return write(v < 0 if v else x.negative & yn, v, double)


def multiply(x, y, double):
    s, kinds = x.negative ^ y.negative, {x.kind, y.kind}
    if 'nan' in kinds or kinds == {'inf', 'zero'}: return NAN
    return inf(s, double) if 'inf' in kinds else write(s, x.value * y.value, double)


def divide(x, y, double):
    s = x.negative ^ y.negative
    if 'nan' in (x.kind, y.kind) or x.kind == y.kind != 'finite': return NAN
    if x.kind == 'inf' or y.kind == 'zero': return inf(s, double)
    return write(s, 0 if y.kind == 'inf' else x.value / y.value, double)


def root(x, double):
    if x.kind == 'zero': return write(x.negative, 0, double)
    if x.kind == 'nan' or x.negative: return NAN
    if x.kind == 'inf': return inf(0, double)
    n, d = x.value.numerator, x.value.denominator
    k = 1200; r = math.isqrt((n << 2 * k) // d)
    exact = r * r * d == n << 2 * k
    return write(0, Fraction(2 * r + (not exact), 2 << k), double)


def fused(x, y, a):
    product = multiply(x, y, True)
    if {x.kind, y.kind, a.kind} != {'finite'}:  # then the SDK's routine rounds twice
        return NAN if product == NAN else add(read(product, True), a, True)
    p = x.negative ^ y.negative
    v = x.value * y.value + a.value
    return write(v < 0 if v else p & a.negative, v, True)


def whole(x, signed, how):
    low, high = (-2 ** 31, 2 ** 31 - 1) if signed else (0, 2 ** 32 - 1)
    if x.kind == 'nan': return None
    if x.kind == 'inf': n = low if x.negative else high
    else: n = {'zero': math.trunc, 'near': round, 'down': math.floor}[how](x.value)
    return min(max(n, low), high) % 2 ** 32


def compare(x, y):
    if 'nan' in (x.kind, y.kind): return None
    f = lambda n: (-1 if n.negative else 1) * 10 ** 999 if n.kind == 'inf' else n.value
    return (f(x) > f(y)) - (f(x) < f(y))


def classify(x): return x.negative << 31 | (x.kind == 'zero') << 30 | (x.kind == 'inf') << 29 | (x.kind == 'nan') << 28


def expected(name, a, b, c):
    """The words of the result, NAN for any NaN, or None for no promise. With a mask for flags."""
    w = a & 0xffffffff
    if name in ('dadd', 'dsub', 'dmul', 'ddiv', 'ddiv_fast', 'dsqrt', 'dsqrt_fast', 'fma', 'mla', 'd2f', 'dclassify') or name.startswith(('double', 'dcmp', 'd2')):
        x, y, z = (read(v, True) for v in (a, b, c))
        if name in ('dadd', 'dsub'): return add(x, y, True, name == 'dsub')
        if name == 'dmul': return multiply(x, y, True)
        if name.startswith('ddiv'): return divide(x, y, True)
        if name.startswith('dsqrt'): return root(x, True)
        if name == 'fma': return fused(x, y, z)
        if name == 'mla': p = multiply(x, y, True); return NAN if p == NAN else add(read(p, True), z, True)
        if name == 'dclassify': return classify(x)
        if name == 'd2f': return NAN if x.kind == 'nan' else inf(x.negative, False) if x.kind == 'inf' else write(x.negative, x.value, False)
        if name == 'double2int' and x.kind == 'finite' and x.value < -2 ** 31: return None  # the SDK takes 1 from the least number
        if name.startswith(('double2', 'd2')): return whole(x, 'uint' not in name and 'ui' not in name, 'near' if name.endswith('_r') else 'down' if name == 'double2int' else 'zero')
        o = compare(x, y)
    else:
        if name == 'i2d': v = w - 2 ** 32 * (w >> 31); return write(v < 0, Fraction(v), True)
        if name == 'ui2d': return write(0, Fraction(w), True)
        if name == 'i2f': v = w - 2 ** 32 * (w >> 31); return write(v < 0, Fraction(v), False)
        if name == 'ui2f': return write(0, Fraction(w), False)
        x, y = read(w, False), read(a >> 32, False)
        if name in ('fadd', 'fsub'): return add(x, y, False, name == 'fsub')
        if name == 'fmul': return multiply(x, y, False)
        if name.startswith('fdiv'): return divide(x, y, False)
        if name.startswith('fsqrt'): return root(x, False)
        if name == 'fclassify': return classify(x)
        if name == 'f2d': return NAN if x.kind == 'nan' else inf(x.negative, True) if x.kind == 'inf' else write(x.negative, x.value, True)
        if name in ('f2iz', 'f2uiz'): return whole(x, name == 'f2iz', 'zero')
        o = compare(x, y)
    k = name[4:]
    return int(o is None) if k == 'un' else 0 if o is None else int({'eq': o == 0, 'lt': o < 0, 'le': o <= 0, 'ge': o >= 0, 'gt': o > 0}[k])


def wide(name): return name in ('dadd', 'dsub', 'dmul', 'ddiv', 'ddiv_fast', 'dsqrt', 'dsqrt_fast', 'fma', 'mla', 'i2d', 'ui2d', 'f2d')


def arguments(rnd, name):
    def one(double, near=None):
        e_bits, places = (11, 52) if double else (8, 23)
        top, bias = 2 ** e_bits - 1, 2 ** (e_bits - 1) - 1
        e = rnd.choice([0, 1, 2, top, top - 1, top - 2, bias, bias + 1, rnd.randrange(top + 1)] + [bias + rnd.randrange(-40, 60) for _ in range(9)])
        if near is not None and rnd.random() < .6: e = min(max((near >> places & top) + rnd.randrange(-places - 4, places + 5) * (rnd.random() < .7), 0), top)
        f = rnd.choice([0, 1, 2 ** places - 1, 2 ** (places - 1), rnd.getrandbits(places), rnd.getrandbits(places), rnd.getrandbits(places),
                        rnd.getrandbits(8) << places - 8, 2 ** places - 1 - rnd.getrandbits(5), rnd.getrandbits(5)])
        if near is not None and rnd.random() < .15: f = near & 2 ** places - 1
        return rnd.getrandbits(1) << e_bits + places | e << places | f
    if name in ('i2d', 'ui2d', 'i2f', 'ui2f'):
        return rnd.choice([0, 1, 2 ** 31, 2 ** 32 - 1, 2 ** 31 - 1, rnd.getrandbits(32), rnd.getrandbits(32), rnd.getrandbits(rnd.randrange(1, 32))]), 0, 0
    if name[0] == 'f' and name != 'fma':
        x = one(False); return x | one(False, x) << 32, 0, 0
    x = one(True); y = one(True, x)
    if name in ('fma', 'mla'):
        p = multiply(read(x, True), read(y, True), True)
        return x, y, one(True, p if p != NAN else None)
    return x, y, 0


def build(d):
    """The ROM's image. The assembler doesn't know MRC2 to the flags, so one macro is spelled out.

    The SDK guards its DCP sources on HAS_DOUBLE_COPROCESSOR, which it defines in
    rp2350/hardware_regs/include/hardware/platform_defs.h. These sources reach it through
    pico/asm_helper.S alone, and this test stands in for the SDK's include tree with
    programs/sdk rather than using it, so the define never arrives and the guard fires. It is
    given here instead of in the shim because this is where the test's other build decisions
    are, and saying the part has a DCP belongs at the point of use rather than hidden in a
    file that is impersonating the SDK.
    """
    out = pathlib.Path(d); macros = out / 'hardware'; macros.mkdir()
    for n in ('dcp_instr.inc.S', 'dcp_canned.inc.S'):
        t = (SDK / 'hardware_dcp/include/hardware' / n).read_text()
        (macros / n).write_text(t.replace(' mrc2 p4,#0,\\rt,c0,c0,#1\n', ' .ifc \\rt,apsr_nzcv\n .inst.w 0xfe10f430\n .else\n mrc2 p4,#0,\\rt,c0,c0,#1\n .endif\n'))
    flags = ['arm-none-eabi-gcc', '-mcpu=cortex-m33+nofp', '-mfloat-abi=soft', '-nostdlib', '-DHAS_DOUBLE_COPROCESSOR=1', '-I', HERE / 'programs/sdk', '-I', out]
    subprocess.run(flags + ['-T', HERE / 'programs/rom.ld', HERE / 'programs/dcp.S', SDK / 'pico_double/double_aeabi_dcp.S', SDK / 'pico_double/double_fma_dcp.S',
                            SDK / 'pico_float/float_aeabi_dcp.S', '-Wl,--allow-multiple-definition', '-o', out / 'dcp.elf'], check=True)
    subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', out / 'dcp.elf', out / 'dcp.bin'], check=True)
    return out / 'dcp.bin'


def main():
    seed, count = (int(x) for x in (sys.argv[1:] + ['1', '1200'][len(sys.argv) - 1:])[:2])
    if not SDK.exists(): sys.exit('set PICO_SDK_PATH to a checkout of the Pico SDK')
    rnd = random.Random(seed)
    cases = [(n, *arguments(rnd, n)) for n in (NAMES[k % len(NAMES)] for k in range(count))]
    with tempfile.TemporaryDirectory() as d:
        image, parts = build(d), 4
        runs = []
        for k in range(parts):
            mine = cases[k::parts]; f = pathlib.Path(d) / f'cases{k}'
            f.write_bytes(struct.pack('<I', len(mine)) + b''.join(struct.pack('<QQQI', a, b, c, NAMES.index(n)) for n, a, b, c in mine))
            runs.append((mine, subprocess.Popen(['node', '--stack-size=8000', HERE / 'dcp.js', image, f, str(seed * 10 + k), str(len(mine))], stdout=subprocess.PIPE, text=True)))
        bad = total = interrupts = 0
        for mine, r in runs:
            out = json.loads(r.communicate()[0]); interrupts += out['interrupts']
            if out['end'] != 1: print('ended', out['end'], out['state']); bad += 1
            for (n, a, b, c), (low, high) in zip(mine, out['results']):
                want = expected(n, a, b, c); got = low | (high << 32 if wide(n) else 0); total += 1
                if want is None: continue
                if 'classify' in n: got &= 0xf0000000
                ok = read(got, wide(n)).kind == 'nan' if want == NAN else got == want
                if not ok and 'fast' in n and want != NAN: ok = abs(got - want) <= 1
                if not ok: bad += 1; print(f'{n} {a:x} {b:x} {c:x}: {got:x}, not {want if want == NAN else hex(want)}') if bad < 20 else 0
        print(f'{total} results, {bad} different; {interrupts} interrupts')
        sys.exit(bad > 0)


if __name__ == '__main__': main()
