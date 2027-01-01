// SPDX-License-Identifier: Apache-2.0
// The start of an image in flash. bootrom.py puts the block that says what it is behind it.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .section .vectors, "a"
    .word   0x20081000
    .word   start
    .rept   14
    .word   trap
    .endr

    .text
    .global start
    .thumb_func
start:
    bl      main

// What the compiler calls to leave for Non-secure code at r4, with its argument in r0.
    .global __gnu_cmse_nonsecure_call
    .thumb_func
__gnu_cmse_nonsecure_call:
    push    {r5-r11, lr}
    mov     r1, r4
    mov     r2, r4
    mov     r3, r4
    mov     r5, r4
    mov     r6, r4
    mov     r7, r4
    mov     r8, r4
    mov     r9, r4
    mov     r10, r4
    mov     r11, r4
    mov     r12, r4
    msr     apsr_nzcvq, r4
    blxns   r4
    pop     {r5-r11, pc}

    .thumb_func
trap:
    // Leave the number of the exception.
    mrs     r0, ipsr
    adds    r0, #0x100
    ldr     r1, =0x20000000
    str     r0, [r1, #20]
    b       .
    .ltorg

// Where a restart by the watchdog goes on, in RAM.
    .section .resume, "ax"
    .thumb_func
resume:
    mov     r0, #0x20000000
    ldr     r1, =0x600df00d
    str     r1, [r0]
    mov     r1, sp
    str     r1, [r0, #12]
    str     r1, [r0, #20]
    b       .
    .ltorg
