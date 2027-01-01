@ SPDX-License-Identifier: Apache-2.0
@ Breakpoints and stepping by DebugMonitor, on one processor. Each event leaves a number for its kind,
@ where it was and a status. See debug.py.
    .syntax unified
    .cpu cortex-m33
    .thumb
    .equ out, 0x20000380
    .section .text
    .word 0x20002000, reset, spin, hard, spin, spin, spin, spin, 0, 0, 0, call, monitor
    .rept 51
    .word spin
    .endr
    .thumb_func
spin: b spin
    .pool

    .thumb_func
reset:
    ldr r7, =0xe000e000
    ldr r6, =out
    movs r0, #0x40
    strb r0, [r7, #0xd1f]       @ SVCall is less urgent than DebugMonitor
    mov.w r0, #0x1000000        @ DEMCR.TRCENA
    str r0, [r7, #0xdfc]
    dsb
    isb
    .globl w_hard, w_bkpt, w_masked, w_at, w_wide, w_pend, w_pended
w_hard: bkpt #1                 @ DebugMonitor is off, so this is a HardFault
    ldr r0, =0x1010000          @ and now it is on
    str r0, [r7, #0xdfc]
    dsb
    isb
w_bkpt: bkpt #1
    cpsid i
w_masked: bkpt #1               @ nothing is urgent enough but HardFault
    cpsie i

    ldr r4, =0xe0002000         @ two breakpoints
    ldr r0, =w_at + 1
    str r0, [r4, #8]
    ldr r0, =w_wide + 1
    str r0, [r4, #0x24]
    movs r0, #3
    str r0, [r4]
    dsb
    isb
    movs r5, #1
w_at: adds r5, #1
w_wide: add.w r5, r5, #0x100
    ldr r2, =out
    str r5, [r2, #-4]
    movs r0, #2
    str r0, [r4]
    dsb
    isb

w_pend:
    ldr r0, [r7, #0xdfc]        @ a program may ask for DebugMonitor itself
    orr r0, #0x20000
    str r0, [r7, #0xdfc]
    dsb
    isb
w_pended:
    movs r0, #5
    bkpt #2                     @ step from here on
    .globl s0, s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, c0, c1
s0: movs r1, #1
s1: cmp r1, #1
s2: ite eq
s3: addeq r0, #1
s4: addne r0, #2                @ this doesn't run, and counts as a step
s5: b s6
    nop
s6: push {r0, r1}
s7: ldrd r2, r3, [sp], #8
s8: svc #0
s9: cbz r0, 1f
s10: nop.w
s11: bkpt #3                    @ up to here, where the handler skips it
1:  ldr r1, =out
    str r0, [r1, #-8]
    movs r0, #9
    str r0, [r6]
    adds r6, #12
    .globl finish
finish: b finish

    .thumb_func
call:
c0: nop
c1: bx lr

    .thumb_func
hard:
    ldr r2, [r7, #0xd2c]        @ HFSR
    str r2, [r7, #0xd2c]
    movs r3, #3
    b note
    .thumb_func
monitor:
    ldr r2, [r7, #0xd30]        @ DFSR
    str r2, [r7, #0xd30]
    movs r3, #12
note:
    ldr r1, [sp, #24]
    stmia r6!, {r3}
    stmia r6!, {r1}
    stmia r6!, {r2}
    ldrh r2, [r1]
    lsrs r3, r2, #8
    cmp r3, #0xbe
    bne 2f
    adds r3, r1, #2             @ go on after BKPT
    str r3, [sp, #24]
    ldr r1, [r7, #0xdfc]
    uxtb r2, r2
    cmp r2, #2
    it eq
    orreq r1, #0x40000          @ DEMCR.MON_STEP
    cmp r2, #3
    it eq
    biceq r1, #0x40000
    str r1, [r7, #0xdfc]
    dsb
    bx lr
2:  ldr r2, =w_at               @ take a breakpoint away
    cmp r1, r2
    itt eq
    moveq r3, #0
    streq r3, [r4, #8]
    ldr r2, =w_wide
    cmp r1, r2
    itt eq
    moveq r3, #0
    streq r3, [r4, #0x24]
    dsb
    bx lr
    .pool
