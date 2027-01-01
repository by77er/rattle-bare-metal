// SPDX-License-Identifier: Apache-2.0
// The cases on QEMU's board mps2-an505, which prints through semihosting.
#include <stdarg.h>
#include <stddef.h>
#include "run.h"
static uint32_t ask(uint32_t what, const void *with) { register uint32_t r0 __asm("r0") = what; register const void *r1 __asm("r1") = with; __asm volatile("bkpt 0xab" : "+r"(r0) : "r"(r1) : "memory"); return r0; }
static void text(const char *s) { ask(4, s); }
static void print(const char *f, ...) {
    va_list l; va_start(l, f); char b[2] = {0, 0};
    for (; *f; f++) {
        if (*f != '%') { b[0] = *f; text(b); continue; }
        f++;
        if (*f == 's') { text(va_arg(l, const char *)); continue; }
        unsigned v = va_arg(l, unsigned), base = *f == 'x' ? 16 : 10; char d[12]; int k = 11; d[k] = 0;
        do d[--k] = "0123456789abcdef"[v % base]; while (v /= base);
        text(d + k);
    }
    va_end(l);
}
static void fault(void) { print("case %u: a fault, status %x\n", (unsigned)current, (unsigned)*(volatile uint32_t *)0xe000ed28); ask(0x18, (void *)0x20023); for (;;); }
static void reset(void);
__attribute__((section(".vectors"), used)) static void *const vectors[16] = {(void *)0x10300000, reset, fault, fault, fault, fault, fault, fault, 0, 0, 0, fault, 0, 0, fault, fault};
__attribute__((naked, used)) static void reset(void) { __asm volatile("ldr r0, =0xe000ed88\nldr r1, =0xf00000\nstr r1, [r0]\ndsb\nisb\nb go"); }
__attribute__((used)) void go(void) { ask(0x18, (void *)(run_all() ? 0x20023 : 0x20026)); for (;;); }
