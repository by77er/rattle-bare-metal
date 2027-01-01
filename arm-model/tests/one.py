#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile a C program for several processors, run it on the model and on QEMU, and compare results.

    [PROGRAM=one SEED=1] one.py [PROCESSOR ...]

PROGRAM is one, or regions for the memory protection of Armv7-M.
"""
import json, os, pathlib, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
# Name of the entry in Running.antt, compiler flags, QEMU's board, and where code and data go.
CPUS = {
    'm0': (['-mcpu=cortex-m0', '-DTRAPS=0'], 'microbit', 0, 0x20000000),
    'm3': (['-mcpu=cortex-m3', '-DTRAPS=0x18'], 'mps2-an385', 0, 0x20000000),
    'm4': (['-mcpu=cortex-m4', '-mfloat-abi=hard', '-mfpu=fpv4-sp-d16', '-DFLOATS', '-DTRAPS=0x18'], 'mps2-an386', 0, 0x20000000),
    'm7': (['-mcpu=cortex-m7', '-mfloat-abi=hard', '-mfpu=fpv5-d16', '-DFLOATS', '-DTRAPS=0x18', '-DALIGNS'], 'mps2-an500', 0, 0x20000000),
    'an505': (['-mcpu=cortex-m33', '-mfloat-abi=hard', '-mfpu=fpv5-sp-d16', '-DFLOATS', '-DTRAPS=0x18'], 'mps2-an505', 0x10000000, 0x10100000),
}


PROGRAM, SEED = os.environ.get('PROGRAM', 'one'), os.environ.get('SEED', '1')


def segments(elf):
    """The parts of an ELF file that go into memory, as (address, size, bytes)."""
    b = elf.read_bytes()
    at, size, count = struct.unpack_from('<I', b, 28)[0], *struct.unpack_from('<HH', b, 42)
    for i in range(count):
        kind, offset, address, _, inside, total = struct.unpack_from('<6I', b, at + i * size)
        if kind == 1 and total: yield address, total, b[offset:offset + inside]


def name_of(job): return ' '.join(job)


def run(job):
    cpu, level = job
    flags, board, code, data = CPUS[cpu]
    with tempfile.TemporaryDirectory(delete=not os.environ.get('KEEP')) as d:
        if os.environ.get('KEEP'): print(name_of(job), d)
        elf = pathlib.Path(d) / 'one.elf'
        subprocess.run(['arm-none-eabi-gcc', '-mthumb', *flags, level, '-ffreestanding', '-nostdlib', '-fno-common', '-DRETURN_TO_THREAD=0xfffffffd', '-Wall', '-Wno-div-by-zero', '-Wno-attributes',
                        f'-Wl,--defsym=CODE={code},--defsym=DATA={data},--defsym=SPACE={0x3000 if PROGRAM == 'one' else 0x8000},--no-warn-rwx-segments', '-T', HERE / 'programs/one.ld', HERE / 'programs/one.S', HERE / f'programs/{PROGRAM}.c', f'-DSEED={SEED}', *os.environ.get('FLAGS', '').split(), '-lgcc', '-o', elf], check=True)
        nm = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run(['arm-none-eabi-nm', elf], capture_output=True, text=True, check=True).stdout.splitlines()}
        # One instruction at a time, as QEMU otherwise forgets what a trapped division should have kept.
        # A program that never ends in QEMU is cut off, and then has no results.
        q = subprocess.run(['timeout', '5', 'qemu-system-arm', '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none', '-semihosting-config', 'enable=on,target=native', '-accel', 'tcg,one-insn-per-tb=on', '-kernel', elf],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        areas = [(code, bytearray(0x10000)), (data, bytearray(0x8000))]
        for address, _, content in segments(elf):
            for base, area in areas:
                if base <= address < base + len(area): area[address - base:address - base + len(content)] = content
        (pathlib.Path(d) / 'image.json').write_text(json.dumps(dict(finish=nm['finish'], text=nm['text'], vectors=code, memory=[(b, len(a), a.hex()) for b, a in areas])))
        ours = subprocess.run(['node', '--stack-size=8000', HERE / 'one.js', cpu, f'{d}/image.json'], env=dict(os.environ, MODEL=f'../out/{cpu}.js'), capture_output=True, text=True)
        a, b = ours.stdout.split(), (q.stdout + q.stderr).split()
        name = f'{cpu} {level}'
        if a == b and len(a) > 20: return f'{name}: {len(a)} results the same, {ours.stderr.strip()}', True
        if len(a) != len(b): return f'{name}: model gives {len(a)} results, {ours.stdout[-60:]!r} {ours.stderr[-300:]!r}; QEMU {len(b)} lines, {q.returncode} {q.stderr[-60:]!r}', False
        return f'{name}: ' + ', '.join(f'result {i}: model {x} QEMU {y}' for i, (x, y) in enumerate(zip(a, b)) if x != y), False


jobs = [(c, l) for c in (sys.argv[1:] or (CPUS if PROGRAM == 'one' else ['m3', 'm4', 'm7'])) for l in os.environ.get('LEVELS', '-O0 -O1 -O2 -Os').split()]
with ThreadPoolExecutor(4) as pool: results = list(pool.map(run, jobs))
for text, _ in results: print(text)
sys.exit(not all(ok for _, ok in results))
