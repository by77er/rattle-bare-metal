// SPDX-License-Identifier: Apache-2.0
// Processor 0 debugs processor 1, through the debug access port that the RP2350 gives it: halting, registers,
// memory, single steps, a breakpoint, a watchpoint and vector catch.
typedef unsigned u32;
#define REG(a) (*(volatile u32 *)(a))
volatile u32 out[14];
struct { volatile u32 count, mail, got; } shared;
volatile u32 faults, stacked;

enum { CSW = 0xd00 / 4, TAR = 0xd04 / 4, DRW = 0xd0c / 4, FAILED = 0xd24 / 4 };
#define PORT ((volatile u32 *)0x40144000)
enum { DFSR = 0xe000ed30, DHCSR = 0xe000edf0, DCRSR = 0xe000edf4, DCRDR = 0xe000edf8, DEMCR = 0xe000edfc };
enum { KEY = 0xa05f0000, DEBUGEN = 1, HALT = 2, STEP = 4 };
enum { HALTED = 1, BKPT = 2, DWTTRAP = 4, VCATCH = 8 };

void worker(void);
extern const char l0[], l1[], l2[], l3[], l4[], l5[], l6[], hard[];
__asm__(
    ".thumb_func\n.globl worker\nworker:\n ldr r4, =shared\n movs r0, #0\n"
    ".globl l0, l1, l2, l3, l4, l5, l6\n"
    "l0: ldr r1, [r4]\nl1: adds r1, #1\nl2: str r1, [r4]\nl3: cmp r0, #0\nl4: beq l0\n"
    "l5: str r0, [r4, #8]\nl6: udf #0\n"
    ".thumb_func\n.globl hard\nhard:\n mov r1, lr\n push {r1, r2}\n add r0, sp, #8\n bl on_hard\n pop {r1, r2}\n bx r1\n .pool\n");

// The instructions that fail here are four bytes long, or UDF, after which processor 1 just stays.
void on_hard(u32 *frame) {
    if (REG(0xd0000000)) { stacked = frame[6]; for (;;) __asm__("wfi"); }
    faults++; frame[6] += 4; REG(0xe000ed28) = REG(0xe000ed28); REG(0xe000ed2c) = REG(0xe000ed2c);
}

static void put(u32 at, u32 v) { PORT[TAR] = at; PORT[DRW] = v; }
static u32 get(u32 at) { PORT[TAR] = at; return PORT[DRW]; }
static u32 reg(u32 n) { put(DCRSR, n); while (!(get(DHCSR) & 1 << 16)); return get(DCRDR); }
static void set(u32 n, u32 v) { put(DCRDR, v); put(DCRSR, 1 << 16 | n); while (!(get(DHCSR) & 1 << 16)); }
static u32 go(u32 how, u32 until) {  // go on, and wait for a reason to halt
    put(DFSR, 31); put(DHCSR, KEY | DEBUGEN | how);
    while (!(get(DFSR) & until));
    while (!(get(DHCSR) & 1 << 17));
    return reg(15);
}

int main(void) {
    if (REG(0xd0000000)) worker();
    u32 x;
    while (!shared.count);
    __asm__ volatile("ldr.w %0, [%1]" : "=r"(x) : "r"(0x40142d00));  // its own port
    out[0] = faults;

    PORT[CSW] = 0x03000012;                 // words, one after the other, as Secure privileged code
    put(DHCSR, KEY | DEBUGEN | HALT);
    while (!(get(DHCSR) & 1 << 17));
    u32 before = shared.count; for (int i = 0; i < 20; i++) __asm__ volatile("nop");
    out[1] = before == shared.count && get((u32)&shared.count) == shared.count;
    u32 pc = reg(15); out[2] = pc >= (u32)l0 && pc < (u32)l5 && reg(4) == (u32)&shared.count;

    const char *const next[] = { l0, l1, l2, l3, l4, l0 };
    for (int i = 0; i < 7; i++) {
        u32 to = go(STEP, HALTED);
        for (int k = 0; k < 5; k++) if (pc == (u32)next[k]) { out[3] += to == (u32)next[k + 1]; break; }
        pc = to;
    }
    put(0xe0002008, (u32)l2 | 1); put(0xe0002000, 3);
    out[4] = go(0, BKPT) == (u32)l2;
    x = shared.count; out[5] = reg(1) == x + 1;
    put(0xe0002000, 2);

    put(DEMCR, 1 << 24 | 1 << 10);          // TRCENA and VC_HARDERR
    put(0xe0001030, (u32)&shared.count); put(0xe0001038, 2 << 10 | 1 << 4 | 5);
    pc = go(0, DWTTRAP); out[6] = shared.count > x && pc >= (u32)l0 && pc < (u32)l5;
    out[7] = get(0xe0001038) >> 24 & 1;
    put(0xe0001038, 0);

    PORT[TAR] = (u32)&shared.mail; PORT[((u32)&shared.mail & 0x3ff) / 4] = 0xcafe; out[8] = shared.mail;
    set(0, 0x1234);
    out[9] = go(0, VCATCH) == ((u32)hard & ~1u);
    out[10] = shared.got;
    put(DHCSR, KEY); while (!stacked); out[11] = stacked == (u32)l6;
    out[12] = out[13] = 1;
    for (;;) __asm__("wfi");
}
