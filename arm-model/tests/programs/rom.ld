MEMORY { ROM (rx) : ORIGIN = 0, LENGTH = 0x4300  RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 0x40000 }
SECTIONS {
  .text : { *(.vectors) *(.text*) *(.rodata*) } > ROM
  .bss 0x20000000 (NOLOAD) : { *(.bss*) *(COMMON) } > RAM
  .data : { *(.data*) } > RAM
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
