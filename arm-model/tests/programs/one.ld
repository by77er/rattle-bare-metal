SECTIONS {
  . = CODE;
  .text : { *(.vectors) *(.text*) *(.rodata*) *(.ARM.*) }
  images = .;
  . = DATA;
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  . = DATA + 0x3000;
  stack_top = .;
  /DISCARD/ : { *(.comment) *(.note*) }
}
