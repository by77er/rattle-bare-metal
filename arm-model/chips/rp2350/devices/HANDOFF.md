# Handoff: the devices of the RP2350

For a session that starts cold, with only this repository. Written on 1 January 2027.

## The goal

Model **every device of the RP2350 except its RISC-V cores**, with nothing left out, each as a module of its own beside the processor model. What its owner asked for, and how the work is judged:

- Proved, with well-defined semantics. The most provable form comes first, and speed later.
- Each peripheral is a clean state machine of its own, apart from its registers.
- Say plainly what is proved, what is tested and what is assumed.
- Where the datasheet is silent or at odds with itself, let every reading it allows happen, and stop the model only where the outcomes themselves are nowhere described. Never guess, and never leave a reading out: a choice that misses one makes the proofs unsound. The owner asked for that plainly on 1 January 2027, of the devices above all. Instructions that Arm calls unpredictable go on stopping the model; faults out of nowhere, such as bit flips, stay out of scope. List either in [`docs/COVERAGE.md`](docs/COVERAGE.md), and mark what rests on memory.
- Analogue and physical effects, such as noise, glitches and brownouts, are events that may come at any moment.
- Close the "Stops at" column of `docs/COVERAGE.md` for the devices that are there already.
- Updates stay short, at real milestones.

## What is done

All of it is on `main`, and everything passes: 1109 declarations in `src`, 462 in `hello`, 45 in `tests`, 330 in `peripherals`, and 325 in `lowering/rp2350`, which builds on this. What each theorem says is in [`README.md`](README.md).

| Device | State machine | Registers | Proved | Version |
|---|---|---|---|---|
| Resets, crystal, PLLs, clocks, ticks, timers, pins, UARTs | in one piece, `src/*.antt` | the same file | through the program in `hello`, and the tick generators pace exactly | 0.1.0 |
| PIO | `src/Machines/Pio` | `src/Registers/Pio.antt` | dividers, a serial sender's timing, blocks beside each other | 0.2.0 |
| DMA | `src/Machines/Dma` | `src/Registers/Dma.antt` | copies, no overrun, channels beside each other | unreleased |
| PWM | `src/Machines/Pwm` | `src/Registers/Pwm.antt` | waveforms, when levels change | unreleased |
| SPI (Arm PL022) | `arm-model/peripherals/src/Pl022` | `src/Registers/Spi.antt` | every word that a master sends arrives | unreleased |
| I2C (DesignWare) | `arm-model/peripherals/src/DwI2c` | `src/Registers/I2c.antt` | all that a master signals is heard | unreleased |
| ADC | `src/Machines/Adc.antt` | `src/Registers/Adc.antt` | one sample in exactly 96 cycles | unreleased |
| Watchdog | `src/Machines/Watchdog.antt` | `src/Registers/Watchdog.antt` | fires on time, never before, and never at all if loaded in time | unreleased |
| Always-on timer | `src/Machines/AlwaysOn` | `src/Registers/AlwaysOn.antt` | the count never drifts from its clock, an alarm rings at its own millisecond, and the correction passes none of them by | unreleased |

"Unreleased" is on purpose: they stand beside breaking changes of `arm-model` that have no version yet. Release them together, and add the lines to [`tags.sh`](../../../../tags.sh) then. The owner pushes the tags.

## What is in progress

