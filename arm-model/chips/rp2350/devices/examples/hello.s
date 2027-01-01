@ SPDX-License-Identifier: Apache-2.0
@ Starts the RP2350 from its reset state, says a line on UART0 (GPIO 0, 115200 baud, 8N1), and then
@ switches the LED on GPIO 25 every half second. It uses no memory but the flash, and no interrupts.
@ It expects a crystal of 12 MHz, as on a Pico 2.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ RESETS, 0x40020000
    .equ CLOCKS, 0x40010000
    .equ XOSC, 0x40048000
    .equ PLL_SYS, 0x40050000
    .equ TICKS_TIMER0, 0x40108018
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ UART0, 0x40070000
    .equ TIMER0, 0x400b0000
    .equ SIO, 0xd0000000
    .equ CLEAR, 0x3000              @ added to an address, clears the bits that are written as 1

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    @ The crystal. 47 * 256 cycles of 12 MHz are about 1 ms.
    ldr r0, =XOSC
    movs r1, #47
    str r1, [r0, #0x0c]
    ldr r1, =0xfabaa0
    str r1, [r0]
1:  ldr r1, [r0, #0x04]             @ stable: bit 31
    cmp r1, #0
    bpl 1b

    @ clk_sys follows clk_ref for now, and clk_ref the crystal.
    ldr r0, =CLOCKS
    movs r1, #0x40
    str r1, [r0, #0x3c]
1:  ldr r1, [r0, #0x44]
    lsls r1, r1, #31
    bpl 1b
    movs r1, #2
    str r1, [r0, #0x30]
1:  ldr r1, [r0, #0x38]
    lsls r1, r1, #29
    bpl 1b

    @ Let the PLL, the pins, the pads and the timer out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 14) | (1 << 6) | (1 << 9) | (1 << 23)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    @ 12 MHz * 125 / (5 * 2) = 150 MHz
    ldr r4, =PLL_SYS
    movs r1, #125
    str r1, [r4, #0x08]
    movs r1, #0x0c
    str r1, [r4, #0x04]             @ power for all but the output
1:  ldr r1, [r4]                    @ locked: bit 31
    cmp r1, #0
    bpl 1b
    ldr r1, =0x52000
    str r1, [r4, #0x0c]
    movs r1, #0x04
    str r1, [r4, #0x04]

    @ clk_sys from the PLL, and clk_peri from clk_sys.
    movs r1, #0
    str r1, [r0, #0x3c]
    movs r1, #1
    str r1, [r0, #0x3c]
1:  ldr r1, [r0, #0x44]
    lsls r1, r1, #30
    bpl 1b
    movs r1, #1
    lsls r1, r1, #11
    str r1, [r0, #0x48]

    @ The timer counts microseconds.
    ldr r0, =TICKS_TIMER0
    movs r1, #12
    str r1, [r0, #0x04]
    movs r1, #1
    str r1, [r0]

    @ The UART leaves its reset once its clock runs. 150 MHz / (16 * 115200) = 81 + 24 / 64
    ldr r0, =RESETS + CLEAR
    lsls r1, r1, #26
    str r1, [r0]
1:  ldr r1, [r2, #0x08]
    lsls r1, r1, #5
    bpl 1b
    ldr r5, =UART0
    movs r1, #81
    str r1, [r5, #0x24]
    movs r1, #24
    str r1, [r5, #0x28]
    movs r1, #0x70                  @ 8 bits, no parity, 1 stop bit, with queues
    str r1, [r5, #0x2c]
    ldr r1, =0x101                  @ on, and sending
    str r1, [r5, #0x30]

    @ The two pins: first their functions, then their pads, which were cut off until now.
    ldr r7, =SIO
    movs r6, #1
    lsls r6, r6, #25
    str r6, [r7, #0x38]             @ drive the LED, which is low
    ldr r0, =IO_BANK0
    movs r1, #2
    str r1, [r0, #0x04]
    movs r1, #5
    str r1, [r0, #0xcc]
    ldr r0, =PADS_BANK0
    movs r1, #0x56
    str r1, [r0, #0x04]
    str r1, [r0, #0x68]

    @ Let the line rest for a millisecond, so that the other side sees where the first character starts.
    ldr r0, =TIMER0
    ldr r3, [r0, #0x28]
1:  ldr r1, [r0, #0x28]
    subs r1, r1, r3
    lsrs r1, r1, #10
    beq 1b

    @ Say the line.
    ldr r4, =message
next:
    ldrb r1, [r4]
    adds r4, r4, #1
    cmp r1, #0
    beq said
1:  ldr r2, [r5, #0x18]             @ the queue is full: bit 5
    lsls r2, r2, #26
    bmi 1b
    str r1, [r5]
    b next
said:

    @ Each switch has its own time, half a second after the one before, however long the last took.
    ldr r4, =500000
    ldr r3, [r0, #0x28]
switch:
    str r6, [r7, #0x28]
    adds r3, r3, r4
1:  ldr r1, [r0, #0x28]
    subs r1, r1, r3
    bmi 1b
    b switch

    .ltorg
message:
    .asciz "Hello, RP2350\r\n"
    .balign 4
