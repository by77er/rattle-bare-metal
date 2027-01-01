# lowering

Compiling Rattle to Thumb, with a proof against [`arm-model`](../arm-model). **Work in progress: there is no compiler yet.**

It takes Rattle's MIR straight to Thumb, for targets with 32- or 64-bit pointers. [The design](docs/DESIGN.md) says what the theorem is, how the code looks, and what is left out.

| Module of [`thumb`](thumb) | Holds | State |
|---|---|---|
| `World` | A processor alone with memory and devices, and the list of what it touches | proved |
| `Bytes` | Numbers in memory, and what a store leaves as it was | proved |
| `Ground` | What compiled code needs of the processor, and that it fetches its next instruction | proved |
| `Steps` | One step of the model, for any decoded instruction whose own effect is known | proved |
| `Known`, `Assembly` | The encodings that the compiler uses, and that the model decodes each to what is meant | proved |
| `Reaching`, `Effects` | What each of them does to registers, flags and memory, unaligned accesses included | proved |
| `Ops` | The instructions that the compiler emits as one type, and one step of the model for each where its code lies in memory | proved |
| `Walking` | Many steps, and one piece of code after another | proved |
| `Terms`, `Computing`, `Evaluating` | Terms over 32-bit words, and code that leaves a term's value in a register | proved |
| `Commands` | Writes to memory, one after another, and code that makes them and leaves everything else as it was | proved |

Proved means that AnTT checks it, with no axiom. It is about the Arm model, which was compared with simulators and not with a chip.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./check.sh --no-cache
```

It needs AnTT and a checkout of Rattle at commit `3237c1496`.
