#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Assembles the programs with LLVM into ../out, and writes the words of hello.s to
# ../hello/src/Image.antt.
set -eu
cd "$(dirname "$0")"
mkdir -p ../out
for name in hello pio dma pwm spi i2c adc; do
  clang --target=thumbv8m.main-none-eabi -c $name.s -o ../out/$name.o
  ld.lld -Ttext 0x10000000 -e 0x10000000 ../out/$name.o -o ../out/$name.elf
  llvm-objcopy -O binary ../out/$name.elf ../out/$name.bin
done
python3 -I - ../out/hello.bin ../hello/src/Image.antt <<'P'
import struct, sys
data = open(sys.argv[1], 'rb').read()
words = ['0x%08x' % w for w, in struct.iter_unpack('<I', data)]
rows = [' ∷ '.join(words[i:i + 8]) for i in range(0, len(words), 8)]
open(sys.argv[2], 'w').write('''-- SPDX-License-Identifier: Apache-2.0
-- Written by examples/build.sh: the words of hello.s, which begin at 0x10000000.
from Prim.Native.Nat use ℕ
use ArmM.World.Store
from ArmM.World.Store use Tree
from std.List use List, [], ◌∷◌

unfoldable pub words : List ℕ
words = %s ∷ []

-- How many there are.
abbrev pub size : ℕ
size = %d

-- The flash that holds them and nothing else, by the offset in it.
unfoldable pub image : Tree
unfolding words
image = Store.load Tree.blank 0 words
''' % (' ∷\n    '.join(rows), len(words)))
P
