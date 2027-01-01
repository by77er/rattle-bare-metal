// SPDX-License-Identifier: Apache-2.0
// Runs each program from its first frame and buffer. Prints the label that it left for, whether it wrote
// outside its room for frames, and that frame and the buffer afterwards.
#include "cases.h"
typedef unsigned char u8;
#define GUARD 64
unsigned run(unsigned code, void *frame, void *limit);
void write0(const char *);
static char line[2 * (FRAME + BUFFER) + 16];
static char *hex(char *at, const u8 *p, unsigned n) {
  for (unsigned i = 0; i < n; i++) { *at++ = "0123456789abcdef"[p[i] >> 4]; *at++ = "0123456789abcdef"[p[i] & 15]; }
  return at;
}
int main(void) {
  u8 *frame = (u8 *)FRAME_AT, *buffer = (u8 *)BUFFER_AT;
  for (unsigned n = 0; n < COUNT; n++) {
    u8 *limit = frame + room[n];
    for (unsigned i = 0; i < own[n]; i++) frame[i] = frames[n][i];
    for (unsigned i = 0; i < BUFFER; i++) buffer[i] = buffers[n][i];
    for (unsigned i = 0; i < GUARD; i++) frame[-1 - (int)i] = limit[i - 1] = 0xa5;
    u8 label = run(code_at[n], frame, limit), wrong = 0;
    for (unsigned i = 0; i < GUARD; i++) wrong |= (frame[-1 - (int)i] ^ 0xa5) | (limit[i - 1] ^ 0xa5);
    char *at = hex(line, &label, 1);
    *at++ = ' '; at = hex(at, &wrong, 1);
    *at++ = ' '; at = hex(at, frame, FRAME); *at++ = ' '; at = hex(at, buffer, BUFFER); *at++ = '\n'; *at = 0;
    write0(line);
  }
  return 0;
}
