@ SPDX-License-Identifier: Apache-2.0
@ Sends a line with SPI0 on GPIO 1 to 3, in mode 0 with a clock of a quarter of clk_sys, and waits until the
@ last bit is out.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ CLOCKS, 0x40010000
    .equ RESETS, 0x40020000
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ SPI0, 0x40080000
    .equ CLEAR, 0x3000              @ added to an address, clears the bits that are written as 1

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    ldr r1, =CLOCKS
    movs r2, #1 << 11 >> 4
    lsls r2, r2, #4
    str r2, [r1, #0x48]             @ CLK_PERI_CTRL: on, from clk_sys

    @ The pins, the pads and SPI0 out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 6) | (1 << 9) | (1 << 18)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    ldr r0, =SPI0
    movs r1, #4
    str r1, [r0, #0x10]             @ CPSR: 4 cycles for each bit
    movs r1, #7
    str r1, [r0, #0x00]             @ CR0: words of 8 bits, in mode 0
    movs r1, #2
    str r1, [r0, #0x04]             @ CR1: on

    @ GPIO 1 to 3 serve SPI0: the select signal, the clock and the data.
    ldr r1, =IO_BANK0
    movs r2, #1
    str r2, [r1, #1 * 8 + 4]
    str r2, [r1, #2 * 8 + 4]
    str r2, [r1, #3 * 8 + 4]
    ldr r1, =PADS_BANK0
    movs r2, #0x56
    str r2, [r1, #1 * 4 + 4]
    str r2, [r1, #2 * 4 + 4]
    str r2, [r1, #3 * 4 + 4]

    ldr r4, =text
2:  ldrb r5, [r4]
    adds r4, #1
    cbz r5, 4f
3:  ldr r1, [r0, #0x0c]             @ SR, until there is room
    lsls r1, r1, #30
    bpl 3b
    str r5, [r0, #0x08]             @ DR
    b 2b

4:  ldr r1, [r0, #0x0c]             @ until it isn't busy any more
    lsls r1, r1, #27
    bmi 4b
5:  b 5b

    .ltorg
text:
    .asciz "Hello, SPI\r\n"
    .balign 4
