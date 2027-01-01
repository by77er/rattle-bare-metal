# Devices of the RP2350

What a program needs to start the chip, tell the time, switch pins and talk over a wire: clocks, resets, GPIO, timers, UARTs and the PIO, as models that the chip in [`..`](..) can run with. Each device is a module of its own, and the chip's model is left as it is.

With them come a small program in machine code that boots, prints a line and blinks an LED, and a program of the PIO that sends over a serial line, each with a proof.

| Folder | Library | Holds |
|---|---|---|
| [`src`](src) | `RP2350Devices` | The devices, how they are connected, and the chip with them (`Chip`) |
| [`examples`](examples) | | The programs, in assembly |
| [`hello`](hello) | `RP2350Hello` | The proof about the first |
| [`tests`](tests) | `DeviceTests` | The same chip as JavaScript, to run an image against a listener |

**No real RP2350 has been compared with this.** The rules were read against the *RP2350 Datasheet*, build of 19 November 2026. [What is covered, by section, and what is assumed](docs/COVERAGE.md) is listed. Where the datasheet leaves something open, the model either lets anything happen or stops.

## How it works

The model has no common time. Each clock makes its cycles by itself, a PLL locks when it likes, and a block comes out of its reset at some later moment. All of these are moves of the devices (`Devices.Happening`), and a run may take them in any order, between any two accesses of the processors. So a theorem about all runs covers every timing that the real chip could show, and some that it could not.

### A machine and its registers

New devices come in two parts, and the older ones will follow:

1. **The machine**, in [`Machines`](src/Machines): a state machine in [the shape that all of them share](../../../peripherals/README.md). It knows nothing of the chip.
2. **The registers**, in [`Registers`](src/Registers): what each read and write is for the machine, as a list of its inputs, by the shape in [`Face`](src/Face.antt).

So whatever a program does to such a device is a run of its machine, and a theorem about the machine is one about the device on the chip.

## The PIO, and what is proved of it

[`Machines/Pio`](src/Machines/Pio) has the three blocks with their twelve state machines: all nine instructions, side-set and delays, autopush and autopull, joined queues and queues as registers, the dividers, and the flags that reach from block to block. A state machine whose next step the datasheet calls undefined has none in the model.

**Proved:**

- [`Divider.exact`](src/Machines/Pio/Divider.antt): after any number of cycles, a divider has given its state machine exactly the cycles that its setting promises, to the 256th. Its fractions never add up to an error.
- [`Serial.on_time`](src/Machines/Pio/Serial.antt): a PIO program of one instruction sends words over pin 0 as a UART would. The pin shows what it should in every single cycle, whatever the divider, whatever is on the other pins, and whenever words arrive. By `one_word` and `then_the_next`, each bit lasts for exactly 8 cycles of the state machine, and the next word follows without a gap if it is there in time.
- [`Serial.beside_others`](src/Machines/Pio/Serial.antt): the same holds on block 0 among the three, whatever the other two do, for as long as none of them does something undefined.

The time in all of these is counted in cycles of the PIO. That a processor sets the program up is proved for the orders that its writes come to (`Serial.is_ready`), and not for a processor's own program.

**Tested:** [`tests/pio.js`](tests/pio.js) runs 14 small programs through the registers, most of them from the datasheet's own examples and figures, and compares them cycle by cycle. [`pio.s`](examples/pio.s) has processor 0 start the block and print a line through it, in five random orders.

## The first program, and what is proved of it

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

**Tested**: the chip compiled to JavaScript ran the same image in random orders, with the LED's period set to 50 ticks. Each of the three runs, made with version 0.1.0, heard the whole line and saw the LED change on time.

**What the proof trusts:** AnTT's kernel with its built-in arithmetic on numbers, the model of the processor, and this model of the devices. There are no axioms.

## Checking and running it

As for [the whole model](../../../README.md#checking-and-running-it), with AnTT from Rattle at commit `3237c1496`:

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh          # check, then compile for the tests
ANTT_HOME=/path/to/rattle/antt ./build.sh check --no-cache
node tests/run.js out/hello.bin 1 15 4 0x118=50    # image, seed, characters, changes, a changed word
node tests/pio.js
BY_CYCLE=1 node tests/run.js out/pio.bin 1 12 0    # after examples/build.sh
```

`examples/build.sh` assembles the programs again, with LLVM, and writes the words of the first into its proof.

## Version

0.2.0, for this folder as a whole, by [the rules of this repository](../../../../README.md#versioning). It needs `arm-model` 0.2 and `arm-model/peripherals` 0.1. Licence: Apache-2.0. Nothing of the datasheet is copied.
