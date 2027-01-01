// SPDX-License-Identifier: Apache-2.0
// Memory protection of Armv7-M: random regions of every size from 32 bytes, in 4 KB of memory, and
// accesses with and without privilege at their edges. Each line of the results sums up some of them.
#include <stdint.h>
#include <stddef.h>
#define REG(a) (*(volatile uint32_t *)(a))
#define KEEP __attribute__((noinline, noclone))
enum { WORDS = 320, ROUNDS = 40 };
uint32_t results[WORDS], next_stack;
static unsigned used;
char text[WORDS * 9 + 1];
static uint8_t window[4096] __attribute__((aligned(4096)));
void *memset(void *d, int c, size_t n) { uint8_t *a = d; while (n--) *a++ = c; return d; }
static uint32_t seed = SEED;
static uint32_t next(void) { seed = seed * 1103515245u + 12345u; return seed >> 8; }
static uint32_t sum;
static int round_now;
// With SHOWN set to a round, its results are those of every step.
static void note(uint32_t x) {
#ifdef SHOWN
    if (round_now == SHOWN && used < WORDS - 50) results[used++] = x;
#endif
    sum = (sum << 5 | sum >> 27) * 33 ^ x;
}
static void put(void) { results[used++] = sum; }

static volatile uint32_t faults;
void on_fault(uint32_t *frame) {
    uint32_t status = REG(0xe000ed28);
    faults++; note(REG(0xe000ed04) & 0x1ff); note(status);
    if (status & 0x80) note(REG(0xe000ed34));
    REG(0xe000ed28) = ~0u;
    frame[6] += (*(uint16_t *)frame[6] >> 11) >= 0x1d ? 4 : 2;
}
KEEP void on_supervisor(uint32_t *frame) { note((uint32_t)frame); note(frame[7] >> 9 & 1); note(frame[0]); }

static uint32_t attributes(void) {
    static const uint8_t types[] = {0x02, 0x03, 0x08, 0x0b, 0x20, 0x26, 0x2d, 0x33, 0x01, 0x10};  // TEX, C and B
    static const uint8_t access[] = {0, 1, 2, 3, 5, 6, 7, 3};
    return access[next() % 8] << 24 | types[next() % sizeof types] << 16 | (next() & 1) << 18;
}
static void region(unsigned n, unsigned way) {
    uint32_t size = 4 + next() % 8, base = (uint32_t)window + ((next() & 4095) >> (size + 1) << (size + 1));
    uint32_t value = attributes() | (size >= 7 && next() % 2 ? (next() & 255) << 8 : 0) | size << 1 | (next() % 5 != 0);
    uint32_t first = 0xe000ed9c + (way & 3) * 8;  // the register or one of its three copies
    if (way & 4) REG(first) = base | 16 | n;      // VALID, with the number
    else { REG(0xe000ed98) = n; REG(first) = base; }
    REG(first + 4) = value;
    note(REG(0xe000ed98)); note(REG(0xe000ed9c)); note(REG(0xe000eda0));
}
#define PROBE(how, x) ({ uint32_t r = 0x77; __asm volatile(how " %0, [%1]" : "+r"(r) : "r"(x) : "memory"); r; })

int main(void) {
    for (unsigned i = 0; i < sizeof window; i++) window[i] = next();
    REG(0xe000ed24) |= 0x70000;
    note(REG(0xe000ed90));
    for (int round = 0; round < ROUNDS; round++) {
        round_now = round;
        REG(0xe000ed94) = 0;
        unsigned count = 1 + next() % 8;
        for (unsigned k = 0; k < 8; k++) { REG(0xe000ed98) = k; REG(0xe000eda0) = 0; }
        for (unsigned k = 0; k < count; k++) region(next() % 8, next());
        REG(0xe000ed94) = 5; __asm volatile("dsb\nisb");
        for (int k = 0; k < 24; k++) {
            uint32_t at = (uint32_t)window + (next() & 4092);
            // QEMU forgets what it found out about small regions only when a register is written.
            REG(0xe000ed94) = 5; __asm volatile("dsb\nisb");
            switch (next() % 6) {
                case 0: note(PROBE("ldr.w", at)); break;
                case 1: PROBE("str.w", at); break;
                case 2: note(PROBE("ldrt", at)); break;
                case 3: PROBE("strt", at); break;
                case 4: note(PROBE("ldrbt", at + 3)); break;
                case 5: PROBE("strh.w", at + 2); break;
            }
            note(faults);
        }
        put();
    }
    REG(0xe000ed94) = 0;
#ifndef ALIGNS  // the processors whose frames may start at any multiple of 4
    for (int k = 0; k < 4; k++) {
        uint32_t off = (k & 1) * 4, after;
        REG(0xe000ed14) = k & 2 ? 0x200 : 0;
        __asm volatile("mov r4, sp\nbic r5, r4, #7\nsub r5, %1\nmov sp, r5\nmovs r0, #9\nsvc 1\nmov %0, sp\nmov sp, r4\n"
                       : "=&l"(after) : "l"(off) : "r0", "r1", "r2", "r3", "r4", "r5", "r12", "lr", "memory");
        note(after);
    }
#endif
    put(); sum = faults; put();
    char *t = text;
    for (unsigned i = 0; i < used; i++) { for (int k = 28; k >= 0; k -= 4) *t++ = "0123456789abcdef"[results[i] >> k & 15]; *t++ = '\n'; }
    *t = 0;
    return 0;
}