The watchdog is done and connected: machine, registers, `tests/watchdog.js`, and every check green. It has no reset in the controller, so `hello` only had to name its two new fields of `Devices`. What is still open there: a watchdog that has fired turns unknown and stops the model, and `Resets.write` takes no set of blocks for it to reset. Lifting that is the work described under ["What a firing watchdog still needs"](#what-a-firing-watchdog-still-needs).

The **always-on timer** is done and connected: machine, registers, wiring, `tests/alwayson.js`, and every check green. It was built to the design in ["Design: the always-on timer"](#design-the-always-on-timer) at the end of this file, and ["What 6.4 and 12.10 say"](#what-64-and-1210-say) below has what a later reading of the datasheet added. What is there:

- `Pace.antt`: cycles of the source clock become ticks of a millisecond, by counting a whole cycle down and a period back up in 65536ths, so that no fraction is lost. `no_drift` and `steady` are the theorems that the count never parts from the clock by a whole period, however long it runs.
- `Timer.antt`: the state as the design lists it, the millisecond, one cycle of whichever clock drives it, the three sources, the correction by a pulse each second, the orders, and the theorems. `not_yet`: an alarm that is on and still ahead has either rung or is ahead yet, however many milliseconds go by. `pin_ticks`: on a pin, which the oscillator samples, the millisecond goes up by one exactly when the level it sees has fallen, and nothing else changes, whatever the open choices are. `counts_each` with `alarm_met` and `pulse_counts`: the correction counts a millisecond at a time and passes none of them by, so an alarm on any of them is met.
- `src/Registers/AlwaysOn.antt`: the timer's sixteen words of the power manager's block, with the key 0x5afe that each of them wants, the four words of a time and the two that read the count, `TIMER` taken apart bit by bit, and the block's four interrupt registers. Held beside the machine: the pin that serves as a time reference, the two bits of `TIMER` that nothing in the model turns on, and the interrupt gate.
- The wiring in `src/Devices.antt`: `Place.powman` at 0x40100000, where everything but those sixteen words stops the model; interrupt 45; the level of the chosen GPIO through `Pins.level`; and bit 2816 of the noise, which brings a cycle.
- `tests/src/AlwaysOn.antt` with [`tests/alwayson.js`](tests/alwayson.js): 32 cases, 19 through the machine cycle by cycle and 13 through the registers.
- In `hello`: `Moving` gained `sampled`, what the timer last saw on its pin, which is all of it that moves while the program leaves it alone, and `Stays.noise` splits on bit 2816.

Two things to know about it, which the next change here will meet:

- **Its cycles keep no step with the rest of the chip.** Bit 2816 of the noise brings each one, at any time, even where clk_ref is its source. Hanging them on `reference_cycle` instead, which is what clk_ref as a source would ask for, changes what that happening does to the devices, and `lowering/rp2350`'s `Happenings.leaves` pins that down field by field. That is another folder, so it was left alone. Doing it would mean one more case in `leaves` there, and a proof here that a count on clk_ref keeps step with it.
- **A move that changes the devices has to change them field by field.** The first wiring put a `cond` around the whole record — a cycle comes, or nothing does — and `leaves` could no longer see that the clocks and the reset controller were untouched, because a projection of a `cond` doesn't reduce. The `cond` belongs inside the timer's own field. The same holds for `hello`'s `Stays`, which needs `split` and `unfolding AlwaysOn.cycle` to take the two branches apart.

**The one thing to do next:** by the order below, flash and PSRAM. But the power manager (item 3) is worth pulling forward while its block is fresh: it now has a place of its own, where everything but the timer is a stop, and it is where `POWMAN.WDSEL` lives, one of the three registers that [a firing watchdog](#what-a-firing-watchdog-still-needs) needs. The firing watchdog itself waits on a change in `lowering/rp2350`, which is another session's folder.

## What is left, in order

The order is by what real programs need most. Sections are those of the datasheet.

1. **Flash and PSRAM** through the XIP cache (4.4) and the QMI (12.14), with the cache's own memory, streaming and maintenance. `RP2350.Bus` in `..` has flash as plain memory so far, and stops in the windows that go round the cache.
2. **Boot RAM** (4.3), **ACCESSCTRL** (10.6), the **bus fabric's** priorities and counters (2.1), and the **pins of bank 1**: QSPI and USB (9).
3. **Chip-level resets** (7.3), the **power-on state machine** (7.4), **power-on reset and brownout** (7.6), the rest of the **power manager** (6.2, 6.4), of whose block only the always-on timer's sixteen words are modelled, with the **regulator** (6.3), **ROSC** (8.3), **LPOSC** (8.4), the **glitch detector** (10.9).
4. **OTP** (4.5, 13), with its page locks, error correction and critical flags.
5. **USB** (12.7), **HSTX** (12.11), **TRNG** (12.12), **SHA-256** (12.13), and the **system control registers** SYSCFG, SYSINFO and TBMAN (12.15).
6. **Gaps in what is there:** the "Stops at" column. Among them are clocks from and to pins, the frequency counter, the guard that revives clk_sys and the switches that stop a clock for one block only (8.1); the count that is left in a tick generator (8.5); infrared for the UART (12.1).
7. **The older devices in the new shape.** The UART becomes Arm's PL011 in `arm-model/peripherals`, and the rest get a machine and a register side. The `hello` proof has to go on passing. If one resists, leave it whole and say why in its module.
8. Go through the datasheet's table of contents once more, so that nothing is missing.

Not part of this, since they belong to the processors and the model in [`..`](..): the double-precision coprocessor, the rest of the SIO, the boot ROM, debugging, sleep and time.

### What a firing watchdog still needs

The core can reset a processor: `Device.holds p` says that processor `p` is held in reset, `Choice.restart p luck` makes that take effect, and a later one lets it start again with any values in its registers. [The model's handoff](../../../HANDOFF.md#what-to-know-before-you-change-something) is the current word on it, under "How a device resets a processor"; read that before using it. Everything else, such as the SIO, a device can reset itself, because it works on the whole `World Devices`.

What is missing is above it, in the proofs. A watchdog that can fire breaks what `lowering/rp2350/src/Happenings.antt` says every move keeps (`Kept`: blocks stay out of their resets), and the same in `hello/src/Stays.antt`. Both then need to know that the watchdog is off. Until that is carried through, the model stays as it is now:

- `Resets.write` takes a set of blocks for the watchdog to reset (`RESETS.WDSEL`, offset 4) only while the watchdog cannot fire, which it learns from the `armed` parameter that `write_place` fills. The check sits in `Resets.write` rather than in `write_place`, where it would disturb `hello` and `lowering/rp2350`.
- `PSM.WDSEL` (0x40018008) and the power manager's `WDSEL` (offset 0x30) aren't modelled at all, so a program that touches them stops the model anyway.
- `Registers.Watchdog.face` takes `selected`, which `Devices.watchdog_selects` reads off `RESETS.WDSEL`. A write that would leave a watchdog that resets something on, or fired, stops the model. Together with the above, no state the model reaches has a watchdog that could fire and a block to reset, which is what keeps `Kept` and `Stays` true as they stand.
- A watchdog that has fired turns unknown (`Devices.watchdog : Option Watchdog`, through `Registers.Watchdog.settled`), because nobody says what one does that resets nothing.

So the work is: let the three `WDSEL` registers take blocks, strengthen `Kept` and `Stays` with "the
watchdog cannot reset anything", and then let a firing watchdog hold the processors and restart them.

**What is done of it.** `RESETS.WDSEL` now takes blocks, as long as the watchdog cannot fire:
`Resets.write` has an `armed` parameter that `Devices.write_place` fills from
`Devices.watchdog_armed`, which is true for a watchdog that is on, has fired, or is unknown. So a
program may select blocks the way a real one starts the chip, with the watchdog still off, and the
two sides now hold each other off: selecting a block for a watchdog that could fire stops the model,
and switching on or triggering one that has blocks selected already did (`Registers.Watchdog.write`,
through `selected`). Taking a selection back is always allowed. `tests/resets.js` has 8 cases for
it. The other two `WDSEL` registers are registers of blocks that are not modelled at all, and they
come with those blocks: the power manager's, at offset 0x30, belongs to the always-on timer's own
block (6.4), and `PSM.WDSEL` to the power-on state machine (7.4). Until then a program that touches
either stops the model, which is what the "Stops at" column says.

**What `Kept` will need to say** when the firing is written, for the session that owns
`lowering/rp2350/src/Happenings.antt`. Not before then: while the two guards above stand, `Kept` is
true as it is. The premise belongs beside `Ready`, in that file, and `Devices.watchdog_armed` is
public for it:

    — A watchdog that can reset nothing: no block is selected for it, or it cannot fire.
    abbrev pub Harmless : Devices → Type 0
    Harmless d = (d.resets.watched ≡ 0) ⊎ (Devices.watchdog_armed d ≡ false)

Then today's record keeps every field and every proof of them, under another name, and `Kept`
becomes the implication:

    pub record Held (d e : Devices) : Type 0 where
      ...  — exactly the fields `Kept` has now

    — What the devices of a program need to stay as they are. A watchdog that resets a block takes
    — it out of `ready`, and with it everything else this record says, so all of it rests on the
    — watchdog's being unable to.
    abbrev pub Kept (d e : Devices) : Type 0
    Kept d e = Harmless d → Held d e

The premise has to cover the whole record, not `ready` alone: `pll_sys`, `pll_usb`, `timer0` and
`dma` are all blocks of the reset controller, so a reset that a watchdog makes can break `timed`,
`idle`, `cycles`, `unlocked` and `no_copies` as well. A form that conditions `ready` only would be
wrong the first day `timer0` is in a watchdog's set, and wrong where no proof would catch it.

What it costs at each place in that file: `one_of` and `either` are unchanged, since they match on
the Bool and `cond true e f` is `e`; `as_it_was` and `with_uart` each gain a `λ _.` in front of the
record they build; `only_devices` and `Left_alone` are unchanged, and `Left_alone.kept` now holds the
implication; every reader of a `Kept` gains the `Harmless` it applies it to.

Where those readers should draw it from, and why no lemma here can hand it to them. `Manner` in
`lowering/rp2350/src/Board.antt` already carries `no_copies : settled d log → No_copies d`, and
`harmless : settled d log → Harmless d` beside it is the same shape: whoever instantiates `settled`
then owes the clause and its preservation, and the one reader of `Kept`, in `host.advances`, gets
what it needs from the field. The tempting alternative — a lemma from this folder saying outright
that no state the model reaches has a watchdog which could fire and a block to reset — looks like it
would make all of that unnecessary, and it will not:

- The fact is true today, by the two refusals above, and **false the day the firing is written**,
  because a program that arms a watchdog which resets blocks is exactly what that work allows. A
  lemma deleted by the commit that needs it is not a foundation.
- Nothing in this folder says what a reachable state is; there is no such predicate to state it
  over. Inventing one only renames the problem, since `Reachable d` at that same line is as hard to
  come by as `Harmless d`.
- The obligation is not an artefact of how `Kept` is written. A compiled program that arms a
  watchdog which resets `timer0` really does break what the compiler proof says every move keeps.
  Something has to say that the program does not, and only the program's own invariant can.

So while the refusals stand, `Kept` wants no change at all: it is true as it is, and nothing is
blocked. What this folder should hand over when the firing is written is a preservation lemma for
each way a step changes the devices — `write_place`, `read_place`, `after_reference`, `after_system`,
`after_baud`, `happens`, and the DMA's own accesses — saying that `Harmless` survives it, with the
one side condition that the write is not a selection for a watchdog that could fire. Today the
refusal discharges that condition; afterwards it becomes the program's to discharge, and the lemmas
keep their shape. That is what turns preserving the clause into one call a step. It is the devices
session's work, and so is the same premise in `hello/src/Stays.antt`; both are better written once
`Held` and `Kept` are settled than guessed at beforehand, since all three have to name one predicate.

**The obvious order here was the unsound one, so read this before rearranging the work.** The plan
above once read "let the three `WDSEL` registers take blocks, then strengthen `Kept` and `Stays`", as
if the refusal in `Resets.write` were only holding up a proof. It was not: with blocks selected and
the watchdog firing, `after_reference` turns the watchdog unknown while the rest of the chip steps
on, so blocks that the real chip resets would stay `ready` in the model and something false would
become provable. The refusal was what kept that safe, which is why it was replaced by the two guards
rather than lifted. Anything that widens what a watchdog may be left able to do needs the same
question asked of it: what in the model would then reset a block, and what says so.

## The shape of a device

[`arm-model/peripherals/README.md`](../../../peripherals/README.md) explains it at length.

- **The machine** is a `Peripherals.Machine.Machine`: `State`, `Input`, `Output`, `initial`, `step : Input → State → Option State` and `output`. Every cycle of its clock, every order of the program and every open choice is an input. `none` means that nobody says what happens. It imports nothing of the RP2350. Designs that other chips have too go to `arm-model/peripherals`, and the RP2350's own to `src/Machines`.
- **Open choices** come in as a number, `noise`, whose bits pick among the outcomes.
- **The registers** are a `RP2350Devices.Face.Face machine Beside`: a read gives a word and a list of inputs, and a write a new `Beside` and a list of inputs. `Beside` holds what only the registers need, such as interrupt masks. `Face.reads` and `Face.writes` run the inputs, so that a theorem about the machine holds on the chip.
- **Small theorems** about the machine alone, as in the table above.

`src/Machines/Watchdog.antt` with `src/Registers/Watchdog.antt` is the smallest whole example, and `src/Machines/Adc.antt` with `src/Registers/Adc.antt` the smallest that proves something about timing. Commit `f7c22b2` shows everything that adding the ADC touched, a reset among it.

## Adding a device, step by step

1. Write the machine and its theorems, then the registers. Name both in `src/Machines.antt` and `src/Registers.antt`.
2. In `src/Devices.antt`:
   - a field in `Devices`, its value in `initial`, and, if the reset controller holds it, a line in `restart`
   - a `Place`, its address in `place` (by 0x4000), the reset it needs in `needs`, and who may use it in `admits` (10.6)
   - a line in `read_place` and in `write_place`
   - its cycle in `after_system`, or in `after_reference` for clk_ref
   - its interrupts in `lines` (3.2), its requests in `offer` (12.6.4.1) and its pins in `signals` (9.4)
   - in `may_leave`, whether it needs its clock to leave its reset
3. Pick bits of `pins.noise` that nobody uses. In use are 0 to 63, 64 to 447 (PIO), 448 to 1023 (DMA), 1024 to 1535 (PWM), 1536 to 1664 (SPI), 2048 to 2175 (I2C), 2304 to 2463 (ADC), 2560 to 2815 (the watchdog, of which only 2560 is used) and 2816 to 2863 (the always-on timer: 2816 brings a cycle, and the thirty-two from 2832 are what it picks among). **Begin at 2864.**
4. If it has a reset, give it a name in `src/Resets.antt` and mend `hello`:
   - put the reset's number at the **end** of `spares` in `hello/src/Facts.antt`, since other proofs go by position
   - one more `off.1…` in the list for `system_cycle` in `hello/src/Stays.antt`
   - its first value and the `use` lines in `hello/src/Phase.antt`
   - `cd hello && python3 open.py`, which writes `hello/src/Open.antt`
5. Write `tests/src/NAME.antt` with entry points and `tests/NAME.js` with cases from the datasheet's own examples and figures. Add it to `tests/build.sh`. A program in `examples` that uses the device is worth having.
6. Update `README.md`, `docs/COVERAGE.md` and the repository's `CHANGELOG.md`.
7. Run all the checks below with `--no-cache`, then pull with a rebase, check again, and push.

## Building AnTT

It needs x86-64 Linux, `rustup`, a C compiler, about 15 minutes and 9 GB of memory. The checkout pins its Rust version.

```sh
git clone https://github.com/anthropics/rattle ~/rattle
cd ~/rattle && git checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
cd antt && cargo build --release --locked -p antt -p antt-core
export PATH=$HOME/rattle/antt/target/release:$PATH ANTT_HOME=$HOME/rattle/antt
```

If `cargo` puts the programs elsewhere, put that folder on the `PATH`. The language is explained in `antt/docs/primer.md` there.

## Pushing from this worktree

This workstream has its own worktree, and `git push` from inside it hangs with no output: the only
remote is over HTTPS, nothing here holds a credential for it, and the prompt it waits on is one that
nobody can answer. Git in WSL cannot use the worktree at all, because its `.git` file names the main
checkout with a Windows path. So commit here with Windows git, which needs no network, and push the
branch by ref over SSH from the main checkout, which has a real `.git` directory and is the one place
the key works. Fetch the same way before each push, and rebase rather than force:

```sh
git -C /mnt/c/Users/bit/Claude/rattle-bare-metal fetch git@github.com:by77er/rattle-bare-metal.git main
git -C /mnt/c/Users/bit/Claude/rattle-bare-metal push git@github.com:by77er/rattle-bare-metal.git rp2350-devices/watchdog:main
```

That reads the main checkout's objects and touches neither its working tree nor its branch, which is
why it is allowed while the folder itself is another session's. `parts/cyw43439/HANDOFF.md` has the
same note, found the same way.

## Checking and testing

```sh
# At the top of the repository. This also sets up .deps, which every project finds the libraries through.
./check.sh

# In this folder. Everything that a change here reaches, side by side: some 10 seconds without the cache.
tools/check-all.sh
tools/check-all.sh --no-cache     # the verdict that counts, because AnTT trusts its cache

./build.sh                        # check, then compile the chip and the tests to JavaScript in out/
for t in pio pwm dma spi i2c adc watchdog alwayson ticks resets; do node tests/$t.js 5 & done; wait
examples/build.sh                 # with clang, ld.lld and llvm-objcopy
git checkout hello/src/Image.antt # which that writes, and another LLVM may write differently
```

The last number of a test says in how many random orders each case runs. How to run a whole program on the modelled chip is in `README.md`. `hello.bin` takes more than ten minutes, and the others a minute or two.

- `antt check src/FILE.antt` checks one file, and `antt fmt FILE` formats it.
- `python3 tools/tidy.py src/FILE.antt` takes unused names off the `use` lines. Run it in the project's folder.

For a new theorem, also check that a wrong variant of it, or of the model, is refused.

## The datasheet

*RP2350 Datasheet*, the build of 19 November 2026, 1371 pages: <https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf>. That address leads on to `pip.raspberrypi.com` and `pip-assets.raspberrypi.com`, which a sandbox may have to allow too. A newer build may have moved sections.

**It is copyrighted. Never commit the file, its text, or words, tables or code copied from it.** Cite sections and write everything in your own words. The same holds for Arm's manuals.

```sh
pdftotext -layout rp2350-datasheet.pdf /tmp/rp2350-datasheet.txt      # outside the repository
DATASHEET=/tmp/rp2350-datasheet.txt python3 -I tools/section.py 12.9
```

Read the figures too, with `pdftoppm`: for timing they often say more than the text.

## Pitfalls

**In the model**

- Don't add a constructor to `Devices.Happening`. All 16 numbers are taken, and `lowering/rp2350` proves something of every constructor. Put cycles into `after_system` or `after_reference`. A cycle that comes at any time can hang on a bit of `noise`.
- `World` isn't in every signature. `after_reference` sees only `Devices`, and a device that looks at pins needs the SIO's state as well.
- A fetch by the DMA from an address about which nothing is known stops the whole model. That is how a device that may do anything is shown.
- Two masters on I2C need their lines let go at once when one loses. When clocks and pins are set up, lines may be anything for a while, so a machine has to get over noise before it is used.

**In AnTT**

- No `unfolding` inside `where`: a function there unfolds what the definition around it does.
- Inside `elim x [...]` a case can't use `x` itself. Compute what you need before it, or use a helper function with a clause for each case.
- Types in public declarations can only name public things. Put `where` functions before their use in other definitions' types.
- Constructor names can't be names of variables in the same module.
- `0 + n` and `n - 0` don't compute. `omega` proves them, or `zero-add` of `native.Nat`.
- `rw` under records is fragile. Prove a helper for each value of a Boolean, and carry it over with `subst` or `ap`. Literal records as states let functions compute.
- Run long equations through small steps of one cycle each, by induction over the list of inputs.

**In the tests**

- `to_js.py` mixes up two constructors with the same short name in one module, and no field may be called `symbol`.
- A conflict in `hello/src/Open.antt`: run `open.py` again and go on.

**In the repository**

- Others push to `main` too. Pull with a rebase before each push, never force, and run `tools/check-all.sh` after the rebase.
- This work owns this folder and `arm-model/peripherals`. Look at who uses what you change, above all `lowering/rp2350`.
- Commit messages are one line in the style of `git log`. A release bumps the version in `README.md` by the rules there.

## The watchdog, as built

Base 0x400d8000, block 0x10036 in `place`, Secure and privileged processors only, no reset in the reset controller, and its tick comes from the generator `watchdog` in `Ticks`. The registers are `src/Registers/Watchdog.antt` and what they do is in [`README.md`](README.md#the-watchdog-and-what-is-proved-of-it); what is open and what stops is in [`docs/COVERAGE.md`](docs/COVERAGE.md). What is still held back, and why, is above under ["What a firing watchdog still needs"](#what-a-firing-watchdog-still-needs).

## The always-on timer, as designed and built

This was the brief, written before 6.4 and 12.10 had been read closely, and it is all built now. Two
things came out otherwise than it says: the cycle of the slow clock and of clk_ref are one input and
not two, since whichever clock drives the timer is the one whose cycles it counts; and that cycle
comes on a bit of the noise whatever the source is, not only on the slow clock's, for the reason
under ["What is in progress"](#what-is-in-progress).

Base 0x40100000, in the power manager, Secure and privileged processors only. Offsets up to 0xac want 0x5afe in the top half of each write. Another write changes nothing and sets `BADPASSWD`. Its interrupt is number 45.

**State:** whether it runs; 64 bits each of time, start and alarm; whether the alarm is on, and has rung; two divisors in units of 2⁻¹⁶ cycles, for the slow clock (32.768 after a reset) and clk_ref (12000.0); which source is in use, and which is asked for; the sync with a pulse each second; the pin's last level; and what is left until the next tick, in the same units.

**Inputs:** a cycle of the slow clock with the level of the chosen pin, a cycle of clk_ref, and orders.

- **Divider:** count down by 2¹⁶ for each cycle, and add the divisor at each tick. Then `left' + 2¹⁶ * cycles = left + ticks * divisor`, which is the theorem that the time never drifts.
- **Starting** loads the start time and begins with the slow clock. Setting the bit again while it runs should load nothing, since programs set other bits of `TIMER` that way. The datasheet doesn't say so outright.
- **Clearing** goes through a pending time that the next cycle of either clock takes over.
- **Another source** takes over at a tick of the old one. Its first tick comes up to two of its own cycles late. A pin takes over at once and may add up to one tick.
- **The pin** is GPIO 12, 20, 14 or 22, and ticks on falling edges that the slow clock samples.
- **With a pulse each second,** the count waits at a full second for the pulse, or runs fast to it. Whether it waits just before or just after the step is open. Written, now that 12.10.6 has been read: see ["What 6.4 and 12.10 say"](#what-64-and-1210-say), which settles what this bullet left open.
- **The alarm** rings for sure at the tick that reaches its time. If the time is already past when it is switched on, it may ring at any moment. Theorem: as long as it hasn't rung, its time hasn't come.
- **Settings** that must not change while in use stop the model when they do: start times and divisors while it runs on them, and the alarm's time while the alarm is on. A divisor below 2 stops it too.
- **The slow clock** runs even when clk_ref doesn't. So hang its cycle on a new bit of `noise` in the happening `noise m`, which may come at any time. That needs no new constructor.

## What 6.4 and 12.10 say

The datasheet was read on 1 January 2027, after the design note above was written from an earlier
reading. It is at `~/rbm-docs/rp2350-datasheet.pdf` in WSL, outside this repository, with its text
beside it. **It is copyrighted: never commit it, its text, or anything copied from it.** What
follows is in the repository's own words, and cites the sections to look at; a session that needs
more should read them itself. One caution on what is here: it came from the text of the register
tables, not from the diagrams, so check anything that looks wrong against the document.

**The registers are the power manager's** (6.4), from its base 0x40100000. The frequency of each
source is a whole number of kilohertz and a fraction of one in 65536ths, in two registers each:
`LPOSC_FREQ_KHZ_INT` at 0x050 with six bits, which must be above 1, and `LPOSC_FREQ_KHZ_FRAC` at
0x054 with sixteen; `XOSC_FREQ_KHZ_INT` at 0x058 with sixteen bits and `XOSC_FREQ_KHZ_FRAC` at 0x05c
with sixteen. Either source has to be 2 kHz or more, which is what `Pace.Sound` and the refusal in
`Order.divide` stand for. The two of clk_ref may only be written while the timer doesn't run on it.
The time a start loads is four words from 0x060 down, the count is read at 0x070 and 0x074, the
alarm's time is four words from 0x078 down, and `TIMER` itself is at 0x088. `EXT_TIME_REF` at 0x04c
picks the pin that serves as a time reference.

**After a reset** the oscillator's frequency is 32 kHz and 50332 in 65536ths of one, and clk_ref's is
12000 kHz and no fraction. That is where `Timer.slow_period` and `Timer.reference_period` come from.
The oscillator's is *not* 32.768 kHz: 50332 in 65536ths is 0.768005…, so writing the number as a
decimal anywhere would be wrong, and wrong where no proof here could see it, since both sides of them
would be rounded alike.

**`TIMER`'s bits,** which the register side has to take apart: the alarm's own bit is 6 and is
cleared by writing a one. Bits 8, 9 and 10 ask for the oscillator, for clk_ref and for a pin at a
thousand pulses a second, and all three clear themselves. Bit 13 asks for the correction by a pulse
each second, and is the bit that 6.4 and 12.10.6 disagree about. Bits 16 to 19 are read only and say
which of the four is in use. Everything is 0 after a reset, and the rest of the bits are reserved.

**The key** (6.4). Every register of the power manager up to and including offset 0xac wants 0x5afe in
bits 31 to 16 of a write; one without it is ignored, and sets a flag in `BADPASSWD` at offset 0x000.
So sixteen bits are all a program can write at a time, which is why a time is four registers. A read
of a protected register gives nothing in those top bits, and such a register has no writable field
there, though it may have read-only ones, which is where `TIMER`'s `USING_*` bits sit. `INTR`, `INTE`
and `INTF` (0x0e0, 0x0e4, 0x0e8, with `INTS` at 0x0ec, read only) lie past 0xac and take a plain write
of 32 bits; bit 1 of each is the timer's, and the other three belong to the regulator and the power
sequencer. `EXT_TIME_REF` has `SOURCE_SEL` in bits 1 and 0 and `DRIVE_LPCK` in bit 4, which would put
the chosen pin in place of the oscillator on the low-power clock and so drive the power sequencer too.

**`TIMER` bit by bit** (6.4): 0 `NONSEC_WRITE`, 1 `RUN`, 2 `CLEAR` (clears itself), 4 `ALARM_ENAB`,
5 `PWRUP_ON_ALARM`, 6 `ALARM` (a 1 written clears it), 8 `USE_LPOSC`, 9 `USE_XOSC` and 10
`USE_GPIO_1KHZ` (all three clear themselves), 13 `USE_GPIO_1HZ`, then read only: 16 `USING_XOSC`, 17
`USING_LPOSC`, 18 `USING_GPIO_1KHZ`, 19 `USING_GPIO_1HZ`. Mind that the three that ask are in the
order oscillator, clk_ref, pin, while the four that answer begin with clk_ref. The rest is reserved,
and everything is 0 after a reset — which is why the model reads the three source bits as nothing
while the timer is stopped, the oscillator being the chosen source from the start.

**When a frequency may be written** (6.4): the oscillator's two registers only while `RUN` is 0 or
`USING_XOSC` is 1, and clk_ref's only while `RUN` is 0 or `USING_XOSC` is 0. The two differ: while
the timer runs on a pin, clk_ref's may be written and the oscillator's may not, although a pin needs
no divider at all. `Timer.free` is that rule.

**Secure code only** (12.10): the registers that pick an external clock, that pick an external tick,
and that let the alarm wake the chip. `TIMER.NONSEC_WRITE` would open the timer's own registers to
Non-secure code, and is 0 after a reset. The model admits only privileged Secure accesses to any
device, so it holds that bit and nothing turns on it.

**Reading the count** (12.10.3): `READ_TIME_UPPER` and `READ_TIME_LOWER` are read only and 32 bits
each, and the count may roll between two reads, so the datasheet gives a procedure: read the upper
word, the lower, then the upper again, and start over if it has changed. The model tears in just that
way, since each read is of the state as it stands.

**The correction** (12.10.6) pulls the count straight at every second, not once: the count is held at
a one-second step of its own until the pulse comes, and a pulse that finds it short of the step
drives it up to there. Every millisecond on the way is counted, so that an alarm set on any of them
cannot be missed, which is what `Timer.counts_each` and `alarm_met` are about. The pulse is a falling
edge of the chosen pin, and for the oscillator to sample it the pulse and the gap between pulses both
have to be longer than one of its cycles, about 31 µs. It works in every mode of power.
