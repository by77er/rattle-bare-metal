# platform

Device registers as calls of [Rattle](https://github.com/anthropics/rattle)'s platform, proved against the machine that defines what a Rattle program does. It needs no change to Rattle. See [the design](../docs/DESIGN.md#5-device-registers).

There are six calls: `read_register_8`, `_16` and `_32`, and the same for `write_register`. The address is an argument. A read's value is the call's result, as the `i32` with the same bits, so that it fits on 32-bit targets too.

| Module | Defines | Proves |
|---|---|---|
| `Calls` | The six rows of the platform's table, for a chip given by its registers and what they may answer | A read always has an answer |
| `Runs` | A register program run by Rattle's machine, call by call | Every run shows the program's accesses once each and in order, with values that the device may give, and leaves memory alone. Every run that the program has can happen. Using a register that the chip doesn't have is undefined behavior |

## Limits

- One thread, with no other between its calls.
- An access shows when its call returns, so nothing is said of the moment between.
- No 64-bit registers.
- [`lowering`](../lowering) compiles each of these calls to one load or store of that width, with a proof. Rattle's own compiler doesn't know them.
