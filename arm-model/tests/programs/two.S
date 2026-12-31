@ SPDX-License-Identifier: Apache-2.0
@ Start-up for programs that both processors run from address 0, each with a stack of its own.
    .syntax unified
    .cpu cortex-m33
    .thumb
    .section .vectors, "a"
    .word 0x20080000, reset, nmi, hard, spin, spin, spin, spin, 0, 0, 0, spin, 0, 0, spin, tick
    .rept 52
    .word irq
    .endr
    .text
    .thumb_func
    .globl reset
reset:
    mov.w r0, #0xd0000000
    ldr r0, [r0]                @ which processor this is
    lsls r1, r0, #14
    mov r2, sp
    subs r2, r2, r1             @ 16 KiB apart
    mov sp, r2
    bl main
1:  wfi
    b 1b
    .thumb_func
spin: b spin
    .weak nmi, hard, tick, irq
    .thumb_set nmi, spin
    .thumb_set hard, spin
    .thumb_set tick, spin
    .thumb_set irq, spin
