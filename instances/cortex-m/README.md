# cortex-m

The shared definitions for Cortex-M processors with Armv8-M Mainline, such as the M33. See [the design](../../docs/DESIGN.md).

**What the processor does is assumed here.** `Hardware` says it in 15 lines or so, from Arm's manual. It is to be replaced by imports from `arm-model`. The rest is proved from it.

| Module | Proves |
|---|---|
| `Vectors` | With our table in memory and its address in the register, each exception starts its handler, and a reset sets the stack pointer |
| `Protection` | The registers that we compute make the MPU enforce the map: it lets through what the map permits, at the address itself, and refuses all else |
| `Priorities` | PRIMASK and BASEPRI hold back what they are meant to, and an inner section lets nothing in |

## Limits

- `Protection` is about all addresses but 0xE0000000 to 0xE00FFFFF, which the MPU doesn't check. The default map for privileged code has to be off.
- A region is made of blocks of 32 bytes, and can't forbid reads alone. The map has to fit in the MPU's regions, commonly 8.
- `Vectors` needs a table at a multiple of 128. Arm also asks for a multiple of the table's size, rounded up to a power of two. The proof doesn't use that, so it has to be seen to.
- BASEPRI and these regions don't exist on every Cortex-M: a Cortex-M0+ has no BASEPRI, and its regions are powers of two.
- Security states aren't covered.
