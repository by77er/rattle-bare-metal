@ SPDX-License-Identifier: Apache-2.0
@ Fades the LED on GPIO 25 with PWM slice 4, output B. At each of the slice's wraps a DMA channel writes the
@ next level, which the slice uses from its next wrap on. The processor only waits for the end.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ RESETS, 0x40020000
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ PWM4, 0x400a8000 + 4 * 0x14
    .equ DMA, 0x50000000
    .equ CLEAR, 0x3000              @ added to an address, clears the bits that are written as 1

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    @ The DMA, the pins, the pads and the PWM out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 2) | (1 << 6) | (1 << 9) | (1 << 16)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    @ GPIO 25 serves the PWM.
    ldr r1, =IO_BANK0
    movs r2, #4
    str r2, [r1, #25 * 8 + 4]
    ldr r1, =PADS_BANK0
    movs r2, #0x56
    str r2, [r1, #25 * 4 + 4]

    ldr r4, =DMA
    ldr r1, =levels
    str r1, [r4, #0x00]             @ READ_ADDR
    ldr r0, =PWM4
    add r1, r0, #0x0c
    str r1, [r4, #0x04]             @ WRITE_ADDR: CC of slice 4
    movs r1, #(end - levels) / 4
    str r1, [r4, #0x08]             @ TRANS_COUNT
    ldr r1, =(36 << 17) | (1 << 4) | (2 << 2) | 1
    str r1, [r4, #0x0c]             @ CTRL_TRIG: words, one after another, when slice 4 wraps

    movw r1, #399
    str r1, [r0, #0x10]             @ TOP: a period of 400 cycles
    movw r1, #0xffff
    str r1, [r0, #0x08]             @ CTR: it wraps with its first count, whatever the limit
    movs r1, #1
    str r1, [r0, #0x00]             @ CSR: on

2:  ldr r1, [r4, #0x400]            @ INTR, which the channel raises at its end
    cmp r1, #0
    beq 2b
3:  b 3b

    .ltorg
    .balign 4
levels:                             @ of output B
    .word 50 << 16, 100 << 16, 200 << 16, 400 << 16, 200 << 16, 100 << 16, 50 << 16, 0
end:
