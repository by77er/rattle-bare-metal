#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile random MIR bodies with the proved compiler, run them on QEMU's Cortex-M33, and compare with
an interpreter of MIR that is written here on its own.

    qemu.py [BODIES] [SEED]

ANTT_HOME is Rattle's `antt` folder, as for check.sh, which has to have run once. It needs `antt`,
clang, lld and qemu-system-arm. What is compared: where the code ends, its result, every local and
memory. Half the bodies are for 32-bit pointers, and half for 64-bit ones. Calls of the platform use
memory as if it were registers, since the code is the same for both.
"""
import json, os, pathlib, random, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 60
assert COUNT <= 120  # that fit below the frame
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
LABELS, CODE, SLOT, FRAME_AT, FRAME, BUFFER_AT, BUFFER = 0x1000f000, 0x10010000, 0x4000, 0x10200100, 256, 0x10201000, 64
INTS = ['u8', 'i8', 'u16', 'i16', 'u32', 'i32', 'u64', 'i64']
ABORTS = ['user_abort', 'stack_overflow', 'heap_overflow', 'type_overflow', 'table_overflow']
MATH = ['add', 'sub', 'mul', 'bit_and', 'bit_or', 'bit_xor']
TESTS = ['eq', 'ne', 'lt', 'le', 'gt', 'ge']
r = random.Random(SEED)


def bits(ty): return 1 if ty == 'bool' else int(ty[1:])
def size(ty, word): return word if ty == 'ptr' else 1 if ty == 'bool' else bits(ty) // 8
def signed(ty, n): return n - (1 << bits(ty)) if ty[0] == 'i' and n >> (bits(ty) - 1) else n


# ## MIR, by itself

class Exit(Exception): pass
class Return(Exception): pass
class Abort(Exception): pass
class Fault(Exception): pass


class Run:
    def __init__(self, case):
        self.types, self.locals, self.memory, self.word = case['types'], list(case['locals']), bytearray(case['buffer']), case['word']

    def read(self, o): return self.locals[o[1]] if o[0] == 'copy' else o[2]
    def type_of(self, o): return self.types[o[1]] if o[0] == 'copy' else o[1]

    def compute(self, op, mode, a, b):
        ty, x, y = self.type_of(a), self.read(a), self.read(b)
        if op in TESTS:
            if ty != 'ptr' and ty != 'bool': x, y = signed(ty, x), signed(ty, y)
            return int({'eq': x == y, 'ne': x != y, 'lt': x < y, 'le': x <= y, 'gt': x > y, 'ge': x >= y}[op])
        if op == 'bit_and': return x & y
        if op == 'bit_or': return x | y
        if op == 'bit_xor': return x ^ y
        x, y = signed(ty, x), signed(ty, y)
        n = {'add': x + y, 'sub': x - y, 'mul': x * y}[op]
        wrapped = n % (1 << bits(ty))
        if mode == 'strict' and signed(ty, wrapped) != n: raise Fault
        return wrapped

    def place(self, p):
        at = self.locals[p[1]] - BUFFER_AT
        if not p[3] and (at % size(p[2], self.word)): raise Fault
        if at < 0 or at + size(p[2], self.word) > BUFFER: raise Fault
        return at

    def body(self, statements):
        for s in statements: self.statement(s)

    def statement(self, s):
        kind = s[0]
        if kind == 'set': self.locals[s[1]] = self.read(s[2])
        elif kind == 'op': self.locals[s[1]] = self.compute(*s[2:])
        elif kind == 'load': at = self.place(s[2]); self.locals[s[1]] = int.from_bytes(self.memory[at:at + size(s[2][2], self.word)], 'little')
        elif kind == 'store': at, n = self.place(s[1]), size(s[1][2], self.word); self.memory[at:at + n] = self.read(s[2]).to_bytes(n, 'little')
        elif kind == 'peek':
            at = self.read(s[3]) - BUFFER_AT; n = int.from_bytes(self.memory[at:at + s[2]], 'little')
            self.locals[s[1]] = (n - (1 << 32) if n >> 31 else n) % (1 << 8 * self.word)  # as an `i32`
        elif kind == 'poke':
            at, n = self.read(s[3]) - BUFFER_AT, self.read(s[4])
            if n >= 256 ** s[2] or signed(self.type_of(s[4]), n) < 0: raise Fault
            self.memory[at:at + s[2]] = n.to_bytes(s[2], 'little'); self.locals[s[1]] = 0
        elif kind == 'if': self.body(s[2] if self.read(s[1]) else s[3])
        elif kind == 'block':
            try: self.body(s[1])
            except Exit as e:
                if e.args[0]: raise Exit(e.args[0] - 1)
        elif kind == 'loop':
            while True:
                try: self.body(s[1])
                except Exit as e:
                    if e.args[0]: raise Exit(e.args[0] - 1)
        elif kind == 'exit': raise Exit(s[1])
        elif kind == 'return': raise Return(self.read(s[1]))
        elif kind == 'abort': raise Abort(s[1])


# ## Random bodies

def value(ty):
    n = bits(ty)
    return r.choice([0, 1, (1 << n) - 1, 1 << (n - 1), (1 << (n - 1)) - 1, r.getrandbits(n), r.getrandbits(n), r.getrandbits(min(n, 7))]) % (1 << n)


def make(word):
    """Locals: some of each type, four pointers into the buffer, and a counter and a test for each loop."""
    types = [r.choice(INTS) for _ in range(7)] + ['bool', 'bool']
    start = [value(t) for t in types]
    pointers = len(types)
    types += ['ptr'] * 4; start += [BUFFER_AT + 8 * r.randrange(8) for _ in range(3)] + [BUFFER_AT + r.randrange(BUFFER - 8)]
    counters = len(types)
    types += ['u32', 'bool'] * 3; start += [0] * 6
    loops = [0]
    own = range(pointers)

    def operand(ty):
        have = [x for x in own if types[x] == ty]
        return ('copy', r.choice(have)) if have and r.random() < .75 else ('constant', ty, value(ty))

    def place():
        ty = r.choice(INTS)
        if r.random() < .4: return ('deref', pointers + 3, ty, True)
        return ('deref', pointers + r.randrange(3), ty, False)

    def leave(around):
        k = r.random()
        if around and k < .7: return ('exit', r.randrange(len(around)))
        return ('return', operand(result)) if k < .95 else ('abort', r.randrange(5))

    def one(depth, around):
        k = r.random()
        if k < .1: x = r.choice(own); return [('set', x, operand(types[x]))]
        if k < .45:
            x = r.choice([x for x in own if types[x] != 'bool']); ty = types[x]
            return [('op', x, r.choice(MATH), 'strict' if r.random() < .1 else 'wrapping', operand(ty), operand(ty))]
        if k < .6:
            x = r.choice([x for x in own if types[x] == 'bool'])
            if r.random() < .1: return [('op', x, r.choice(TESTS), '', ('copy', pointers + r.randrange(4)), ('copy', pointers + r.randrange(4)))]
            if r.random() < .2: return [('op', x, r.choice(MATH[3:] + TESTS), '', operand('bool'), operand('bool'))]
            ty = r.choice(INTS); return [('op', x, r.choice(TESTS), '', operand(ty), operand(ty))]
        if k < .67:
            p = place(); have = [x for x in own if types[x] == p[2]]
            return [('load', r.choice(have), p)] if have else []
        if k < .70:
            have = [x for x in own if types[x] == ('i32' if word == 4 else 'i64')]
            if not have: return []
            width = r.choice([1, 2, 4]); at = ('constant', r.choice(['u32', 'u64', 'i32']), BUFFER_AT + width * r.randrange(BUFFER // width))
            if r.random() < .5: return [('peek', r.choice(have), width, at)]
            small = [x for x in own if types[x] in ('u8', 'u16', 'u32') and size(types[x], word) <= width]
            what = ('copy', r.choice(small)) if small and r.random() < .7 else ('constant', r.choice(['u32', 'u64']), r.getrandbits(8 * width))
            return [('poke', r.choice(have), width, at, what)]
        if k < .75: p = place(); return [('store', p, operand(p[2]))]
        if depth == 0: return []
        if k < .86:
            yes, no = some(depth - 1, around), some(depth - 1, around)
            if r.random() < .5: r.choice([yes, no]).append(leave(around))
            return [('if', operand('bool'), yes, no)]
        if k < .92 or loops[0] == 3: return [('block', some(depth - 1, ['block'] + around))]
        i = counters + 2 * loops[0]; loops[0] += 1
        return [('set', i, ('constant', 'u32', r.randrange(1, 6))), ('block', [('loop', [
            ('op', i + 1, 'eq', '', ('copy', i), ('constant', 'u32', 0)), ('if', ('copy', i + 1), [('exit', 1)], []),
            ('op', i, 'sub', 'wrapping', ('copy', i), ('constant', 'u32', 1))] + some(depth - 1, ['loop', 'block'] + around))])]

    def some(depth, around): return [s for _ in range(r.randrange(1, 6)) for s in one(depth, around)]

    result = r.choice(INTS)
    body = [s for _ in range(3) for s in some(3, [])] + [('return', operand(result))]
    return dict(types=types, locals=start, result=result, body=body, word=word, buffer=bytes(r.getrandbits(8) for _ in range(BUFFER)))


def finish(case):
    run = Run(case)
    try: run.body(case['body'])
    except Return as e: return dict(label=0, value=e.args[0], locals=run.locals, memory=run.memory)
    except Abort as e: return dict(label=1 + e.args[0], value=None, locals=run.locals, memory=run.memory)


# `sum` of Examples.antt, which adds up the numbers to 1000.
SUM = dict(types=['u32', 'u32', 'bool'], locals=[1000, 7, 1], result='u32', word=4, buffer=bytes(BUFFER), body=[
    ('set', 1, ('constant', 'u32', 0)),
    ('block', [('loop', [
        ('op', 2, 'eq', '', ('copy', 0), ('constant', 'u32', 0)), ('if', ('copy', 2), [('exit', 1)], []),
        ('op', 1, 'add', 'wrapping', ('copy', 1), ('copy', 0)), ('op', 0, 'sub', 'wrapping', ('copy', 0), ('constant', 'u32', 1))])]),
    ('return', ('copy', 1))])
SUM['after'] = finish(SUM)
assert SUM['after']['value'] == 500500

cases = [SUM]
while len(cases) < COUNT:
    case = make(4 if len(cases) % 2 == 0 else 8)
    try: case['after'] = finish(case)
    except Fault: continue  # the theorem says nothing of these
    cases.append(case)


# ## The same, for AnTT

def ty(t): return 'Ty.bool' if t == 'bool' else 'raw_pointer' if t == 'ptr' else f'(Ty.int RattleLanguage.Syntax.{t})'
def operand(o): return f'(Operand.copy {o[1]})' if o[0] == 'copy' else f'(Operand.constant {ty(o[1])} {o[2]})'
def place(p): return ('(unaligned %s)' if p[3] else '%s') % f'(Place.deref (Operand.copy {p[1]}) {ty(p[2])})'
def body(b): return '(' + ' ⨾ '.join([statement(s) for s in b] + ['Body.skip']) + ')'


def statement(s):
    kind = s[0]
    if kind == 'set': return f'assign {s[1]} (Rvalue.operand {operand(s[2])})'
    if kind == 'op':
        op = f'(RattleLanguage.Syntax.{s[2]} {s[3]})' if s[2] in MATH[:3] else f'RattleLanguage.Syntax.{s[2]}'
        o = s[4]; t = case['types'][o[1]] if o[0] == 'copy' else o[1]
        return f'assign {s[1]} (binary {op} {ty(t)} {operand(s[4])} {operand(s[5])})'
    if kind == 'load': return f'assign {s[1]} (load {place(s[2])})'
    if kind == 'store': return f'Statement.store {place(s[1])} {operand(s[2])}'
    if kind in ('peek', 'poke'):
        name = f'{"read" if kind == "peek" else "write"}_register_{8 * s[2]}'
        return f'assign {s[1]} (Rvalue.intrinsic (RattleLanguage.Syntax.system_call "{name}") [ {", ".join(map(operand, s[3:]))} ])'
    if kind == 'if': return f'Statement.cond {operand(s[1])} {body(s[2])} {body(s[3])}'
    if kind in ('block', 'loop'): return f'Statement.{kind} {body(s[1])}'
    if kind == 'exit': return f'Statement.exit {s[1]}'
    if kind == 'return': return f'Statement.return {operand(s[1])}'
    return f'Statement.abort {ABORTS[s[1]]}'


text = '''from Prim.Native.Nat use ℕ, ◌+◌
from RattleDenotation.Context use Context
from RattleLanguage.Options use bind
use RattleLanguage.Syntax
from RattleLanguage.Syntax use Body, Operand, Place, Statement, Ty, assign, binary, load, raw_pointer, strict, unaligned, wrapping, ◌⨾◌,
    heap_overflow, stack_overflow, table_overflow, type_overflow, user_abort
from RattleLanguage.Syntax use AbortKind, Rvalue
from RattleLanguage.Target use Target, bits64
from ThumbLowering.Compile use body_code
from ThumbLowering.Examples use context, cortex_m, written
from ThumbLowering.Homes use Home, lay_out
from std.List use List, [], map, ◌∷◌
from std.Option use Option, none, some

abbrev wide : Context
wide = record context { declarations = record context.declarations { target = record cortex_m { pointer_size = bits64 } } }

abbrev stop : (labels : ℕ) → AbortKind → ℕ
stop labels = elim [ user_abort ↦ labels + 16 | stack_overflow ↦ labels + 32 | heap_overflow ↦ labels + 48 | type_overflow ↦ labels + 64 | table_overflow ↦ labels + 80 ]

abbrev made : Context → (at : ℕ) → Ty → List Ty → Body → Option (List ℕ × List ℕ)
made own at result types body =
    bind (lay_out own 0 (result ∷ types)) λ (homes, _).
    bind (body_code own homes body) λ piece.
    some (map (λ (h : Home). h.offset) homes, written at (piece.ops at (record { exits = λ _. 0; finish = %d; aborts = stop %d })))

''' % (LABELS, LABELS)
for n, case in enumerate(cases):
    text += f"abbrev case{n} : Option (List ℕ × List ℕ)\ncase{n} = made {'context' if case['word'] == 4 else 'wide'} {CODE + n * SLOT} {ty(case['result'])} [ {', '.join(map(ty, case['types']))} ]\n    {body(case['body'])}\n\n"
text += 'pub cases : List (Option (List ℕ × List ℕ))\ncases = [ ' + ', '.join(f'case{n}' for n in range(COUNT)) + ' ]\n'


def call(*a, **k):
    p = subprocess.run([str(x) for x in a], capture_output=True, text=True, **k)
    if p.returncode: sys.exit(f'{a[0]} failed:\n' + '\n'.join(l for l in (p.stdout + p.stderr).splitlines() if 'note:' not in l)[:3000])
    return p.stdout


with tempfile.TemporaryDirectory(delete=not os.environ.get('KEEP')) as d:
    d = pathlib.Path(d)
    if os.environ.get('KEEP'): print(d)
    project = json.loads((HERE / '../thumb/antt-project.json').read_text())
    mounts = {name: str((HERE / '../thumb' / at).resolve()) for name, at in project['mounts'].items()}
    (d / 'src').mkdir()
    (d / 'antt-project.json').write_text(json.dumps({**project, 'name': 'Cases', 'mounts': {**mounts, 'ThumbLowering': str((HERE / '../thumb').resolve())}}))
    (d / 'src/Lib.antt').write_text('pub mod Bodies\n')
    (d / 'src/Bodies.antt').write_text(text)
    out = call(os.environ.get('ANTT', 'antt'), 'nf', '--whole', 'src/Bodies.antt', 'cases', cwd=d)
    compiled = []
    for part in re.split(r'\bsome\b', out)[1:]:
        numbers = [[int(x) for x in re.findall(r'\d+', half)] for half in part.split('[]')[:2]]
        compiled.append(numbers)
    if len(compiled) != COUNT: sys.exit(f'{COUNT - len(compiled)} bodies have no code')
    code = bytearray()
    for n, (case, (homes, halfwords)) in enumerate(zip(cases, compiled)):
        assert 2 * len(halfwords) <= SLOT and len(homes) == 1 + len(case['types'])
        code += b'\0' * (n * SLOT - len(code)) + b''.join(h.to_bytes(2, 'little') for h in halfwords)
        frame = bytearray(FRAME)
        for t, v, at in zip(case['types'], case['locals'], homes[1:]): frame[at:at + size(t, case['word'])] = v.to_bytes(size(t, case['word']), 'little')
        case['frame'] = frame
    (d / 'code.bin').write_bytes(code)
    rows = lambda name, key, n: f'static const unsigned char {name}[][{n}] = {{' + ','.join('{' + ','.join(map(str, c[key])) + '}' for c in cases) + '};\n'
    (d / 'cases.h').write_text(f'#define COUNT {COUNT}\n#define FRAME {FRAME}\n#define BUFFER {BUFFER}\n#define FRAME_AT {FRAME_AT}\n#define BUFFER_AT {BUFFER_AT}\n'
                               f'static const unsigned code_at[] = {{{",".join(str(CODE + n * SLOT) for n in range(COUNT))}}};\n' + rows('frames', 'frame', FRAME) + rows('buffers', 'buffer', BUFFER))
    (d / 'code.S').write_text('.section .cases, "ax"\n.incbin "code.bin"\n')
    call('clang', '--target=thumbv8m.main-none-eabi', '-mcpu=cortex-m33', '-mfloat-abi=soft', '-O1', '-ffreestanding', '-nostdlib', '-fuse-ld=lld', '-I', '.', '-T', HERE / 'image.ld',
         HERE / 'start.S', HERE / 'main.c', 'code.S', '-o', 'image.elf', cwd=d)
    q = subprocess.run(['timeout', '30', 'qemu-system-arm', '-M', 'mps2-an505', '-nographic', '-monitor', 'none', '-serial', 'none', '-semihosting-config', 'enable=on,target=native', '-kernel', d / 'image.elf'],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    lines = (q.stdout + q.stderr).split('\n')
    bad = 0
    for n, (case, (homes, halfwords)) in enumerate(zip(cases, compiled)):
        got, after = lines[n].split() if n < len(lines) else [], case['after']
        if len(got) != 3: print(f'case {n}: QEMU said {" ".join(got)!r}'); bad += 1; break
        frame, memory = bytes.fromhex(got[1]), bytes.fromhex(got[2])
        have = [int.from_bytes(frame[at:at + size(t, case['word'])], 'little') for t, at in zip([case['result']] + case['types'], homes)]
        wrong = []
        if int(got[0], 16) != after['label']: wrong.append(f'left for label {int(got[0], 16)}, not {after["label"]}')
        if after['value'] is not None and have[0] != after['value']: wrong.append(f'result {have[0]:#x}, not {after["value"]:#x}')
        wrong += [f'local {x} {a:#x}, not {b:#x}' for x, (a, b) in enumerate(zip(have[1:], after['locals'])) if a != b]
        if memory != after['memory']: wrong.append('memory')
        if wrong: bad += 1; print(f'case {n} (pointers of {case["word"]} bytes): ' + '; '.join(wrong))
    ends = [c['after']['label'] for c in cases]
    print(f'{COUNT} bodies, {sum(len(h) for _, h in compiled) * 2} bytes of code, {sum(e == 0 for e in ends)} returned and {sum(e > 0 for e in ends)} aborted: {bad or "none"} different')
    sys.exit(bad > 0)
