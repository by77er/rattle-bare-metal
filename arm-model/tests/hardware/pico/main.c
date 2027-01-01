// SPDX-License-Identifier: Apache-2.0
// The cases on a Pico 2, which prints over USB. Any key runs them again.
#include <stdio.h>
#include "pico/stdlib.h"
#define print printf_
#include "../run.h"
#undef print
#include <stdarg.h>
static void printf_(const char *f, ...) { va_list l; va_start(l, f); vprintf(f, l); va_end(l); }

// An unexpected fault can't be reported over USB from here, so the next start says where it was.
static uint32_t __uninitialized_ram(last)[2];
void isr_hardfault(void) { last[0] = 0xca5e0000u | current; last[1] = *(volatile uint32_t *)0xe000ed28; *(volatile uint32_t *)0xe000ed0c = 0x05fa0004; for (;;); }

int main(void) {
    uint32_t fault = last[0], status = last[1]; last[0] = 0;
    stdio_init_all();
#ifndef OVER_UART
    while (!stdio_usb_connected()) sleep_ms(100);
#endif
    sleep_ms(500);
    for (;;) {
        printf("chip revision %u\n", (unsigned)rp2350_chip_version());
        if (fault >> 16 == 0xca5e) printf("case %u ended in a fault, status %x\n", (unsigned)(fault & 0xffff), (unsigned)status);
        run_all();
        printf("press a key to run them again\n");
        getchar();
    }
}
