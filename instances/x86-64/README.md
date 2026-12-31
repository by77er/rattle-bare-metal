# x86-64

The shared definitions for x86-64, proved against [Rattle's own x86 model](https://github.com/anthropics/rattle/tree/main/x86-model). See [the design](../../docs/DESIGN.md).

| Module | Proves |
|---|---|
| `Gates` | The model reads each 16-byte entry of our interrupt table as the gate that was meant, and its two loads get those bytes |
| `Interrupts` | With the interrupt flag clear and outside virtual machines, the model accepts no external interrupt |

## Limits

- Nothing here runs the model's whole delivery of an interrupt, which also reads the global descriptor table, checks the handler's segment and pushes a frame.
- The model stops at device memory, so nothing is proved about it.
- Startup begins in 64-bit mode. How a machine gets there isn't covered.
