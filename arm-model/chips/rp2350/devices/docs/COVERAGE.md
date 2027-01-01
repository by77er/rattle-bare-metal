# What the devices cover

"Stops" means that the model gives up with a reason, so that nothing can be proved about a program that gets there. Sections are those of the *RP2350 Datasheet*, build of 19 November 2026. Every row was read against them, after a first version written from memory and Raspberry Pi's `pico-sdk`.

| Part | Modelled | Sections | Stops at |
|---|---|---|---|
| Reset controller | every block, of which those below are then as after a reset | 7.5 | |
| Crystal | start, start delay, status | 8.2 | its deep sleep, another range while it runs |
| PLLs | power, lock, dividers, loss of the lock | 8.6 | settings outside the allowed ranges, changes while in use |
| Clocks | clk_ref, clk_sys, clk_peri, clk_usb, clk_adc and clk_hstx: their sources, and whether they run | 8.1 | clocks from and to pins, the frequency counter, the guard that revives clk_sys, the switches that stop a clock for one block only |
| Tick generators | all six | 8.5 | the count that is left |
| Timers | the 64-bit clock, four alarms each, pause, lock | 12.8 | |
| Bank 0 of the pins | functions, overrides, pads with pulls and isolation, interrupts for both processors | 9 | overridden interrupts, isolating a pad again |
| UARTs | sending and receiving with queues, parity, errors, loopback, CTS and RTS, interrupts | 12.1 | infrared, a read from an empty queue, a write to a full one |
| PIO | all three blocks: the nine instructions, side-set, delays, queues, autopush and autopull, dividers, flags, interrupts, both synchronised and direct inputs | 11 | whatever the datasheet calls undefined or reserved, a read from an empty queue, and a few orders in the middle of something else (below) |
| Access control | that only privileged Secure code, as after a reset, reaches a device | 10.6.2 | `ACCESSCTRL` itself |

A device that isn't in the table stops the model when a program touches it. No device makes an access to memory yet.

## Choices that the datasheet leaves open

The model lets any of them happen, whenever it likes:

- when a cycle of a clock comes, and how the clocks interleave
- when a block is out of its reset, a clock has changed its source, or a PLL has locked
- when in its first period a tick generator starts
- what a pin shows that nobody drives, or that two drive against each other
- what the modem's other lines do
- for a PIO state machine: when its divider's first period ends after a new setting or a restart, whether a stalled instruction from the processor tries again in every cycle, whether autopull goes on while it is off, whether a `push` that loses its word clears the count, and what the status shows of a queue that serves as registers

## Where the PIO stops

Beside what the datasheet names itself, a PIO block stops where it says too little:

- an instruction from the processor in the middle of a delay or while the state machine waits for its own flag, and one that would run another (`exec`)
- a restart right after an `exec`, before its instruction has begun
- `wait gpio` while the block's pins begin with 16
- a write to pins that may or may not happen and would make a difference: a side-set of a stalled instruction after its first cycle, and older writes under `OUT_STICKY`
- `mov` to pins while `INLINE_OUT_EN` is on
- turning the receiving queue into registers, or back, while it holds words, and reading such a register before anything has been written to it since the queue was last used
- flags of a neighbour that is still in its reset

Once one of the three blocks has stopped, the model says nothing of any of them until all three have been reset.

## Assumptions

Each is a place where the datasheet says less than the model needs:

- **The SIO sees a pin two cycles late.** The datasheet gives two stages of synchronisers for the PIO (11.5.6.3) and doesn't say so for the SIO.
- **The PIO's own synchronisers show what those of bank 0 do**, so that all of them see a change at the same cycle.
- **What a PIO block drives reaches its pins in the same cycle**, with no time in the pads or on the way.
- **An instruction that stalls is done anew in the next cycle**, so that `in pins` takes the pins of the cycle in which it completes.
- **A PLL that has locked stays locked** for the clocks that run from it. That it may say otherwise in its status is modelled.
- **clk_peri may be at most 5/3 as fast as clk_sys** for the UART (12.1). The model doesn't check it. In the example they are the same.
- **clk_ref runs from the ring oscillator after a reset**, as its status register says. The datasheet leaves the field that asks for it open.
- **clk_sys starts on the setting of chip revision A3** after a reset. Revision A2 starts with another. The example's first write sets both to the same.
- **The receive timeout** of a UART comes once, after 32 bits of silence.
- **The pull-down of a pad isn't relied on** while the chip looks at the pin, because of erratum RP2350-E9 (appendix D).

## Against the processor model

The bus of `RP2350.Bus` passes a device only its own state. Pins also need that of the SIO, so `Devices.bus` stands in its place for addresses of devices and hands everything else on.
