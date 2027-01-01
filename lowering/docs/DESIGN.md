# From Rattle to Thumb, with a proof

How a verified Rattle program becomes code for a Cortex-M processor, and what is proved of that code. The state of the work is in the [README](../README.md).

## The route: through WebAssembly

```
Rattle → MIR → WebAssembly → Thumb → bytes in flash
         └ proved: rattle-wasm ┘└ proved here ┘
```

[`rattle-wasm`](https://github.com/by77er/rattle-wasm) already compiles Rattle's MIR, for whole programs, and proves that the WebAssembly keeps what was verified of the program. WebAssembly is a small language of 32-bit addresses, 32- and 64-bit numbers and structured control, and has an exact model. So only the second half is new, and its proof never mentions Rattle.

| | Through WebAssembly | Straight from MIR |
|---|---|---|
| What is left to prove | some 60 instructions | layouts, aggregates, calls, atomics and the linker again, 50,000 lines in `rattle-wasm` |
| Whole programs | as soon as the second half covers the instructions | last |
| Code | slower: values pass through a frame in memory, and every access is checked | could be better |

The aim is what can be proved first, and speed later. Later work can improve the second half without touching the first.

## The theorem

For a module `m` that compiles to an image, a processor of the Arm model that starts at the image's entry, and any devices:

> If WebAssembly's own run of `m` ends, then the processor gets, in some number of steps, to where that ending belongs: past the code with the same result, or at the place for a trap. On the way it has touched the same device registers, in the same order, with the same widths and values, and its memory holds what the module's memory holds.

- **The processor is the whole model**, `ArmM.Step.step`: it fetches halfwords from memory, decodes them and checks every access. Nothing is said of an abstract assembly language in the statement.
- **It never faults and never does what the architecture leaves open.** Both would end the model's run, and the theorem says that the run goes on.
- **All behaviours are covered.** With one processor and no interrupts, the model has one run for given device answers.
- With the first half: what MIR can't do, the processor doesn't do.

A run that never ends, as most firmware has, needs a statement of its own: for any number of steps, what the processor has touched is the beginning of what the module touches. It follows from the same simulation if each round of a loop takes at least one step. It is the next theorem after the first slices.

## What can be observed

A Linux process is observed by its system calls and its exit status. A bare chip has neither. What counts here is:

1. the list of accesses to device registers, each with its address, width and value, in order;
2. how the program ends, if it does: returned or trapped.

Registers, memory and time don't count. A device may answer a read with anything, and its answer may depend on all that was touched before. [`platform`](../../platform) gives Rattle the same accesses as calls of its platform, one call for each. In WebAssembly they are calls of imported functions, and here each becomes one load or store of that width.

## The code

| Thing | Where it lives |
|---|---|
| Locals and the operand stack | 8 bytes each in a frame in memory, at a fixed offset from R11 |
| The module's memory | one range of RAM, from the address in R10; R9 holds its size |
| Scratch | R0 to R7, never across two WebAssembly instructions |
| SP | not used by compiled code, so it stays ready for interrupts |
| A trap | a jump to one address |

- **Bounds are checked**, as WebAssembly says. The first half proves that a module made from a verified program never fails the check, so a later version can leave it out.
- The frame's layout is known when compiling, so there is no stack at run time but that of calls.
- All code is Thumb for the Main Extension (Armv7-M, Armv8-M Mainline). Cortex-M0 and M23 lack some of the encodings.

## Order of work

1. **Code without calls:** constants, locals, sums, products, comparisons, loads and stores, blocks, loops, branches. It is what `rattle-wasm`'s first compiler makes of a MIR body without calls, so the two theorems join into one from MIR to Thumb.
2. **Device registers**, one load or store each.
3. **Calls**, and the rest of the integer instructions.
4. **Whole modules:** globals, tables, data, growth of memory. Then `rattle-wasm`'s theorem about whole programs applies.
5. **The chip:** the same run on `ArmM.World.Board` with the RP2350's memory map, startup code, and a bootable image.
6. Interrupts, and the second core.

## What changes, and what is left out

| Topic | Here |
|---|---|
| **64-bit atomics** | One core without interrupts runs one thing at a time, so plain loads and stores do. With a second core they need a lock or `LDREXD`, which a Cortex-M33 doesn't have. |
| **Atomic fetches** | The same. Later they are loops of `LDREX` and `STREX`, which retry when another core interferes. |
| **Threads** | None, as in `rattle-wasm`. |
| **Linux's system calls** | None. A program that makes one needs a host that refuses it. |
| **Floats** | Later. The chip's floats are 32-bit, so `f64` needs routines. |
| **`usize`** | `rattle-wasm` starts from programs verified for x86-64, where `usize` has 64 bits. Such programs run on the chip, with 64-bit arithmetic on addresses. Programs verified for a 32-bit target need the first half for that target, which is separate work. |

## What it rests on

- The Arm model says what the processor does. It was written without Arm's full manual and compared with simulators only ([arm-model](../../arm-model/README.md)).
- WebAssembly's model is not trusted in the joined theorem: it stands on both sides and cancels out.
- The proofs use the Arm model's definitions in a few modules (`Ground`, `Steps`, `Reaching`, `Effects`). If a rule of the model changes, only those follow.
