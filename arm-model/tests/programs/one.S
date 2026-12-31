@ SPDX-License-Identifier: Apache-2.0
@ Start-up for one processor, on any Cortex-M. After the program, `finish` prints the results with
@ semihosting, which QEMU has. The model stops there.
    .syntax unified
    .thumb
    .section .vectors, "a"
    .word stack_top, reset, nmi, fault, fault, fault, fault, fault, 0, 0, 0, supervisor, 0, 0, switcher, tick
    .rept 32
    .word interrupt
    .endr
    .text
    .thumb_func
    .globl reset
reset:
#ifdef FLOATS
    ldr r0, =0xe000ed88         @ before any compiled code, which may save float registers
    ldr r1, [r0]
    orr r1, r1, #0xf00000
    str r1, [r0]
    dsb
    isb
#endif
    bl main
    .thumb_func
    .globl finish
finish:
    movs r0, #4                 @ SYS_WRITE0
    ldr r1, =text
    bkpt 0xab
    movs r0, #0x18              @ SYS_EXIT
    ldr r1, =0x20026
    bkpt 0xab
1:  b 1b
    .pool
@ The handlers that need the frame get it as an argument.
    .thumb_func
fault:
    mrs r0, msp
    mov r1, lr
    movs r2, #4
    tst r1, r2
    beq 1f
    mrs r0, psp
1:  ldr r2, =on_fault
    bx r2
    .thumb_func
supervisor:
    mrs r0, msp
    mov r1, lr
    movs r2, #4
    tst r1, r2
    beq 1f
    mrs r0, psp
1:  ldr r2, =on_supervisor
    bx r2

@ PendSV switches between two threads, as a small kernel does.
    .thumb_func
switcher:
    mrs r0, psp
#ifdef FLOATS
    tst lr, #16
    it eq
    vstmdbeq r0!, {s16-s31}
#endif
    subs r0, #36
    mov r1, r0
    stmia r1!, {r4-r7}
    mov r4, r8
    mov r5, r9
    mov r6, r10
    mov r7, r11
    mov r3, lr
    stmia r1!, {r3-r7}
    ldr r1, =next_stack         @ keep one, take the other
    ldr r2, [r1]
    str r0, [r1]
    mov r0, r2
    ldmia r0!, {r4-r7}
    mov r12, r0
    ldmia r0!, {r3-r7}
    mov r8, r4
    mov r9, r5
    mov r10, r6
    mov r11, r7
    mov lr, r3
    mov r1, r12
    subs r1, #16
    ldmia r1!, {r4-r7}
#ifdef FLOATS
    tst lr, #16
    it eq
    vldmiaeq r0!, {s16-s31}
#endif
    msr psp, r0
    bx lr
    .pool
    .weak nmi, tick, interrupt
    .thumb_set nmi, fault
    .thumb_set interrupt, fault
    .thumb_set tick, fault
