@ SPDX-License-Identifier: Apache-2.0
@ Carries out the accesses that it finds at 0x10000000: a count, then an address and a value for each.
@ An address with bit 0 set is written, and the others are read. What was read goes to 0x20000010, in
@ order, and 0xdeadbeef for an access that gives an error.
    .syntax unified
    .cpu cortex-m33
    .thumb
    .section .vectors, "a"
    .word 0x20040000, reset, error, error, error, error, error, error, 0, 0, 0, error, 0, 0, error, error
    .text
    .thumb_func
error:
    ldr r0, [sp, #24]           @ go on after the access
    adds r0, #4
    str r0, [sp, #24]
    ldr r0, =0xdeadbeef
    str r0, [sp, #4]
    bx lr
    .thumb_func
reset:
    mov.w r0, #0xd0000000
    ldr r0, [r0]
    cbnz r0, idle
    mov.w r8, #0x10000000
    mov.w r9, #0x20000000
    add.w r9, r9, #16
    ldr r10, [r8], #4
next:
    ldrd r2, r3, [r8], #8
    lsrs r4, r2, #1
    bcs store
    movs r1, #0
    ldr.w r1, [r2]
    str r1, [r9], #4
    b done
store:
    bic r2, r2, #1
    movs r1, #0
    str.w r3, [r2]
    str r1, [r9], #4
done:
    subs.w r10, r10, #1
    bne next
    mov.w r0, #0x20000000
    movs r1, #1
    str r1, [r0]
idle:
    wfi
    b idle
