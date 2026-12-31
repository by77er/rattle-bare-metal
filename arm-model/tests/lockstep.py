#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the model with QEMU, step by step, on exceptions, security states and memory protection.

    lockstep.py [SEED] [COUNT] [SHOW]

With FLOATS=1 in the environment, the programs use floats too.

Each scenario is a random program for both security states, with handlers, on the board mps2-an505,
whose Cortex-M33 has the Security Extension. QEMU runs it one step at a time under its debugger, and
the model (lockstep.js) runs next to what QEMU did. The registers must agree after each step, and
memory at the end.
"""
import json, os, pathlib, random, re, socket, struct, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
S, NS = 0x10020000, 0x00220000
BANKED = ['msp_ns', 'msp_s', 'psp_ns', 'psp_s', 'primask_ns', 'primask_s', 'control_ns', 'control_s', 'basepri_ns',
          'basepri_s', 'faultmask_ns', 'faultmask_s', 'msplim_ns', 'msplim_s', 'psplim_ns', 'psplim_s']


class Qemu:
    def __init__(self, elf, machine='mps2-an505'):
        self.path = tempfile.mktemp(suffix='.gdb')
        self.p = subprocess.Popen(['qemu-system-arm', '-M', machine, '-display', 'none', '-serial', 'null', '-monitor', 'none', '-S',
                                   '-kernel', elf, '-chardev', f'socket,path={self.path},server=on,wait=off,id=g',
                                   '-gdb', 'chardev:g'], stderr=subprocess.DEVNULL)
        for _ in range(200):
            try: self.s = socket.socket(socket.AF_UNIX); self.s.connect(self.path); break
            except OSError: time.sleep(.02)
        self.s.settimeout(3); self.buf = b''
        self.cmd('qSupported:xmlRegisters=arm')
        names, n = {}, 0
        for f in re.findall('href="(.*?)"', self.cmd('qXfer:features:read:target.xml:0,ffb')):
            for m in re.finditer(r'<reg name="(.*?)"([^>]*)', self.cmd(f'qXfer:features:read:{f}:0,ffb')):
                k = re.search(r'regnum="(\d+)"', m[2])
                n = int(k[1]) if k else n
                names[m[1]] = n; n += 1
        self.names = names

    def cmd(self, c):
        c = c.encode(); self.s.sendall(b'$' + c + b'#%02x' % (sum(c) & 255)); return self.reply()

    def more(self):
        got = self.s.recv(65536)
        if not got: raise ConnectionError('QEMU ended')
        self.buf += got

    def reply(self):
        while b'$' not in self.buf: self.more()
        self.buf = self.buf[self.buf.index(b'$') + 1:]
        while self.buf.find(b'#') < 0 or len(self.buf) < self.buf.index(b'#') + 3: self.more()
        r, _, self.buf = self.buf.partition(b'#'); self.buf = self.buf[2:]; self.s.sendall(b'+')
        return r.decode('latin1')

    def reg(self, name): return int.from_bytes(bytes.fromhex(self.cmd(f'p{self.names[name]:x}')), 'little')
    def floats(self): return [x for i in range(16) for x in struct.unpack('<2I', bytes.fromhex(self.cmd(f'p{self.names[f"d{i}"]:x}')))]
    def set(self, name, v): assert self.cmd(f'P{self.names[name]:x}={struct.pack("<I", v).hex()}') == 'OK', name
    def general(self): return list(struct.unpack('<17I', bytes.fromhex(self.cmd('g')[:136])))
    def read(self, a, n):
        out = ''
        while n: k = min(n, 1024); out += self.cmd(f'm{a:x},{k:x}'); a += k; n -= k
        return out
    def write(self, a, b):
        for i in range(0, len(b), 1024): assert self.cmd(f'M{a + i:x},{len(b[i:i+1024]):x}:{b[i:i+1024].hex()}') == 'OK', hex(a)
    def close(self): self.p.kill(); self.p.wait(); os.path.exists(self.path) and os.unlink(self.path)


# ## Programs

def program(rnd):
    floats = os.environ.get('FLOATS')
    r = rnd.random
    lab = [0]

    def label(): lab[0] += 1; return f'l{lab[0]}'
    def put(reg, v): return f' movw {reg},#{v & 0xffff}\n movt {reg},#{v >> 16 & 0xffff}\n'
    def store(addr, v, a='r0', b='r1'): return put(a, addr) + put(b, v) + f' str {b},[{a}]\n'
    prio = lambda: rnd.choice([0, 0x20, 0x40, 0x60, 0x80, 0xa0, 0xc0, 0xff]) | rnd.choice([0, 0, 0, 0x10])
    prios = lambda: sum(prio() << 8 * i for i in range(4))
    size = rnd.choice([0x20, 0x40, 0x100, 0x1000, 0x10000])
    where = lambda secure: rnd.choice([S, S + 0x10000, S + 0x20000 - 0x200] if secure and r() < .8 else [NS, NS + 0x10000, NS + 0x20000 - 0x200])

    def region(secure, bank):  # one MPU region
        base = where(secure) & ~31; end = base + rnd.choice([0, 0x20, 0x1000, 0x8000, 0xffe0])
        o = 0xe002e000 if bank == 'other' else 0xe000e000
        n = rnd.randrange(8)
        return (store(o + 0xd98, n) + store(o + 0xd9c, base | rnd.randrange(32)) +
                store(o + 0xda0, (end & ~31) | rnd.randrange(8) << 1 | (r() < .9)))

    def scs(secure):
        o = 0xe000e000 if not secure or r() < .6 else 0xe002e000
        view = secure and o == 0xe000e000
        k = rnd.randrange(17)
        irq = 1 << rnd.randrange(8)
        if k == 0: return store(o + 0x200, irq | (1 << rnd.randrange(8)))  # pend
        if k == 1: return store(o + 0x280, irq)
        if k == 2: return store(o + 0x400 + 4 * rnd.randrange(2), prios())
        if k == 3: return store(o + 0xd04, rnd.choice([1 << 28, 1 << 26, 1 << 31, 1 << 27, 1 << 25, 1 << 28 | 1 << 26]))
        if k == 4: return store(o + 0xd24, rnd.randrange(16) << 16)
        if k == 5: return store(o + 0xd14, rnd.choice([0, 8, 16, 24, 0x100, 0x118, 0x200, 0x418, 2, 0x3ff]))
        if k == 6: return store(o + 0xd18 + 4 * rnd.randrange(3), prios())
        if k == 7: return store(o + 0xd0c, 0x05fa0000 | rnd.randrange(8) << 8 | (rnd.randrange(8) << 13 if r() < .5 else 0))
        if k == 8: return region(secure, 'own' if view or not secure else 'other')
        if k == 9: return store(o + 0xd94, rnd.randrange(8))
        if k == 10 and secure: return store(0xe000e380, rnd.getrandbits(8))
        if k == 11 and secure and r() < .4:
            base = where(r() < .5) & ~31
            return store(0xe000edd8, rnd.randrange(2, 8)) + store(0xe000eddc, base) + store(0xe000ede0, base + rnd.choice([0, 0x100, 0xffe0]) | rnd.randrange(4))
        # QEMU lets STIR reach Secure interrupts for Non-secure code, which the architecture doesn't.
        if k == 12 and view: return store(o + 0xf00, rnd.randrange(10))
        if k == 13: return store(o + 0x100 if r() < .8 else o + 0x180, rnd.getrandbits(8))
        if k == 14: return store(o + 0xd28, 0xffffffff) if r() < .5 else store(0xe000ede4, 0xff)
        # QEMU shows HFSR to Non-secure code even where only Secure code should see it.
        a = o + rnd.choice([0xd04, 0xd24, 0xd28, 0xd2c if view else 0xd04, 0xd0c, 0xd14, 0xd18, 0xd1c, 0xd20, 0x400, 0x404, 0x200, 0x300, 0x100,
                            0xd90, 0xd94, 0xd98, 0xd9c, 0xda0, 0x380, 0xde4, 0xde8, 0xd34, 0xd38, 0xd08, 0xd10])
        return put('r0', a) + f' ldr r{rnd.randrange(8, 12)},[r0]\n'

    special = ['msp', 'psp', 'primask', 'basepri', 'basepri_max', 'faultmask', 'control', 'msplim', 'psplim', 'ipsr', 'xpsr', 'apsr', 'iapsr']
    other = ['msp_ns', 'psp_ns', 'primask_ns', 'basepri_ns', 'faultmask_ns', 'control_ns', 'msplim_ns', 'psplim_ns', 'sp_ns']

    def float_op(secure):
        o = 0xe000e000
        a, b, c = (rnd.choice([0, 1, 2, 5, 14, 15, 16, 17, 31]) for _ in range(3))
        return rnd.choice([
            f' vadd.f32 s{a},s{b},s{c}\n', f' vmul.f32 s{a},s{b},s{c}\n', f' vdiv.f32 s{a},s{b},s{c}\n', f' vmov.f32 s{a},#1.5\n',
            f' vmov s{a},r2\n vcvt.f32.u32 s{a},s{a}\n', f' vmov r8,s{b}\n', f' vmov s{a},r3\n', f' vsqrt.f32 s{a},s{b}\n',
            f' vldr s{a},[r{4 if secure else 5},#16]\n', f' vstr s{b},[r{6 if secure else 7},#32]\n', ' vpush {s0-s3}\n', ' vpush {s14-s18}\n vpop {s14-s18}\n',
            ' vmrs r9,fpscr\n', ' ldr r0,=0x01c00000\n vmsr fpscr,r0\n'.replace('ldr r0,=0x01c00000', 'movt r0,#0x01c0'),
            f' vcvt.s32.f32 s{a},s{b}\n', f' vcmp.f32 s{a},s{b}\n vmrs apsr_nzcv,fpscr\n', f' vcvt.f32.u32 s{a},s{a},#7\n',
            store(o + 0xf34, rnd.choice([0xc0000000, 0x80000000, 0x40000000, 0, 0xc4000000, 0x84000000, 0xd0000000])),
            store(o + 0xf3c, rnd.randrange(32) << 22), store(o + 0xd88, rnd.choice([0, 0xf00000, 0xf00000, 0x500000])),
            put('r0', o + rnd.choice([0xf34, 0xf38, 0xf3c, 0xd88])) + f' ldr r{rnd.randrange(8, 12)},[r0]\n'] + ([
                f' vlstm r{rnd.choice([4, 5, 6])}\n', f' vlldm r{rnd.choice([4, 6])}\n', ' sub sp,#0x88\n vlstm sp\n vlldm sp\n add sp,#0x88\n',
                store(o + 0xd8c, rnd.choice([0, 0xc00, 0xc00])), store(0xe002ed88, rnd.choice([0xf00000, 0x500000, 0])),
                store(0xe002ef34, rnd.choice([0x80000000, 0]))] if secure else []))

    def op(secure):
        if floats and r() < .45: return float_op(secure)
        k = r(); base = S if secure else NS
        if k < .3: return scs(secure)
        if k < .36: return f' svc #{rnd.randrange(4)}\n'
        if k < .42: return rnd.choice([' udf #1\n', ' udf.w #1\n', ' movs r1,#0\n udiv r0,r0,r1\n', ' bkpt #1\n', ' mcr p0,#0,r0,c0,c0,#0\n', ' vmov s0,r0\n'])
        if k < .52:
            a = rnd.choice(['r4', 'r5', 'r6', 'r7'])
            return rnd.choice([' ldr r8,[{0},#4]\n', ' str r1,[{0},#8]\n', ' ldr r8,[{0},#1]\n', ' strh r2,[{0},#3]\n', ' ldrd r8,r9,[{0}]\n', ' ldm {0},{{r8-r10}}\n',
                               ' stm {0},{{r1-r3}}\n', ' ldrt r8,[{0}]\n', ' strt r1,[{0}]\n', ' ldrex r8,[{0}]\n strex r9,r1,[{0}]\n', ' tt r9,{0}\n', ' ttt r9,{0}\n',
                               ' ldr r8,[{0},#2]!\n sub {0},{0},#2\n', ' add r8,{0},#2\n ldrd r9,r10,[r8]\n']).format(a) if r() < .8 or not secure else rnd.choice([' tta r9,{0}\n', ' ttat r9,{0}\n']).format(a)
        if k < .57: return put('r1', rnd.choice([0x00f00000, 0x90000000, 0x40400000, 0xe0100000, 0x10f00000, 0x60000000][:2] + [0x10f00000])) + rnd.choice([' ldr r0,[r1]\n', ' str r0,[r1]\n', ' blx r1\n'])
        if k < .65:
            n = rnd.choice(special + (other if secure else []))
            return f' mrs r{rnd.randrange(8, 12)},{n}\n'
        if k < .75:
            n = rnd.choice(special[2:7] + (other[2:6] if secure else []))
            v = rnd.randrange(4) if 'control' in n else prio() if 'basepri' in n else rnd.randrange(2)
            return f' movs r0,#{v}\n msr {n},r0\n' + (' isb\n' if r() < .5 else '')
        if k < .78:
            n = rnd.choice(['msplim', 'psplim'] + (['msplim_ns', 'psplim_ns'] if secure else []))
            return put('r0', (S if secure and 'ns' not in n else NS) + rnd.choice([0x20000, 0x21000]) - rnd.choice([0x10, 0x20, 0x28, 0x48, 0x50, 0x400])) + f' msr {n},r0\n'
        if k < .82: return rnd.choice([' cpsid i\n', ' cpsie i\n', ' cpsid f\n', ' cpsie f\n', ' cpsie if\n'])
        if k < .87: return rnd.choice([' push {r0-r3}\n', ' sub sp,#16\n', ' push {r4,lr}\n pop {r4,lr}\n', ' push {r0-r7,lr}\n', ' add sp,#8\n', ' sev\n wfe\n', ' ldr r0,[sp],#4\n', ' str r0,[sp,#-4]!\n', ' sub sp,#4\n'])
        if k < .95:
            if secure: return put('r12', NS + 0x401 - (r() < .85) + 0x100 * rnd.randrange(3)) + rnd.choice([' blxns r12\n', ' blxns r12\n', ' bxns r12\n', ' blx r12\n'])
            return put('r12', S + rnd.choice([0x801, 0x801, 0x811, 0x401, 0x805])) + ' blx r12\n'
        if k < .97: return f' it {rnd.choice(["eq", "ne", "cs", "mi"])}\n' + rnd.choice([' svc{0} #1\n', ' udf{0} #1\n']).format('XX')
        return ' subs r3,r3,#1\n adc r8,r3,r2\n dsb\n isb\n'

    def ops(secure, n):
        out = ''
        for _ in range(n):
            o = op(secure)
            m = re.search(r' it (..)', o)
            out += (o.replace('XX', m[1]) if m else o) + ' .balign 4\n'
        return out

    skip_s = ''' tst lr,#0x40
 beq 1f
 tst lr,#8
 beq 2f
 tst lr,#4
 beq 2f
 mrs r0,psp
 b 3f
2: mrs r0,msp
 b 3f
1: tst lr,#8
 beq 2f
 mrs r1,control_ns
 tst r1,#2
 beq 2f
 mrs r0,psp_ns
 b 3f
2: mrs r0,msp_ns
3: ldr r1,[r0,#24]
 adds r1,#4
 str r1,[r0,#24]
'''
    skip_ns = ''' tst lr,#0x40
 bne 3f
 tst lr,#4
 ite eq
 mrseq r0,msp
 mrsne r0,psp
 ldr r1,[r0,#24]
 adds r1,#4
 str r1,[r0,#24]
3:
'''

    def handler(secure):
        k = r(); skip = skip_s if secure else skip_ns
        if k < .5: return skip + ' bx lr\n'
        if k < .6: return ' bx lr\n'
        if k < .9: return ' push {r2,lr}\n' + ops(secure, rnd.randrange(1, 3)) + ' pop {r2,lr}\n' + skip + ' bx lr\n'
        return skip + f' eor lr,lr,#{rnd.choice([1, 4, 8, 16, 32, 64])}\n bx lr\n'

    def world(secure):
        base = S if secure else NS
        out = '.word %#x\n' % (base + 0x20000)
        out += ''.join(f'.word h{rnd.randrange(6)}+{int(r() < .985)}\n' for _ in range(31))
        out += '.org 0x400\nbody:\n'
        if secure:
            setup = [store(0xe000ed08, S), store(0xe002ed08, NS), store(0xe000edd8, 0), store(0xe000eddc, NS & ~0xffff), store(0xe000ede0, 0x3fffe1),
                     store(0xe000edd8, 1), store(0xe000eddc, S + 0x800), store(0xe000ede0, S + 0x8e3), store(0xe000edd0, 1),
                     store(0xe000e100, 0xff), store(0xe000e380, rnd.getrandbits(8)), store(0xe000ed24, rnd.choice([0, 0xf0000, 0x70000, 0x80000])),
                     store(0xe002ed24, rnd.choice([0, 0x70000])),
                     put('r0', NS + 0x20000) + ' msr msp_ns,r0\n', put('r0', NS + 0x21000) + ' msr psp_ns,r0\n', put('r0', S + 0x21000) + ' msr psp,r0\n']
            if floats: setup[1:1] = [store(0xe000ed88, 0xf00000), store(0xe002ed88, 0xf00000), store(0xe000ed8c, 0xc00)]
            # The first nine make Non-secure code possible at all.
            out += ''.join(x for i, x in enumerate(setup) if i < (12 if floats else 9) or r() < .9)
            out += ops(True, rnd.randrange(4, 16)) + put('r12', NS + 0x400) + ' bxns r12\n'
        else:
            out += ops(False, 3) + ' .balign 4\n' + rnd.choice([' bx lr\n', ' nop\n']) + ops(False, 4) + ' bx lr\n' + ops(False, 4) + ' bx lr\n'
        out += 'e: b e\n'
        out += '.org 0xc00\n' + ''.join(f'.balign 4\n.thumb_func\nh{i}:\n{handler(secure)}' for i in range(6)) + ' nop\n'
        return out

    gates = '.org 0x800\n sg\n b.w g1\n sg\n b.w g2\n.org 0x880\ng1: adds r3,#1\n bxns lr\ng2:\n' + ops(True, 1) + ' bxns lr\n'
    s = world(True)
    # The gates have a fixed place, so the body goes after them.
    s = s.replace('.org 0x400\nbody:\n', '.org 0x400\n b.w body\n' + gates + '.org 0x2000\nbody:\n').replace('.org 0xc00\n', '.org 0x4000\n')
    n = world(False).replace('.org 0x400\nbody:\n', '.org 0x400\n').replace('.org 0xc00\n', '.org 0x4000\n')
    head = '.syntax unified\n.cpu cortex-m33\n.fpu fpv5-sp-d16\n.arch_extension sec\n.thumb\n'
    return head + s, head + n


def assemble(text, tmp):
    a, o, b = tmp / 'x.s', tmp / 'x.o', tmp / 'x.bin'
    a.write_text(text)
    e = subprocess.run(['arm-none-eabi-as', '-mcpu=cortex-m33', '-mfpu=fpv5-sp-d16', str(a), '-o', str(o)], capture_output=True, text=True)
    if e.returncode: sys.exit(e.stderr[:1500])
    return o, b


def build(text, base, tmp):
    o, b = assemble(text, tmp); e = tmp / 'x.elf'
    subprocess.run(['arm-none-eabi-ld', f'-Ttext={base:#x}', '-e', '0', str(o), '-o', str(e)], check=True, capture_output=True)
    subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', str(e), str(b)], check=True)
    return b.read_bytes(), subprocess.run(['arm-none-eabi-objdump', '-d', str(e)], capture_output=True, text=True).stdout


def trace(tmp, seed, steps):
    rnd = random.Random(seed)
    s, n = program(rnd)
    s, ds = build(s, S, tmp); n, dn = build(n, NS, tmp)
    q = Qemu(str(tmp / 'boot.elf'))
    try:
        data = rnd.randbytes(0x400)
        mem = [(0x10000000, (tmp / 'boot.bin').read_bytes()), (S, s), (NS, n), (S + 0x10000, data), (NS + 0x10000, data[::-1])]
        # Until the boot code has run, all of the memory is Secure.
        for a, b in mem: q.write(a | 0x10000000, b)
        q.cmd('Z1,10000034,2'); q.cmd('c'); q.cmd('z1,10000034,2'); q.cmd('Qqemu.sstep=1')
        regs = [rnd.getrandbits(8) for _ in range(13)]
        regs[4], regs[5] = S + 0x10000, NS + 0x10000
        regs[6], regs[7] = S + 0x10200, NS + 0x10200
        for i, v in enumerate(regs): q.set(f'r{i}', v)
        q.set('sp', S + 0x20000); q.set('lr', 0xffffffff); q.set('pc', S + 0x400)
        # The vector table moves to the program, as the boot code would do it.
        floats = bool(os.environ.get('FLOATS'))
        out = dict(seed=seed, memory=[(a, b.hex()) for a, b in mem], states=[])
        for i in range(steps + 1):
            out['states'].append(q.general() + [q.reg(x) for x in BANKED] + ([q.reg('fpscr')] + q.floats() if floats else []))
            if i < steps:
                try: q.cmd('s')
                except ConnectionError:  # QEMU gives up where a processor would lock up
                    out['lockup'] = True; return out, ds + dn
                except socket.timeout: out['asleep'] = True; return out, ds + dn  # WFE with no event
        if len(sys.argv) > 3:
            for a in (0xe000ed04, 0xe000ed24, 0xe000ed28, 0xe000ed2c, 0xe000ede4, 0xe000ed0c, 0xe000ed14, 0xe000e200, 0xe000e280, 0xe000e300, 0xe000ef34, 0xe000ed38):
                print(f'{a:x}: {q.read(a, 4)}', end='  ')
        # The debugger reads as the running code would, so a block of the other state may read as zero.
        out['end'] = [(a, q.read(a, k)) for a, k in ((S + 0x10000, 0x400), (NS + 0x10000, 0x400), (S + 0x1fc00, 0x400), (NS + 0x1fc00, 0x400), (S + 0x20c00, 0x400), (NS + 0x20c00, 0x400))
                      if q.read(S if a >= S else NS, 4) == (s if a >= S else n)[:4].hex()]
    finally:
        q.close()
    return out, ds + dn


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        subprocess.run(['arm-none-eabi-gcc', '-c', str(HERE / 'boot.s'), '-o', str(tmp / 'boot.o')], check=True)
        subprocess.run(['arm-none-eabi-ld', '-Ttext', '0x10000000', '-e', '0x10000008', str(tmp / 'boot.o'), '-o', str(tmp / 'boot.elf')], check=True)
        subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', str(tmp / 'boot.elf'), str(tmp / 'boot.bin')], check=True)
        dis, lines = {}, []
        for k in range(seed, seed + count):
            try: t, dis[k] = trace(tmp, k, int(os.environ.get('STEPS', 150)))
            except (socket.timeout, ConnectionError, BrokenPipeError) as e: print('QEMU stopped answering in', k, e); continue
            lines.append(json.dumps(t))
            if os.environ.get('VERBOSE'): print('traced', k, len(t['states']), flush=True)
        if len(sys.argv) > 3:
            (HERE.parent / 'out' / 'dis.txt').write_text(dis[seed]); (HERE.parent / 'out' / 'trace.json').write_text(lines[0])
        r = subprocess.run(['node', '--stack-size=8000', str(HERE / 'lockstep.js')] + sys.argv[3:], input='\n'.join(lines), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        print(r.stdout, r.stderr[-2000:], end='')
        sys.exit(r.returncode)


if __name__ == '__main__': main()
