/* SPDX-License-Identifier: Apache-2.0 */
SECTIONS {
  . = 0x10000000;
  vectors = .;
  .flash : { *(.vectors) *(.text*) *(.rodata*) . = ALIGN(4); }
  .loaded 0x20010000 : AT(0x10000800) { *(.loaded*) . = ALIGN(4); }
  .outside 0x10001000 : AT(0x10001000) { *(.outside*) . = ALIGN(4); }
  .resume 0x20020000 : { *(.resume) }
  /DISCARD/ : { *(.ARM*) *(.comment) *(.note*) }
}
