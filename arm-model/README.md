# arm-model

A formal model of Arm's Cortex-M processors, and of the Arm side of the RP2350, written in AnTT.

It says what a processor does with every instruction, interrupt and fault, as a function that can be run and reasoned about. It is meant as the ground that a compiler from Rattle to Thumb is proved against.

| Folder | Library | Holds |
|---|---|---|
| [`core`](core) | `ArmM` | What Armv6-M, Armv7-M and Armv8-M share, with settings for what differs, and a machine of several processors, memory and devices |
| [`cortex`](cortex) | `CortexM` | Settings for Cortex-M0, M0+, M3, M4, M7, M23 and M33 |
| [`chips/rp2350`](chips/rp2350) | `RP2350` | The chip: two Cortex-M33 processors, address map, fixed security attributes, the single-cycle IO block, three coprocessors |
| [`tests`](tests) | `Tests` | Comparisons with LLVM, Unicorn and QEMU |

Read more:

- [What it covers and why it is built this way](docs/SCOPE.md)
- [What is modelled, and what isn't](docs/COVERAGE.md)
- [What is proved](docs/THEOREMS.md)
- [Which rules were checked against the manuals](docs/CHECKED.md)
- [How it was tested, and where it differs from simulators](docs/DIFFERENCES.md)
- [How to compare it with a real Pico 2](tests/hardware/README.md)
- [Reads satisfied late: the decision, and how the mechanism works](docs/PROMISES.md)
- [Where the work stands, and how to go on](HANDOFF.md)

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

0.2.0, for the folder as a whole, by [the rules of this repository](../README.md#versioning). Arm's manual and the chip's datasheet were read against 0.1.0, and about 70 points changed. [What that found](docs/DIFFERENCES.md#mistakes-found-so-far) is listed.

It breaks code written for 0.1.0:

- `RP2350.Chip` has lost its parameter `hidden`. The functions behind it are in the datasheet, and now in `RP2350.Rcp`.
- `Fault.protection` says from which security state the access came.
- `Exception.Entry` and `Exception.Return` have other parts, though `Entry.take` and `Step.step` keep their types.
- Where code may run is `Protection.may_run` for a region, and `default_runs` only for the default map.

**Since 0.2.0, and not yet released:** debugging, with breakpoints, watchpoints, stepping and the ports by which one processor debugs the other, the double-precision coprocessor, the interpolators, TMDS encoder and platform timer of the SIO, and what [the manuals of Armv6-M and Armv7-M](docs/CHECKED.md#settings-of-other-processors) say differently. It will be 0.3.0, as it breaks code: the world of `RP2350` has a field `dcp`, `Coprocessors.give` takes the value of what is open, the chip's bus shares `advance` between its devices and the SIO's timer, `Memory.Origin`, `Entry.Link` and some functions for faults have more parts, and accesses to memory of two kinds at once stop. With debugging came:

- `Implementation.plain`, which lists a chip's identification registers, in place of `secure_debug`
- `Arch.debug` and `System.debug`. A step is what it was while `Debug.is_idle` holds, so a proof about a program needs that fact of its start.
- `Device.inspects` and `Device.inspected`, `Requester.debugger` and `Choice.inspect`, for devices that debug a processor
- the field `ports` in the world of `RP2350`, and `Private.answered`

[The chip's boot ROM](tests/bootrom.py) runs on it, compiled from its source. For that came `Reply.varies`, with which a device leaves the value of an answer open, and `Place.upkeep`. Resets while the model runs added `Device.holds`, `Chip.vectors`, `Chip.restarts`, `Choice.restart` and `Running.held`.

## Sources

The rules follow Arm's [manuals](docs/CHECKED.md) for Armv8-M, Armv7-M and Armv6-M, in words and definitions of their own. Nothing of its text or pseudocode is copied. Facts about the chip come from the *RP2350 Datasheet*, and from Raspberry Pi's `pico-sdk` and boot ROM sources. Licence: Apache-2.0.
