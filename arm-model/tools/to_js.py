#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Turn definitions that AnTT has checked into JavaScript that runs them fast.

    antt print --standalone FILE NAME | to_js.py OUT.js

The input is core text, in which nothing is left to infer. Types and proofs are dropped, and what
is left is a lazy functional program. This is a tool for testing: it isn't proved, so its answers
are compared with AnTT's own on samples (tests/agree.py).
"""
import re, sys

sys.setrecursionlimit(100000)

DELIMS = set(' \t\n(){}[].;,@"⟨⟩')


def lex(s):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c in ' \t\n':
            i += 1
        elif c == '"':
            j = s.index('"', i + 1)
            out.append(('q', s[i + 1:j])); i = j + 1
        elif c == '.' and i and s[i - 1] not in ' (' and i + 1 < n and s[i + 1] not in ' \n':
            j = i + 1
            while j < n and s[j] not in DELIMS: j += 1
            out.append(('p', s[i + 1:j])); i = j
        elif c in '(){}[].;,@⟨⟩':
            out.append((c, c)); i += 1
        else:
            j = i
            while j < n and s[j] not in DELIMS: j += 1
            out.append(('w', s[i:j])); i = j
    out.append(('end', ''))
    return out


class Unsupported(Exception):
    pass


# Terms: ('v',x) ('g',name) ('n',k) ('lam',[x],b) ('app',f,[a]) ('let',x,e,b) ('elim',T) ('rec',[(f,e)])
# ('proj',e,f) ('type',) ('pi',x,A,B) ('star',)
TYPE = ('type',)


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0): return self.t[min(self.i + k, len(self.t) - 1)]
    def next(self): t = self.t[self.i]; self.i += 1; return t
    def eat(self, v):
        t = self.next()
        if t[1] != v or t[0] == 'q': raise Unsupported(f'expected {v}, found {t}')

    def is_word(self, w): return self.peek() == ('w', w)

    def skip_group(self, open_, close):
        depth = 0
        while True:
            k = self.next()[0]
            if k == open_: depth += 1
            elif k == close:
                depth -= 1
                if depth == 0: return
            elif k == 'end': raise Unsupported('unclosed')

    def term(self):
        k, v = self.peek()
        if (k, v) == ('w', 'λ'):
            self.next(); xs = []
            while self.peek()[0] != '.':
                k, v = self.peek()
                if k == '[': self.skip_group('[', ']')
                elif k == '(': raise Unsupported('typed binder')
                else: xs.append(self.next()[1])
            self.next()
            b = self.term()
            return ('lam', xs, b) if xs else b
        if (k, v) == ('w', 'let'):
            self.next(); x = self.next()[1]
            self.eat(':'); self.term(); self.eat('=')
            e = self.term(); self.eat('in')
            return ('let', x, e, self.term())
        if k == '⟨': raise Unsupported('path')
        if k == '[':
            self.skip_group('[', ']')
            if self.peek()[1] in ('→', '.'):
                self.next()
                return self.term()
            raise Unsupported('bracket')
        if k == '(' and self.is_binder():
            self.next(); x = self.next()[1]; self.eat(':'); a = self.term(); self.eat(')')
            if self.peek()[1] not in ('→', '×'): raise Unsupported('binder')
            arrow = self.next()[1]; b = self.term()
            return ('pi', x, a, b) if arrow == '→' else TYPE
        e = self.app()
        if self.is_word('→'):
            self.next(); return ('pi', '_', e, self.term())
        if self.is_word('×') or self.is_word('⊔'):
            self.next(); self.term(); return TYPE
        if self.is_word('∧') or self.is_word('∨'): raise Unsupported('face')
        return e

    def is_binder(self):
        return self.peek(1)[0] in ('w', 'q') and self.peek(2) == ('w', ':')

    def app(self):
        f = self.atom()
        args = []
        while True:
            k, v = self.peek()
            if k == '{':
                self.skip_group('{', '}'); continue
            if k in ('q', '(') or (k == 'w' and v not in (
                    '→', '×', '⊔', '=', ':', 'in', '↦', '|', '∧', '∨', 'where', '⊕')):
                if v == '*' and k == 'w': self.next(); continue
                args.append(self.atom())
            elif k in ('@', '⟨', '['): raise Unsupported(k)
            else: break
        if f == ('v', 'the') and len(args) >= 2: f, args = args[1], args[2:]  # `the TYPE e` is `e`
        return ('app', f, args) if args else f

    def atom(self):
        k, v = self.next()
        if k == 'q': e = ('g', v)
        elif k == '(':
            e = self.term()
            self.eat(')')
        elif k == 'w' and v == '\\nat': e = ('n', int(self.next()[1]))
        elif k == 'w' and v == 'elim':
            e = ('elim', self.next()[1])
        elif k == 'w' and v == 'record':
            self.eat('{'); fs = []; types = False
            while self.peek()[0] != '}':
                f = self.next()[1]
                sep = self.next()[1]
                if sep == ':': types = True
                fs.append((f, self.term()))
                if self.peek()[0] == ';': self.next()
            self.next()
            e = TYPE if types else ('rec', fs)
        elif k == 'w' and v == 'Type':
            self.next(); e = TYPE
        elif k == 'w' and v in ('coe', 'hcom', 'com', 'V', 'vin', 'vproj', 'Sub', 'Path', 'Ext', 'box', 'cap', 'fcoe', 'tcoe', 'inS', 'outS'):
            raise Unsupported(v)
        elif k == 'w': e = ('v', v)
        else: raise Unsupported(f'atom {k} {v}')
        while self.peek()[0] == 'p':
            e = ('proj', e, self.next()[1])
        return e


class Data:
    def __init__(self, name, params, indices):
        self.name, self.params, self.indices, self.cons = name, params, indices, []


def pis(t):
    out = []
    while t[0] == 'pi': out.append((t[1], t[2])); t = t[3]
    return out, t


def head(t):
    while t[0] == 'app': t = t[1]
    return t


def read(text):
    defs, datas, cons, records = {}, {}, {}, set()
    cur = None
    for line in text.split('\n'):
        if line.startswith('data '):
            p = Parser(lex(line[5:]))
            name = p.next()[1]; params = 0
            while p.peek()[1] != ':':
                k = p.peek()[0]
                if k == '{': p.skip_group('{', '}')
                else:
                    # one binder may name several parameters
                    p.next()
                    while p.peek()[1] != ':': p.next(); params += 1
                    depth = 1
                    while depth:
                        k = p.next()[0]
                        depth += (k == '(') - (k == ')')
            p.next()
            try: ix = len(pis(p.term())[0])
            except Unsupported: ix = 0
            cur = Data(name, params, ix); datas[name] = cur
        elif line.startswith('  "') and cur:
            p = Parser(lex(line))
            cname = p.next()[1]
            try:
                p.eat(':'); fields, _ = pis(p.term())
                rec = []
                for x, t in fields:
                    inner, end = pis(t)
                    rec.append(len(inner) if head(end) == ('g', cur.name) else None)
                cons[cname] = (cur, len(cur.cons), len(fields))
                cur.cons.append((cname, rec))
            except Unsupported as e:
                cur.cons.append((cname, None))
        elif line.startswith('"'):
            cur = None
            j = line.index('"', 1); name = line[1:j]
            m = re.match(r'( \{[^}]*\})? = ', line[j + 1:])
            if m: defs[name] = line[j + 1 + m.end():]
        elif line.startswith('record "'):
            cur = None; records.add(line[8:line.index('"', 8)])
        elif line.startswith('sealed "'):
            cur = None
            name = line[8:line.index('"', 8)]
            defs.setdefault(name, None)
        elif not line.startswith(' '): cur = None
    return defs, datas, cons, records


N = 'Prim.Native.Nat.'
OPS = {N + '◌+◌': 'add', N + '◌*◌': 'mul', N + '◌-◌': 'sub', N + '◌/◌': 'div', N + '◌%◌': 'mod',
       N + '◌^◌': 'pow', N + 'min': 'min', N + 'max': 'max', N + 'bit_and': 'band',
       N + 'bit_or': 'bor', N + 'bit_xor': 'bxor', N + 'shift_left': 'shl', N + 'shift_right': 'shr',
       N + 'log2': 'log2'}
TESTS = {'native.Bool.leb': 'le', 'native.Bool.ltb': 'lt', 'native.Bool.eqb': 'eq'}
ARITY1 = {N + 'log2'}
ERASED = re.compile(r'(^ArmM\.Base\.Bits\.(mod-bound|eq_of_.*)$)')

RUNTIME = r'''"use strict";
class Lazy { constructor(f) { this.f = f; this.v = undefined; } }
function F(x) {
  if (x instanceof Lazy) {
    if (x.f !== null) { const f = x.f; x.f = null; let v = f(); x.v = v; return v; }
    return x.v;
  }
  return x;
}
const L = f => new Lazy(f);
const SAFE = Number.MAX_SAFE_INTEGER;
const norm = b => (b <= 9007199254740991n ? Number(b) : b);
const isN = x => typeof x === 'number';
const N = {
  add(a, b) { if (isN(a) && isN(b)) { const r = a + b; if (r <= SAFE) return r; } return norm(BigInt(a) + BigInt(b)); },
  mul(a, b) { if (isN(a) && isN(b)) { const r = a * b; if (r <= SAFE) return r; } return norm(BigInt(a) * BigInt(b)); },
  sub(a, b) { if (isN(a) && isN(b)) return a > b ? a - b : 0; a = BigInt(a); b = BigInt(b); return a > b ? norm(a - b) : 0; },
  div(a, b) { if (b === 0) return 0; if (isN(a) && isN(b)) return Math.floor(a / b) - (Math.floor(a / b) * b > a ? 1 : 0); return norm(BigInt(a) / BigInt(b)); },
  mod(a, b) { if (b === 0) return a; if (isN(a) && isN(b)) return a % b; return norm(BigInt(a) % BigInt(b)); },
  pow(a, b) { if (a === 2 && b < 53) return POW2[b]; return norm(BigInt(a) ** BigInt(b)); },
  min(a, b) { return a <= b ? a : b; }, max(a, b) { return a >= b ? a : b; },
  band(a, b) { if (isN(a) && isN(b) && a <= 0xffffffff && b <= 0xffffffff) return (a & b) >>> 0; return norm(BigInt(a) & BigInt(b)); },
  bor(a, b) { if (isN(a) && isN(b) && a <= 0xffffffff && b <= 0xffffffff) return (a | b) >>> 0; return norm(BigInt(a) | BigInt(b)); },
  bxor(a, b) { if (isN(a) && isN(b) && a <= 0xffffffff && b <= 0xffffffff) return (a ^ b) >>> 0; return norm(BigInt(a) ^ BigInt(b)); },
  shl(a, b) { return norm(BigInt(a) << BigInt(b)); }, shr(a, b) { return norm(BigInt(a) >> BigInt(b)); },
  log2(a) { if (a === 0) return 0; return BigInt(a).toString(2).length - 1; },
};
const POW2 = Array.from({ length: 53 }, (_, i) => 2 ** i);
// Compare numbers that may be of either kind: a mixed == is right in JavaScript.
const missing = name => { throw new Error('not runnable: ' + name); };
'''


class Gen:
    def __init__(self, defs, datas, cons, records):
        self.defs, self.datas, self.cons, self.records = defs, datas, cons, records
        self.ids, self.terms, self.code, self.queue = {}, {}, [], []
        self.fresh = 0
        self.unsupported = {}
        self.con_ids = {}

    def gid(self, name):
        if name not in self.ids:
            self.ids[name] = f'g{len(self.ids)}'
            self.queue.append(name)
        return self.ids[name]

    def term_of(self, name):
        if name in self.terms: return self.terms[name]
        src = self.defs.get(name)
        if src is None:
            u = name + '.@unfolding'
            t = self.term_of(u) if u in self.defs else None
        else:
            p = Parser(lex(src))
            try:
                t = p.term()
                if p.peek()[0] != 'end': raise Unsupported(f'left over: {p.peek()}')
            except Unsupported as e:
                self.unsupported[name] = str(e); t = None
        self.terms[name] = t
        return t

    def arity(self, name):
        t = self.term_of(name)
        return len(t[1]) if t and t[0] == 'lam' else 0

    def var(self, x):
        self.fresh += 1
        return 'x' + str(self.fresh)

    def con(self, c):
        if c not in self.con_ids: self.con_ids[c] = f'c{len(self.con_ids)}'
        return self.con_ids[c]

    # Whether a term needs no thunk.
    def lazy(self, e, env):
        k = e[0]
        if k == 'v': return env.get(e[1], '0')
        if k == 'n': return self.num(e[1])
        if k == 'type' or k == 'pi': return '0'
        if k == 'lam': return self.val(e, env)
        if k == 'rec': return self.val(e, env)
        if k == 'g':
            if e[1] in env: return env[e[1]]
            if e[1] in self.cons and self.cons[e[1]][2] == 0: return self.val(e, env)
            if e[1] in self.datas or e[1] in self.records: return '0'
            if self.erased(e[1]): return '0'
        if k == 'app':
            h = e[1]
            if h[0] == 'g':
                if h[1] in self.datas or h[1] in self.records or self.erased(h[1]): return '0'
                if h[1] in self.cons and self.cons[h[1]][2] == len(e[2]) and h[1] != N + 'suc':
                    return self.val(e, env)
        return 'L(()=>' + self.wrap(self.val(e, env)) + ')'

    @staticmethod
    def wrap(s): return '(' + s + ')' if s.startswith('{') else s

    def erased(self, name): return bool(ERASED.match(name))

    @staticmethod
    def num(k): return str(k) if k < 2**53 else f'{k}n'

    # An expression whose value is computed as far as its head.
    def val(self, e, env):
        k = e[0]
        if k == 'v':
            j = env.get(e[1])
            if j is None: return '0'
            return f'F({j})'
        if k == 'n': return self.num(e[1])
        if k in ('type', 'pi'): return '0'
        if k == 'g': return self.call(e, [], env)
        if k == 'app': return self.call(e[1], e[2], env)
        if k == 'lam':
            env = dict(env); names = []
            for x in e[1]:
                j = self.var(x); env[x] = j; names.append(j)
            return '(' + '=>'.join(names) + '=>' + self.body(e[2], env) + ')'
        if k == 'rec':
            return '({' + ','.join(f'{self.key(f)}:{self.lazy(x, env)}' for f, x in e[1]) + '})'
        if k == 'proj':
            return f'F({self.val(e[1], env)}.{self.key(e[2])})'
        if k in ('let', 'elim'):
            return '(()=>{' + self.stmt(e, env) + '})()'
        raise Unsupported(k)

    @staticmethod
    def key(f): return '_' + ''.join(c if c.isalnum() and c.isascii() else '$%x$' % ord(c) if c != '_' else '_' for c in f)

    def body(self, e, env):
        if self.is_stmt(e): return '{' + self.stmt(e, env) + '}'
        return self.wrap(self.val(e, env))

    def is_stmt(self, e):
        if e[0] == 'let': return True
        if e[0] == 'app':
            if e[1][0] == 'elim' or e[1] == ('g', 'std.Bool.cond'): return True
            if e[1][0] in ('lam', 'let'): return True
        return False

    # Statements that return the value.
    def stmt(self, e, env):
        if e[0] == 'let':
            j = self.var(e[1]); v = self.lazy(e[2], env)
            env = dict(env); env[e[1]] = j
            return f'const {j}={v};' + self.stmt(e[3], env)
        if e[0] == 'app' and e[1] == ('g', 'std.Bool.cond') and len(e[2]) >= 4:
            _, b, x, y = e[2][:4]; rest = e[2][4:]
            if rest: x, y = ('app', x, rest), ('app', y, rest)
            return f'if({self.val(b, env)}.t===1){{{self.stmt(x, env)}}}' + self.stmt(y, env)
        if e[0] == 'app' and e[1][0] == 'app': return self.stmt(('app', e[1][1], e[1][2] + e[2]), env)
        if e[0] == 'app' and e[1][0] == 'let':
            x = self.var(e[1][1]); v = self.lazy(e[1][2], env)
            args = []; pre = ''
            for a in e[2]:
                j = self.var('a'); pre += f'const {j}={self.lazy(a, env)};'; args.append(('v', j)); env = dict(env); env[j] = j
            env2 = dict(env); env2[e[1][1]] = x
            return pre + f'const {x}={v};' + self.stmt(('app', e[1][3], args), env2)
        if e[0] == 'app' and e[1][0] == 'lam':
            xs, b = e[1][1], e[1][2]; args = e[2]; pre = ''
            n = min(len(xs), len(args)); env2 = dict(env)
            for x, a in zip(xs[:n], args[:n]):
                l = self.lazy(a, env)
                if re.fullmatch(r'x\d+|\d+', l): env2[x] = l
                else:
                    j = self.var(x); pre += f'const {j}={l};'; env2[x] = j
            if len(xs) > n: b = ('lam', xs[n:], b)
            elif len(args) > n:
                more = []
                for a in args[n:]:
                    j = self.var('a'); pre += f'const {j}={self.lazy(a, env)};'; env2[j] = j; more.append(('v', j))
                b = ('app', b, more)
            return pre + self.stmt(b, env2)
        if e[0] == 'app' and e[1][0] == 'elim': return self.elim(e[1][1], e[2], env)
        return 'return ' + self.val(e, env) + ';'

    def elim(self, T, args, env):
        d = self.datas[T]
        methods = args[d.params + 1:d.params + 1 + len(d.cons)]
        rest = args[d.params + 1 + len(d.cons) + d.indices:]
        if len(methods) < len(d.cons): raise Unsupported('elim without its cases')
        if not rest:
            j = self.var('s')
            skip = ''.join(f'{self.var("i")}=>' for _ in range(max(0, d.params + 1 + len(d.cons) + d.indices - len(args))))
            env = dict(env); env[j] = j
            return f'return {skip}{j}=>{{' + self.elim_on(d, methods, ('v', j), [], env) + '};'
        return self.elim_on(d, methods, rest[0], rest[1:], env)

    def elim_on(self, d, methods, scrut, extra, env):
        # Bind what follows the value, since a case is entered at most once.
        pre = ''; env = dict(env); xs = []
        s = self.var('s')
        recursive = any(self.uses_hyp(m, c) for m, c in zip(methods, d.cons))
        for a in extra:
            l = self.lazy(a, env)
            if re.fullmatch(r'x\d+|\d+', l): j = l
            else: j = self.var('a'); pre += f'const {j}={l};'
            v = f' {j}'; env[v] = j; xs.append(('v', v))
        if recursive:
            go = self.var('go')
            code = f'const {go}={s}=>{{' + self.cases(d, methods, s, [], env, go) + '};'
            call = f'{go}({self.val(scrut, env)})'
            for x in xs: call += f'({env[x[1]]})'
            return pre + code + 'return ' + call + ';'
        return pre + f'const {s}={self.val(scrut, env)};' + self.cases(d, methods, s, xs, env, None)

    def uses_hyp(self, m, c):
        if c[1] is None: return False
        if not any(r is not None for r in c[1]): return False
        if m[0] != 'lam': return True
        names, i = m[1], 0
        for r in c[1]:
            i += 1
            if r is not None:
                if i >= len(names): return True
                if occurs(names[i], m[2], names[i + 1:]): return True
                i += 1
        return False

    def cases(self, d, methods, s, extra, env, go):
        out = []
        nat = d.name == N + 'ℕ'
        for k, (m, (cname, rec)) in enumerate(zip(methods, d.cons)):
            if rec is None: body = f'missing({cname!r});'
            else:
                args, env2 = [], dict(env)
                pre = ''
                for i, r in enumerate(rec):
                    v = f' f{i}{s}'
                    if nat: env2[v] = self.var('p'); pre += f'const {env2[v]}=N.sub({s},1);'
                    else: env2[v] = f'{s}.a{i}'
                    args.append(('v', v))
                    if r is not None:
                        h = f' h{i}{s}'
                        if go is None: env2[h] = '0'
                        elif r == 0: env2[h] = f'L(()=>{go}(F({env2[v]})))'
                        else:
                            ys = [self.var('y') for _ in range(r)]
                            env2[h] = '(' + '=>'.join(ys) + f'=>{go}(F({env2[v]})' + ''.join(f'({y})' for y in ys) + '))'
                        args.append(('v', h))
                args += extra
                # A hypothesis is used by name more than once: bind it.
                if go is not None:
                    for i, r in enumerate(rec):
                        if r is not None:
                            h = f' h{i}{s}'; j = self.var('h'); pre += f'const {j}={env2[h]};'; env2[h] = j
                body = pre + self.stmt(('app', m, args) if args else m, env2)
            if nat: test = f'if({s}===0)' if k == 0 else ''
            elif len(d.cons) == 1: test = ''
            else: test = f'case {k}:'
            out.append(test + '{' + body + '}')
        if nat or len(d.cons) == 1: return ''.join(out)
        if not d.cons: return 'missing("empty");'
        return f'switch({s}.t){{' + ''.join(out) + '}'

    def call(self, f, args, env):
        if f[0] == 'app': return self.call(f[1], f[2] + args, env)
        if f[0] == 'g' and f[1] in env: s = f'F({env[f[1]]})'
        elif f[0] == 'g':
            name = f[1]
            if self.erased(name) or name in self.datas or name in self.records: return '0'
            if name == N + 'suc': 
                if not args: return '(x=>N.add(F(x),1))'
                return f'N.add({self.val(args[0], env)},1)'
            if name == N + 'zero': return '0'
            if name in self.cons:
                n = self.cons[name][2]
                if len(args) < n:
                    xs = [self.var('e') for _ in range(n - len(args))]
                    return '(' + '=>'.join(xs) + f'=>new {self.con(name)}(' + ','.join([self.lazy(a, env) for a in args] + xs) + '))'
                c = self.con(name)
                if n == 0: return c + '_'
                return f'new {c}(' + ','.join(self.lazy(a, env) for a in args) + ')'
            if name in OPS or name in TESTS:
                n = 1 if name in ARITY1 else 2
                if len(args) >= n:
                    a = [self.val(x, env) for x in args]
                    if name in OPS: return f'N.{OPS[name]}(' + ','.join(a) + ')'
                    op = {'le': '<=', 'lt': '<', 'eq': '=='}[TESTS[name]]
                    return f'({a[0]}{op}{a[1]}?{self.con("std.Bool.true")}_:{self.con("std.Bool.false")}_)'
            if name == N + 'compare' and len(args) >= 2:
                a, b = self.val(args[0], env), self.val(args[1], env)
                lt, eq, gt = (self.con(N + x) + '_' for x in ('lt', 'eq', 'gt'))
                return f'((a,b)=>a<b?{lt}:a==b?{eq}:{gt})({a},{b})'
            if name == 'std.Bool.cond' and len(args) >= 4:
                rest = args[4:]
                x, y = (('app', z, rest) if rest else z for z in args[2:4])
                return f'({self.val(args[1], env)}.t===1?{self.val(x, env)}:{self.val(y, env)})'
            if name in ('std.Bool.◌&&◌', 'std.Bool.◌||◌') and len(args) == 2:
                a, b = self.val(args[0], env), self.val(args[1], env)
                t, z = self.con('std.Bool.true') + '_', self.con('std.Bool.false') + '_'
                return f'({a}.t===1?{b}:{z})' if '&&' in name else f'({a}.t===1?{t}:{b})'
            if name == 'std.Bool.not' and len(args) == 1:
                return f'({self.val(args[0], env)}.t===1?{self.con("std.Bool.false")}_:{self.con("std.Bool.true")}_)'
            n = self.arity(name); g = self.gid(name)
            if n and len(args) >= n:
                s = f'{g}_(' + ','.join(self.lazy(a, env) for a in args[:n]) + ')'
                args = args[n:]
            else: s = f'{g}()'
        elif f[0] in ('elim', 'lam', 'let'):
            return '(()=>{' + self.stmt(('app', f, args) if args else f, env) + '})()'
        else: s = self.val(f, env)
        for a in args: s += f'({self.lazy(a, env)})'
        return s

    def emit(self, roots):
        for r in roots: self.gid(r)
        done = 0; out = []
        while done < len(self.queue):
            name = self.queue[done]; done += 1
            g = self.ids[name]; t = self.term_of(name)
            try:
                if t is None: raise Unsupported(self.unsupported.get(name) or self.unsupported.get(name + '.@unfolding') or 'no body')
                if t[0] == 'lam':
                    env = {}; xs = []
                    for x in t[1]: j = self.var(x); env[x] = j; xs.append(j)
                    out.append(f'// {name}\nfunction {g}_({",".join(xs)}){{{self.stmt(t[2], env)}}}\nconst {g}=()=>{"=>".join(xs)}=>{g}_({",".join(xs)});')
                else:
                    out.append(f'// {name}\nlet {g}$;const {g}=()=>{g}$===undefined?({g}$=(()=>{{{self.stmt(t, {})}}})()):{g}$;')
            except Unsupported as e:
                self.unsupported[name] = str(e)
                n = self.arity(name); xs = [self.var('u') for _ in range(n)]
                out.append(f'// {name}: {e}\nfunction {g}_(){{missing({name!r});}}\nconst {g}=()=>missing({name!r});')
        cls = []
        short = lambda c: c.rsplit('.', 1)[-1] if not c.endswith('◌') else c
        for c, i in self.con_ids.items():
            d, k, n = self.cons[c]
            ps = [f'a{q}' for q in range(n)]
            cls.append(f'class {i}{{constructor({",".join(ps)}){{{"".join(f"this.{p}={p};" for p in ps)}}}}}{i}.prototype.t={k};{i}.prototype.n={n};{i}.prototype.name={short(c)!r};' + (f'const {i}_=new {i}();' if n == 0 else ''))
        table = ','.join(f'{r!r}:{self.ids[r]}' for r in roots)
        ctab = ','.join(f'{c!r}:{i}' for c, i in self.con_ids.items())
        return RUNTIME + '\n'.join(cls) + '\n' + '\n'.join(out) + '\n' + r'''
// The whole value, with nothing left to compute.
function deep(x) {
  x = F(x);
  if (typeof x === 'object' && x !== null) {
    for (const k in x) { const v = x[k]; if (typeof v !== 'number') x[k] = deep(v); }
  }
  return x;
}
function show(x) {
  x = F(x);
  if (typeof x === 'number' || typeof x === 'bigint') return String(x);
  if (typeof x === 'function') return '<function>';
  if (x.name !== undefined && x.n !== undefined) {
    if (x.name.endsWith('∷◌')) {
      const parts = [];
      while (x.n === 2) { parts.push(show(x.a0)); x = F(x.a1); }
      return '[' + parts.join(' ') + ']';
    }
    if (x.n === 0) return x.name;
    let s = '(' + x.name; for (let i = 0; i < x.n; i++) s += ' ' + show(x['a' + i]); return s + ')';
  }
  return '{' + Object.keys(x).filter(k => k !== '_bound').map(k => k.slice(1) + '=' + show(x[k])).join(' ') + '}';
}
module.exports = { F, L, deep, show, C: {''' + ctab + '}, G: {' + table + '} };\n'


def occurs(x, e, shadow=()):
    if x in shadow: return False
    k = e[0]
    if k in ('v', 'g'): return e[1] == x
    if k == 'lam': return x not in e[1] and occurs(x, e[2])
    if k == 'app': return occurs(x, e[1]) or any(occurs(x, a) for a in e[2])
    if k == 'let': return occurs(x, e[2]) or (e[1] != x and occurs(x, e[3]))
    if k == 'rec': return any(occurs(x, b) for _, b in e[1])
    if k == 'proj': return occurs(x, e[1])
    return False


def main():
    out = sys.argv[1]; roots = sys.argv[2:]
    g = Gen(*read(sys.stdin.read()))
    js = g.emit(roots)
    open(out, 'w').write(js)
    for n, why in g.unsupported.items(): print(f'not runnable: {n}: {why}', file=sys.stderr)


main()
