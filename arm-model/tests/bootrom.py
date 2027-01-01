#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Starts both processors of the model in the RP2350's boot ROM, and follows it to an image in flash.

    bootrom.py SOURCES|ROM [SEED]

SOURCES is a folder with checkouts of Raspberry Pi's pico-bootrom-rp2350 (as `pico-bootrom`), and of the
pico-sdk and sweet-b that it names (as `rom-libs/sdk` and `rom-libs/rpi-sweet-b`). The ROM is compiled
from them for each run, without its USB and RISC-V parts. ROM is a file of 32 KB with the ROM itself, such
as one read from a chip. SIGNED=1 in the environment adds a secure boot with a signature, which takes
many minutes.

PROGRESS=n makes every run say on stderr, every n moves, where processor 0 is, how fast it goes and how
much heap it holds, and how long each stage of its setup took. The verdict comes only at the end, so for
a long run those lines are the only way to tell one that crawls from one that hangs. The signed runs
report every 250000 moves unless PROGRESS says otherwise.
"""
import hashlib, json, os, pathlib, struct, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
FLASH, BLOCK, LOADED, OUTSIDE = 0x10000000, 0x300, 0x800, 0x1000
FIELD, ORDER = 2 ** 256 - 2 ** 32 - 977, 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
START = 0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798, 0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8
SECRET, NONCE = 0x1234567890abcdef << 100 | 5, 0xfedcba987654321 << 120 | 7
WATCHDOG, MAGIC = 0x400d8000, 0xb007c0d3
PROGRESS = int(os.environ.get('PROGRESS', 0))  # moves between reports on stderr, 0 for none


def words(data): return struct.unpack(f'<{len(data) // 4}I', data)
def pack(*ws): return struct.pack(f'<{len(ws)}I', *ws)
def run(*a): return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True).stdout


def compiled(d):
    """The image, without the block that describes it."""
    run('arm-none-eabi-gcc', '-mcpu=cortex-m33', '-mthumb', '-mcmse', '-Os', '-ffreestanding', '-nostdlib', '-Wall', '-T', HERE / 'bootrom/image.ld',
        HERE / 'bootrom/image.S', HERE / 'bootrom/image.c', '-o', f'{d}/image.elf')
    image = bytearray(0x1200)
    for section, at, most in ('flash', 0, BLOCK), ('loaded', LOADED, 0x400), ('outside', OUTSIDE, 0x200):
        run('arm-none-eabi-objcopy', '-O', 'binary', '-j', '.' + section, f'{d}/image.elf', f'{d}/part')
        part = pathlib.Path(f'{d}/part').read_bytes(); assert 0 < len(part) <= most, (section, len(part))
        image[at:at + len(part)] = part
    run('arm-none-eabi-objcopy', '-O', 'binary', '-j', '.resume', f'{d}/image.elf', f'{d}/resume')
    return image


def block(image, loads, sign=None):
    """A block with an IMAGE_DEF, and with a load map and a hash or a signature if `loads`."""
    items = [0x10210142]  # an executable for Arm in Secure state, for the RP2350
    if loads:
        parts = (FLASH, FLASH, FLASH + BLOCK), (FLASH + LOADED, 0x20010000, 0x20010000 + 0x40), (FLASH + OUTSIDE, FLASH + OUTSIDE, FLASH + OUTSIDE + 0x200)
        items += [0x83000006 | 1 + 3 * len(parts) << 8, *(x for p in parts for x in p)]
        items += [0x01000247, len(items) + 3]  # SHA-256, over the block up to here
        covered = b''.join(bytes(image[low - FLASH:low - FLASH + end - to]) for low, to, end in parts) + pack(0xffffded3, *items)
        digest = hashlib.sha256(covered).digest()
        items += [0x01002109, *words(sign(digest))] if sign else [0x0000094b, *words(digest)]
    return pack(0xffffded3, *items, 0x000000ff | len(items) << 8, 0, 0xab123579)


def point(p, q):
    """The sum of two points of the curve secp256k1, where None is zero."""
    if not p or not q: return p or q
    (x, y), (u, v) = p, q
    if x == u and (y + v) % FIELD == 0: return None
    k = (3 * x * x * pow(2 * y, -1, FIELD) if p == q else (v - y) * pow(u - x, -1, FIELD)) % FIELD
    z = (k * k - x - u) % FIELD
    return z, (k * (x - z) - y) % FIELD


def times(n, p):
    s = None
    while n: s, p, n = point(s, p) if n & 1 else s, point(p, p), n >> 1
    return s


def raw(*ns): return b''.join(n.to_bytes(32, 'big') for n in ns)


def signed(digest):
    """The public key of a key for tests only, and its signature."""
    r = times(NONCE, START)[0] % ORDER
    return raw(*times(SECRET, START), r, pow(NONCE, -1, ORDER) * (int.from_bytes(digest, 'big') + r * SECRET) % ORDER)


def main():
    source, seed = pathlib.Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with tempfile.TemporaryDirectory() as d:
        usb = marks = None
        if source.is_dir():
            subprocess.run([sys.executable, '-I', HERE / 'bootrom/build.py', source, f'{d}/rom'], check=True, stdout=subprocess.DEVNULL)
            rows = [l.split() for l in run('arm-none-eabi-nm', f'{d}/rom/raw.elf').splitlines() if len(l.split()) == 3]
            names = {r[2]: int(r[0], 16) for r in rows}
            marks = f'{d}/symbols.json'  # the code symbols, by which run.js names where a processor is
            pathlib.Path(marks).write_text(json.dumps(sorted({(int(r[0], 16), r[2]) for r in rows if r[1] in 'tTwW'})))
            source, usb = f'{d}/rom/bootrom.bin', names['s_varm_crit_nsboot_start']
        image = compiled(d); jobs = []

        def scenario(name, expected, described, button=False, registers={}, fuses={}, sram=(), share=4, limit=600000, progress=PROGRESS):
            # `share`: processor 1 makes one move in so many.
            flash = bytearray(image); flash[BLOCK:BLOCK + len(described)] = described
            n = len(jobs); pathlib.Path(f'{d}/flash{n}').write_bytes(flash)
            pathlib.Path(f'{d}/job{n}').write_text(json.dumps(dict(seed=seed * 1000 + n, rom=str(source), flash=[[0, f'{d}/flash{n}']], sram=sram, button=button, usb=usb,
                                                                 registers=registers, fuses=fuses, share=share, limit=limit,
                                                                 name=name, symbols=marks, progress=progress)))
            jobs.append((name, expected, subprocess.Popen(['node', '--stack-size=8000', HERE / 'bootrom/run.js', f'{d}/job{n}'], stdout=subprocess.PIPE, text=True)))

        plain, loads = block(image, False), block(image, True)
        scenario('an image', started(0), plain)
        scenario('an image with a part for the RAM and a hash', started(43), loads)
        pathlib.Path(f'{d}/again').write_bytes(pack(1))
        scenario('an image that resets its processor once', {**started(0), 7: 2}, plain, sram=[[0x2000001c, f'{d}/again']])
        at, stack = 0x20020001, 0x20060000
        scenario('a restart by the watchdog, to code in RAM', {0: 0x600df00d, 1: 0, 3: stack, 5: stack}, plain, sram=[[at - 1, f'{d}/resume']], registers={
            WATCHDOG + 8: 1, WATCHDOG + 0x1c: MAGIC, WATCHDOG + 0x20: at ^ -MAGIC % 2 ** 32, WATCHDOG + 0x24: stack, WATCHDOG + 0x28: at})
        if usb:
            scenario('an image with a wrong hash', None, loads[:-20] + bytes([loads[-20] ^ 1]) + loads[-19:])
            scenario('the button that asks for USB', None, plain, button=True)
        if os.environ.get('SIGNED'):
            key = hashlib.sha256(raw(*times(SECRET, START))).digest()
            fuses = {**{0x40 + i: 1 for i in range(8)}, **{0x4b + i: 1 for i in range(3)}, **{0x80 + i: key[2 * i] | key[2 * i + 1] << 8 for i in range(16)}}
            for name, expected, described in ('a secure boot of a signed image', started(43), block(image, True, signed)), ('a secure boot without a signature', None, loads):
                if expected or usb:
                    scenario(name, expected, described, registers={0x40120148: 1}, fuses=fuses, share=64, limit=40000000, progress=PROGRESS or 250000)
        bad = sum([report(*job) for job in jobs])
    sys.exit(bad > 0)


def started(loaded):
    """What the image leaves. Non-secure code gets its answer only once it is allowed to ask, and only in its own memory."""
    return {0: 0x600df00d, 1: 0x600dc0de, 2: 1, 3: 0x20070000, 4: 5, 5: 0xd09e, 6: loaded, 16: -4 % 2 ** 32, 17: 5, 18: -10 % 2 ** 32}


def report(name, expected, p):
    """Whether a run went wrong. Without expected words, it should end where the ROM turns to USB."""
    r = json.loads(p.communicate()[0])
    good = r['end'] == ('image' if expected else 'usb') and all(r['mail'][k] == v for k, v in (expected or {}).items())
    print(f"{'ok   ' if good else 'WRONG'} {name}: {r['end']} after {r['moves']} moves", '' if good else r)
    return not good


if __name__ == '__main__': main()
