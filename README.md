# rattle-bare-metal

Definitions and proofs for running [Rattle](https://github.com/anthropics/rattle) programs on bare hardware, written in AnTT, Rattle's proof assistant.

This is a research project. It is unofficial, isn't affiliated with Anthropic, and isn't meant for production.

**Status:** the shared definitions and their laws are proved. Interrupt tables, masking and memory protection are proved to fit x86-64 and Cortex-M, and device registers to fit the platform calls of Rattle's semantics. The proofs are about formal models: Rattle's own for x86, and [`arm-model`](arm-model) for Cortex-M, which no real chip has been compared with yet.

| Folder | Holds | State |
|---|---|---|
| [`docs`](docs) | [The design](docs/DESIGN.md) of the shared definitions | being kept up to date |
| [`shared`](shared) | Memory maps, tables in memory, handlers, device registers, startup and masking, for any processor | first version, proved |
| [`instances/x86-64`](instances/x86-64) | The same for x86-64, proved against Rattle's own x86 model | interrupts and page tables |
| [`instances/cortex-m`](instances/cortex-m) | The same for Cortex-M, proved against `arm-model` | vectors, reset, MPU and masking |
| [`platform`](platform) | Device registers as calls of Rattle's platform | first version, proved against Rattle's own machine |
| [`arm-model`](arm-model) | A formal model of Cortex-M processors and the RP2350 | tested against simulators, and read against Arm's manual and the datasheet |
| [`arm-model/peripherals`](arm-model/peripherals) | The shape of a peripheral's state machine, and designs that several chips share | the shape, proved |
| [`arm-model/chips/rp2350/devices`](arm-model/chips/rp2350/devices) | Devices of the RP2350, and proved programs that use them | clocks, resets, GPIO, timers, UARTs and PIO, read against the datasheet |
| [`lowering`](lowering) | Compiling Rattle to Thumb, with a proof | later |
| [`parts`](parts) | Chips beside the processor, reached over a bus | one part so far |
| [`parts/cyw43439`](parts/cyw43439) | The gSPI bus to Infineon's CYW43439, the Wi-Fi and Bluetooth chip beside an RP2350 | the bus and its handshake, first version, proved; [the chip behind it cannot be](parts/cyw43439/docs/COVERAGE.md#what-cannot-be-proved-about-this-part-and-why) |

`shared` imports no processor, and `platform` only Rattle's semantics. An instance imports `shared` and one processor model. `lowering` will import all three. A part in `parts` imports no processor either: it models a bus to a chip that is not one.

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

## Versioning

Releases follow [semantic versioning](https://semver.org). AnTT's project files hold no version, so each library's is in this table and in the [changelog](CHANGELOG.md), and each release has a tag `LIBRARY-vX.Y.Z`. The libraries have separate versions, so that one can move without the others.

[`tags.sh`](tags.sh) lists every release with its commit, and pushes the tags that the remote doesn't have yet. It never moves one. Whoever releases a version adds a line there.

| Library | Version | Tag | Needs |
|---|---|---|---|
| `shared` | 0.1.0 | `shared-v0.1.0` | |
| `platform` | 0.1.0 | `platform-v0.1.0` | `shared` 0.1 |
| `instances/x86-64` | 0.1.0 | `x86-64-v0.1.0` | `shared` 0.1 |
| `instances/cortex-m` | 0.2.0 | `cortex-m-v0.2.0` | `shared` 0.1, `arm-model` 0.2 |
| `arm-model`, as a whole | 0.2.0 | `arm-model-v0.2.0` | |
| `arm-model/peripherals` | 0.1.0 | `peripherals-v0.1.0` | `arm-model` 0.2 |
| `arm-model/chips/rp2350/devices` | 0.2.0 | `rp2350-devices-v0.2.0` | `arm-model` 0.2, `arm-model/peripherals` 0.1 |
| `lowering` | none yet | | |
| `parts/cyw43439` | none yet | | |

While a version is 0.x, a minor release (0.1 → 0.2) may break what uses it, and a patch release (0.1.0 → 0.1.1) only fixes. The public API is a library's public definitions and the statements of its public theorems. These are breaking changes:

- a public name removed or renamed, or one whose meaning changes
- a theorem that asks for more or promises less, so a new premise too
- a new assumption or axiom under a theorem
- a move to another commit of Rattle that what uses the library has to follow

A new proof of the same statement isn't one. Documents and `check.sh` may change in any release.

## Licence

Apache-2.0, like Rattle. See [LICENSE](LICENSE). Nothing here is copied from Rattle, from its x86 model, from Arm's manuals, from the CYW43439's datasheet or from `cyw43-driver`.
