SECTIONS {
  . = 0x10000000;
  .text : { *(.vectors) *(.text*) *(.rodata*) }
  . = 0x1000f000;
  .labels : { *(.labels) }
  . = 0x10010000;
  .cases : { *(.cases) }
  . = 0x10300000;
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  . = 0x10310000;
  stack_top = .;
  /DISCARD/ : { *(.ARM.*) *(.comment) *(.note*) }
}
