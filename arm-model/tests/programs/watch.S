@ SPDX-License-Identifier: Apache-2.0
@ One load, store or other instruction under watchpoints, which DebugMonitor notes. See debug.py.
    .syntax unified
    .cpu cortex-m33
    .thumb
    .equ in, 0x20000300         @ what the test wants
    .equ out, 0x20000380        @ and what comes of it
    .section .text
    .word 0x20002000, reset, spin, spin, spin, spin, spin, spin, 0, 0, 0, spin, monitor
    .rept 51
    .word spin
    .endr
    .thumb_func
spin: b spin
    .thumb_func
reset:
    ldr r0, =in
    ldr r1, =0xe000e000
    ldr r2, [r0, #0x38]
    str r2, [r1, #0xe04]        @ DAUTHCTRL
    ldr r2, [r0, #0x3c]
    str r2, [r1, #0xdfc]        @ DEMCR
    ldr r3, =0xe0001020
    ldm r0!, {r4-r11}           @ four values and four functions
    str r4, [r3]
    str r5, [r3, #0x10]
    str r6, [r3, #0x20]
    str r7, [r3, #0x30]
    ldr r4, [r0], #4            @ the address, two values and the instruction
    ldr r6, [r0], #4
    ldr r7, [r0], #4
    ldr r2, [r0], #4
    ldr r0, [r0]
    cbz r0, 1f
    cpsid i
1:  str r8, [r3, #8]
    str r9, [r3, #0x18]
    str r10, [r3, #0x28]
    str r11, [r3, #0x38]
    dsb
    isb
    blx r2
    .globl back, after
back:
    dsb                         @ now every match is there
    isb
    cpsie i
after:
    ldr r1, =out
    ldr r0, [r3, #8]
    str r0, [r1], #4
    ldr r0, [r3, #0x18]
    str r0, [r1], #4
    ldr r0, [r3, #0x28]
    str r0, [r1], #4
    ldr r0, [r3, #0x38]
    str r0, [r1], #4
    movs r0, #1
    str r0, [r1, #0x10]
    .globl finish
finish: b finish
    .thumb_func
monitor:
    ldr r1, =out
    ldr r0, [r1, #0x10]
    adds r0, #1
    str r0, [r1, #0x10]         @ how often it ran
    ldr r0, [sp, #24]
    str r0, [r1, #0x14]         @ where
    ldr r2, =0xe000ed30
    ldr r0, [r2]
    str r0, [r2]
    str r0, [r1, #0x18]         @ and why, which is DFSR
    dsb
    bx lr
    .pool
    .balign 16
    .globl table
table:
    .macro one op:vararg
    .balign 16
    \op
    dsb
    isb
    bx lr
    .endm
    one nop.w
    one ldrb.w r5, [r4]
    one ldrh.w r5, [r4]
    one ldr.w r5, [r4]
    one strb.w r6, [r4]
    one strh.w r6, [r4]
    one str.w r6, [r4]
    one ldrd r5, r7, [r4]
    one strd r6, r7, [r4]
    one ldm.w r4, {r5, r7}
