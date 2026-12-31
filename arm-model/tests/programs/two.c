// SPDX-License-Identifier: Apache-2.0
// Both processors at once: shared counters, messages, interrupts and the coprocessors. The results
// don't depend on the order in which the processors run.
#include <stdint.h>
#define REG(a) (*(volatile uint32_t *)(a))
#define SIO 0xd0000000u
#define N 40
struct { volatile uint32_t atomic, locked, echo, bells, ticks, gpio, gpio2, enables, canary, truth, count, done[2]; } out;
static volatile uint32_t flag, awake;

static void add(volatile uint32_t *p) {
    uint32_t v, failed;
    do {
        __asm volatile("ldrex %0, [%1]" : "=r"(v) : "r"(p));
        __asm volatile("strex %0, %1, [%2]" : "=&r"(failed) : "r"(v + 1), "r"(p));
    } while (failed);
    __asm volatile("dmb");
}
static void send(uint32_t v) { while (!(REG(SIO + 0x50) & 2)); REG(SIO + 0x54) = v; __asm volatile("sev"); }
static uint32_t receive(void) { while (!(REG(SIO + 0x50) & 1)) __asm volatile("wfe"); return REG(SIO + 0x58); }

void irq(void) { REG(SIO + 0x18c) = 1; out.bells++; __asm volatile("dsb"); }
void tick(void) { out.ticks++; if (out.ticks == 3) REG(0xe000e010) = 0; }

// Checked with interrupts held back, so that none can slip in between the check and the sleep.
#define SLEEP_WHILE(c) for (;;) { __asm volatile("cpsid i"); if (!(c)) break; __asm volatile("wfi\ncpsie i\nisb"); }

static void both(void) {
    for (int i = 0; i < N; i++) add(&out.atomic);
    for (int i = 0; i < N; i++) {
        while (!REG(SIO + 0x104));
        __asm volatile("dmb");
        out.locked++;
        __asm volatile("dmb");
        REG(SIO + 0x104) = 0;
    }
}

int main(void) {
    int me = REG(SIO);
    REG(0xe000e008) |= 1u << 29;  // all exclusives are shared ones
    REG(0xe000ed88) |= 0xc003;    // coprocessors 0 and 7
    __asm volatile("dsb\nisb");
    both();
    if (me == 0) {
        for (uint32_t i = 1; i <= 8; i++) { send(i); out.echo += receive(); }
        send(1);
        for (int i = 0; i < 5; i++) { REG(SIO + 0x180) = 1; while (REG(SIO + 0x180) & 1); }
        while (!awake);
        // Time.
        REG(0xe000e014) = 20; REG(0xe000e018) = 0; REG(0xe000e010) = 7;
        SLEEP_WHILE(out.ticks < 3); __asm volatile("cpsie i");
        // Pins, through the coprocessor and back through the bus.
        __asm volatile("mcr p0, #0, %0, c0, c0" :: "r"(0x0f0f));
        __asm volatile("mcr p0, #1, %0, c0, c0" :: "r"(0x00ff));
        __asm volatile("mcr p0, #6, %0, c0, c0" :: "r"(33));
        __asm volatile("mcrr p0, #4, %0, %1, c0" :: "r"(16), "r"(1));
        __asm volatile("mcrr p0, #2, %0, %1, c4" :: "r"(0x30), "r"(2));
        out.gpio = REG(SIO + 0x10); out.gpio2 = REG(SIO + 0x14); 
        REG(SIO + 0x40) = 0x10;
        uint32_t lo, hi; __asm volatile("mrrc p0, #0, %0, %1, c4" : "=r"(lo), "=r"(hi)); out.enables = lo + hi * 256;
        // Redundancy checks that hold.
        uint32_t t, c;
        __asm volatile("mrc p7, #1, %0, c0, c0, #0" : "=r"(t)); out.truth = t;
        __asm volatile("mcrr p7, #8, %0, %1, c0" :: "r"(0x12345678), "r"(0x9abcdef0));
        __asm volatile("mrc p7, #1, %0, c0, c0, #0" : "=r"(t)); out.truth += t;
        __asm volatile("mrc p7, #0, %0, c4, c2, #1" : "=r"(c)); out.canary = c;
        __asm volatile("mcr p7, #0, %0, c4, c2, #1" :: "r"(c));
        __asm volatile("mcrr p7, #7, %0, %1, c0" :: "r"(c), "r"(c));
        __asm volatile("mcr p7, #4, r0, c1, c0, #0"); __asm volatile("mcr p7, #5, r0, c1, c0, #1"); __asm volatile("mcr p7, #5, r0, c1, c1, #1");
        out.count = 1;
    } else {
        for (int i = 0; i < 8; i++) send(receive() * 3);
        receive();
        REG(0xe000e100) = 1u << 26;
        __asm volatile("cpsie i");
        SLEEP_WHILE(out.bells < 5);
        awake = 1;
    }
    out.done[me] = 1;
    return 0;
}
