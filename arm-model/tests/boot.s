@ SPDX-License-Identifier: Apache-2.0
@ Gives the lower half of a memory of the board mps2-an505 to Secure code and the rest to Non-secure
@ code, and lets both kinds of Secure memory hold gateways.
.syntax unified
.thumb
.cpu cortex-m33
.section .text
.word 0x10010000, start+1
start:
 ldr r0,=0x58007000   @ MPC of SSRAM1
 ldr r1,[r0,#0x10]    @ highest block index
 ldr r2,[r0,#0x14]
 movs r3,#0
 str r3,[r0,#0x18]
 ldr r4,=0
 adds r5,r1,#1
 lsrs r6,r5,#1
1: cmp r3,r6
 ite lo
 movlo r4,#0
 movhs r4,#0xffffffff
 str r3,[r0,#0x18]
 str r4,[r0,#0x1c]
 adds r3,#1
 cmp r3,r5
 blo 1b
 ldr r0,=0x50080014
 movs r1,#3
 str r1,[r0]
done: b done
