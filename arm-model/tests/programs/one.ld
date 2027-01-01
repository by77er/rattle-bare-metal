SECTIONS {
  . = CODE;
  .text : { *(.vectors) *(.text*) *(.rodata*) *(.ARM.*) }
  images = .;
  . = DATA;
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  . = DATA + SPACE;
  stack_top = .;
  /DISCARD/ : { *(.comment) *(.note*) }
}
