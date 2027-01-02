# Devices of the RP2350

What a program needs to start the chip, tell the time, switch pins and talk over a wire: clocks, resets, GPIO, timers, UARTs, SPI, I2C, the ADC, the watchdog, the PIO, the DMA and PWM, as models that the chip in [`..`](..) can run with. Each device is a module of its own, and the chip's model is left as it is.

With them come proofs: about a small program in machine code that boots, prints a line and blinks an LED, about a program of the PIO that sends over a serial line, about copies and paced transfers by the DMA, about the waveforms of PWM, and about what is heard over SPI and I2C.

| Folder | Library | Holds |
|---|---|---|
| [`src`](src) | `RP2350Devices` | The devices, how they are connected, and the chip with them (`Chip`) |
| [`examples`](examples) | | The programs, in assembly |
| [`hello`](hello) | `RP2350Hello` | The proof about the first |
| [`tests`](tests) | `DeviceTests` | The same chip as JavaScript, to run an image against a listener |

What is left to model, and how to go on, is in [the handoff](HANDOFF.md).

**No real RP2350 has been compared with this.** The rules were read against the *RP2350 Datasheet*, build of 19 November 2026. [What is covered, by section, and what is assumed](docs/COVERAGE.md) is listed. Where the datasheet leaves something open, the model either lets anything happen or stops.

## How it works

The model has no common time. Each clock makes its cycles by itself, a PLL locks when it likes, and a block comes out of its reset at some later moment. All of these are moves of the devices (`Devices.Happening`), and a run may take them in any order, between any two accesses of the processors. So a theorem about all runs covers every timing that the real chip could show, and some that it could not.

### A machine and its registers

New devices come in two parts, and the older ones will follow:

1. **The machine**, in [`Machines`](src/Machines): a state machine in [the shape that all of them share](../../../peripherals/README.md). It knows nothing of the chip. Designs that other chips have too, such as Arm's PL022 for SPI and the DesignWare controller for I2C, are in [a library of their own](../../../peripherals).
2. **The registers**, in [`Registers`](src/Registers): what each read and write is for the machine, as a list of its inputs, by the shape in [`Face`](src/Face.antt).

So whatever a program does to such a device is a run of its machine, and a theorem about the machine is one about the device on the chip.

## The tick generators, and what is proved of them

All six of them, in [`Ticks.antt`](src/Ticks.antt): one tick in so many cycles of clk_ref, for the two processors, the two timers, the watchdog and the RISC-V timer. They are what the timers and the watchdog count, so what they are worth is what those are worth.

**Proved**, for a generator that runs with a period and a count inside it, which is how `settle` starts one and all that a write may leave it:

- `no_drift`: after any number of cycles of clk_ref, the count it has left plus the cycles that have gone by is the count it began with plus a whole period for each tick it made. Nothing is rounded away, however long it runs.
- `steady`: the same as bounds. The time that its ticks stand for and the time that the cycles stand for are never a whole period apart. So a watchdog loaded with *n*, on a generator whose period is *c*, fires *n · c* cycles of clk_ref later, give or take one period: `Watchdog.on_time` gives the tick it fires on, and `steady` what a tick is worth in cycles. That last step is still by hand — nothing in the model puts the two together as one theorem.

**Tested:** [`tests/ticks.js`](tests/ticks.js) runs 8 cases through the registers, cycle by cycle, and counts what `steady` bounds.

## The PIO, and what is proved of it

[`Machines/Pio`](src/Machines/Pio) has the three blocks with their twelve state machines: all nine instructions, side-set and delays, autopush and autopull, joined queues and queues as registers, the dividers, and the flags that reach from block to block. A state machine whose next step the datasheet calls undefined has none in the model.

**Proved:**

