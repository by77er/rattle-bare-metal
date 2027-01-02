# Changelog

Each library has its own version. See [Versioning](README.md#versioning) for what counts as a breaking change. All were checked with AnTT from Rattle's commit `3237c1496`.

## arm-model, since 0.2.0

Not released yet. The double-precision coprocessor, the rest of the single-cycle IO block, bit-banding, and about 70 rules for Cortex-M0 to M7 after reading the older manuals, [which break some code](arm-model/README.md#version). The proofs in `rp2350-devices` and `lowering` follow them. The lowering's `Ground` asks for one more fact, that code doesn't lie in device memory, and a stronger one about the memory for data.

## peripherals, since 0.1.0

Not released yet. `Pl022`, Arm's synchronous serial port in all its formats, with a proof that every word that a master sends arrives. `DwI2c`, the DesignWare I2C controller, as master and slave, with a proof [that whatever its master signals is heard](arm-model/peripherals/README.md).

## parts/cyw43439, before 0.1.0

Not released yet. First version: [the gSPI bus to Infineon's CYW43439](parts/cyw43439/README.md), the Wi-Fi and Bluetooth chip beside an RP2350 on a Pico 2 W. The command word, a frame's sections and length, the edges, F0's register window and the power-up handshake, with proofs that a frame is a whole number of words exactly when the response delay is, that the status costs its own 32 bits and no more, and that 0x0000 is the host's alone. Every rule carries the source it rests on, and no proof rests on the driver. Two theorems state the boundary inside the model: no transfer past F0, and none to an address table 6 is silent about, is answered with anything the model knows. [What that leaves out, and why it will stay out](parts/cyw43439/docs/COVERAGE.md#what-cannot-be-proved-about-this-part-and-why). Also the host's side of the bus, proved against a device free to answer anything and so untouched by that boundary: that a host builds commands the command word can carry, asks for the bytes it meant, keeps its frames aligned, and that the power-up order is forced rather than advised. The one thing the datasheet never states -- the order of bytes within a word -- is settled by a proof instead of a document: the pattern at 0x0014 has four distinct bytes, so the read-back the datasheet already prescribes proves host and device agree about every word. `parts` is a new top-level category: a chip beside the processor, reached over a bus. It depends on nothing else here; `src/Machine.antt` and `src/Words.antt` are short, marked duplicates of two modules of `peripherals`, which sits inside the Arm model and so cannot be imported from a part.

## rp2350-devices, since 0.2.0

Not released yet. The DMA with all 16 channels, and proofs [that its copies are right and that it overruns no device](arm-model/chips/rp2350/devices/README.md#the-dma-and-what-is-proved-of-it). PWM with all 12 slices, and proofs [about its waveforms](arm-model/chips/rp2350/devices/README.md#pwm-and-what-is-proved-of-it). SPI and I2C, which need `peripherals` after 0.1.0. The ADC. The watchdog, with proofs [that it fires on time and never before](arm-model/chips/rp2350/devices/README.md#the-watchdog-and-what-is-proved-of-it). The always-on timer, [with proofs that its count never drifts from its clock, that a pin's falling edges are its milliseconds, and that the correction by a pulse each second passes no millisecond by, so an alarm on any of them is met](arm-model/chips/rp2350/devices/README.md#the-always-on-timer-and-what-is-proved-of-it), and now with its registers: the sixteen words of the power manager's block that are the timer's, each wanting the key 0x5afe in the top half of a write, with interrupt 45 and the level of whichever of the four GPIOs serves as a time reference. Nothing else of that block is modelled, so the rest of it stops the model. Its cycles come on a bit of the noise, at any time, even where clk_ref is its source. [The six tick generators pace exactly](arm-model/chips/rp2350/devices/README.md#the-tick-generators-and-what-is-proved-of-them), which is what the timers and the watchdog count. Breaking: `Devices` also has their state, `read_place` and `write_place` take the level of security of an access, `Machines.Pio.Divider` is now `Machines.Divider`, as PWM has the same one, and `Resets.write` takes a set of blocks for the watchdog to reset only while the watchdog cannot fire, and takes an `armed` parameter to know, since nothing in the model can be reset by a watchdog yet. Breaking too: `Devices` has the always-on timer and what stands beside it, `Place` has `powman`, and `hello`'s `Moving` has `sampled`, the level that timer last saw on its pin.

## rp2350-devices 0.2.0

Needs `arm-model` 0.2.0 and `peripherals` 0.1.0. The PIO: all three blocks with their nine instructions, and proofs [about its timing](arm-model/chips/rp2350/devices/README.md#the-pio-and-what-is-proved-of-it). Breaking:

- `Devices` also has the state of the PIO, and `write_place` takes that of the SIO. The blocks' pins and interrupts show on the chip.

## peripherals 0.1.0

First release. [The shape](arm-model/peripherals/README.md) that the state machines of all peripherals share, and what follows for each of them.

## rp2350-devices 0.1.0

First release. Needs `arm-model` 0.2.0. Clocks, resets, GPIO, timers and UARTs of the RP2350, [read against its datasheet](arm-model/chips/rp2350/devices/docs/COVERAGE.md), and a program in machine code that boots, prints a line and blinks an LED, with [a proof](arm-model/chips/rp2350/devices/README.md#the-first-program-and-what-is-proved-of-it) about every run of it.

## cortex-m 0.2.0

Needs `arm-model` 0.2.0, and is proved against it. Breaking:

- `region_allows` and `CanRun.in_low` follow the model's new rule for code: a region can let it run anywhere below 0xE0000000, not only where the default map does. Every map that could be made before still can.
- `loads_and_stores` names a fault that also says which security state the access came from.

## arm-model 0.2.0

Read against Arm's manual and the RP2350 datasheet, and about 70 rules changed. [What was read](arm-model/docs/CHECKED.md), [what was wrong](arm-model/docs/DIFFERENCES.md#mistakes-found-so-far), and [what breaks](arm-model/README.md#version).

## shared 0.1.0

First release. Bit fields, codecs and tables in memory, memory maps, views, handlers, the state at startup, masked sections and device registers, with their laws.

## platform 0.1.0

First release. Device registers of 8, 16 and 32 bits as calls of Rattle's platform, proved against the machine of Rattle's semantics.

## x86-64 0.1.0

First release. Interrupt gates, the interrupt flag, and a memory map as page tables, proved against Rattle's x86 model.

## cortex-m 0.1.0

First release, proved against `arm-model` 0.1.0: the vector table, the state after a reset, the MPU, `PRIMASK` and `BASEPRI`. Before this, it assumed the hardware's rules. Against the model, a region that lets code run has to lie where the model's default map does, too.

## arm-model 0.1.0

First release. See [its own README](arm-model/README.md).
