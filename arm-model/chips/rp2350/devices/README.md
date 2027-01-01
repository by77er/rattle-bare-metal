# Devices of the RP2350

What a program needs to start the chip, tell the time, switch pins and talk over a wire: clocks, resets, GPIO, timers and UARTs, as models that the chip in [`..`](..) can run with. Each device is a module of its own, and the chip's model is left as it is.

With them comes a small program in machine code that boots, prints a line and blinks an LED, and a proof about it.

| Folder | Library | Holds |
|---|---|---|
| [`src`](src) | `RP2350Devices` | The devices, how they are connected, and the chip with them (`Chip`) |
| [`examples`](examples) | | The program, in assembly |
| [`hello`](hello) | `RP2350Hello` | The proof about it |
| [`tests`](tests) | `DeviceTests` | The same chip as JavaScript, to run an image against a listener |

**No real RP2350 has been compared with this.** The rules were read against the *RP2350 Datasheet*, build of 19 November 2026. [What is covered, by section, and what is assumed](docs/COVERAGE.md) is listed. Where the datasheet leaves something open, the model either lets anything happen or stops.

## How it works

The model has no common time. Each clock makes its cycles by itself, a PLL locks when it likes, and a block comes out of its reset at some later moment. All of these are moves of the devices (`Devices.Happening`), and a run may take them in any order, between any two accesses of the processors. So a theorem about all runs covers every timing that the real chip could show, and some that it could not.

## The program, and what is proved of it

[`hello.s`](examples/hello.s) is 90 instructions long. It switches the crystal on, brings the processor to 150 MHz through the PLL, sets up the timer, UART 0 on GPIO 0 and the LED on GPIO 25, sends `Hello, RP2350`, and then changes the LED every 500000 ticks of the timer.

**Proved**, in [`Theorem.keeps`](hello/src/Theorem.antt): start processor 0 with this program in flash, with anything in the registers that a reset leaves alone, and anything in the ROM, in the SRAM and in the rest of the flash. Then let the processor, the devices and the world outside make any number of moves in any order. Afterwards:

- The processor is still running the program. It has met no fault, taken no exception and reached nothing that the model leaves open.
- What a listener on GPIO 0 has heard is a beginning of the message, and no character was garbled.
- The LED has changed at most once for every 6000000 cycles of clk_ref, which are half a second at the crystal's 12 MHz, and once more. So it is never ahead of time. If something held it up, it may catch up.

One thing is asked of the world outside: that it doesn't drive these two pins itself. The other processor stays off.

**Proved too**, in [`Example.says_all`](hello/src/Example.antt): there is a run of some 27000 moves after which the whole message has been heard and the LED is on. AnTT's kernel works it out step by step.

**Not proved:**

- That it gets there in every run. Nothing in the model forces a clock to go on, so a run in which the crystal never starts is a run too.
- How late the LED may be, and that the line rests for a millisecond before the first character. Both need a common time.
- Anything about the boot ROM, which comes first on a real chip and wants a block of its own in the image. The image here has none.

**Tested**: the chip compiled to JavaScript ran the same image in random orders, with the LED's period set to 50 ticks. Each of the three runs heard the whole line and saw the LED change on time.

**What the proof trusts:** AnTT's kernel with its built-in arithmetic on numbers, the model of the processor, and this model of the devices. There are no axioms.

## Checking and running it

As for [the whole model](../../../README.md#checking-and-running-it), with AnTT from Rattle at commit `3237c1496`:

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh          # check, then compile for the tests
ANTT_HOME=/path/to/rattle/antt ./build.sh check --no-cache
node tests/run.js out/hello.bin 1 15 4 0x118=50    # image, seed, characters, changes, a changed word
```

`examples/build.sh` assembles the program again, with LLVM, and writes its words into the proof.

## Version

0.1.0, for this folder as a whole, by [the rules of this repository](../../../../README.md#versioning). It needs `arm-model` 0.2. Licence: Apache-2.0. Nothing of the datasheet is copied.
