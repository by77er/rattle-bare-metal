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
| DMA | all 16 channels: sizes, steps, rings, byte swaps, chains, null triggers, modes, requests and pacing timers, aborts, bus errors, interrupts, the sniffer, levels of security and the protection unit | 12.6, D.4 | reserved modes and checksums, addresses that don't fit the size, and what the datasheet doesn't explain (below) |
| PWM | all 12 slices: both ways to count, dividers, inputs as levels and edges, inverted outputs, shifts of the phase, common start, interrupts and requests to the DMA | 12.5 | a fraction beside a divider of 256, another way to count while a slice is on, and a shift of a slice that is off, of one at full speed towards later counts, or asked for by clearing or flipping bits |
| SPI | both blocks: Motorola's, Texas Instruments' and the Microwire format, as master and, but for the last, as slave, loopback, queues, interrupts, requests to the DMA | 12.3 | a slave in the Microwire format, new settings while it is on, switching it off in the middle of a word, a read from an empty queue, a write to a full one, a slave that is selected for part of a word or whose master is faster than a twelfth of its clock |
| I2C | both blocks: master, or slave, with 7 or 10 bits of address, second STARTs, the general call and the START byte, arbitration, clock stretching, filters, queues, aborts, all interrupts, requests to the DMA | 12.2 | a master with counts that 12.2.14.1 doesn't allow, `IC_SDA_RX_HOLD`, master and slave at once, a slave whose master is too fast for its hold and setup times, a second START or a STOP that another master disturbs, an abort while the master is idle, clearing the abort of a START byte while its cause stands |
| ADC | single samples, many in a row, the pace with its fractions, inputs that take turns, the queue, errors, the interrupt, requests to the DMA | 12.4 | asking for a sample while the converter isn't ready, or in a write that clears or flips bits |
| Watchdog | the countdown and the time left, the trigger, the bits that pause it for a debugger, the reason for the last reset, the eight scratch words | 12.9 | a read of `LOAD`, a watchdog that has fired, switching on or triggering one that has blocks to reset, selecting blocks for one that could fire (`RESETS.WDSEL`), switching it on with nothing loaded or loading nothing while it is on, and a trigger asked for by clearing or flipping bits |
| Always-on timer | the count of 64 bits, the alarm, the three sources with their fractional dividers, the correction by a pulse each second, and the timer's sixteen words of the power manager's block with its key and its interrupt | 12.10, 6.4 | a pin that drives it and corrects it at once, what it counts from while it counts, the alarm's time while the alarm is on, a period under two cycles, the oscillator's frequency while it runs on a pin, a word that asks for more than one source, a write of the bit that would drive the low-power clock from a pin, and a clear or a flip of a bit that acts on a one |
| Access control | that only privileged Secure code, as after a reset, reaches a device | 10.6.2 | `ACCESSCTRL` itself |

A device that isn't in the table stops the model when a program touches it. Only the DMA makes accesses to memory by itself.

The always-on timer shares the power manager's block (6.4), from 0x40100000, and only the timer's own sixteen words of it are modelled: 0x04c to 0x088, and the block's four interrupt registers. Everything else there, the power state machine and the regulator among it, stops the model, and that includes the `WDSEL` at 0x030 that a watchdog which fires would use. Its cycles keep no step with the rest of the chip: the low-power oscillator runs when nothing else on the chip does, so a bit of the noise brings each cycle, at any time, and that holds even where clk_ref is the source. Tying those cycles to `reference_cycle` would change what that happening does to the devices, which is pinned down in `lowering/rp2350`, outside this folder.

## Choices that the datasheet leaves open

The model lets any of them happen, whenever it likes. That is what the owner asked for on 1 January 2027: where the datasheet leaves a device's behaviour unclear, or contradicts itself, the model is to allow every reading it permits, so that a proof covers all of them, rather than stop. Leaving one reading out would make the proofs unsound, so a choice has to cover them all; a stop is for where the outcomes themselves are nowhere described, and that is where the "Stops at" column above still stands. Instructions that Arm calls unpredictable go on stopping the model, so that a proof has to show a program never reaches one, and faults out of nowhere, such as bit flips, stay out of scope.

The choices:

- when a cycle of a clock comes, and how the clocks interleave
- when a block is out of its reset, a clock has changed its source, or a PLL has locked
- when in its first period a tick generator starts
- what a pin shows that nobody drives, or that two drive against each other
- what the modem's other lines do
- for a PIO state machine: when its divider's first period ends after a new setting or a restart, whether a stalled instruction from the processor tries again in every cycle, whether autopull goes on while it is off, whether a `push` that loses its word clears the count, and what the status shows of a queue that serves as registers
- for the DMA: which channel does something next, how long after its read a write follows, when a device's request becomes a credit, whether a channel that isn't running gathers credits from a pacing timer, how far an address has gone on when an error of the bus halts its channel, and whether a channel that is being aborted interrupts or takes a trigger (erratum RP2350-E5)
- for the ADC: what each input and the temperature sensor show, and whether a conversion has an error; how long the converter takes to wake; where the pace begins; the last result after it was switched off in the middle; a sample whose input was changed meanwhile; what reading an empty queue gives; how many cycles clk_adc has in one of clk_sys
- for I2C: when a START, a second START and a STOP come once their least times are over, and how long after data came late the clock line is let go; what a bit is if the data line changes under it; when a received byte reaches the queue; whether the bus waits for room before or after a byte; whether the abort is told before or after the STOP; whether a master that turns from writing to reading at 10 bits sends its whole address again; up to two more cycles before a slave moves the data line; what reading an empty queue and the clearing registers gives
- for SPI: when a master starts once a word waits, whether it sees a word that is newer than one frame when it looks whether to go on without a pause, when a word that came reaches the queue, when the timeout comes and whether an emptied queue or a new word ends it, and what the data line of a master shows between words
- for the watchdog: whether a tick is lost while a bit that pauses it for a debugger is set, since a device can't see that a debugger has halted a processor
- for the always-on timer: how late the first tick of a source that has just taken over comes, up to two cycles of its own; whether taking over a pin costs a millisecond, since the oscillator begins to sample it part way through a pulse; which side of a one-second step the count waits on for the pulse that corrects it, since 12.10.6 says it waits at the step without saying whether it has taken it; and when a cycle of the oscillator comes, which is any time at all
- for PWM: whether a slice that is off uses a new level at once or only after a wrap, where its divider stands when it begins, which way a counter goes after it has been set, whether a counter above its limit wraps or goes on to its last value, and what an input is that no pin serves

