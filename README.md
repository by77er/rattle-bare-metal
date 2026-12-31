# rattle-bare-metal

Definitions and proofs for running [Rattle](https://github.com/anthropics/rattle) programs on bare hardware, written in AnTT, Rattle's proof assistant.

This is a research project. It is unofficial, isn't affiliated with Anthropic, and isn't meant for production.

**Status:** the shared definitions and their laws are proved. Interrupt tables, masking and memory protection are proved to fit x86-64 and Cortex-M, and device registers to fit the platform calls of Rattle's semantics. For Cortex-M, what the processor does is still assumed.

| Folder | Holds | State |
|---|---|---|
| [`docs`](docs) | [The design](docs/DESIGN.md) of the shared definitions | being kept up to date |
| [`shared`](shared) | Memory maps, tables in memory, handlers, device registers, startup and masking, for any processor | first version, proved |
| [`instances/x86-64`](instances/x86-64) | The same for x86-64, proved against Rattle's own x86 model | interrupts and page tables |
| [`instances/cortex-m`](instances/cortex-m) | The same for Cortex-M, to be proved against `arm-model` | vectors, MPU and masking, from assumed hardware rules |
| [`platform`](platform) | Device registers as calls of Rattle's platform | first version, proved against Rattle's own machine |
| [`arm-model`](arm-model) | A formal model of Cortex-M processors and the RP2350 | being written |
| [`lowering`](lowering) | Compiling Rattle to Thumb, with a proof | later |

`shared` imports no processor, and `platform` only Rattle's semantics. An instance imports `shared` and one processor model. `lowering` will import all three.

## What the words mean here

- **Proved:** AnTT checks it, with no axiom. The statement is about a model of the processor.
- **Tested:** compared with another tool or a chip, on the cases that were run.
- **Assumed:** neither. Every assumption is listed where it is used.

## Checking it

It needs AnTT and a checkout of Rattle, at commit `3237c1496`:

```sh
ANTT_HOME=/path/to/rattle/antt ./check.sh
```

`antt` has to be on the `PATH`, or named by `ANTT`. AnTT trusts its cache, so add `--no-cache` for a final verdict.
