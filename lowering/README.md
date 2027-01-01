# lowering

Compiling Rattle to Thumb, with a proof against [`arm-model`](../arm-model). **Work in progress: it compiles the bodies of functions, and doesn't make a program yet.**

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
| `Copies`, `Blocks` | Copying values, and Rattle's memory laid over the chip's | proved |
| `Reaches` | One run of a MIR computation, to a value, a fault or an abort | proved |
| `Homes`, `Matching` | Where each local lives, and when the chip's memory shows what MIR has | proved |
| `Numbers`, `Wides`, `Arithmetic`, `Operators`, `Operands` | Rattle's numbers and operators on them, in one or two words | proved |
| `Reading`, `Putting`, `Straight`, `Transfers` | Operands, places, assignments, loads and stores | proved |
| `Branching` | Jumps, tests, and runs that are known only for so many steps | proved |
| `Compile` | The compiler, from a MIR body to instructions | |
| `Correct` | That it is right | proved |
| `Examples` | The code of a small function | |

## What is proved

`body_right` in [`Correct`](thumb/src/Correct.antt) is about any body that the compiler takes. Say its code lies in memory, and the processor starts it with memory that shows MIR's locals and blocks. Then for every number of steps, one of these holds:

- the processor makes that many steps without going wrong, as in an endless loop;
- it gets to where the body ends, and MIR can end the same way: with the same result, or the same kind of abort;
- MIR can be at fault, so the program was wrong already.

**What that leaves open:** nothing yet says that the code ends when MIR does. Code that went round for ever would meet the statement, even for a body that returns. Rattle's own compiler proves that every endless run of its code is one of MIR's too, and so will this.

So far the compiler takes:

- numbers, booleans and pointers: copies, constants, adding, subtracting, multiplying, bitwise operators and comparing. Other types can be copied;
- loads and stores through pointers;
- conditions, blocks, loops, returns and aborts.

It gives no code for anything else, such as calls, division, shifts, casts, fields, switches and device registers. Those come next.

Proved means that AnTT checks it, with no axiom. It is about the Arm model, which was compared with simulators and not with a chip.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./check.sh --no-cache
```

It needs AnTT and a checkout of Rattle at commit `3237c1496`.
