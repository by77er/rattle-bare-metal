# Peripherals as state machines

What chips share of their peripherals, as an AnTT library that knows no chip: no addresses, no registers and no other devices.

[`Machine`](src/Machine.antt) is the shape of all of them: states, inputs, an output for each state, and a step that gives one next state at most. Cycles of a clock, levels on pins, commands and whatever a manual leaves open are all inputs. Without a next state, the manual doesn't say what happens.

| Theorem | Says |
|---|---|
| `always` | What holds at first and survives every step holds wherever the machine gets |
| `same_trace` | Two machines whose steps fit together show the same, for as long as they go on |
| `lifted` | What every step of a machine keeps, a system keeps that moves the machine only by its own inputs (`Part`) |

So a theorem about one peripheral is proved on its machine alone, and then holds for it on a chip.

## Designs

| Design | Modelled | Proved |
|---|---|---|
| [Arm's PL022](src/Pl022/Port.antt), a synchronous serial port | Motorola's SPI, Texas Instruments' format and Microwire, as master and (but for Microwire) as slave, with its queues and interrupts | [`Heard`](src/Pl022/Heard.antt): an ear on the wires of an SPI master hears every word, in order |

They were read from the chapters of the RP2350's datasheet that quote Arm's manual. [What is assumed](../chips/rp2350/devices/docs/COVERAGE.md#assumptions) is listed there.

More standard designs that several makers use will have their machines here. Those of one maker are with the chip, as in [the RP2350's devices](../chips/rp2350/devices).

Version 0.1.0 and the PL022, which has no version yet, by [the rules of this repository](../../README.md#versioning). Licence: Apache-2.0.
