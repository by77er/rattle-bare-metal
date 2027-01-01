# arm-model

A formal model of Arm's Cortex-M processors, and of the Arm side of the RP2350, written in AnTT.

It says what a processor does with every instruction, interrupt and fault, as a function that can be run and reasoned about. It is meant as the ground that a compiler from Rattle to Thumb is proved against.

| Folder | Library | Holds |
|---|---|---|
| [`core`](core) | `ArmM` | What Armv6-M, Armv7-M and Armv8-M share, with settings for what differs, and a machine of several processors, memory and devices |
| [`cortex`](cortex) | `CortexM` | Settings for Cortex-M0, M0+, M3, M4, M7, M23 and M33 |
| [`chips/rp2350`](chips/rp2350) | `RP2350` | The chip: two Cortex-M33 processors, address map, fixed security attributes, the single-cycle IO block, two coprocessors |
| [`tests`](tests) | `Tests` | Comparisons with LLVM, Unicorn and QEMU |

Read more:

- [What it covers and why it is built this way](docs/SCOPE.md)
- [What is modelled, and what isn't](docs/COVERAGE.md)
- [What is proved](docs/THEOREMS.md)
- [How it was tested, and where it differs from simulators](docs/DIFFERENCES.md)
- [How to compare it with a real Pico 2](tests/hardware/README.md)

**No real RP2350 has been compared with it.** What the documents call tested was tested against simulators.

## Where to start

| To | Look at |
|---|---|
| follow one step of a processor | `ArmM.Step.step` |
| find what an instruction does | `ArmM.Exec.Run`, which lists them all |
| run several processors with devices | `ArmM.World.Board` |
| add a device | `ArmM.World.Device`, and `RP2350.Sio` as an example |
| describe another chip | `RP2350.Chip` as an example, or `tests/src/Running.antt` for the smallest one |

A step is a tree of requests to memory and the outside (`ArmM.Machine.Prog`), so that other processors and devices can act between any two of them. Where the architecture leaves a value open, the tree asks for it. Where it promises nothing, the tree ends as `stuck` and names the reason.

## Checking and running it

It needs AnTT from Rattle, at commit `3237c1496`:

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh
```

That checks the libraries and compiles them to JavaScript for the tests, which need Node.js, Python 3 and what each names at its top. `./build.sh check --no-cache` only checks, and trusts no earlier run.

## Version

0.1.0, for the folder as a whole, by [the rules of this repository](../README.md#versioning). It is the first release: the processors, the RP2350's Arm side, the place for devices, and the tests.

## Sources

The rules follow the *Armv8-M Architecture Reference Manual* (Arm DDI 0553), in words and definitions of their own. Nothing of its text or pseudocode is copied. **The full manual wasn't at hand while they were written**, so they haven't been compared with it rule by rule, and rest on general knowledge of it and on the tests. Facts about the chip come from Raspberry Pi's `pico-sdk` and boot ROM sources. Licence: Apache-2.0.
