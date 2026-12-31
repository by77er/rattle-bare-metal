# rattle-bare-metal

Definitions and proofs for running [Rattle](https://github.com/anthropics/rattle) programs on bare hardware, written in AnTT, Rattle's proof assistant.

This is a research project. It is unofficial, isn't affiliated with Anthropic, and isn't meant for production.

**Status:** the design is written. No definition has been checked yet, and nothing here is proved.

| Folder | Holds | State |
|---|---|---|
| [`docs`](docs) | [The design](docs/DESIGN.md) of the shared definitions | first version |
| [`shared`](shared) | Memory maps, tables in memory, handlers, device registers, startup and masking, for any processor | not started |
| [`instances/x86-64`](instances/x86-64) | The same for x86-64, proved against Rattle's own x86 model | not started |
| [`instances/cortex-m`](instances/cortex-m) | The same for Cortex-M, proved against `arm-model` | not started |
| [`arm-model`](arm-model) | A formal model of Cortex-M processors and the RP2350 | being written |
| [`lowering`](lowering) | Compiling Rattle to Thumb, with a proof | later |

`shared` imports no processor. An instance imports `shared` and one processor model. `lowering` will import all three.

## What the words mean here

- **Proved:** AnTT checks it, with no axiom. The statement is about a model of the processor.
- **Tested:** compared with another tool or a chip, on the cases that were run.
- **Assumed:** neither. Every assumption is listed where it is used.