- [`Divider.exact`](src/Machines/Divider.antt): after any number of cycles, a divider has given its state machine exactly the cycles that its setting promises, to the 256th. Its fractions never add up to an error.
- [`Serial.on_time`](src/Machines/Pio/Serial.antt): a PIO program of one instruction sends words over pin 0 as a UART would. The pin shows what it should in every single cycle, whatever the divider, whatever is on the other pins, and whenever words arrive. By `one_word` and `then_the_next`, each bit lasts for exactly 8 cycles of the state machine, and the next word follows without a gap if it is there in time.
- [`Serial.beside_others`](src/Machines/Pio/Serial.antt): the same holds on block 0 among the three, whatever the other two do, for as long as none of them does something undefined.

The time in all of these is counted in cycles of the PIO. That a processor sets the program up is proved for the orders that its writes come to (`Serial.is_ready`), and not for a processor's own program.

**Tested:** [`tests/pio.js`](tests/pio.js) runs 14 small programs through the registers, most of them from the datasheet's own examples and figures, and compares them cycle by cycle. [`pio.s`](examples/pio.s) has processor 0 start the block and print a line through it, in five random orders.

## The DMA, and what is proved of it

[`Machines/Dma`](src/Machines/Dma) has the controller: 16 channels, each a machine of its own, and what connects them, which are chains, pacing timers, the checksum sniffer, interrupts, levels of security and the protection unit. It moves data while the processors run. Each transfer is a read and a later write, and any other move may come in between.

**Proved**, for every order of moves:

- [`Copy.copied`](src/Machines/Dma/Copy.antt): when a channel that copies memory stops without an error, the target holds what the source held at the start. Meanwhile the processors and the other channels may do anything else: write elsewhere in memory, or start, stop and set up other channels. Source and target must not overlap, and nobody may write to either or set up this channel anew.
- [`Credits.never_too_much`](src/Machines/Dma/Credits.antt): a channel that a device paces never writes to it when it is full. This holds through pauses, aborts, errors of the bus and new sequences, for a device of any size that only this channel writes to.
- [`Parts.part`](src/Machines/Dma/Parts.antt): each channel does only what it can do alone, whatever the other 15 do. So a theorem about one channel holds in the whole controller.

[`Example.ends_right`](src/Machines/Dma/Example.antt) is one whole copy of three words, which AnTT's kernel works out step by step. That a copy comes to its end in every run is not proved: nothing in the model forces a transfer to happen.

The two theorems are about the controller beside a memory or a device that stands for any. That a processor's program sets a channel up is not part of them.

**Tested:** [`tests/dma.js`](tests/dma.js) runs 17 cases through the registers, each in many random orders, with known values for the checksums. In [`dma.s`](examples/dma.s) a channel carries a line of text from the flash to the PIO, which prints it, in five random orders.

## PWM, and what is proved of it

[`Machines/Pwm`](src/Machines/Pwm) has the 12 slices, each a machine of its own: counting up or both ways, two outputs or an input that opens the divider, levels that wait for the next wrap, and shifts of the phase. A wrap can interrupt and ask the DMA for a transfer.

**Proved** of a slice that counts cycles, in [`Wave`](src/Machines/Pwm/Wave.antt), for both ways to count, every divider and every number of cycles:

- `shows`: output A is high exactly while the counter's place in its period is below the level. The period is TOP + 1 counts, or twice as many both ways, and how many counts a number of cycles gives is known to the 256th (`Divider.exact`).
- `never` and `always`: a level of 0 gives no pulse, and one above TOP no gap.
- `waits`: nothing that is written to a slice that is on changes the levels in use. Only a wrap does, and then the limit and both levels change at once.

**Tested:** [`tests/pwm.js`](tests/pwm.js) runs 14 cases through the registers, cycle by cycle, each in many random orders. In [`pwm.s`](examples/pwm.s) a DMA channel fades the LED by writing a level at each wrap, and the pin stayed high for exactly the cycles asked for, in three random orders.

## SPI, and what is proved of it

Both SPI blocks are Arm's [PL022](../../../peripherals/src/Pl022/Port.antt): all of its formats (Motorola's in four modes, Texas Instruments' and Microwire), words of 4 to 16 bits, master and slave, queues, loopback, interrupts and requests to the DMA.

