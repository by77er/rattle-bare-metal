@ SPDX-License-Identifier: Apache-2.0
@ Reads twelve characters out of a memory with I2C0 on GPIO 4 and 5, and says them with UART 0 on GPIO 0.
@ The memory answers to the address 0x50, and begins at the place that it is told.
    .syntax unified
    .cpu cortex-m33
    .thumb

    .equ CLOCKS, 0x40010000
    .equ RESETS, 0x40020000
    .equ IO_BANK0, 0x40028000
    .equ PADS_BANK0, 0x40038000
    .equ UART0, 0x40070000
    .equ I2C0, 0x40090000
    .equ CLEAR, 0x3000              @ added to an address, clears the bits that are written as 1

vectors:
    .word 0x20001000                @ the stack, which is never used
    .word start + 1

start:
    ldr r1, =CLOCKS
    movs r2, #1 << 11 >> 4
    lsls r2, r2, #4
    str r2, [r1, #0x48]             @ CLK_PERI_CTRL: on, from clk_sys

    @ The pins, the pads, I2C0 and UART 0 out of their resets.
    ldr r2, =RESETS + CLEAR
    ldr r3, =(1 << 4) | (1 << 6) | (1 << 9) | (1 << 26)
    str r3, [r2]
    ldr r2, =RESETS
1:  ldr r1, [r2, #0x08]
    bics r1, r3, r1
    bne 1b

    @ The UART, as fast as it goes.
    ldr r5, =UART0
    movs r1, #1
    str r1, [r5, #0x24]
    movs r1, #0
    str r1, [r5, #0x28]
    movs r1, #0x70                  @ 8 bits, no parity, 1 stop bit, with queues
    str r1, [r5, #0x2c]
    ldr r1, =0x101                  @ on, and sending
    str r1, [r5, #0x30]

    @ The pins: GPIO 0 for the UART, and GPIO 4 and 5, pulled up, for the data and the clock line.
    ldr r1, =IO_BANK0
    movs r2, #2
    str r2, [r1, #0 * 8 + 4]
    movs r2, #3
    str r2, [r1, #4 * 8 + 4]
    str r2, [r1, #5 * 8 + 4]
    ldr r1, =PADS_BANK0
    movs r2, #0x56
    str r2, [r1, #0 * 4 + 4]
    movs r2, #0x4a
    str r2, [r1, #4 * 4 + 4]
    str r2, [r1, #5 * 4 + 4]

    @ A master in the fast mode, which may begin again without a STOP.
    ldr r0, =I2C0
    movs r1, #0x65
    str r1, [r0, #0x00]             @ IC_CON
    movs r1, #0x50
    str r1, [r0, #0x04]             @ IC_TAR
    movs r1, #8
    str r1, [r0, #0x1c]             @ IC_FS_SCL_HCNT
    movs r1, #16
    str r1, [r0, #0x20]             @ IC_FS_SCL_LCNT
    movs r1, #1
    str r1, [r0, #0xa0]             @ IC_FS_SPKLEN
    movs r1, #1
    str r1, [r0, #0x6c]             @ IC_ENABLE

    @ Write the place, then ask for twelve bytes, with a STOP after the last one.
    movs r1, #0x20
    str r1, [r0, #0x10]
    movs r6, #12
    movs r7, #1
    lsls r7, r7, #8                 @ a read
1:  cmp r6, #1
    bne 2f
    lsls r1, r7, #1
    orrs r7, r1
2:  ldr r1, [r0, #0x70]             @ room in the queue: bit 1
    lsls r1, r1, #30
    bpl 2b
    str r7, [r0, #0x10]
    subs r6, #1
    bne 1b

    @ Say each byte as it comes.
    movs r6, #12
3:  ldr r1, [r0, #0x78]             @ IC_RXFLR
    cmp r1, #0
    beq 3b
    ldr r2, [r0, #0x10]
    uxtb r2, r2
4:  ldr r1, [r5, #0x18]             @ the UART's queue is full: bit 5
    lsls r1, r1, #26
    bmi 4b
    str r2, [r5]
    subs r6, #1
    bne 3b
5:  b 5b
