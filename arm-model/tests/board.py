#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Runs a program for both processors on the model, in many random orders, and compares its results.

    board.py [FIRST_SEED [COUNT]]
"""
import json, os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
EXPECTED = 'atomic=50 locked=50 echo=6c bells=5 ticks=3 gpio=10ff0 gpio2=2 enables=220 canary=76e67a00 truth=a5c3a5c3 count=1 done0=1 done1=1'
FIELDS = [x.split('=')[0] for x in EXPECTED.split()]


def main():
    first, count = (int(x) for x in (sys.argv[1:] + ['1', '12'][len(sys.argv) - 1:])[:2])
    with tempfile.TemporaryDirectory() as d:
        elf, image = f'{d}/two.elf', f'{d}/two.bin'
        subprocess.run(['arm-none-eabi-gcc', '-mcpu=cortex-m33', '-mthumb', '-O1', '-ffreestanding', '-nostdlib', '-Wall', '-T', HERE / 'programs/rom.ld',
                        HERE / 'programs/two.S', HERE / 'programs/two.c', '-o', elf], check=True)
        subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', elf, image], check=True)
        nm = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run(['arm-none-eabi-nm', elf], capture_output=True, text=True, check=True).stdout.splitlines()}
        symbols = json.dumps({'out': nm['out'], 'done': nm['out'] + 4 * FIELDS.index('done0'), 'fields': FIELDS})
        bad = 0
        for at in range(first, first + count, 3):  # three at a time
            runs = [subprocess.Popen(['node', '--stack-size=8000', HERE / 'board.js', image, symbols, str(s), '80000'], stdout=subprocess.PIPE, text=True)
                    for s in range(at, min(at + 3, first + count))]
            for r in runs:
                line = r.communicate()[0].strip()
                if EXPECTED not in line: bad += 1; print(line)
        print(f'{count - bad} of {count} orders give the expected results')
        sys.exit(bad > 0)


if __name__ == '__main__': main()
