@ SPDX-License-Identifier: Apache-2.0
@ Stands in for the Pico SDK's file of this name, so that its float routines assemble alone.
#define SECTION_NAME(x) .text.x
#define RAM_SECTION_NAME(x) .text.x
#define WRAPPER_FUNC_NAME(x) __wrap_##x
.macro pico_default_asm_setup
    .syntax unified
    .cpu cortex-m33
    .thumb
.endm
.macro regular_func x
    .globl \x
    .type \x, %function
    .thumb_func
\x:
.endm
.macro wrapper_func x
    regular_func __wrap_\x
.endm
