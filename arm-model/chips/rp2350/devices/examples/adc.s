@ SPDX-License-Identifier: Apache-2.0
@ Samples input 0 of the converter, which is GPIO 26 on the small package, and lights GPIO 25 while it is over
@ the middle.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ CLOCKS, 0x40010000
    .equ RESETS, 0x40020000
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ ADC, 0x400a0000
    .equ SIO, 0xd0000000
    .equ SET, 0x2000                @ added to an address, sets or clears the bits that are written as 1
    .equ CLEAR, 0x3000

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    @ clk_adc, from the ring oscillator. The datasheet wants 48 MHz for it, which is faster than that.
    ldr r1, =CLOCKS
    movs r2, #2 << 5                @ the source first
    str r2, [r1, #0x6c]
    ldr r2, =(1 << 11) | (2 << 5)
    str r2, [r1, #0x6c]

    @ The pins, the pads and the converter out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 0) | (1 << 6) | (1 << 9)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    @ GPIO 25 is driven by the SIO. The pad of GPIO 26 has its digital side off.
    ldr r7, =SIO
    movs r6, #1
    lsls r6, r6, #25
    str r6, [r7, #0x38]
    ldr r1, =IO_BANK0
    movs r2, #5
    str r2, [r1, #25 * 8 + 4]
    ldr r1, =PADS_BANK0
    movs r2, #0x56
    str r2, [r1, #25 * 4 + 4]
    movs r2, #0x80
    str r2, [r1, #26 * 4 + 4]

    ldr r0, =ADC
    movs r1, #1
    str r1, [r0]                    @ CS: on
2:  ldr r1, [r0]                    @ ready: bit 8
    lsls r1, r1, #23
    bpl 2b

3:  ldr r1, =ADC + SET
    movs r2, #4
    str r2, [r1]                    @ CS: one sample
4:  ldr r1, [r0]
    lsls r1, r1, #23
    bpl 4b
    ldr r1, [r0, #0x04]             @ RESULT
    lsrs r1, r1, #11
    beq 5f
    str r6, [r7, #0x18]             @ on
    b 3b
5:  str r6, [r7, #0x20]             @ off
    b 3b
