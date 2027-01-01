#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compiles the RP2350's boot ROM from Raspberry Pi's published source, the part for the Arm processors.

    build.py SOURCES OUT [ARM_SIZE]

SOURCES holds checkouts of pico-bootrom-rp2350, and of the pico-sdk and sweet-b that it names."""
import pathlib, re, subprocess, sys

SRC, OUT = (pathlib.Path(x).resolve() for x in sys.argv[1:3]); OUT.mkdir(parents=True, exist_ok=True)
ROM, SDK, SWEET = SRC / 'pico-bootrom', SRC / 'rom-libs/sdk', SRC / 'rom-libs/rpi-sweet-b'
ARM = ROM / 'src/main/arm'
ARM_SIZE = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x4a40
CC = 'arm-none-eabi-'

# ## The layout, which the source's build files compute
NSBOOT = 0x204c if ARM_SIZE == 0x4a40 else 0x200
L = dict(BOOTROM_SIZE=0x8000, BOOTRAM_SIZE=0x400, BOOTROM_ROMTABLE_SIZE=0x11c, NSBOOT_VTOR_OFFSET='-0x40', BOOTROM_ARM_SIZE=ARM_SIZE,
         BOOTROM_IDAU_EXEMPT_END=0x4300, NSBOOT_SIZE=NSBOOT, BOOTROM_RISCV_SIZE=0x7e00 - ARM_SIZE - NSBOOT, BOOTROM_SG_SIZE=0x200, BOOTROM_ARM_START=0,
         NSBOOT_RAM_START=0x50100480, NSBOOT_RAM_END=0x50101000, BOOTRAM_BASE=0x400e0000, BOOTRAM_RUNTIME_PER_CORE_SIZE=0x114,
         BOOTRAM_ALWAYS_SIZE=0xd8, BOOTRAM_PREBOOT_STACK_SIZE=0x20c, BOOTROM_RISCV_END_SIZE=16, HACK_STACK_WORDS=0, CPACR_OFFSET=0x34,
         TT_VALUE_OFFSET=0x38, ALWAYS_POINTER_OFFSET=0x3c, PARTITION_TABLE_POINTER_OFFSET=0x40, MSC_POINTER_OFFSET=0x44,
         BOOTRAM_ARM_STATIC_DATA_SIZE=0, BOOTRAM_RISCV_STATIC_DATA_SIZE=0xb0, PICOBIN_MAX_BLOCK_SIZE=0x280, PICOBIN_MAX_IMAGE_DEF_BLOCK_SIZE=0x180,
         PICOBIN_MAX_PARTITION_TABLE_BLOCK_SIZE=0x280, PARSED_BLOCK_LOOP_SIZE=0x49c, BLOCK_BUFFER_OR_SIGNATURE_WORKSPACE_SIZE=0x280, MAX_XIP_SETUP_SIZE=0x100,
         CORE0_BOOT_USBRAM_WORKSPACE_SIZE_PADDING_WORDS=0, LARGEST_BOOTSCAN_CONTEXT_SIZE=0x40, CORE0_BOOT_USBRAM_MAX_WORKSPACE_SIZE=0xc00, NSBOOT_CONFIG_SIZE=12)
L['CORE0_BOOT_USBRAM_WORKSPACE_SIZE'] = 0x280 + 0x49c * 2 + 0x40
L['NSBOOT_MSC_START'] = L['NSBOOT_RAM_START'] + 12
L['BOOTROM_ARM_END'] = L['NSBOOT_START'] = ARM_SIZE
L['NSBOOT_END'] = L['BOOTROM_RISCV_START'] = ARM_SIZE + NSBOOT
L['BOOTROM_RISCV_END'] = L['BOOTROM_SG_START'] = 0x7e00
L['BOOTROM_SG_END'] = L['SG_BOOTPATH_NEEDED_START_ROUNDUP_32'] = 0x8000
L['BOOTRAM_ARM_STATIC_DATA_START'] = 0x400e0000 + 0x400 - 0xd8
L['BOOTRAM_RISCV_STATIC_DATA_START'] = L['BOOTRAM_ARM_STATIC_DATA_START'] - 0xb0

P16 = ['sonly_text_end', 'sonly_text_end_plus_7', 's_native_default_xip_setup', '_end_of_core1_boot_path_roundup_32_plus_5', 'otp_ecc_parity_table',
       'sg_api_table', 'rq_cq_seq_table', 'sb_fe_one', 'varm_from_nsboot_func_table', 's_varm_api_get_sys_info', 's_varm_api_get_partition_table_info', 'nsboot_vm_constants']
CODE = {'s_varm_api_get_sys_info', 's_varm_api_get_partition_table_info'}


def fill(text): return re.sub(r'\$\{(\w+)\}', lambda m: str(L[m[1]] if isinstance(L[m[1]], str) else hex(L[m[1]])), text)
def run(*a, **k): return subprocess.run([str(x) for x in a], check=True, **k)


L['P16_ASSERTS_LINKER_SCRIPT'] = str(OUT / 'p16_asserts.ld')
(OUT / 'bootrom_layout.h').write_text(fill((ROM / 'src/bootrom_layout.template.h').read_text()))
(OUT / 'bootrom_arm.ld').write_text(fill((ARM / 'bootrom_arm.template.ld').read_text()))
(OUT / 'p16_asserts.ld').write_text(''.join(f'ASSERT ({p} >= 0, "{p} does not exist")\n' for p in P16))
(OUT / 'p16.h').write_text('#pragma once\n' + ''.join(f'#define P16_{p} {i:#x}\n' for i, p in enumerate(P16)))
(OUT / 'pico').mkdir(exist_ok=True)
(OUT / 'pico/config_autogen.h').write_text('#include "boards/none.h"\n')
(OUT / 'pico/version.h').write_text('#define PICO_SDK_VERSION_MAJOR 2\n#define PICO_SDK_VERSION_MINOR 2\n#define PICO_SDK_VERSION_REVISION 0\n#define PICO_SDK_VERSION_STRING "2.2.0"\n')

common = ['boot_uf2_headers', 'boot_picoboot_headers', 'boot_picobin_headers', 'pico_base_headers', 'pico_binary_info', 'hardware_claim', 'pico_stdlib_headers']
two = ['hardware_resets', 'hardware_sync', 'hardware_sync_spin_lock', 'hardware_gpio', 'hardware_irq', 'hardware_exception', 'boot_bootrom_headers', 'hardware_base', 'hardware_rcp', 'pico_platform_common',
       'pico_platform_compiler', 'pico_platform_panic', 'pico_platform_sections', 'hardware_sha256', 'pico_bootrom', 'hardware_timer', 'hardware_dcp']
includes = [OUT, ARM, ROM / 'src/main/native', ROM / 'src/common', ROM / 'src/nsboot', ROM / 'src/mini_printf', SWEET / 'include', SWEET / 'src', SDK / 'src/boards/include', SDK / 'src/rp2350/hardware_regs/include',
            SDK / 'src/rp2350/hardware_structs/include', SDK / 'src/rp2350/pico_platform/include', SDK / 'src/rp2_common/cmsis/stub/CMSIS/Core/Include',
            SDK / 'src/rp2_common/cmsis/stub/CMSIS/Device/RP2350/Include'] + [SDK / f'src/common/{x}/include' for x in common] + [SDK / f'src/rp2_common/{x}/include' for x in two]
defines = '''PICO_RP2350=1 PICO_RP2350A=0 PICO_ON_DEVICE=1 PICO_NO_HARDWARE=0 PICO_BUILD=1 PICO_NO_BINARY_INFO=1 USE_BOOTROM_GPIO=1 BOOTROM_BUILD=1 NDEBUG FEATURE_HARDENING_STEPS=1 FEATURE_RISCV_USB_BOOT=1 FEATURE_CANARIES=1
 FEATURE_UART_BOOT_SELECTABLE_INSTANCE=0 GENERAL_SIZE_HACKS=1 ASM_SIZE_HACKS=1 TAIL_CALL_HACKS=1 USE_16BIT_POINTERS=1 PICO_USE_SW_SPIN_LOCKS=0 MINI_PRINTF_BAUD=1000000 SILICON_BUILD=1 BOOTROM_ASSERT_DISABLED=1
 BREAKPOINT_AT_DEAD=1 PICO_SECURE=1 PICO_NO_FPGA_CHECK=0 PICO_USE_GPIO_COPROCESSOR=0 BOOTROM_HARDENING=1 SB_UNROLL=0 SB_SW_P256_SUPPORT=0 SB_USE_RP2350_SHA256=1 SB_FE_ASM=1 SB_HMAC_DRBG_RESEED_INTERVAL=18
 SB_HMAC_DRBG_MAX_BYTES_PER_REQUEST=128 SB_HMAC_DRBG_MAX_ENTROPY_INPUT_LENGTH=256 PICO_BARE_METAL=1 PICO_NO_CMSE=1 _POSIX_C_SOURCE=200112L'''.split()
flags = '-g -Os -fno-jump-tables -ftree-vrp -ffunction-sections -fdata-sections -flto -mthumb -std=gnu11 --param max-completely-peel-times=0 -w'.split()
M33, M23 = ['-mcpu=cortex-m33', '-mfloat-abi=soft', '-march=armv8-m.main+dsp'], ['-mcpu=cortex-m23', '-march=armv8-m.base', '-mfloat-abi=soft']
varm = [ARM / f'varm_{x}' for x in 'apis.c blocks.c boot_path.c flash_boot.c flash_permissions.c nsboot.c checked_flash.c generic_flash.c misc.S otp.c launch_image.c s_from_nsboot_wrappers.c s_from_ns_hardened_buffer_wrappers.S'.split()] + [SWEET / 'src/sb_sha256.c']
arm8 = [ARM / f'arm8_{x}' for x in 'bootrom_rt0.S misc.S s_from_ns_wrappers.c secure_gateways.S sig.c nsboot_vm.S validate_ns_buffer.S'.split()] + [ROM / 'src/main/native/native_generic_flash.c', SWEET / 'src/sb_fe_armv7.S'] + [
    SWEET / f'src/sb_{x}.c' for x in ('hmac_sha256', 'hmac_drbg', 'hkdf', 'fe', 'sw_lib')]
objects, jobs = [], []
for f in varm + arm8:
    o = OUT / (f.stem + '.o'); objects.append(o)
    jobs.append((f, subprocess.Popen([CC + 'gcc', '-c', f, '-o', o, *(M23 if f in varm else M33), *(['-Wa,-g'] if f.suffix == '.S' else []), *flags, *[f'-I{i}' for i in includes], *[f'-D{d}' for d in defines]],
                                     stderr=subprocess.PIPE, text=True)))
bad = 0
for f, p in jobs:
    e = p.communicate()[1]
    if p.returncode: bad += 1; print('==', f.name, '\n'.join(e.splitlines()[:6]))
if bad: sys.exit(1)
run(CC + 'gcc', *M33, *flags, *objects, '-o', OUT / 'raw.elf', '--specs=nosys.specs', '-nostartfiles', '-Wl,--build-id=none', '-Wl,--gc-sections', f'-Wl,--script={OUT}/bootrom_arm.ld', f'-Wl,-Map={OUT}/raw.map',
    *[f'-Wl,--undefined={p}' for p in P16], '-Wl,--undefined=software_git_revision')

# ## What the source's own scripts do to the linked code

symbols = {l.split()[2]: int(l.split()[0], 16) for l in run(CC + 'nm', OUT / 'raw.elf', capture_output=True, text=True).stdout.splitlines() if len(l.split()) == 3}
for part in ('text', 'secure_gateways'): run(CC + 'objcopy', '-O', 'binary', '-j', '.' + part, OUT / 'raw.elf', OUT / f'{part}.bin')
rom = bytearray(0x8000)
text, gates = (OUT / 'text.bin').read_bytes(), (OUT / 'secure_gateways.bin').read_bytes()
rom[:len(text)] = text; rom[0x7e00:0x7e00 + len(gates)] = gates


def half(a): return rom[a] | rom[a + 1] << 8
def put(a, *hs):
    for i, h in enumerate(hs): rom[a + 2 * i:a + 2 * i + 2] = h.to_bytes(2, 'little')


# An address that fits 16 bits stands as MOVW with its number in the list, after 0xbb.
# A constant of the redundancy coprocessor stands as an instruction of it that the compiler can't look into.
MODIFIED = [0x20a5, 0x10c3, 0x2096, 0x10e1, 0x101e, 0x1013, 0x10d0, 0x1054, 0x1097, 0x208a, 0x202f, 0x30c3]
used = set()
for a in range(0, 0x8000 - 4, 2):
    h, k = half(a), half(a + 2)
    if h == 0xf64b and k >> 12 == 3:
        name = P16[k & 0xff]; used.add(name); v = symbols[name] + (name in CODE)
        put(a, 0xf240 | v >> 12 | (v >> 11 & 1) << 10, (k >> 8 & 15) << 8 | v & 0xff | (v >> 8 & 7) << 12)
    elif h == 0xeef0 and k & 0x0ff0 == 0x0710: put(a, 0xf04f, MODIFIED[k & 15] | k >> 12 << 8)
assert used == set(P16), set(P16) - used
# The end of one function lies over a prologue that never runs.
at = symbols['sonly_varm_make_hx_bool_impl']; assert half(at) == 0xfe15 and half(symbols['s_varm_crit_core0_boot_path_entry_p2'] - 2) & 0xff80 == 0xb080
put(at + 26, 0x4058, 0xee20, 0x0710, 0xfe05, 0xc736, 0xbd0c)
# Instructions of that coprocessor wait for a random time unless their highest bit is set.
for a in range(0, 0x8000 - 4, 2):
    h, k = half(a), half(a + 2)
    if (h & 0xef00 == 0xee00 or h & 0xff50 == 0xec40) and not h & 0x1000 and k & 0x0f00 == 0x0700 and (h, k) != (0xee00, 0x0720): put(a, h | 0x1000)

# ## The table of functions, without those for RISC-V
constants = (SDK / 'src/rp2_common/boot_bootrom_headers/include/boot/bootrom_constants.h').read_text()
chars = {n: ord(a) | ord(b) << 8 for n, a, b in re.findall(r"#define (ROM_\w+)\s+ROM_TABLE_CODE\('(.)', '(.)'\)", constants)}
table, source = [], (ROM / 'src/main/riscv/rom_table.S').read_text().split('_rom_table_start:')[1].split('#endif')[1].split('_rom_table_end')[0]
for kind, code, rest in re.findall(r'^(RT_\w+)\s*\(\s*(\w+)\s*,(.*)\)\s*$', source, re.M):
    names = re.findall(r'\w+', rest); names = [n for n in names if n != 'RT_ARM_ADDR']
    address = lambda n: symbols[n] + (not kind.startswith('RT_DATA'))
    row = {'RT_FUNC_ENTRY_RISCV_AND_ARM_SEC': lambda: [5, 0, address(names[-1])], 'RT_FUNC_ENTRY_SHARED_SEC': lambda: [7, 0, 0, address(names[0])],
           'RT_FUNC_ENTRY_SHARED_SEC_NONSEC': lambda: [0x17, 0, 0, address(names[0]), address(names[1])], 'RT_FUNC_ENTRY_ARM_NONSEC': lambda: [0x10, address(names[0])],
           'RT_FUNC_ENTRY_ARM_SEC': lambda: [4, address(names[0])], 'RT_FUNC_ENTRY_RISCV': lambda: [1, 0], 'RT_DATA_ENTRY_PTR': lambda: [0x40, address(names[0])]}[kind]()
    table += [chars[code]] + row
table.append(0); print(len(table) * 2, 'bytes of table of', 0x11c)
put(0x7e00 - 16 - 0x11c, *table)
(OUT / 'bootrom.bin').write_bytes(rom)
