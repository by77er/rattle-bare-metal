// SPDX-License-Identifier: Apache-2.0
// Runs the cases of cases.h on the processor itself, and prints each end that the model doesn't allow.
#include <stdint.h>
#include "cases.h"
#define WORD(offset) (*(volatile uint32_t *)(BLOCK_BASE + (offset)))
#define ALL (sizeof cases / sizeof cases[0])

static void print(const char *format, ...);
static volatile uint32_t current;

static uint32_t checksum(void) {
    uint32_t c = ~0u;
    for (int i = 0; i < 128; i++) { uint32_t w = WORD(0x600 + 4 * i); for (int k = 0; k < 4; k++, w >>= 8) { c ^= w & 255; for (int j = 0; j < 8; j++) c = c >> 1 ^ (0xedb88320u & -(c & 1)); } }
    return ~c;
}

static void one(const struct one *t, uint32_t *end) {
    for (int i = 0; i < 0x800; i += 4) WORD(i) = 0;
    for (unsigned i = 0; i < sizeof block; i += 4) { WORD(i) = block[i] | block[i + 1] << 8 | block[i + 2] << 16 | (uint32_t)block[i + 3] << 24; }
    for (unsigned i = 0; i < t->length; i++) *(volatile uint16_t *)(BLOCK_BASE + 0x200 + 2 * i) = t->code[i];
    for (int i = 0; i < 49; i++) WORD(0x400 + 4 * i) = t->before[i];
    uint32_t s = t->seed;
    for (int i = 0; i < 128; i++) { s ^= s << 13; s ^= s >> 17; s ^= s << 5; WORD(0x600 + 4 * i) = s; }
    __asm volatile("cpsid i\ndsb\nisb");
    ((void (*)(void))(BLOCK_BASE | 1))();
    __asm volatile("cpsie i");
    for (int i = 0; i < 49; i++) end[i] = WORD(0x500 + 4 * i);
    end[49] = checksum();
}

static const char *name(int i, char *b) {
    if (i == 13) return "sp"; if (i == 14) return "lr"; if (i == 15) return "flags"; if (i == 16) return "fpscr"; if (i == 49) return "memory";
    b[0] = i < 13 ? 'r' : 's'; if (i > 16) i -= 17;
    int k = 1; if (i > 9) b[k++] = '0' + i / 10; b[k++] = '0' + i % 10; b[k] = 0; return b;
}

static int run_all(void) {
    int wrong = 0;
    for (current = 0; current < ALL; current++) {
        const struct one *t = &cases[current]; uint32_t end[50]; int best = 51, at = 0;
        one(t, end);
        for (int k = 0; k < t->ends; k++) { int d = 0; for (int i = 0; i < 50; i++) d += end[i] != t->after[50 * k + i]; if (d < best) best = d, at = k; }
        if (!best) continue;
        wrong++;
        print("case %u: code", (unsigned)current);
        for (int i = 0; i + 2 < t->length; i++) print(" %x", t->code[i]);
        print("\n");
        for (int i = 0; i < 50; i++) if (end[i] != t->after[50 * at + i]) { char b[8]; print("    %s: model %x, here %x\n", name(i, b), (unsigned)t->after[50 * at + i], (unsigned)end[i]); }
    }
    print("%u cases, %u different\n", (unsigned)ALL, (unsigned)wrong);
    return wrong;
}