**Proved** of a master in Motorola's four modes, in [`Heard`](../../../peripherals/src/Pl022/Heard.antt), for every speed and size of words, and for every order in which words are written and read:

- `arrives`: a listener that knows the format, and only sees the three wires, never finds the data line unsure when it takes a bit. What it has heard is what was written, in order, but for the words that still wait and at most one that is on the wires.
- `all_heard`: once nothing waits and the block rests, it has heard everything.

**Tested:** [`tests/spi.js`](tests/spi.js) runs 14 cases through the registers: each format against a partner that was written from the datasheet's text and figures, in both directions, and two blocks against each other as master and slave. In [`spi.s`](examples/spi.s) processor 0 sends a line, which a listener on the pins heard in three random orders.

## I2C, and what is proved of it

Both I2C blocks are Synopsys' [DesignWare controller](../../../peripherals/src/DwI2c/Port.antt): a master or a slave with 7 or 10 bits of address, second STARTs, general calls, arbitration, clock stretching, filters, queues, aborts with their causes, interrupts and requests to the DMA.

**Proved** of the signals that a master makes, in [`Heard`](../../../peripherals/src/DwI2c/Heard.antt), for all counts that leave the filters enough time, and whatever the program does: `arrives`. An ear on the two lines, which knows only the rules of the bus, hears each START, each bit and each STOP that the master made, in order and nothing else, and is never more than one of them behind. The other side may answer, hold the clock line and move the data line, as the rules let a slave do. No other master may win the bus.

**Tested:** [`tests/i2c.js`](tests/i2c.js) runs 19 cases through the registers, against a partner that was written from the rules of the bus, two masters at once, and two blocks as master and slave. Where the datasheet gives a formula for the clock's low and high times, each cycle is counted. In [`i2c.s`](examples/i2c.s) processor 0 reads a line out of a memory on GPIO 4 and 5, which holds the clock line now and then, and says it with the UART.

## The ADC, and what is proved of it

[`Adc`](src/Machines/Adc.antt) is the converter from analogue to digital: single samples and many in a row, the pace, inputs that take turns, the queue of eight, errors, the interrupt and requests to the DMA. What the inputs show comes from outside, so noise and the temperature may be anything.

**Proved** there, without a divider: `on_time` and `not_before`. A conversion takes 96 cycles of its clock, neither more nor fewer, and gives what its input shows at the end. With many in a row, the next one is under way then. With a divider, the pace is [exact to a 256th of a cycle](src/Machines/Divider.antt), as it is for PWM.

**Tested:** [`tests/adc.js`](tests/adc.js) runs 11 cases through the registers, among them the examples of the datasheet. In [`adc.s`](examples/adc.s) processor 0 lights GPIO 25 whenever an input is over the middle.

## The watchdog, and what is proved of it

[`Watchdog`](src/Machines/Watchdog.antt) counts down the ticks that were loaded, fires when they run out, and can be fired by the program itself. Beside it stand the bits that pause it for a debugger, the reason for the last reset it made, and the eight scratch words that a reset leaves alone.

**Proved** there, for every number of ticks and every pattern of pauses:

- `not_before`: after any ticks of which fewer were counted than were loaded, it is still at work, and exactly as many are left as were counted.
- `on_time`: it fires with the very tick that the load promised, neither sooner nor later.
- `never`: a program that loads it again, each time before that tick, is never stopped by it, however many rounds it plays.

