// SPDX-License-Identifier: Apache-2.0
// An image that the RP2350's boot ROM starts. It asks the ROM for what it knows about the boot, from
// Secure and from Non-secure code, and starts the second processor, which waits in the ROM.
// bootrom.py reads the results from 0x20000000.
#include <stdint.h>

#define AT(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000000)
#define NONSECURE __attribute__((cmse_nonsecure_call))

typedef int query(uint32_t *out, uint32_t words, uint32_t which);
typedef void *lookup(uint32_t code, uint32_t mask);
typedef int permit(uint32_t which, _Bool may);
typedef int NONSECURE outside(uint32_t *out);

enum { for_secure = 4, for_nonsecure = 16, boot_info = 0x40 };

extern const uint32_t vectors[];

static void *find(char a, char b, uint32_t mask) {
    return ((lookup *)(uintptr_t)*(const volatile uint16_t *)0x16)(a | b << 8, mask);
}

static void push(uint32_t v) {
    while (!(AT(0xd0000050) & 2));
    AT(0xd0000054) = v;
    __asm volatile("sev");
}

static uint32_t pop(void) {
    while (!(AT(0xd0000050) & 1)) __asm volatile("wfe");
    return AT(0xd0000058);
}

__attribute__((noreturn)) static void second(void) {
    uint32_t stack;
    __asm volatile("mov %0, sp" : "=r"(stack));
    MAIL[2] = AT(0xd0000000);
    MAIL[3] = stack;
    __asm volatile("dmb");
    MAIL[1] = 0x600dc0de;
    for (;;) __asm volatile("wfe");
}

// This runs as Non-secure code, and asks the ROM through its gateways.
__attribute__((section(".outside"), noinline, used)) int ask(uint32_t *out) {
    lookup *const table = (lookup *)(uintptr_t)*(const volatile uint16_t *)0x16;
    return ((query *)table('G' | 'S' << 8, for_nonsecure))(out, 5, boot_info);
}

// This one comes to RAM only if the ROM loads it.
__attribute__((section(".loaded"), noinline, used)) uint32_t loaded(uint32_t x) { return x * 3 + 1; }

static void region(uint32_t number, uint32_t from, uint32_t to) {
    AT(0xe000edd8) = number;
    AT(0xe000eddc) = from;
    AT(0xe000ede0) = (to & ~31u) | 1;
}

int main(void) {
    // Asked to, start all over once by resetting the processor, while the other one goes on.
    if (MAIL[7] == 1) {
        MAIL[7] = 2;
        __asm volatile("dsb");
        AT(0xe000ed0c) = 0x05fa0004;
        __asm volatile("dsb");
        for (;;);
    }
    MAIL[0] = 0x600df00d;
    MAIL[1] = 0;
    MAIL[4] = ((query *)find('G', 'S', for_secure))((uint32_t *)&MAIL[8], 5, boot_info);
    MAIL[6] = AT(0x20010000) ? loaded(14) : 0;

    // A part of the flash and of the RAM for Non-secure code, beside the ROM's own regions.
    region(0, 0x10001000, 0x10001fff);
    region(1, 0x20030000, 0x2003ffff);
    AT(0xe000edd0) |= 1;
    __asm volatile("dsb; isb; msr msp_ns, %0; msr msplim_ns, %1" :: "r"(0x20040000), "r"(0x20030000));
    outside *const call = (outside *)((uintptr_t)ask & ~1u);
    uint32_t *const there = (uint32_t *)0x20030000;
    MAIL[16] = call(there);  // not allowed yet
    ((permit *)find('S', 'P', for_secure))(0, 1);
    MAIL[17] = call(there);
    for (int i = 0; i < 5; i++) MAIL[24 + i] = there[i];
    MAIL[18] = call((uint32_t *)0x20050000);  // a buffer that isn't Non-secure code's own

    // Start the other processor, as the datasheet says (5.3).
    const uint32_t words[] = {0, 0, 1, (uint32_t)vectors, 0x20070000, (uint32_t)second};
    for (unsigned k = 0; k < 6;) {
        if (!words[k]) {
            while (AT(0xd0000050) & 1) (void)AT(0xd0000058);
            __asm volatile("sev");
        }
        push(words[k]);
        k = pop() == words[k] ? k + 1 : 0;
    }
    while (MAIL[1] != 0x600dc0de);
    __asm volatile("dmb");
    MAIL[5] = 0xd09e;
    for (;;) __asm volatile("wfi");
}
