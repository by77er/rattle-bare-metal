#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the model's decoder with LLVM's disassembler: every 16-bit encoding, and a sample of the
32-bit ones with every first halfword. Prints each kind of difference once, with a count."""
import collections, os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))
MC = ['llvm-mc', '--disassemble', '-triple=thumbv8m.main-none-eabi', '-mattr=+dsp,+fp-armv8d16']


def model(words, place):
    r = subprocess.run(['node', here + '/decoded.js'] + ([place] if place else []), input='\n'.join(words),
                       capture_output=True, text=True, check=True)
    return dict(l.split('\t') for l in r.stdout.splitlines())


def llvm(words):
    """Each word alone on a line, so that line numbers tell which text belongs to which."""
    def raw(w):
        hs = [w[i:i + 4] for i in range(0, len(w), 4)]
        return ' '.join(f'0x{h[2:]} 0x{h[:2]}' for h in hs)
    # Brackets hold what belongs together. A hint after each keeps the output in step, and four nops
    # use up an IT block.
    it = lambda w: '[0x00 0xbf] ' * 4 if w.startswith('bf') and w[3:] != '0' and len(w) == 4 else ''
    src = '\n'.join('[' + raw(w) + ']\n' + it(w) + '[0xaf 0xf3 0x2a 0x80]' for w in words)
    r = subprocess.run(MC, input=src, capture_output=True, text=True)
    bad, soft = set(), set()
    for m in re.finditer(r'<stdin>:(\d+):\d+: warning: (invalid|potentially)', r.stderr):
        n = int(m[1])
        if n % 2: (bad if m[2] == 'invalid' else soft).add((n - 1) // 2)
    chunks, cur = [], []
    for l in r.stdout.splitlines():
        l = l.split('@')[0].strip()
        if not l or l == '.text': continue
        if re.match(r'hint(\.w)?\s+#42$', l): chunks.append(cur); cur = []
        else: cur.append(re.sub(r'\s+', ' ', l))
    assert len(chunks) == len(words), (len(chunks), len(words))
    return {w: ('invalid' if i in bad else ('soft ' if i in soft else '') + (chunks[i][0] if chunks[i] else 'nothing'))
            for i, w in enumerate(words)}


# ## The model's terms as assembly text

def parse(s):
    toks = re.findall(r'[()\[\]{}]|[^\s()\[\]{}]+', s)
    pos = 0
    def go():
        nonlocal pos
        t = toks[pos]; pos += 1
        if t in '([{':
            close = {'(': ')', '[': ']', '{': '}'}[t]; xs = []
            while toks[pos] != close: xs.append(go())
            pos += 1
            if t == '{': return dict((x.split('=', 1) if isinstance(x, str) and not x.endswith('=') else (x, None)) for x in xs)
            return xs if t == '[' else tuple(xs)
        return t
    return go()


def signed(v): v = int(v); return v - 2**32 if v >= 2**31 else v
T = 'true'
def sh(by, n): return [] if (by == 'lsl' and n == '0') else (['rrx'] if by == 'rrx' else [f'{by} #{n}'])
def operand(o):
    if o[0] == 'constant': return ['#' + str(int(o[1]['val']))]
    if o[0] == 'shifted': return [o[1]] + sh(o[2], o[3])
    return [o[1], f'{o[2]} {o[3]}']
def place(p):
    if p[0] == 'literal': return [f'[pc, #{"" if p[1] == T else "-"}{p[2]}]']
    _, rn, off, index, wb = p
    if off[0] == 'by_register': return [f'[{rn}, {off[1]}' + (f', lsl #{off[2]}]' if off[2] != '0' else ']')]
    k = ('' if off[1] == T else '-') + off[2]
    if index == T:
        return [(f'[{rn}]' if k == '0' and wb != T else f'[{rn}, #{k}]') + ('!' if wb == T else '')]
    return [f'[{rn}]', '#' + k]
SIZE = {'byte': 'b', 'half': 'h', 'word': ''}
SPECIAL = {5: 'ipsr', 6: 'epsr', 7: 'iepsr', 8: 'msp', 9: 'psp', 10: 'msplim', 11: 'psplim', 16: 'primask', 17: 'basepri',
           18: 'basepri_max', 19: 'faultmask', 20: 'control', 0x88: 'msp_ns', 0x89: 'psp_ns', 0x8a: 'msplim_ns', 0x8b: 'psplim_ns',
           0x90: 'primask_ns', 0x91: 'basepri_ns', 0x93: 'faultmask_ns', 0x94: 'control_ns', 0x98: 'sp_ns',
           0: 'apsr', 1: 'iapsr', 2: 'eapsr', 3: 'xpsr'}
def opt(o): return [] if o == 'none' else [o[1]]
def regs(l): return '{' + ', '.join(l) + '}'

def text(i):
    if isinstance(i, str):
        return ({'clear_exclusive': 'clrex', 'secure_gateway': 'sg'}[i], [])
    k, a = i[0], i[1:]
    s = lambda b: 's' if b == T else ''
    u = lambda b: 's' if b == T else 'u'
    if k == 'alu': return a[0] + s(a[1]), [a[2], a[3]] + operand(a[4])
    if k == 'move':
        o = a[3]
        if a[0] == T: return 'mvn' + s(a[1]), [a[2]] + operand(o)
        if o[0] == 'shifted' and not (o[2] == 'lsl' and o[3] == '0'):
            return o[2] + s(a[1]), [a[2], o[1]] + ([] if o[2] == 'rrx' else ['#' + o[3]])
        if o[0] == 'shifted_by': return o[2] + s(a[1]), [a[2], o[1], o[3]]
        return 'mov' + s(a[1]), [a[2]] + operand(o)
    if k == 'test': return a[0], [a[1]] + operand(a[2])
    if k == 'move_top': return 'movt', [a[0], '#' + a[1]]
    if k == 'address': return 'adr', [a[0], '#' + ('' if a[1] == T else '-') + a[2]]
    if k == 'extend':
        part = {'a_byte': 'b', 'a_half': 'h', 'two_bytes': 'b16'}[a[1]]
        return u(a[0]) + 'xt' + ('a' if a[5] != 'none' else '') + part, [a[2]] + opt(a[5]) + [a[3]] + ([f'ror #{a[4]}'] if a[4] != '0' else [])
    if k == 'extract': return u(a[0]) + 'bfx', [a[1], a[2], '#' + a[3], '#' + a[4]]
    if k == 'insert': return ('bfc' if a[1] == 'none' else 'bfi'), [a[0]] + opt(a[1]) + ['#' + a[2], '#' + a[3]]
    if k == 'count_zeros': return 'clz', list(a)
    if k == 'reverse': return {'bytes': 'rev', 'bytes_in_halves': 'rev16', 'signed_half': 'revsh', 'bits': 'rbit'}[a[0]], list(a[1:])
    if k == 'pack': return ('pkhtb' if a[0] == T else 'pkhbt'), list(a[1:4]) + sh('asr' if a[0] == T else 'lsl', a[4])
    if k == 'select': return 'sel', list(a)
    if k == 'saturate': return u(a[0]) + 'sat', [a[2], '#' + a[1], a[3]] + sh(a[4], a[5])
    if k == 'saturate16': return u(a[0]) + 'sat16', [a[2], '#' + a[1], a[3]]
    if k == 'saturating_add': return 'q' + ('d' if a[1] == T else '') + ('sub' if a[0] == T else 'add'), list(a[2:])
    if k == 'lanes':
        pre = {'wraps': ('u', 's'), 'saturates': ('uq', 'q'), 'halves': ('uh', 'sh')}[a[2]][a[1] == T]
        return pre + a[0], list(a[3:])
    if k == 'sum_differences': return ('usad8' if a[3] == 'none' else 'usada8'), list(a[:3]) + opt(a[3])
    if k == 'multiply': return 'mul' + s(a[0]), list(a[1:])
    if k == 'multiply_add': return ('mls' if a[0] == T else 'mla'), list(a[1:])
    if k == 'multiply_long': return u(a[0]) + ('mlal' if a[1] == T else 'mull'), list(a[2:])
    if k == 'multiply_add_add': return 'umaal', list(a)
    tb = lambda b: 't' if b == T else 'b'
    x = lambda b: 'x' if b == T else ''
    if k == 'multiply_halves': return ('smul' if a[5] == 'none' else 'smla') + tb(a[0]) + tb(a[1]), list(a[2:5]) + opt(a[5])
    if k == 'multiply_halves_long': return 'smlal' + tb(a[0]) + tb(a[1]), list(a[2:])
    if k == 'multiply_by_half': return ('smulw' if a[4] == 'none' else 'smlaw') + tb(a[0]), list(a[1:4]) + opt(a[4])
    if k == 'multiply_dual': return ('smu' if a[5] == 'none' else 'sml') + ('s' if a[0] == T else 'a') + 'd' + x(a[1]), list(a[2:5]) + opt(a[5])
    if k == 'multiply_dual_long': return 'sml' + ('s' if a[0] == T else 'a') + 'ld' + x(a[1]), list(a[2:])
    if k == 'multiply_top': return 'smm' + ('ul' if a[5] == 'none' else 'ls' if a[0] == T else 'la') + ('r' if a[1] == T else ''), list(a[2:5]) + opt(a[5])
    if k == 'divide': return u(a[0]) + 'div', list(a[1:])
    if k == 'load': return 'ldr' + s(a[1]) + SIZE[a[0]] + ('t' if a[2] == T else ''), [a[3]] + place(a[4])
    if k == 'store': return 'str' + SIZE[a[0]] + ('t' if a[1] == T else ''), [a[2]] + place(a[3])
    if k == 'load_two': return 'ldrd', [a[0], a[1]] + place(a[2])
    if k == 'store_two': return 'strd', [a[0], a[1]] + place(a[2])
    if k in ('load_many', 'store_many'):
        l = k == 'load_many'
        if a[2] == 'sp' and a[1] == T and l != (a[0] == T): return ('pop' if l else 'push'), [regs(a[3])]
        return ('ldm' if l else 'stm') + ('db' if a[0] == T else ''), [a[2] + ('!' if a[1] == T else ''), regs(a[3])]
    if k == 'load_exclusive': return 'ld' + ('aex' if a[1] == T else 'rex') + SIZE[a[0]], [a[2], f'[{a[3]}' + (f', #{a[4]}]' if a[4] != '0' else ']')]
    if k == 'store_exclusive': return 'st' + ('lex' if a[1] == T else 'rex') + SIZE[a[0]], [a[2], a[3], f'[{a[4]}' + (f', #{a[5]}]' if a[5] != '0' else ']')]
    if k == 'load_acquire': return 'lda' + SIZE[a[0]], [a[1], f'[{a[2]}]']
    if k == 'store_release': return 'stl' + SIZE[a[0]], [a[1], f'[{a[2]}]']
    if k == 'branch': return 'b' + ('' if a[0] == 'al' else {'cs': 'hs', 'cc': 'lo'}.get(a[0], a[0])), ['#' + str(signed(a[1]['val']))]
    if k == 'call': return 'bl', ['#' + str(signed(a[0]['val']))]
    if k == 'branch_to': return 'b' + ('l' if a[0] == T else '') + 'x' + ('ns' if a[1] == T else ''), [a[2]]
    if k == 'branch_if_zero': return 'cb' + ('n' if a[0] == T else '') + 'z', [a[1], '#' + a[2]]
    if k == 'branch_table': return 'tb' + ('h' if a[0] == T else 'b'), [f'[{a[1]}, {a[2]}' + (', lsl #1]' if a[0] == T else ']')]
    if k == 'if_then':
        n = int(a[0]); c, m = n >> 4, n & 15
        names = ['eq', 'ne', 'hs', 'lo', 'mi', 'pl', 'vs', 'vc', 'hi', 'ls', 'ge', 'lt', 'gt', 'le', 'al']
        low = (m & -m).bit_length() - 1
        return 'it' + ''.join('t' if (m >> b & 1) == (c & 1) else 'e' for b in range(3, low, -1)), [names[c]]
    if k == 'supervisor_call': return 'svc', ['#' + a[0]]
    if k == 'breakpoint': return 'bkpt', ['#' + a[0]]
    if k == 'hint': return 'hint', [a[0]]
    if k == 'barrier': return a[0], [a[1]]
    if k == 'change_masks': return 'cpsi' + ('d' if a[0] == T else 'e'), [('i' if a[1] == T else '') + ('f' if a[2] == T else '')]
    if k == 'read_special': return 'mrs', [a[0], SPECIAL[int(a[1])]]
    if k == 'write_special':
        n = int(a[0])
        return 'msr', [SPECIAL[n] + ({1: '_g', 2: '_nzcvq', 3: '_nzcvqg'}[int(a[1])] if n < 4 else ''), a[2]]
    if k == 'test_target': return 'tt' + ('a' if a[2] == T else '') + ('t' if a[3] == T else ''), [a[0], a[1]]
    if k == 'coprocessor' or 'coprocessor' in k:
        o = a[0]; two = '2' if o['second'] == T else ''; p = 'p' + o['number']
        if k == 'coprocessor': return 'cdp' + two, [p, '#' + o['opc1'], 'c' + a[1], 'c' + o['crn'], 'c' + o['crm'], '#' + o['opc2']]
        if k in ('to_coprocessor', 'from_coprocessor'):
            return ('mcr' if k[0] == 't' else 'mrc') + two, [p, '#' + o['opc1'], 'apsr_nzcv' if a[1] == 'pc' else a[1], 'c' + o['crn'], 'c' + o['crm'], '#' + o['opc2']]
        if k.endswith('_two'): return ('mcrr' if k[0] == 't' else 'mrrc') + two, [p, '#' + o['opc1'], a[1], a[2], 'c' + o['crm']]
        pl = place(a[3])
        if a[3][0] == 'based' and a[3][3] != T and a[3][4] != T: pl = [pl[0], '{raw}']
        return ('ldc' if k[0] == 'l' else 'stc') + two + ('l' if a[1] == T else ''), [p, 'c' + a[2]] + pl
    raise ValueError(k)


THREE = {'add', 'adds', 'sub', 'subs', 'and', 'ands', 'orr', 'orrs', 'orn', 'orns', 'eor', 'eors', 'bic', 'bics', 'adc', 'adcs', 'sbc', 'sbcs',
         'mul', 'muls', 'lsl', 'lsls', 'lsr', 'lsrs', 'asr', 'asrs', 'ror', 'rors', 'rsb', 'rsbs'}
def split(s):
    out, d, cur = [], 0, ''
    for ch in s:
        if ch in '[{': d += 1
        if ch in ']}': d -= 1
        if ch == ',' and d == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    return out + ([cur.strip()] if cur.strip() else [])

def tidy(line):
    """LLVM's text in the model's spelling."""
    mn, _, rest = line.partition(' ')
    mn = mn.removesuffix('.w'); ops = split(rest)
    if mn == 'addw': mn = 'add'
    if mn == 'subw': mn = 'sub'
    if mn == 'movw': mn = 'mov'
    if mn in ('nop', 'yield', 'wfe', 'wfi', 'sev'): return 'hint', [mn]
    if mn in ('hint', 'dbg', 'csdb', 'sevl', 'esb', 'pld', 'pldw', 'pli', 'bti', 'pac', 'aut', 'pacbti', 'tsb'): return 'hint', ['other']
    if mn in THREE and (len(ops) == 2 or (len(ops) == 3 and re.match(r'(lsl|lsr|asr|ror) |rrx', ops[2]))): ops = [ops[0]] + ops
    if mn in ('dsb', 'dmb', 'isb'):
        names = {'sy': 15, 'st': 14, 'ld': 13, 'ish': 11, 'ishst': 10, 'ishld': 9, 'nsh': 7, 'nshst': 6, 'nshld': 5, 'osh': 3, 'oshst': 2, 'oshld': 1}
        ops = [str(names[ops[0]]) if ops[0] in names else str(int(ops[0].strip('#'), 0))]
    if mn == 'ssbb': return 'dsb', ['0']
    if mn == 'pssbb': return 'dsb', ['4']
    if mn == 'bfcsel': pass
    if mn in ('ldmia', 'stmia'): mn = mn[:3]
    if mn == 'stmdb' and ops[0] == 'sp!': mn, ops = 'push', ops[1:]
    if mn == 'ldm' and ops[0] == 'sp!': mn, ops = 'pop', ops[1:]
    if mn == 'adr' and False: pass
    if (mn.startswith('ldc') or mn.startswith('stc')) and len(ops) == 4 and ops[3].startswith('{'): ops[3] = '{raw}'
    if mn in ('mrc', 'mcr', 'mrc2', 'mcr2', 'cdp', 'cdp2') and len(ops) == (5 if mn[0] == 'm' else 5): ops.append('#0')
    ops = [re.sub(r'#-0\b', '#0', o) for o in ops]
    ops = [str_imm(o) for o in ops]
    if mn == 'msr' and ops[0] in ('apsr', 'iapsr', 'eapsr', 'xpsr'): ops[0] += '_nzcvq'
    return mn, ops

def str_imm(o):
    if o == '[pc]': return '[pc, #0]'
    m = re.fullmatch(r'#(-?)(0x[0-9a-f]+|\d+)', o)
    return '#' + m[1] + str(int(m[2], 0)) if m else o


def compare(words, place, diffs):
    m, l = model(words, place), llvm(words)
    for w in words:
        a, b = m[w], l[w]
        if a in ('undefined', 'unpredictable'):
            # Coprocessors 8, 9, 14 and 15 are Arm's, and none exists in Armv8.0-M.
            if a == 'undefined' and re.search(r' p(8|9|14|15),', b): continue
            if a == 'undefined' and re.match(r'(soft )?(udf|trap|__brkdiv0)', b): continue
            if b != 'invalid' and not (a == 'unpredictable' and b.startswith('soft')):
                diffs[f'{a}, LLVM reads: {b.removeprefix("soft ").split(" ")[0]}'].append((w, b))
            continue
        h1, h2 = int(w[:4], 16), int(w[4:] or '0', 16)
        if h1 & 0xec00 == 0xec00 and h1 >> 8 & 3 != 3 and h2 >> 9 & 7 == 5:
            # Floats. Only whether there is such an instruction is compared here, and the rest by single.py.
            # In place of one that doesn't exist, the model has an access of coprocessor 10.
            there, theirs = 'number=10' not in a, b != 'invalid'
            if there != theirs and not re.match('(soft )?(ldc|stc)', b): diffs[f'float: model {"reads" if there else "has none"}, LLVM {b.removeprefix("soft ").split(" ")[0]}'].append((w, b))
            continue
        # Numbers 8, 9 and 12 to 15 count as an access too, which always faults.
        if re.search(r'number=(8|9|12|13|14|15) ', a): continue
        ours = text(parse(a)[1])
        # STC without an index or a change of its base. The access is checked before it is undefined.
        if b == 'invalid' and ours[0].startswith('stc') and h1 & 0x1e0 == 0: continue
        if b == 'invalid': diffs[f'{ours[0]}, LLVM reads nothing'].append((w, ' '.join([ours[0], ', '.join(ours[1])]))); continue
        # LLVM warns of LDRD and STRD that move SP, which compilers use and the manual allows.
        if ours[0] in ('ldrd', 'strd') and '[sp' in b and b.endswith('!'): b = b.removeprefix('soft ')
        if b.startswith('soft '): diffs[f'{ours[0]}, LLVM calls it unpredictable'].append((w, b)); continue
        theirs = tidy(b)
        ours = (ours[0], [re.sub(r'#-0\b', '#0', o) for o in ours[1]])
        if ours[0].startswith(('add', 'sub', 'mov', 'mvn', 'cmp', 'cmn', 'tst', 'teq', 'and', 'orr', 'orn', 'eor', 'bic', 'adc', 'sbc', 'rsb')):
            ours = (ours[0], [('#' + str(int(o[1:]) % 2**32)) if o.startswith('#') else o for o in ours[1]])
            theirs = (theirs[0], [('#' + str(int(o[1:]) % 2**32)) if re.fullmatch(r'#-?\d+', o) else o for o in theirs[1]])
        # ADD Rd, SP, Rd and ADD Rd, Rd, SP share an encoding.
        if ours[0] == theirs[0] == 'add' and sorted(ours[1]) == sorted(theirs[1]) and 'sp' in ours[1]: continue
        if tuple(map(str, ours)) != tuple(map(str, theirs)):
            diffs[f'{ours[0]} against {theirs[0]}'].append((w, f'{ours} / {theirs}'))


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    rnd = random.Random(seed)
    narrow = [f'{w:04x}' for w in range(0xe800)]
    # Registers 13 and 15 are common in the checks, and random fields seldom make a valid word.
    wide = set()
    for h in range(0xe800, 0x10000):
        for _ in range(per):
            x = rnd.getrandbits(16)
            if rnd.random() < .5: x = x | 0xf000 if rnd.random() < .5 else x & 0x0fff
            if rnd.random() < .3: x |= 0x0f00
            if rnd.random() < .2: x &= ~0x00f0
            wide.add(f'{h:04x}{x:04x}')
    wide |= {f'f3ef8{x:03x}' for x in range(0x1000)} | {f'f38{n:x}{x:04x}' for n in (0, 13) for x in range(0x8000, 0x9000)}
    wide |= {f'f3{b:x}f8{x:03x}' for b in (0xa, 0xb) for x in range(0x1000)} | {f'e97f{x:04x}' for x in range(0xe900, 0xea00)}
    # Floats are few of these, so take more, and leave out LLVM's coprocessor loads with numbers 10 and 11.
    wide |= {f'{0xec00 | rnd.getrandbits(12) & 0x13ff:04x}{rnd.getrandbits(16) & 0xf1ff | 0xa00:04x}' for _ in range(per * 1500)}
    wide = sorted(wide - {'f3af802a'})  # the mark in llvm()
    chunks = [narrow[i::2] for i in range(2)] + [wide[i::6] for i in range(6)]
    diffs = collections.defaultdict(list)
    with ThreadPoolExecutor(4) as ex: list(ex.map(lambda c: compare(c, '', diffs), chunks))
    print(f'{len(narrow)} narrow and {len(wide)} wide encodings compared, seed {seed}')
    stricter = [k for k in diffs if k.startswith('unpredictable')]
    print(f'{sum(len(diffs.pop(k)) for k in stricter)} that the model calls unpredictable and LLVM reads')
    for k, v in sorted(diffs.items(), key=lambda x: -len(x[1])): print(f'{len(v):7} {k}: {v[0][0]} {v[0][1]}'[:230])
    return 1 if diffs else 0


if __name__ == '__main__': sys.exit(main())