Which blocks a watchdog that fires would reset is set outside it, in `RESETS.WDSEL` and in two registers of blocks that aren't modelled at all. Nothing in the model resets a block for a watchdog yet, so the two sides hold each other off: `RESETS.WDSEL` takes blocks only while the watchdog cannot fire, which is the order a program starts the chip in, and the watchdog's own registers refuse to switch on or trigger one that has blocks to reset. Either way round the model stops rather than let a reset go unmodelled. A watchdog that has fired turns unknown as well, since nobody says what one does that resets nothing. Lifting all of this is [what a firing watchdog still needs](HANDOFF.md#what-a-firing-watchdog-still-needs).

**Tested:** [`tests/watchdog.js`](tests/watchdog.js) runs 13 cases through the registers, tick by tick, and [`tests/resets.js`](tests/resets.js) 8 through the reset controller, whose `WDSEL` is the other side of that.

## The always-on timer, and what is proved of it

[`Machines/AlwaysOn`](src/Machines/AlwaysOn) has the clock of 64 bits that counts milliseconds off the low-power oscillator, off clk_ref or off a pin, with one alarm. [`Registers/AlwaysOn.antt`](src/Registers/AlwaysOn.antt) has the sixteen words of the power manager's block that are the timer's (6.4), so a program on the chip now reaches it.

**Proved:**

- [`Pace.no_drift`](src/Machines/AlwaysOn/Pace.antt): a tick takes a period counted in 65536ths of a cycle, and every cycle takes a whole one off while every tick puts a period back, so no fraction is ever rounded away. After any number of cycles the ticks and the cycles stand for the same time to the exact 65536th, and by `steady` they never part by a whole period.
- [`Timer.not_yet`](src/Machines/AlwaysOn/Timer.antt): an alarm that is on and whose time is still ahead has, after any number of milliseconds, either rung or its time still ahead.
- [`Timer.pin_ticks`](src/Machines/AlwaysOn/Timer.antt): on a pin, which the oscillator samples, the millisecond goes up by one exactly when the level it sees has fallen, and nothing else about the timer changes, whatever the open choices are. `pin_waits` and `pin_counts` are its two halves.
- [`Timer.counts_each`](src/Machines/AlwaysOn/Timer.antt): after any number of the milliseconds that the correction counts off, the count shows exactly that many more than it did, to the last of its 64 bits. So each of them is a number the count takes in turn, and by `alarm_met` an alarm on any one of them is met. That is 12.10.6's own reason for pulling the count straight a millisecond at a time instead of setting it, and `pulse_counts` is what ties the machine's own cycle to it.

**The correction by a pulse each second** (12.10.6) holds the count at a one-second step of its own until the pulse comes, and a pulse that finds the count still short of the step drives it up to there. The pulse is a falling edge of the chosen pin, the same edge that serves a pin as a source. Which side of the step the count waits on is not said, so a bit of the noise picks, and the proofs above hold either way. A pin that drove the timer and corrected it at once is nowhere described, and stops the model.

**The registers are the power manager's** (6.4), from its base 0x40100000, and the timer has sixteen of its words: the pin that serves as a time reference, the two frequencies as a whole number of kilohertz and a fraction in 65536ths, the four words that set the time and the four of the alarm, the two that read the count, and `TIMER` itself. Every one of them takes a write only with the key 0x5afe in its top sixteen bits, so a program writes sixteen bits at a time; one without the key is ignored, as 6.4 says, and the flag that notes it is in a register of the power manager that isn't modelled. Nothing else of that block is, so the rest of it stops the model. The frequency of the oscillator after a reset is 32 kHz and 50332 in 65536ths of one, which is 32.76800537… kHz and not 32.768: the pair is what the registers hold, and no decimal is written anywhere, since a rounded one would hide itself from every proof here.

Three bits of `TIMER` ask for a source and clear themselves, so they read as nothing; three read-only bits say which source is in use, and are read as nothing at all while the timer is stopped, which is what their reset values ask for, while a fourth says that the correction is on. All four sit in the top sixteen bits, inside the key's own field, so no write can reach them: a word that sets one is a word with the wrong key. Whether the bit that asks for the correction by a pulse each second reads back what was written is the one thing that 6.4 and 12.10.6 differ on, so a bit of the noise picks, and under the reading that has it clear itself a program cannot take the correction back again.

**Tested:** [`tests/alwayson.js`](tests/alwayson.js) runs 32 cases, 19 through the machine cycle by cycle and 13 through the registers.

## The first program, and what is proved of it

[`hello.s`](examples/hello.s) is 90 instructions long. It switches the crystal on, brings the processor to 150 MHz through the PLL, sets up the timer, UART 0 on GPIO 0 and the LED on GPIO 25, sends `Hello, RP2350`, and then changes the LED every 500000 ticks of the timer.

**Proved**, in [`Theorem.keeps`](hello/src/Theorem.antt): start processor 0 with this program in flash, with anything in the registers that a reset leaves alone but those for debugging, which no debugger may have touched since power-up, and anything in the ROM, in the SRAM and in the rest of the flash. Then let the processor, the devices and the world outside make any number of moves in any order. Afterwards:

- The processor is still running the program. It has met no fault, taken no exception and reached nothing that the model leaves open.
- What a listener on GPIO 0 has heard is a beginning of the message, and no character was garbled.
- The LED has changed at most once for every 6000000 cycles of clk_ref, which are half a second at the crystal's 12 MHz, and once more. So it is never ahead of time. If something held it up, it may catch up.

One thing is asked of the world outside: that it doesn't drive these two pins itself. The other processor stays off.

**Proved too**, in [`Example.says_all`](hello/src/Example.antt): there is a run of some 27000 moves after which the whole message has been heard and the LED is on. AnTT's kernel works it out step by step.

**Not proved:**

- That it gets there in every run. Nothing in the model forces a clock to go on, so a run in which the crystal never starts is a run too.
- How late the LED may be, and that the line rests for a millisecond before the first character. Both need a common time.
- Anything about the boot ROM, which comes first on a real chip and wants a block of its own in the image. The image here has none.

**Tested**: the chip compiled to JavaScript ran the same image in random orders, with the LED's period set to 50 ticks. Each of the three runs, made with version 0.1.0, and one with 0.2.0 heard the whole line and saw the LED change on time.

**What the proof trusts:** AnTT's kernel with its built-in arithmetic on numbers, the model of the processor, and this model of the devices. There are no axioms.

## Checking and running it

As for [the whole model](../../../README.md#checking-and-running-it), with AnTT from Rattle at commit `3237c1496`:

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh          # check, then compile for the tests
ANTT_HOME=/path/to/rattle/antt ./build.sh check --no-cache
node tests/run.js out/hello.bin 1 15 4 0x118=50    # image, seed, characters, changes, a changed word
node tests/pio.js
node tests/dma.js 30                               # how many orders of each
node tests/pwm.js 20
node tests/spi.js 20
node tests/i2c.js 5
node tests/adc.js 20
node tests/watchdog.js 20
node tests/alwayson.js 20
node tests/ticks.js 20
node tests/resets.js 20
BY_CYCLE=1 node tests/run.js out/pio.bin 1 12 0    # after examples/build.sh
DMA=1 BY_CYCLE=1 node tests/run.js out/dma.bin 1 12 0
MOVES=60000 DMA=1 BY_CYCLE=1 node tests/run.js out/pwm.bin 1 1 99
MOVES=40000 SPI=1 BY_CYCLE=1 node tests/run.js out/spi.bin 1 1 99
MOVES=50000 I2C=1 node tests/run.js out/i2c.bin 1 12 0
MOVES=40000 ADC=1 node tests/run.js out/adc.bin 1 1 9999
```

`examples/build.sh` assembles the programs again, with LLVM, and writes the words of the first into its proof.

## Version

0.2.0, for this folder as a whole, by [the rules of this repository](../../../../README.md#versioning). It needs `arm-model` 0.2 and `arm-model/peripherals` 0.1. The DMA, PWM, SPI, I2C, the ADC and the watchdog came after it and have no version yet, as they stand beside changes of `arm-model` that have none either. Licence: Apache-2.0. Nothing of the datasheet is copied.
