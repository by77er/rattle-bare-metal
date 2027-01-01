# cortex-m

The shared definitions for Cortex-M processors with Armv8-M Mainline, such as the M33, proved against [`arm-model`](../../arm-model). See [the design](../../docs/DESIGN.md).

Nothing about the hardware is assumed here. The proofs are as good as the model, and [no real chip has been compared with it yet](../../arm-model/README.md).

| Module | Proves |
|---|---|
| `Vectors` | With our table in memory and its address in the register, the model goes to the handler of whichever exception is due. After a reset it has our stack pointer, starts at our first handler, and nothing is pending |
| `Rules` | What the model's MPU answers, in terms of its registers |
| `Protection` | The registers that we compute make the model's MPU enforce the map: it lets through what the map permits, at the address itself, and refuses all else. An aligned load or store is refused just if the map doesn't permit it |
| `Priorities` | `CPSID i` and a write to `BASEPRI_MAX` hold back what they are meant to, and an inner section lets nothing in |

## Limits

- `Vectors` starts when the frame is saved. Saving it can fault, and then another exception may be due. Secure code that is interrupted by a Non-secure handler isn't covered, and the table has to be readable in the handler's security state. After a reset, the data that a program starts with still has to be copied.
- A write to VTOR keeps only multiples of 128, and Arm also asks for a multiple of the table's size, rounded up to a power of two. That has to be seen to.
- `Protection` is about all addresses but 0xE0000000 to 0xE00FFFFF, which the MPU doesn't check. The default map for privileged code has to be off.
- A region is made of blocks of 32 bytes, and can't forbid reads alone. The map has to fit in the MPU's regions, commonly 8.
- **Code only runs below 0x40000000 or from 0x60000000 to 0x9FFFFFFF.** The model refuses it elsewhere even if a region allows it, so the map may not ask for it. QEMU does allow it, outside the system region from 0xE0000000 on. Which of the two a chip follows isn't settled.
- BASEPRI and these regions don't exist on every Cortex-M: a Cortex-M0+ has no BASEPRI, and its regions are powers of two.
