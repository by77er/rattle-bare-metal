@ SPDX-License-Identifier: Apache-2.0
@ Says a line on GPIO 0 with PIO block 0, as pio.s does, but a DMA channel carries the characters from the
@ flash to the block whenever it has room, and the processor only waits for the end.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ RESETS, 0x40020000
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ DMA, 0x50000000
    .equ PIO0, 0x50200000
    .equ CLEAR, 0x3000              @ added to an address, clears the bits that are written as 1

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    @ The DMA, the pins, the pads and the PIO block out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 2) | (1 << 6) | (1 << 9) | (1 << 11)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    ldr r0, =PIO0
    ldr r1, =0x6701                 @ out pins, 1 [7]
    str r1, [r0, #0x48]
    ldr r1, =0x00020000             @ every second cycle of clk_sys
    str r1, [r0, #0xc8]
    movs r1, #0                     @ EXECCTRL: wrap from 0 to 0
    str r1, [r0, #0xcc]
    ldr r1, =(10 << 25) | (1 << 19) | (1 << 18) | (1 << 17)
    str r1, [r0, #0xd0]             @ SHIFTCTRL: autopull after 10 bits, to the right
    ldr r1, =(1 << 26) | (1 << 20)
    str r1, [r0, #0xdc]             @ PINCTRL: one pin for set and for out
    ldr r1, =0xe001                 @ set pins, 1
    str r1, [r0, #0xd8]
    ldr r1, =0xe081                 @ set pindirs, 1
    str r1, [r0, #0xd8]

    @ GPIO 0 serves PIO0.
    ldr r1, =IO_BANK0
    movs r2, #6
    str r2, [r1, #0x04]
    ldr r1, =PADS_BANK0
    movs r2, #0x56
    str r2, [r1, #0x04]

    movs r1, #1
    str r1, [r0]                    @ CTRL: state machine 0 runs

    ldr r4, =DMA
    ldr r1, =frames
    str r1, [r4, #0x00]             @ READ_ADDR
    ldr r1, =PIO0 + 0x10
    str r1, [r4, #0x04]             @ WRITE_ADDR: the queue to send
    movs r1, #(end - frames) / 2
    str r1, [r4, #0x08]             @ TRANS_COUNT
    movs r1, #(1 << 4) | (1 << 2) | 1
    str r1, [r4, #0x0c]             @ CTRL_TRIG: halves, one after another, when TX queue 0 asks

2:  ldr r1, [r4, #0x400]            @ INTR, which the channel raises at its end
    cmp r1, #0
    beq 2b
3:  b 3b

    .ltorg
    .balign 2
    .macro frame characters:vararg  @ a 0, the character and a 1
    .irp c, \characters
    .hword 0x200 + \c * 2
    .endr
    .endm
frames:
    frame 'H', 'e', 'l', 'l', 'o', ',', ' ', 'D', 'M', 'A', 13, 10
end:
    .balign 4
