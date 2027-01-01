// SPDX-License-Identifier: Apache-2.0
// Runs each case from its first frame and buffer, and prints the label and both afterwards.
#include "cases.h"
typedef unsigned char u8;
unsigned run(unsigned code, void *frame);
void write0(const char *);
static char line[2 * (FRAME + BUFFER) + 8];
static char *hex(char *at, const u8 *p, unsigned n) {
  for (unsigned i = 0; i < n; i++) { *at++ = "0123456789abcdef"[p[i] >> 4]; *at++ = "0123456789abcdef"[p[i] & 15]; }
  return at;
}
int main(void) {
  u8 *frame = (u8 *)FRAME_AT, *buffer = (u8 *)BUFFER_AT;
  for (unsigned n = 0; n < COUNT; n++) {
    for (unsigned i = 0; i < FRAME; i++) frame[i] = frames[n][i];
    for (unsigned i = 0; i < BUFFER; i++) buffer[i] = buffers[n][i];
    u8 label = run(code_at[n], frame);
    char *at = hex(line, &label, 1);
    *at++ = ' '; at = hex(at, frame, FRAME); *at++ = ' '; at = hex(at, buffer, BUFFER); *at++ = '\n'; *at = 0;
    write0(line);
  }
  return 0;
}
