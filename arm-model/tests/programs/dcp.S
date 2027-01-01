@ SPDX-License-Identifier: Apache-2.0
@ Calls the Pico SDK's routines for the double-precision coprocessor, one for each case that it finds
@ at 0x10000000: a count, then six words of arguments and the number of a routine for each. The
@ results go to 0x20000010, two words each. While they run, the timer's handler uses the coprocessor.
    .syntax unified
    .cpu cortex-m33
    .thumb
    .section .vectors, "a"
    .word 0x20040000, reset, bad, bad, bad, bad, bad, bad, 0, 0, 0, bad, 0, 0, bad, tick
    .text
    .thumb_func
bad:
    mov.w r0, #0x20000000
    movs r1, #2
    str r1, [r0]
    b bad
    .thumb_func
reset:
    mov.w r0, #0xd0000000
    ldr r0, [r0]
    cbnz r0, idle
    ldr r0, =0xe000ed88         @ coprocessor 4 for all
    mov.w r1, #0x300
    str r1, [r0]
    dsb
    isb
    ldr r0, =0xe000e010         @ the timer, often
    movs r1, #40
    str r1, [r0, #4]
    movs r1, #7
    str r1, [r0]
    mov.w r8, #0x10000000
    mov.w r9, #0x20000000
    add.w r9, r9, #16
    ldr r10, [r8], #4
next:
    ldr r0, [r8, #24]
    ldr r1, =routines
    ldr r11, [r1, r0, lsl #2]
    ldrd r2, r3, [r8, #16]
    push {r2, r3}
    ldrd r0, r1, [r8]
    ldrd r2, r3, [r8, #8]
    blx r11
    add sp, #8
    strd r0, r1, [r9], #8
    add.w r8, r8, #28
    subs.w r10, r10, #1
    bne next
    ldr r0, =0xe000e010
    movs r1, #0
    str r1, [r0]
    mov.w r0, #0x20000000
    movs r1, #1
    str r1, [r0]
idle:
    wfi
    b idle
@ 3 times 7 is 21, if the coprocessor is as it was for the code below, too.
    .thumb_func
tick:
    push {r4, lr}
    movs r0, #0
    ldr r1, =0x40080000
    movs r2, #0
    ldr r3, =0x401c0000
    bl __wrap___aeabi_dmul
    ldr r2, =0x40350000
    cmp r1, r2
    bne bad
    cmp r0, #0
    bne bad
    ldr r2, =0x20000004
    ldr r3, [r2]
    adds r3, #1
    str r3, [r2]
    pop {r4, pc}
    .macro wrap name
    .thumb_func
\name:
    .endm
@ For what gives the flags.
    wrap classify
    push {lr}
    bl dclassify
    mrs r0, apsr
    pop {pc}
    wrap classify_single
    push {lr}
    bl fclassify
    mrs r0, apsr
    pop {pc}
    .align 2
routines:
    .word __wrap___aeabi_dadd, __wrap___aeabi_dsub, __wrap___aeabi_dmul, __wrap___aeabi_ddiv, ddiv_fast
    .word __wrap_sqrt, sqrt_fast, __wrap_fma, classify
    .word __wrap___aeabi_d2f, __wrap___aeabi_i2d, __wrap___aeabi_ui2d, double2int, double2int_r, double2uint_r
    .word __wrap___aeabi_d2iz, __wrap___aeabi_d2uiz
    .word __wrap___aeabi_dcmpun, __wrap___aeabi_dcmpeq, __wrap___aeabi_dcmplt, __wrap___aeabi_dcmple
    .word __wrap___aeabi_dcmpge, __wrap___aeabi_dcmpgt
    .word __wrap___aeabi_fadd, __wrap___aeabi_fsub, __wrap___aeabi_fmul, __wrap___aeabi_fdiv, fdiv_fast
    .word __wrap_sqrtf, sqrtf_fast, classify_single, __wrap___aeabi_f2d, __wrap___aeabi_i2f, __wrap___aeabi_ui2f
    .word __wrap___aeabi_f2iz, __wrap___aeabi_f2uiz, __wrap___aeabi_fcmpun, __wrap___aeabi_fcmpeq, __wrap___aeabi_fcmplt
    .word mla
