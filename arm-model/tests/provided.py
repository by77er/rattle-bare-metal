#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare which instructions the model gives each processor with what LLVM's disassembler accepts for
its architecture: every 16-bit encoding, and a sample of the 32-bit ones.

    provided.py [SEED [COUNT]]
"""
import collections, json, pathlib, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
CPUS = [('Cortex-M0', 'thumbv6m', ''), ('Cortex-M3', 'thumbv7m', ''), ('Cortex-M4', 'thumbv7em', ''),
        ('Cortex-M23', 'thumbv8m.base', '+8msecext'), ('Cortex-M33 without DSP', 'thumbv8m.main', '+8msecext')]
seed, count = (int(x) for x in (sys.argv[1:] + ['1', '40000'][len(sys.argv) - 1:])[:2])

JS = r"""
const m = require('../out/provided.js'), T = new m.C['std.Bool.true'](), Z = new m.C['std.Bool.false']();
const f = m.G['Tests.Decoding.provided'](), out = [];
for (const l of require('fs').readFileSync(0, 'utf8').split('\n')) if (l) out.push([0, 1, 2, 3, 4, 5].map(k => m.F(f(k)(l.length > 4 ? T : Z)(parseInt(l, 16))).name === 'true' ? 1 : 0).join(''));
console.log(out.join('\n'));
"""


def model(words):
    r = subprocess.run(['node', '--stack-size=8000', '-e', JS], input='\n'.join(words), capture_output=True, text=True, cwd=HERE)
    if r.returncode: sys.exit(r.stderr[-2000:])
    return r.stdout.split()


def llvm(cpu, words):
    lines = []
    for w in words:
        hs = [w[i:i + 4] for i in range(0, len(w), 4)]
        lines.append('[' + ' '.join(f'0x{h[2:]} 0x{h[:2]}' for h in hs) + ']')
    r = subprocess.run(['llvm-mc-18', '--disassemble', '-triple=' + cpu[1] + '-none-eabi', '-mattr=' + cpu[2]], input='\n'.join(lines), capture_output=True, text=True)
    bad = {int(x) - 1 for x in re.findall(r'<stdin>:(\d+):\d+: warning: invalid', r.stderr)}
    return ['0' if i in bad else '1' for i in range(len(words))]


def name(w):
    raw = ' '.join(f'0x{w[i + 2:i + 4]} 0x{w[i:i + 2]}' for i in range(0, len(w), 4))
    r = subprocess.run(['llvm-mc-18', '--disassemble', '-triple=thumbv8m.main-none-eabi', '-mattr=+dsp,+8msecext,+fp-armv8d16sp'], input=raw, capture_output=True, text=True).stdout
    return ' '.join(r.replace('.text', '').split())


rnd = random.Random(seed)
FULL = ('Cortex-M33', 'thumbv8m.main', '+dsp,+8msecext')
narrow = [f'{w:04x}' for w in range(0xe800) if not (w >> 8 == 0xbf and w & 15)]  # LLVM reads on after IT
wide = [f'{rnd.randrange(0xe800, 0x10000):04x}{rnd.getrandbits(16) | (0xf000 if rnd.random() < .4 else 0):04x}' for _ in range(count)]
everything = narrow + wide
# Only what both take for an instruction of Cortex-M33 with everything. The decoders are compared elsewhere.
everything = [w for w, a, b in zip(everything, model(everything), llvm(FULL, everything)) if a[5] == b == '1']
chunks = [everything[i:i + 25000] for i in range(0, len(everything), 25000)]
with ThreadPoolExecutor(3) as pool:
    ours = [x for c in pool.map(model, chunks) for x in c]
    wrong = 0
    for k, theirs in enumerate(pool.map(lambda c: llvm(c, everything), CPUS)):
        diff = collections.defaultdict(list)
        for w, a, b in zip(everything, ours, theirs):
            # LLVM also takes these where there is no Security Extension.
            if a[k] != b and b == '1' and k < 3 and re.match('bl?xns|tt', name(w)): continue
            if a[k] != b: diff[name(w).split(' ')[0] if len(diff) < 400 else '?', b].append(w)
        print(f'{CPUS[k][0]}: {len(everything)} encodings, {sum(map(len, diff.values()))} different')
        for (n, b), l in sorted(diff.items(), key=lambda p: -len(p[1]))[:14]: print(f'    {n}: only {"LLVM" if b == "1" else "the model"} has it, {len(l)}, such as {l[0]}  {name(l[0])}'); wrong += 1
    sys.exit(wrong > 0)