## Where the datasheet contradicts itself

- The bit that asks the always-on timer for the correction by a pulse each second: 12.10.6 has it clear itself once the change has taken effect, while 6.4's table marks it as a bit that holds what is written, and marks its three neighbours as self-clearing. Either way the feature goes on, and a read-only bit beside them shows that it is on, so only the read-back of that one bit differs, and whether a program can take the correction back: a bit that clears itself cannot be cleared. A bit of the registers' own noise picks, and both readings are there to be proved over.

## Where the DMA stops

- a channel whose addresses, steps, size or pace change while it is busy
- a trigger register that is written by an address that sets, clears or flips bits, where only one of the two words, the one written and the one that results, is 0
- an error flag that stands while `CTRL` is written in one of those ways
- `INTF` for an interrupt that `INTE` doesn't let through, where two places of the datasheet differ
- reading `TRANS_COUNT` after a new mode has been written and before it is in use, `FIFO_LEVELS`, and a checksum that the datasheet doesn't define or that an error has overtaken
- changes to the levels of security, and to the protection unit, by anything but privileged Secure code

A channel may also be paced by a device that isn't modelled. The model then lets its requests come at any time.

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
- **The DMA's count of credits starts anew** when a channel turns to another device. The datasheet speaks of a handshake at that point and doesn't say when it happens. Without this, nothing could be promised about a channel's first use.
- **A UART's requests to the DMA** come one for each character or place, and no more than there are. The datasheet describes the signals of the UART's design, and not how they become credits.
- **clk_adc has less than 96 cycles in one of clk_sys.** It may run at any frequency: the model doesn't ask for the 48 MHz that 12.4.3 wants.
- **The ADC leaves its reset only while clk_adc runs**, as the SDK takes for granted. This rests on memory.
- **The ADC's inputs take turns after single samples too,** and its queue shows that it is empty after a reset, where the table of 12.4.7 has a 0.
- **I2C's bus is idle again** after a STOP, or once both lines have been high for the count of the high time and 10 more, which the datasheet only says beside a limit of that count.
- **An I2C abort empties the received bytes too**, as the datasheet says twice. Commands that are written before it is cleared are lost.
- **A second START repeats the address but not the START byte**, and a command is taken from the queue when its byte begins, by figures 81 to 88.
- **An I2C slave whose master takes fewer bytes than are ready** tells the cause that stands for old data in the queue, as the datasheet names none.
- **The DMA hears nothing from an I2C block that is off.**
- **clk_peri is not faster than clk_sys** for SPI, as 12.3.4.4 demands. The model gives it one cycle at most with each of clk_sys, and always one if clk_sys is its source.
- **SPI's frames have the timing of figures 96 to 105**, where the text says less.
- **A word that comes to SPI's full queue is lost**, and those in the queue stay. This rests on memory of Arm's manual for the PL022; the datasheet only says that the overrun is told.
- **An SPI slave changes its output when it sees the clock's edge**, which takes three cycles of clk_peri, and isn't sure of data that changes around that time.
- **PWM's inputs pass the two stages of synchronisers** that bank 0 has, and its outputs reach the pins in the cycle in which the counter changes.
- **A bit-reversed checksum** takes each transfer from its lowest bit on.
- **The receive timeout** of a UART comes once, after 32 bits of silence.
- **The pull-down of a pad isn't relied on** while the chip looks at the pin, because of erratum RP2350-E9 (appendix D).
- **The always-on timer takes the pad's own level** on the pin that serves it as a time reference, whatever function bank 0 gives that pin, since the timer is in the always-on domain.
- **The timer's bit of POWMAN's interrupts is interrupt 45**, which is POWMAN_IRQ_TIMER, and the other three bits of the same registers belong to 44, POWMAN_IRQ_POW. The datasheet names the two interrupts and names each bit after its own source, and says nowhere which line carries which.
- **The three read-only bits that say which source the always-on timer uses read as nothing while it is stopped**, which is what 6.4 gives as their value after a reset, when the oscillator is already the chosen source.
- **The key of a protected register is looked for in the word that the access carries**, and not in the word that a write which sets, clears or flips bits would leave. 6.4 says only that such a register has no writable field in its top sixteen bits.

## Against the processor model

The bus of `RP2350.Bus` passes a device only its own state. Pins also need that of the SIO, so `Devices.bus` stands in its place for addresses of devices and hands everything else on.

The SIO is beside the processors and out of the DMA's reach (12.6.7), so a transfer there is an error of the bus. `RP2350.Bus` stops the model there, which is safe and says less.
