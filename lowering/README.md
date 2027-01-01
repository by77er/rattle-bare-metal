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
| `Reaches`, `Paths` | One run of a MIR computation, with the registers it touches: to a value, a fault or an abort, a part of it, or for ever | proved |
| `Homes`, `Matching` | Where each local lives, and when the chip's memory shows what MIR has | proved |
| `Numbers`, `Wides`, `Arithmetic`, `Operators`, `Operands` | Rattle's numbers and operators on them, in one or two words | proved |
| `Reading`, `Putting`, `Straight`, `Transfers` | Operands, places, assignments, loads and stores | proved |
| `Devices`, `Touching` | Calls of [`platform`](../platform) that read or write a device register, as one load or store each | proved |
| `Branching` | Jumps, tests, and runs that are known only for so many steps | proved |
| `Compile` | The compiler, from a MIR body to instructions | |
| `Correct` | That it is right | proved |
| `Examples` | The code of a small function | |

## What is proved

Two theorems in [`Correct`](thumb/src/Correct.antt) are about any body that the compiler takes. Say its code lies in memory, and the processor starts it with memory that shows MIR's locals and blocks. Say also that the chip has each register where MIR's platform has it, and that it gives only answers that the platform allows.

- **`safe`:** for every `n`, the processor makes `n` steps without going wrong, or it gets to an end within its run. After `n` steps, the device accesses it has made are the first ones of a run that MIR has: the same registers, widths and values, in the same order. At an end, MIR can end the same way: with the same accesses, and the same result or kind of abort. Or else MIR can be at fault, so the program was wrong already.
- **`ends_with_it`:** if the processor gets to no end, MIR has a run that never ends either. So code of a body that always ends gets to an end.

So far the compiler takes:

- numbers, booleans and pointers: copies, constants, adding, subtracting, multiplying, bitwise operators and comparing. Other types can be copied;
- loads and stores through pointers;
- reads and writes of device registers of 8, 16 and 32 bits, for a target whose system calls are `platform`'s;
- conditions, blocks, loops, returns and aborts.

It gives no code for anything else, such as calls, division, shifts, casts, fields and switches. Those come next.

Proved means that AnTT checks it, with no axiom. It is about the Arm model, which was compared with simulators and not with a chip. What the theorems ask of the chip (`Ground` and `Fitted`) is a premise: nobody has shown yet that the RP2350 meets it.

## What is tested

[`tests/qemu.py`](tests/qemu.py) makes random bodies, compiles them with the compiler that the proof is about, and runs the code on QEMU's Cortex-M33 (`mps2-an505`). It compares where the code ends, its result, every local and memory with a small interpreter of MIR, written separately. Half the bodies have 32-bit pointers and half 64-bit ones. In the last run, 960 bodies with 0.9 MB of code all agreed. A body of these has at most about ten local variables and three loops, and always ends.

The 664 register accesses in them go to ordinary memory. So the test sees their addresses, widths and values, and not their order or number.

This checks what the proof takes for granted: that the Arm model and Rattle's semantics, as used here, mean what they should. No chip has run any of this code.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./check.sh --no-cache
```

It needs AnTT and a checkout of Rattle at commit `3237c1496`. The test also needs clang, lld and `qemu-system-arm`:

```sh
tests/qemu.py 120 1    # how many bodies, and a seed
```
