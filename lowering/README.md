# lowering

Compiling Rattle to Thumb, with a proof against [`arm-model`](../arm-model). **Work in progress: there is no compiler yet.**

Rattle's MIR goes to WebAssembly by [`rattle-wasm`](https://github.com/by77er/rattle-wasm), which has its own proof, and WebAssembly goes to Thumb here. [The design](docs/DESIGN.md) says why, what the theorem is, and what is left out.

| Module of [`thumb`](thumb) | Holds | State |
|---|---|---|
| `World` | A processor alone with memory and devices, and the list of what it touches | proved |
| `Ground` | What compiled code needs of the processor, and that it fetches its next instruction | proved |
| `Steps` | One step of the model, for any decoded instruction whose own effect is known | proved |
| `Known`, `Assembly` | The encodings that the compiler uses, and that the model decodes each to what is meant | proved |
| `Reaching`, `Effects` | What each of them does to registers, flags and memory, unaligned accesses included | proved |
| `Ops` | The instructions that the compiler emits as one type, and one step of the model for each where its code lies in memory | proved |

Proved means that AnTT checks it, with no axiom. It is about the Arm model, which was compared with simulators and not with a chip.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt RATTLE_WASM=/path/to/rattle-wasm ./check.sh --no-cache
```

It needs AnTT and a checkout of Rattle at commit `3237c1496`, and a checkout of `rattle-wasm` that can find that Rattle, as its README says.
