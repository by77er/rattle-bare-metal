#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make cases for a board and, for QEMU, run them there.

    simulator.py [SEED [COUNT]]             run cases on QEMU's mps2-an505
    simulator.py --pico OUT [SEED [COUNT]]  write cases.h for a Pico 2 (see README.md)
"""
import os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
FLAGS = ['-mcpu=cortex-m33', '-mthumb', '-mfloat-abi=hard', '-mfpu=fpv5-sp-d16']


def generate(base, seed, count, out):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['arm-none-eabi-gcc', '-c', *FLAGS, HERE / 'block.S', '-o', f'{d}/block.o'], check=True)
        subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', f'{d}/block.o', f'{d}/block.bin'], check=True)
        after = [l.split()[0] for l in subprocess.run(['arm-none-eabi-nm', f'{d}/block.o'], capture_output=True, text=True, check=True).stdout.splitlines() if l.endswith(' after')][0]
        with open(out, 'w') as f:
            subprocess.run(['node', '--stack-size=8000', HERE / 'generate.js', f'{d}/block.bin', hex(base), str(seed), str(count)], stdout=f, check=True, cwd=HERE,
                           env=dict(os.environ, AFTER=str(int(after, 16)), MODEL='../out/m33.js'))


def main():
    a = sys.argv[1:]
    if a and a[0] == '--pico': return generate(0x20070000, *(a[2:] + ['1', '400'][len(a) - 2:])[:2], a[1])
    seed, count = (a + ['1', '200'][len(a):])[:2]
    with tempfile.TemporaryDirectory() as d:
        generate(0x10380000, seed, count, f'{d}/cases.h')
        subprocess.run(['arm-none-eabi-gcc', *FLAGS, '-O1', '-ffreestanding', '-nostdlib', '-w', f'-I{d}', '-Wl,-Ttext=0x10000000,-Tdata=0x10200000,--section-start=.vectors=0x10000000,-Ttext=0x10000100',
                        HERE / 'simulator.c', '-o', f'{d}/cases.elf', '-lgcc'], check=True)
        r = subprocess.run(['timeout', '30', 'qemu-system-arm', '-M', 'mps2-an505', '-nographic', '-monitor', 'none', '-serial', 'none', '-semihosting-config', 'enable=on,target=native', '-kernel', f'{d}/cases.elf'],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip())
        sys.exit(r.returncode)


if __name__ == '__main__': main()
