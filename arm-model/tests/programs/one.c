// SPDX-License-Identifier: Apache-2.0
// Ordinary C, and what a small kernel does: supervisor calls, faults, two threads. Every line of the
// results is a number that doesn't depend on time.
#include <stdint.h>
#include <stddef.h>
#define REG(a) (*(volatile uint32_t *)(a))
#define KEEP __attribute__((noinline, noclone))
enum { WORDS = 64 };
uint32_t results[WORDS];
static unsigned used;
char text[WORDS * 9 + 1];
uint32_t next_stack;
void *memcpy(void *d, const void *s, size_t n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, size_t n) { uint8_t *a = d; while (n--) *a++ = c; return d; }
static void put(uint32_t x) { results[used++] = x; }

static uint32_t seed = 12345;
static uint32_t next(void) { seed = seed * 1103515245u + 12345u; return seed >> 4; }

KEEP uint32_t crc32(const uint8_t *p, unsigned n) {
    uint32_t c = ~0u;
    while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = c >> 1 ^ (0xedb88320u & -(c & 1)); }
    return ~c;
}

static const uint32_t K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
#define ROT(x, n) ((x) >> (n) | (x) << (32 - (n)))
KEEP void sha256_abc(uint32_t h[8]) {
    uint32_t w[64] = {0x61626380, [15] = 24};
    static const uint32_t start[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    for (int i = 16; i < 64; i++) w[i] = w[i - 16] + w[i - 7] + (ROT(w[i - 15], 7) ^ ROT(w[i - 15], 18) ^ w[i - 15] >> 3) + (ROT(w[i - 2], 17) ^ ROT(w[i - 2], 19) ^ w[i - 2] >> 10);
    uint32_t v[8]; for (int i = 0; i < 8; i++) v[i] = start[i];
    for (int i = 0; i < 64; i++) {
        uint32_t t1 = v[7] + (ROT(v[4], 6) ^ ROT(v[4], 11) ^ ROT(v[4], 25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + K[i] + w[i];
        uint32_t t2 = (ROT(v[0], 2) ^ ROT(v[0], 13) ^ ROT(v[0], 22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
        for (int k = 7; k; k--) v[k] = v[k - 1];
        v[4] += t1; v[0] = t1 + t2;
    }
    for (int i = 0; i < 8; i++) h[i] = start[i] + v[i];
}

typedef int (*order)(const void *, const void *);
KEEP void sort(int32_t *a, int n, order f) {
    if (n < 2) return;
    int32_t pivot = a[n / 2]; int i = 0, j = n - 1;
    for (;; i++, j--) {
        while (f(&a[i], &pivot) < 0) i++;
        while (f(&a[j], &pivot) > 0) j--;
        if (i >= j) break;
        int32_t t = a[i]; a[i] = a[j]; a[j] = t;
    }
    sort(a, i, f); sort(a + i, n - i, f);
}
KEEP int up(const void *a, const void *b) { int32_t x = *(const int32_t *)a, y = *(const int32_t *)b; return (x > y) - (x < y); }
KEEP int down(const void *a, const void *b) { return up(b, a); }

KEEP uint32_t pick(unsigned k, uint32_t x) {
    switch (k) {
        case 0: return x + 7; case 1: return x * 31; case 2: return x ^ x >> 5; case 3: return __builtin_bswap32(x);
        case 4: return __builtin_clz(x | 1); case 5: return (int32_t)x >> 3; case 6: return x % 1000; case 7: return ~x; default: return 0;
    }
}
KEEP int64_t wide(int64_t a, int64_t b) { return a * b + (a << 3) - (b >> 7) + a / (b | 1) + (int64_t)((uint64_t)a % ((uint64_t)b | 1)); }

struct packed { uint8_t a; uint32_t b; uint16_t c; int8_t d; } __attribute__((packed));
KEEP uint32_t fields(struct packed *p) { p->b += p->c; p->d = -p->d; return p->b ^ p->a << 8 ^ (uint32_t)(int32_t)p->d; }

KEEP float series(float x) { float s = 0, t = 1; for (int i = 1; i < 12; i++) { s += t; t *= x / (float)i; } return s; }
KEEP double root(double x) { double r = x; for (int i = 0; i < 8; i++) r = (r + x / r) * 0.5; return r; }
static uint32_t bits(float x) { union { float f; uint32_t u; } u = {x}; return u.u; }

// ## A small kernel

static volatile uint32_t faults, fault_at;
void on_fault(uint32_t *frame) { faults++; fault_at = frame[6]; frame[6] += (*(uint16_t *)frame[6] >> 11) >= 0x1d ? 4 : 2; }
void on_supervisor(uint32_t *frame) { uint8_t number = ((uint8_t *)frame[6])[-2]; frame[0] = frame[0] * 10 + number; }
#define CALL(n, x) ({ register uint32_t r0 __asm("r0") = (x); __asm volatile("svc %1" : "+r"(r0) : "i"(n) : "memory"); r0; })

static uint32_t stacks[2][160] __attribute__((aligned(8)));
static volatile uint32_t turns[2], shared, finished;
static void yield(void) { REG(0xe000ed04) = 1u << 28; __asm volatile("dsb\nisb"); }
static void thread(uint32_t me) {
    uint32_t mine = me + 3; float f = (float)me;
    for (int i = 0; i < 6; i++) { mine = mine * 7 + i; f = f * 1.5f + 1.0f; shared = shared * 3 + me; yield(); }
    turns[me] = mine ^ bits(f);
    finished++;
    while (finished < 2) yield();
}
KEEP static void second(void) { thread(1); for (;;) yield(); }

KEEP static void run_threads(void) {
    uint32_t *s = stacks[1] + 160 - 8;
    s[7] = 0x01000000; s[6] = (uint32_t)second & ~1u; s[5] = 0;
    s -= 9; s[4] = RETURN_TO_THREAD;
    next_stack = (uint32_t)s;
    __asm volatile("mov r3, sp\nmsr psp, %0\nmovs r2, #2\nmsr control, r2\nisb" :: "r"(stacks[0] + 158) : "r2", "r3");
    thread(0);
    __asm volatile("movs r2, #0\nmsr control, r2\nisb" ::: "r2");
}

int main(void) {
    uint8_t bytes[96]; for (unsigned i = 0; i < sizeof bytes; i++) bytes[i] = next();
    put(crc32((const uint8_t *)"123456789", 9)); put(crc32(bytes, sizeof bytes));
    uint32_t h[8]; sha256_abc(h); for (int i = 0; i < 8; i++) put(h[i]);
    int32_t a[24]; for (int i = 0; i < 24; i++) a[i] = (int32_t)(next() << 5) >> 9;
    sort(a, 24, up); put(crc32((uint8_t *)a, sizeof a)); put(a[0]); put(a[23]);
    sort(a, 24, down); put(crc32((uint8_t *)a, sizeof a));
    uint32_t x = 1; for (int i = 0; i < 40; i++) x = pick(next() % 9, x) + i; put(x);
    int64_t w = 0x123456789abcdefll; for (int i = 0; i < 6; i++) w = wide(w, (int64_t)next() << 13 ^ next()); put(w); put(w >> 32);
    struct packed p = {1, 0x01020304, 0xfffe, 5}; put(fields(&p)); put(crc32((uint8_t *)&p, sizeof p));
    put(bits(series(1.0f))); put(bits(series(-2.5f))); put((int32_t)(series(0.7f) * 1e6f));
    union { double d; uint32_t u[2]; } d = {root(2.0)}; put(d.u[0]); put(d.u[1]);
    d.d = root(d.d * 1e10) - 1.0 / 3.0; put(d.u[0]); put(d.u[1]); put((int32_t)(d.d * 3.7));
    // Supervisor calls and faults.
    put(CALL(3, 5)); put(CALL(7, CALL(1, 2)));
    REG(0xe000ed14) |= TRAPS;
    __asm volatile(".inst.n 0xde01"); put(faults);
#if __ARM_ARCH >= 7 && !defined(__ARM_ARCH_8M_BASE__)
    { uint32_t r; __asm volatile("udiv %0, %1, %2" : "=r"(r) : "r"(17), "r"(0), "0"(5)); put(r); put(faults); }
    put(REG(0xe000ed28)); REG(0xe000ed28) = ~0u;
#endif
    { uint32_t r; __asm volatile("ldr %0, [%1]" : "=r"(r) : "r"((uint32_t)results + 1), "0"(0)); put(faults); }
    run_threads(); put(turns[0]); put(turns[1]); put(shared); put(faults);
    // What QEMU will print.
    char *t = text;
    for (unsigned i = 0; i < used; i++) { for (int k = 28; k >= 0; k -= 4) *t++ = "0123456789abcdef"[results[i] >> k & 15]; *t++ = '\n'; }
    *t = 0;
    results[WORDS - 1] = used;
    return 0;
}
