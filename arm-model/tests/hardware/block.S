@ SPDX-License-Identifier: Apache-2.0
@ What surrounds the code of a case, in a block of memory at a fixed address:
@   0x000  this code: put a state into the registers, go to the case, and write down the state after it
@   0x200  the case, which ends with a jump to `after`
@   0x400  the state before: R0 to R12, SP, LR, APSR, FPSCR, S0 to S31
@   0x500  the state after, in the same order
@   0x600  the memory that the case may use, with its stack
    .syntax unified
    .cpu cortex-m33
    .fpu fpv5-sp-d16
    .thumb
    .text
start:
    push {r4-r11, lr}
    vpush {s16-s31}
    adr r0, start
    str sp, [r0, #0x5fc]
    add r0, r0, #0x400
    ldr r1, [r0, #60]
    msr apsr_nzcvqg, r1
    ldr r1, [r0, #64]
    vmsr fpscr, r1
    add r1, r0, #68
    vldmia r1, {s0-s31}
    ldr r1, [r0, #52]
    mov sp, r1
    ldr lr, [r0, #56]
    ldmia.w r0, {r0-r12}
    b.w start + 0x200
    .thumb_func
    .globl after
after:
    push {r0-r12, lr}           @ onto the stack of the case
    mrs r1, apsr
    adr r0, start
    add r0, r0, #0x500
    str r1, [r0, #60]
    add r2, sp, #56             @ SP as the case left it
    str r2, [r0, #52]
    ldr r2, [sp, #52]
    str r2, [r0, #56]
    mov r2, sp
    ldmia r2!, {r4-r10}
    stmia r0!, {r4-r10}
    ldmia r2!, {r4-r9}
    stmia r0!, {r4-r9}
    vmrs r1, fpscr
    adr r0, start
    add r0, r0, #0x540
    str r1, [r0], #4
    vstmia r0, {s0-s31}
    adr r0, start
    ldr sp, [r0, #0x5fc]
    vpop {s16-s31}
    pop {r4-r11, pc}
