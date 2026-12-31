#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the compiled model with AnTT's own evaluation, on single steps from states that a number
picks. The other tests run the compiled one, which isn't proved to be the same.

    agree.py [SEED [COUNT]]
"""
import json, os, pathlib, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
seed, count = (int(x) for x in (sys.argv[1:] + ['1', '400'][len(sys.argv) - 1:])[:2])
rnd = random.Random(seed)


def code():
    k = rnd.random()
    if k < .35: return rnd.randrange(0xe800) << 16 | 0xbf00
    if k < .6: return rnd.choice([0xee00, 0xee00, 0xfe00, 0xed00]) << 16 | rnd.getrandbits(24) & 0xfff0ff | 0xa00
    return rnd.randrange(0xe800, 0x10000) << 16 | rnd.getrandbits(16) | (0xf000 if rnd.random() < .4 else 0)


cases = [(rnd.getrandbits(30), code()) for _ in range(count)]
JS = r"""
const m = require('../out/samples.js'), f = m.G['Tests.Samples.sample']();
const list = l => { const o = []; l = m.F(l); while (l.n === 2) { o.push(String(m.F(l.a0))); l = m.F(l.a1); } return o; };
for (const l of require('fs').readFileSync(0, 'utf8').split('\n')) if (l) { const [s, c] = l.split(' ').map(Number); console.log(list(m.F(f(s))(c)).join(' ')); }
"""


def compiled():
    r = subprocess.run(['node', '--stack-size=8000', '-e', JS], input='\n'.join(f'{s} {c}' for s, c in cases), capture_output=True, text=True, cwd=HERE)
    if r.returncode: sys.exit(r.stderr[-3000:])
    return [[int(x) for x in l.split()] for l in r.stdout.splitlines()]


def checked(part):
    """AnTT's normal forms, each a list of numbers."""
    with tempfile.TemporaryDirectory(dir=HERE.parent / 'out') as d:
        deps = '../../../.deps/antt-lib'
        pathlib.Path(d, 'antt-project.json').write_text(json.dumps({'name': 'Scratch', 'src': '.', 'native-extensions': ['nat'], 'mounts': {
            'std': deps, 'native': deps + '/native', 'ArmM': '../../core', 'CortexM': '../../cortex', 'RP2350': '../../chips/rp2350', 'Tests': '../../tests'}}))
        text = 'use Tests.Samples\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n'
        text += 'pub all : List (List ℕ)\nall = ' + ' ∷ '.join(f'Samples.sample {s} {c}' for s, c in part) + ' ∷ []\n'
        pathlib.Path(d, 'Lib.antt').write_text(text)
        r = subprocess.run([os.environ.get('ANTT', 'antt'), 'nf', '--whole', 'Lib.antt', 'all'], cwd=d, capture_output=True, text=True)
        if r.returncode: sys.exit(r.stderr[-3000:] or r.stdout[-3000:])
        return r.stdout


ours = compiled()
parts = [cases[i:i + 50] for i in range(0, count, 50)]
with ThreadPoolExecutor(3) as pool: texts = list(pool.map(checked, parts))
if os.environ.get('RAW'): print(texts[0][:3000])
theirs = []
for t in texts:
    # Lists print as `a ∷ b ∷ []`, and a list in a list stands in brackets of its own.
    t = t[t.index('='):] if '=' in t else t
    theirs += [[int(x) for x in re.findall(r'\d+', g)] for g in re.findall(r'\(([^()]*)\)', t)]
assert len(theirs) == count, (len(theirs), count)
bad = [(c, a, b) for c, a, b in zip(cases, ours, theirs) if a != b]
kinds = [len(a) for a in ours]
print(f'{count} steps, {count - len(bad)} the same; {sum(a[-1:] == [2] for a in ours)} of them stop')
for (s, c), a, b in bad[:5]: print(f'state {s}, code {c:#x}: compiled {a[:30]} AnTT {b[:30]}')
sys.exit(bool(bad))
