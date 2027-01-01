@ SPDX-License-Identifier: Apache-2.0
@ Runs compiled programs on a Cortex-M33 for qemu.py. Each starts like the theorem says: R11 at its
@ first frame, R9 at the limit of the room for frames, and nothing else promised. The labels that it may leave for lie at fixed addresses.
    .syntax unified
    .thumb
    .section .vectors, "a"
    .word stack_top, reset
    .rept 14
    .word broken
    .endr
    .text
    .thumb_func
reset:
    bl main
    movs r0, #0x18              @ SYS_EXIT
    ldr r1, =0x20026
    bkpt 0xab
    .thumb_func
broken:                         @ any fault
    movs r0, #4                 @ SYS_WRITE0
    ldr r1, =fault
    bkpt 0xab
    movs r0, #0x18
    ldr r1, =0x20026
    bkpt 0xab
fault: .asciz "fault\n"
    .align 2

@ unsigned run(code, frame, limit): which label it left for.
    .globl run
    .thumb_func
run:
    push {r4-r11, lr}
    ldr r3, =saved
    str sp, [r3]
    mov r11, r1
    mov r9, r2
    orr r12, r0, #1
    ldr r1, =0xdeadbeef         @ nothing may depend on what scratch registers held
    mov r0, r1
    mov r2, r1
    mov r3, r1
    mov r4, r1
    mov r5, r1
    mov r6, r1
    mov r7, r1
    mov r8, r1
    mov r10, r1
    bx r12
back:
    ldr r2, =saved
    ldr r2, [r2]
    cmp r2, sp                  @ compiled code leaves SP alone
    it ne
    addne r0, r0, #100
    mov sp, r2
    pop {r4-r11, pc}
    .globl write0
    .thumb_func
write0:
    mov r1, r0
    movs r0, #4
    bkpt 0xab
    bx lr
    .pool
    .section .labels, "ax"
    .set n, 0
    .rept 6
    .balign 16
    movs r0, #n
    b.w back
    .set n, n + 1
    .endr
    .bss
    .align 2
saved: .space 4
