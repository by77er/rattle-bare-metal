#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile random MIR programs with the proved compiler, run them on QEMU's Cortex-M33, and compare
with an interpreter of MIR that is written here on its own.

    qemu.py [PROGRAMS] [SEED]

ANTT_HOME is Rattle's `antt` folder, as for check.sh, which has to have run once. It needs `antt`,
clang, lld and qemu-system-arm. A program has up to four functions, which call each other and
themselves, and a generic one in a copy for each type. What is compared: where the run ends, its
result, every local of the first function, and memory. Nothing outside the room for frames may change.
Half the programs are for 32-bit pointers, and half for 64-bit ones. Some have little room, and have to
stop where they run out of it. Calls of the platform use memory as if it were registers, since the code
is the same for both.
"""
import json, os, pathlib, random, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 40
assert COUNT <= 60  # that fit below the frames
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
LABELS, CODE, SLOT, FRAME_AT, FRAME, ROOM, BUFFER_AT, BUFFER = 0x1000f000, 0x10010000, 0x8000, 0x10200100, 256, 0x4000, 0x10210000, 96
INTS = ['u8', 'i8', 'u16', 'i16', 'u32', 'i32', 'u64', 'i64']
ABORTS = ['user_abort', 'stack_overflow', 'heap_overflow', 'type_overflow', 'table_overflow']
MATH = ['add', 'sub', 'mul', 'bit_and', 'bit_or', 'bit_xor', 'bit_nand', 'min', 'max']
BOOLS = ['bit_and', 'bit_or', 'bit_xor', 'bit_nand']
MODED = ['add', 'sub', 'mul', 'div', 'rem', 'shl', 'shr', 'min', 'max', 'abs']  # the operators that take a mode
TESTS = ['eq', 'ne', 'lt', 'le', 'gt', 'ge']
MOST = 4000  # statements in one run
r = random.Random(SEED)


def bits(ty): return 1 if ty == 'bool' else int(ty[1:])
def size(ty, word): return word if ty == 'ptr' else 1 if ty == 'bool' else bits(ty) // 8
def signed(ty, n): return n - (1 << bits(ty)) if ty[0] == 'i' and n >> (bits(ty) - 1) else n


# ## MIR, by itself

class Exit(Exception): pass
class Return(Exception): pass
class Abort(Exception): pass
class Fault(Exception): pass
class Long(Exception): pass


class Run:
    """One call. `whole` has the size of each function's frame, and `left` the room after this one's."""
    def __init__(self, program, name, values, left, whole):
        f, generic = program['functions'][name[0]], name[1]
        self.program, self.left, self.whole = program, left, whole
        self.types = [generic if t == 'T' else t for t in f['parameters'] + f['variables']]
        self.locals = list(values) + [None] * len(f['variables'])
        self.code, self.memory, self.word = f['body'], program['memory'], program['word']

    def result(self):
        try: self.body(self.code)
        except Return as e: return e.args[0]
        raise Fault

    def read(self, o):
        n = self.locals[o[1]] if o[0] == 'copy' else o[2]
        if n is None: raise Fault
        return n
    def type_of(self, o): return self.types[o[1]] if o[0] == 'copy' else o[1]

    def compute(self, op, mode, a, b):
        ty, x, y = self.type_of(a), self.read(a), self.read(b)
        if op in TESTS:
            if ty != 'ptr' and ty != 'bool': x, y = signed(ty, x), signed(ty, y)
            return int({'eq': x == y, 'ne': x != y, 'lt': x < y, 'le': x <= y, 'gt': x > y, 'ge': x >= y}[op])
        if op == 'three_way':
            if ty != 'ptr': x, y = signed(ty, x), signed(ty, y)
            return ((x > y) - (x < y)) % 256
        if op == 'bit_and': return x & y
        if op == 'bit_nand': return (1 << bits(ty)) - 1 - (x & y)
        if op in ('shl', 'shr'):
            x, y = signed(ty, x), signed(self.type_of(b), y)
            if mode == 'wrapping': y %= bits(ty)
            if not 0 <= y < bits(ty): raise Fault
            return (x << y if op == 'shl' else x >> y) % (1 << bits(ty))
        if op == 'bit_or': return x | y
        if op == 'bit_xor': return x ^ y
        x, y = signed(ty, x), signed(ty, y)
        if op in ('div', 'rem'):
            if y == 0: raise Fault
            n = abs(x) // abs(y) * (-1 if (x < 0) != (y < 0) else 1)
            if op == 'rem':
                if mode == 'strict' and signed(ty, n % (1 << bits(ty))) != n: raise Fault
                n = x - n * y
        else: n = {'add': x + y, 'sub': x - y, 'mul': x * y, 'min': min(x, y), 'max': max(x, y)}[op]
        return self.fitted(ty, mode, n)

    def fitted(self, ty, mode, n):
        wrapped = n % (1 << bits(ty))
        if mode == 'strict' and signed(ty, wrapped) != n: raise Fault
        return wrapped

    def unary(self, op, mode, a):
        ty, x = self.type_of(a), self.read(a)
        if op == 'not': return (1 << bits(ty)) - 1 - x
        return self.fitted(ty, mode, -signed(ty, x) if op == 'neg' else abs(signed(ty, x)))

    def place(self, p):
        at, more = self.read(('copy', p[1])) - BUFFER_AT, p[4]
        if more:
            n = signed(self.type_of(more[2]), self.read(more[2]))
            if more[0] == 'element' and n >= more[1]: raise Fault
            at += n * size(p[2], self.word)
        if not p[3] and (at % size(p[2], self.word)): raise Fault
        if at < 0 or at + size(p[2], self.word) > BUFFER: raise Fault
        return at

    def body(self, statements):
        for s in statements: self.statement(s)

    def statement(self, s):
        kind = s[0]
        self.program['steps'] += 1
        if self.program['steps'] > MOST: raise Long
        if kind == 'set': self.locals[s[1]] = self.read(s[2])
        elif kind == 'op': self.locals[s[1]] = self.compute(*s[2:])
        elif kind == 'unary': self.locals[s[1]] = self.unary(*s[2:])
        elif kind == 'cast':
            own, n = self.type_of(s[4]), self.read(s[4])
            self.locals[s[1]] = self.fitted(s[3], 'strict' if s[2] == 'cast' else 'wrapping', n if own == 'bool' else signed(own, n))
        elif kind == 'call':
            values, left = [self.read(o) for o in s[3]], self.left - self.whole[s[2]]
            self.program['calls'] += 1
            if left <= 0: raise Abort(1)
            self.locals[s[1]] = Run(self.program, s[2], values, left, self.whole).result()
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
        elif kind == 'switch':
            ty, bits = self.type_of(s[1]), self.read(s[1])
            if ty in ('bool', 'ptr'): raise Fault  # `as_bits` gives a number for integers alone
            for keys, arm in s[2]:  # the first arm whose keys hold the bits, or the last arm
                if keys is None or bits in keys: self.body(arm); break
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


def finish(case, whole, left):
    case.update(memory=bytearray(case['buffer']), steps=0, calls=0)
    run = Run(case, (0, None), case['arguments'], left, whole)
    try: end = dict(label=0, value=run.result())
    except Abort as e: end = dict(label=1 + e.args[0], value=None)
    return dict(end, locals=run.locals, memory=case['memory'])


# ## Random programs

def value(ty):
    n = bits(ty)
    return r.choice([0, 1, (1 << n) - 1, 1 << (n - 1), (1 << (n - 1)) - 1, r.getrandbits(n), r.getrandbits(n), r.getrandbits(min(n, 7))]) % (1 << n)


POINTERS = 2  # of each function, the last of which may be unaligned


def signature():
    """First how deep calls may still go, then pointers, and then the rest."""
    return dict(parameters=['u32'] + ['ptr'] * POINTERS + [r.choice(INTS + ['bool']) for _ in range(r.randrange(1, 5))], result=r.choice(INTS + ['bool']))


def fill(f, functions, word):
    """A body: each local that is no parameter gets a value at once. Each loop has a counter and a test."""
    given = f['parameters']
    word_type = 'u32' if word == 4 else 'u64'
    variables = [r.choice(INTS) for _ in range(4)] + ['bool', 'bool']
    counters = len(given) + len(variables)
    types = given + variables + ['u32', 'bool'] * 2 + ['bool', 'u32', word_type]
    test, deeper, index = len(types) - 3, len(types) - 2, len(types) - 1
    own = list(range(1 + POINTERS, counters))
    result, loops = f['result'], [0]

    def operand(ty):
        if ty == 'ptr': return ('copy', r.randrange(1, 1 + POINTERS))
        have = [x for x in own if types[x] == ty]
        return ('copy', r.choice(have)) if have and r.random() < .75 else ('constant', ty, value(ty))

    def place():
        """Maybe in an array, or some steps on. With what has to run before."""
        unaligned, t, before, more = r.random() < .4, r.choice(INTS), [], None
        if r.random() < .5:
            n = r.randrange(1, 16 // size(t, word) + 1); k = r.choice([k for k in (1, 2, 4, 8) if k <= n])
            by = ('constant', word_type, r.randrange(n))
            if r.random() < .6: by = ('copy', index); before = [('op', index, 'bit_and', '', operand(word_type), ('constant', word_type, k - 1))]
            more = ('element', n, by) if r.random() < .6 else ('further', 0, by if r.random() < .6 else ('constant', 'i' + word_type[1:], r.randrange(-1, 2) % (1 << 8 * word)))
        return before, ('deref', POINTERS if unaligned else r.randrange(1, POINTERS), t, unaligned, more)

    def leave(around):
        k = r.random()
        if around and k < .7: return ('exit', r.randrange(len(around)))
        return ('return', operand(result)) if k < .95 else ('abort', r.randrange(5))

    def call():
        if r.random() < .3:
            x = r.choice(own); t = types[x]
            return [('call', x, (len(functions), t), [operand('bool'), operand(t), operand(t)])]
        k = r.randrange(len(functions)); g = functions[k]
        have = [x for x in own if types[x] == g['result']]
        if not have: return []
        # Aligned pointers for aligned parameters, and how deep to go last.
        pointers = [('copy', r.randrange(1, POINTERS)) for _ in range(POINTERS - 1)] + [operand('ptr')]
        return [('op', test, 'ne', '', ('copy', 0), ('constant', 'u32', 0)), ('if', ('copy', test), [
            ('op', deeper, 'sub', 'wrapping', ('copy', 0), ('constant', 'u32', 1)),
            ('call', r.choice(have), (k, None), [('copy', deeper)] + pointers + [operand(t) for t in g['parameters'][1 + POINTERS:]])], [])]

    def one(depth, around):
        k = r.random()
        if k < .1: x = r.choice(own); return [('set', x, operand(types[x]))]
        if k < .25: return call()
        if k < .45:
            x = r.choice([x for x in own if types[x] != 'bool']); ty = types[x]
            mode, k = 'strict' if r.random() < .1 else 'wrapping', r.random()
            if k < .5: return [('op', x, r.choice(MATH), mode, operand(ty), operand(ty))]
            if k < .6 and ty != 'u64' and ty != 'i64':
                return [('op', x, r.choice(['div', 'rem']), mode, operand(ty), ('constant', ty, value(ty) or 7) if r.random() < .9 else operand(ty))]
            if k < .7:
                by = r.choice(INTS); return [('op', x, r.choice(['shl', 'shr']), mode, operand(ty), ('constant', by, r.randrange(bits(ty))) if r.random() < .5 or mode == 'strict' else operand(by))]
            if k < .8: return [('unary', x, 'not', '', operand(ty))]
            if k < .85 and ty[0] == 'i': return [('unary', x, r.choice(['neg', 'abs']), 'strict', ('constant', ty, r.randrange(1 << (bits(ty) - 1))) if r.random() < .8 else operand(ty))]
            if k < .9 and ty[0] == 'i': return [('unary', x, 'abs', 'wrapping', operand(ty))]
            if k < .92: return [('cast', x, 'cast', ty, operand('bool'))]
            if k < .95: return [('cast', x, 'cast', ty, ('constant', r.choice(INTS), r.randrange(128)))]
            return [('cast', x, 'truncating_cast', ty, operand(r.choice(INTS)))]
        if k < .6:
            small = [x for x in own if types[x] == 'i8']
            if small and r.random() < .2: ty = r.choice(INTS + ['ptr']); return [('op', r.choice(small), 'three_way', '', operand(ty), operand(ty))]
            x = r.choice([x for x in own if types[x] == 'bool'])
            if r.random() < .1: return [('op', x, r.choice(TESTS), '', operand('ptr'), operand('ptr'))]
            if r.random() < .2: return [('op', x, r.choice(BOOLS + TESTS), '', operand('bool'), operand('bool'))] if r.random() < .8 else [('unary', x, 'not', '', operand('bool'))]
            ty = r.choice(INTS); return [('op', x, r.choice(TESTS), '', operand(ty), operand(ty))]
        if k < .67:
            before, p = place(); have = [x for x in own if types[x] == p[2]]
            return before + [('load', r.choice(have), p)] if have else []
        if k < .70:
            have = [x for x in own if types[x] == ('i32' if word == 4 else 'i64')]
            if not have: return []
            width = r.choice([1, 2, 4]); at = ('constant', r.choice(['u32', 'u64', 'i32']), BUFFER_AT + width * r.randrange(BUFFER // width))
            if r.random() < .5: return [('peek', r.choice(have), width, at)]
            small = [x for x in own if types[x] in ('u8', 'u16', 'u32') and size(types[x], word) <= width]
            what = ('copy', r.choice(small)) if small and r.random() < .7 else ('constant', r.choice(['u32', 'u64']), r.getrandbits(8 * width))
            return [('poke', r.choice(have), width, at, what)]
        if k < .75: before, p = place(); return before + [('store', p, operand(p[2]))]
        if depth == 0: return []
        if k < .80:
            yes, no = some(depth - 1, around), some(depth - 1, around)
            if r.random() < .5: r.choice([yes, no]).append(leave(around))
            return [('if', operand('bool'), yes, no)]
        if k < .86:
            # A key too large for the type is never it, and an arm may have no keys at all.
            ty = r.choice(INTS); o = operand(ty)
            key = lambda: r.choice([r.randrange(4), r.randrange(4), value(ty), (1 << bits(ty)) + r.randrange(4)])
            def arm():
                b = some(depth - 1, around)
                if r.random() < .3: b.append(leave(around))
                return b
            keys = lambda: [key() for _ in range(r.randrange(4))] + ([o[2]] if o[0] == 'constant' and r.random() < .4 else [])
            return [('switch', o, [(keys(), arm()) for _ in range(r.randrange(1, 4))] + [(None, arm())])]
        if k < .92 or loops[0] == 2: return [('block', some(depth - 1, ['block'] + around))]
        i = counters + 2 * loops[0]; loops[0] += 1
        return [('set', i, ('constant', 'u32', r.randrange(1, 5))), ('block', [('loop', [
            ('op', i + 1, 'eq', '', ('copy', i), ('constant', 'u32', 0)), ('if', ('copy', i + 1), [('exit', 1)], []),
            ('op', i, 'sub', 'wrapping', ('copy', i), ('constant', 'u32', 1))] + some(depth - 1, ['loop', 'block'] + around))])]

    def some(depth, around): return [s for _ in range(r.randrange(1, 5)) for s in one(depth, around)]

    first = [('set', x, ('constant', types[x], value(types[x]))) for x in range(len(given), counters)]
    f['variables'] = types[len(given):]
    f['body'] = first + [s for _ in range(2) for s in some(2, [])] + [('return', operand(result))]


# fn pick<T>(first: bool, a: T, b: T) -> T { let mut c = b; if first { c = a; } c }
PICK = dict(parameters=['bool', 'T', 'T'], result='T', variables=['T'], body=[
    ('set', 3, ('copy', 2)), ('if', ('copy', 0), [('set', 3, ('copy', 1))], []), ('return', ('copy', 3))])


def make(word):
    functions = [signature() for _ in range(r.randrange(1, 4))]
    for f in functions: fill(f, functions, word)
    given = functions[0]['parameters']
    arguments = [r.randrange(5)] + [BUFFER_AT + 8 * r.randrange(1, 10) for _ in range(POINTERS - 1)] + [BUFFER_AT + r.randrange(8, BUFFER - 16)]
    arguments += [value(t) for t in given[1 + POINTERS:]]
    names = [(k, None) for k in range(len(functions))] + [(len(functions), t) for t in INTS + ['bool']]
    return dict(functions=functions + [PICK], arguments=arguments, word=word, buffer=bytes(r.getrandbits(8) for _ in range(BUFFER)), names=names)


# `fibonacci` of Examples.antt.
def minus(x, n): return ('op', x, 'sub', 'wrapping', ('copy', 0), ('constant', 'u32', n))
FIBONACCI = dict(arguments=[12], word=4, buffer=bytes(BUFFER), names=[(0, None)], functions=[dict(parameters=['u32'], result='u32', variables=['bool', 'u32', 'u32'], body=[
    ('op', 1, 'lt', '', ('copy', 0), ('constant', 'u32', 2)), ('if', ('copy', 1), [('return', ('copy', 0))], []),
    minus(2, 1), ('call', 2, (0, None), [('copy', 2)]), minus(3, 2), ('call', 3, (0, None), [('copy', 3)]),
    ('op', 2, 'add', 'wrapping', ('copy', 2), ('copy', 3)), ('return', ('copy', 2))])])

nowhere = dict.fromkeys([(k, t) for k in range(5) for t in [None, 'bool'] + INTS], 0)
assert finish(FIBONACCI, nowhere, 1)['value'] == 144
cases = [FIBONACCI]
while len(cases) < COUNT:
    case = make(4 if len(cases) % 2 == 0 else 8)
    try: finish(case, nowhere, 1)
    except (Fault, Long): continue  # the theorem says nothing of faults
    if case['calls'] < r.randrange(4): continue
    cases.append(case)


# ## The same, for AnTT

def ty(t): return 'Ty.bool' if t == 'bool' else 'raw_pointer' if t == 'ptr' else '(Ty.generic 0)' if t == 'T' else f'(Ty.int RattleLanguage.Syntax.{t})'
def operand(o): return f'(Operand.copy {o[1]})' if o[0] == 'copy' else f'(Operand.constant {ty(o[1])} {o[2]})'
def place(p):
    at = ('(unaligned %s)' if p[3] else '%s') % f'(Place.deref (Operand.copy {p[1]}) {f"(Ty.array {ty(p[2])} {p[4][1]})" if p[4] and p[4][0] == "element" else ty(p[2])})'
    return f'(Place.{"element_of" if p[4][0] == "element" else "further"} {at} {operand(p[4][2])})' if p[4] else at
def body(b, types): return '(' + ' ⨾ '.join([statement(s, types) for s in b] + ['Body.skip']) + ')'
def arms(a, types):
    keys, b = a[0]
    if keys is None: return f'(Arms.otherwise {body(b, types)})'
    return f'(Arms.arm {listed([str(k) for k in keys])} {body(b, types)} {arms(a[1:], types)})'
def listed(l): return '[ ' + ', '.join(l) + ' ]' if l else '[]'
TERMS = INTS + ['bool']


def named(op, mode): return f'(RattleLanguage.Syntax.{op} {mode})' if op in MODED else f'RattleLanguage.Syntax.{op}'


USED = set()  # the kinds of statement the cases hold, so that coverage can be read off a run


def statement(s, types):
    kind = s[0]
    USED.add(kind)
    if kind == 'set': return f'assign {s[1]} (Rvalue.operand {operand(s[2])})'
    if kind == 'op':
        op = named(s[2], 'strict' if s[2] in ('min', 'max') else s[3])
        o = s[4]; t = types[o[1]] if o[0] == 'copy' else o[1]
        return f'assign {s[1]} (binary {op} {ty(t)} {operand(s[4])} {operand(s[5])})'
    if kind == 'unary':
        o = s[4]; t = types[o[1]] if o[0] == 'copy' else o[1]
        return f'assign {s[1]} (Rvalue.unary {named(s[2], s[3])} {ty(t)} {operand(o)})'
    if kind == 'cast':
        o = s[4]; t = types[o[1]] if o[0] == 'copy' else o[1]
        return f'assign {s[1]} (Rvalue.{s[2]} {ty(t)} {ty(s[3])} {operand(o)})'
    if kind == 'call':
        generic = f'[ known {TERMS.index(s[2][1])} ]' if s[2][1] else '[]'
        return f'Statement.call {s[1]} (RattleLanguage.Syntax.function {s[2][0]} {generic}) [ {", ".join(map(operand, s[3]))} ]'
    if kind == 'load': return f'assign {s[1]} (load {place(s[2])})'
    if kind == 'store': return f'Statement.store {place(s[1])} {operand(s[2])}'
    if kind in ('peek', 'poke'):
        name = f'{"read" if kind == "peek" else "write"}_register_{8 * s[2]}'
        return f'assign {s[1]} (Rvalue.intrinsic (RattleLanguage.Syntax.system_call "{name}") [ {", ".join(map(operand, s[3:]))} ])'
    if kind == 'if': return f'Statement.cond {operand(s[1])} {body(s[2], types)} {body(s[3], types)}'
    if kind == 'switch': return f'Statement.switch {operand(s[1])} {arms(s[2], types)}'
    if kind in ('block', 'loop'): return f'Statement.{kind} {body(s[1], types)}'
    if kind == 'exit': return f'Statement.exit {s[1]}'
    if kind == 'return': return f'Statement.return {operand(s[1])}'
    return f'Statement.abort {ABORTS[s[1]]}'


def function(f):
    generic = 'T' in f['parameters']
    terms = '[]' if generic else '[ ' + ', '.join(f'type_term {ty(t)}' for t in TERMS) + ' ]'
    return f"""record {{
  generics = record {{ parameter_count = {int(generic)}; terms = {terms} }};
  parameters = [ {', '.join(map(ty, f['parameters']))} ]; result = {ty(f['result'])};
  variables = [ {', '.join(map(ty, f['variables']))} ];
  body = {body(f['body'], f['parameters'] + f['variables'])};
}}"""


def callee(name): return f'(record {{ id = {name[0]}; generic_args = {f"[ scalar {ty(name[1])} ]" if name[1] else "[]"} }})'


text = '''from Prim.Native.Nat use ℕ, ◌+◌
from RattleDenotation.Context use Context
from RattleLanguage.Options use bind, traverse
use RattleLanguage.Syntax
from RattleLanguage.Syntax use Arms, Body, Function, FunctionId, Operand, Place, Statement, Ty, assign, binary, known, load, raw_pointer, strict, type_term, unaligned, wrapping, ◌⨾◌,
    heap_overflow, stack_overflow, table_overflow, type_overflow, user_abort
from RattleLanguage.Syntax use AbortKind, Rvalue
from RattleLanguage.Target use Target, bits64
from RattleLanguage.Types use scalar
from RattleLanguage.Value use Callee
from ThumbLowering.Examples use context, cortex_m
from ThumbLowering.Homes use Home
from ThumbLowering.Instances use Instance, instance_of, whole
from ThumbLowering.Linking use code_at, starts_at
from native.List use get_elem?
from std.List use List, [], map, ◌++◌, ◌∷◌
from std.Option use Option, none, some

abbrev wide : Context
wide = record context { declarations = record context.declarations { target = record cortex_m { pointer_size = bits64 } } }

abbrev stop : AbortKind → ℕ
stop = elim [ user_abort ↦ %d | stack_overflow ↦ %d | heap_overflow ↦ %d | type_overflow ↦ %d | table_overflow ↦ %d ]

-- Where the first function starts, the size of each frame, the first function's homes, and the code.
abbrev made : Context → (at : ℕ) → (FunctionId → Option Function) → Callee → List Callee → Option (List ℕ)
made own at functions first names =
    bind (code_at own.declarations functions names at stop) λ code.
    bind (starts_at own.declarations functions names at first) λ start.
    bind (traverse (instance_of own.declarations functions) names) λ them.
    bind (instance_of own.declarations functions first) λ it.
    some (start ∷ map whole them ++ map (λ (h : Home). h.offset) it.homes ++ code)

''' % tuple(LABELS + 16 * k for k in range(1, 6))
for n, case in enumerate(cases):
    for k, f in enumerate(case['functions']): text += f'abbrev f{n}_{k} : Function\nf{n}_{k} = {function(f)}\n\n'
    text += f"abbrev g{n} : FunctionId → Option Function\ng{n} = get_elem? {listed([f'f{n}_{k}' for k in range(len(case['functions']))])}\n\n"
    text += f"abbrev case{n} : Option (List ℕ)\ncase{n} = made {'context' if case['word'] == 4 else 'wide'} {CODE + n * SLOT} g{n} {callee((0, None))} {listed([callee(c) for c in case['names']])}\n\n"
text += 'pub cases : List (Option (List ℕ))\ncases = [ ' + ', '.join(f'case{n}' for n in range(COUNT)) + ' ]\n'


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
    made = [[int(x) for x in re.findall(r'\d+', part)] for part in re.split(r'\bsome\b', out)[1:]]
    if len(made) != COUNT: sys.exit(f'{COUNT - len(made)} programs have no code')
    image, halfwords = bytearray(), 0
    for n, (case, numbers) in enumerate(zip(cases, made)):
        names, main = case['names'], case['functions'][0]
        case['types'] = main['parameters'] + main['variables']
        case['start'], numbers = numbers[0], numbers[1:]
        whole, numbers = dict(zip(names, numbers)), numbers[len(names):]
        case['homes'], code = numbers[:1 + len(case['types'])], numbers[1 + len(case['types']):]
        assert 2 * len(code) <= SLOT and whole[0, None] <= FRAME
        halfwords += len(code)
        image += b'\0' * (n * SLOT - len(image)) + b''.join(h.to_bytes(2, 'little') for h in code)
        # A frame has to end before the limit, so the last byte of the room is never used.
        case['room'] = ROOM if n % 3 < 2 else whole[0, None] + sum(r.choices(list(whole.values()), k=r.randrange(1, 4))) + r.choice([0, 0, 1, 1, 50])
        frame = bytearray(r.getrandbits(8) for _ in range(FRAME))
        frame[:4] = LABELS.to_bytes(4, 'little')
        for t, v, at in zip(case['types'], case['arguments'], case['homes'][1:]): frame[at:at + size(t, case['word'])] = v.to_bytes(size(t, case['word']), 'little')
        case['frame'] = frame[:whole[0, None]] + bytes(FRAME - whole[0, None])
        case['main'] = whole[0, None]
        case['after'] = finish(case, whole, case['room'] - whole[0, None])
    (d / 'code.bin').write_bytes(image)
    rows = lambda name, key, n: f'static const unsigned char {name}[][{n}] = {{' + ','.join('{' + ','.join(map(str, c[key])) + '}' for c in cases) + '};\n'
    row = lambda name, numbers: f'static const unsigned {name}[] = {{{",".join(map(str, numbers))}}};\n'
    (d / 'cases.h').write_text(f'#define COUNT {COUNT}\n#define FRAME {FRAME}\n#define BUFFER {BUFFER}\n#define FRAME_AT {FRAME_AT}\n#define BUFFER_AT {BUFFER_AT}\n'
                               + row('code_at', (c['start'] for c in cases)) + row('room', (c['room'] for c in cases)) + row('own', (c['main'] for c in cases))
                               + rows('frames', 'frame', FRAME) + rows('buffers', 'buffer', BUFFER))
    (d / 'code.S').write_text('.section .cases, "ax"\n.incbin "code.bin"\n')
    call('clang', '--target=thumbv8m.main-none-eabi', '-mcpu=cortex-m33', '-mfloat-abi=soft', '-O1', '-ffreestanding', '-nostdlib', '-fuse-ld=lld', '-I', '.', '-T', HERE / 'image.ld',
         HERE / 'start.S', HERE / 'main.c', 'code.S', '-o', 'image.elf', cwd=d)
    q = subprocess.run(['timeout', '30', 'qemu-system-arm', '-M', 'mps2-an505', '-nographic', '-monitor', 'none', '-serial', 'none', '-semihosting-config', 'enable=on,target=native', '-kernel', d / 'image.elf'],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    lines = (q.stdout + q.stderr).split('\n')
    bad = 0
    for n, case in enumerate(cases):
        got, after = lines[n].split() if n < len(lines) else [], case['after']
        if len(got) != 4: print(f'case {n}: QEMU said {" ".join(got)!r}'); bad += 1; break
        frame, memory = bytes.fromhex(got[2]), bytes.fromhex(got[3])
        have = [int.from_bytes(frame[at:at + size(t, case['word'])], 'little') for t, at in zip([case['functions'][0]['result']] + case['types'], case['homes'])]
        wrong = []
        if int(got[0], 16) != after['label']: wrong.append(f'left for label {int(got[0], 16)}, not {after["label"]}')
        if int(got[1], 16): wrong.append('wrote outside its room')
        if after['value'] is not None and have[0] != after['value']: wrong.append(f'result {have[0]:#x}, not {after["value"]:#x}')
        wrong += [f'local {x} {a:#x}, not {b:#x}' for x, (a, b) in enumerate(zip(have[1:], after['locals'])) if b is not None and a != b]
        if memory != after['memory']: wrong.append('memory')
        if wrong: bad += 1; print(f'case {n} (pointers of {case["word"]} bytes): ' + '; '.join(wrong))
    ends = [c['after']['label'] for c in cases]
    print(f'{COUNT} programs, {halfwords * 2} bytes of code, {sum(c["calls"] for c in cases)} calls; {sum(e == 0 for e in ends)} returned, '
          f'{sum(e == 2 for e in ends)} ran out of room and {sum(e not in (0, 2) for e in ends)} aborted: {bad or "none"} different')
    # What the cases actually held, so that the claim that a construct is under test can be checked.
    print('of MIR: ' + ', '.join(sorted(USED)))
    sys.exit(bad > 0)
