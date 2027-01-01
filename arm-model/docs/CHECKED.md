# Which rules were checked against the manuals

The model was read against these manuals, rule by rule, and what differed was changed: for version 0.2.0 the first two, and since then the older versions of the architecture.

- **Arm:** *Armv8-M Architecture Reference Manual*, DDI 0553B.y
- **Older versions:** *Armv7-M*, DDI 0403E.e, and *Armv6-M*, DDI 0419E, with the technical reference manuals of Cortex-M0+ r0p1, M3 r2p1, M4 r0p1 and M7 r1p1 for what these leave to Arm's own designs
- **Chip:** *RP2350 Datasheet*, build of 19 November 2026

This was reading, not proof: someone can have misread a rule on either side. Where the manual calls something UNPREDICTABLE, the model should stop. Where it calls a value UNKNOWN, the model should ask for any value or stop. Where it offers a choice, the model should allow every choice or stop.

## Arm's manual

| Subject | Where in the manual | Checked |
|---|---|---|
| Reset | B1.1, rule RBHVG, `TakeReset` | yes |
| Sleep and events | B2.1, B2.2, WFE, WFI, SEV | yes |
| Modes, privilege, registers, stack pointers, CONTROL | B3.1 to B3.8 | yes |
| Exception numbers, priorities, escalation, masking, lockup | B3.9 to B3.13, B3.31 to B3.33 | yes |
| Changes of security state | B3.14 to B3.17, SG, BXNS, BLXNS | yes |
| Exception entry and return, stack limits, derived and late exceptions, the integrity signature | B3.18 to B3.26 | yes |
| Instructions cut short by an interrupt | B3.27 | in part: the model never cuts one short, and stops where a program continues one |
| Vector tables | B3.30 | yes |
| Access to coprocessors | B3.36, CPACR, NSACR, CPPWR | yes. CPPWR stops the model. |
| Floats: registers, encodings, rounding, flush to zero, NaN, lazy saving | B4 | yes |
| Alignment, device memory, endianness | B7.4 to B7.6, B7.11, B7.15 | yes. Only little-endian data is modelled. |
| Where code may run | B8.1, B10.1, rule RKJHG, `MPUCheck` | yes |
| Exclusives | B9 | yes |
| MPU, SAU, the chip's attribution, TT | B10, `SecurityCheck`, `TTResp` | yes |
| SysTick | B11 | its registers. When it counts is left to the run. |
| NVIC | B12 | yes |
| Integer, DSP, load and store, branch and system instructions | C2 | every one that Armv8.0-M has, with its UNPREDICTABLE cases |
| Float instructions | C2 | every one of FPv5 |
| System registers | D1 | those that the model has |
| Debug: authentication, halting, stepping, DebugMonitor, vector catch, registers through DCRSR | B13, D1 | yes, for Armv8.0-M |
| DWT, FPB, ITM | B14, D1, E2 | what software and a debugger can see. Packets aren't modelled. |
| The manual's own definitions | E2 | those behind the rows above |

Not checked, because the model doesn't have it or stops there:

- vectors (B5), pointer authentication (B6), low-overhead loops and branch future (B3.28, B3.29), custom instructions (B3.37)
- the order of accesses between processors (B7.1, B7.2, B7.18) and caches (B7.19 to B7.29). Accesses happen one at a time here, which is stronger than the manual promises.
- trace packets, performance monitors and error records (B14 to B16, F), and the debugging of unprivileged code alone, which Armv8.1-M adds

## Settings of other processors

| Subject | Checked against |
|---|---|
| Armv8-M Baseline (Cortex-M23) | DDI 0553B.y, where it names Baseline |
| Armv7-M: modes and registers, reset, priorities, entry and return, derived and late exceptions, lockup, floats and their lazy saving | B1 |
| Armv7-M: memory model, alignment, device memory, bit-banding | A3, B2, and for bit-banding the manual of Cortex-M3, 3.7 |
| Armv7-M: system registers, SysTick, NVIC, regions by size | B3 |
| Armv7-M: instructions that Armv8-M changed, with their UNPREDICTABLE cases | A5, A7 |
| Armv6-M: the same subjects | A3, A5, A6, B1, B3 |
| Which instructions each processor has | A5 of each manual, and against LLVM |
| The MVFR registers | no |

## The RP2350 datasheet

| Subject | Section | Checked |
|---|---|---|
| Settings of the processors | 3.7.2 | yes |
| Address map, ROM, flash windows, cache maintenance, SRAM | 2.2, 4.1, 4.2, 4.4 | yes. Writes through the flash windows after a program opens them, pinned lines and the cache's own memory aren't modelled. |
| Fixed security attributes, and no code from devices | 10.2.2 | yes |
| Exclusives between the processors | 2.1.6 | yes |
| SIO: GPIO, FIFOs, doorbells, spinlocks, both sets | 3.1.1 to 3.1.6, 3.1.11 | yes, with erratum RP2350-E2 |
| SIO: interpolators, TMDS, RISC-V timer | 3.1.8 to 3.1.10 | yes, with erratum RP2350-E1. Every value that the datasheet prints for its examples comes out. |
| Interrupt numbers, NMI mask, private registers | 3.2, 3.7.5 | yes |
| Debug units, and a processor that debugs the other | 3.5.6, 3.7.2 to 3.7.4 | yes |
| GPIO coprocessor | 3.6.1 | yes |
| Double-precision coprocessor | 3.6.2 | every instruction that it lists. What it leaves open was read from the routines in `pico-sdk`, see below. |
| Redundancy coprocessor, with the canary and random functions | 3.6.3 | yes |
| Access control of devices (`ACCESSCTRL`) | 10.6 | not modelled |
| Errata | appendix D | those that touch the parts above |

### Where the older manuals leave a choice

The model takes what Arm's design of that number does, if its reference manual says so (`Arch.part`), and otherwise allows each choice or stops:

- **MMFAR and BFAR** are one register on Cortex-M3 and M4. A new fault there makes the address of the other kind invalid, which is how the model reads that the two marks exclude each other.
- **After a lockup**, Armv7-M fetches the same instruction again and again, so the model may try it again at any moment. The address that an NMI then saves is that of the instruction or 0xFFFFFFFE. What IPSR and FAULTMASK show during it is as before the fault, though the manual lets them change.
- **A fault of stacking with the same group priority** as the exception that is taken may come first or second.
- **Returns that fail:** Armv6-M promises nothing for nearly all of them, and the model stops. Armv7-M puts a frame with a wrong exception number back on the stack. The model follows that for frames without floats, and stops for the others.
- **Armv7-M contradicts itself** on whether HardFault ends with the return of another exception. The model stops there.
- **Unaligned accesses to device memory** stop the model for Armv7-M, and fault on Cortex-M7.
- **Registers that a version lacks** stop the model, as reads and writes of them promise nothing there.
- **Changing MPU_RBAR before MPU_RASR** while the region and the MPU are on stops the model if the base doesn't fit the old size in between.

### Where debugging leaves a choice

- **When a watchpoint takes effect** is open until the next DSB, so the model lets it come at any step before.
- **What an unaligned access has to do with a watched value** is up to the processor, which may split it in several ways. The model allows a match in more cases than the manual.
- **A pending exception less urgent than DebugMonitor** may come just before it after a step. The model always takes DebugMonitor first.
- **Settings of watchpoints that promise nothing** stop the model at the next access or instruction that is watched.

## What can't be read from a manual

- **The number that TT reports for the ROM's callable part** comes from the published boot ROM source, and the other region numbers aren't known.
- **What an instruction of the redundancy coprocessor leaves behind** when its check fails. The alarm reaches both processors before the next instruction, so the model lets it complete.
- **The parity of its instructions.** The datasheet's rule says even, but every instruction that it lists is odd. The model follows the instructions.
- **What the double-precision coprocessor does between its instructions.** The datasheet names each step, and the SDK's routines only work if the steps mean what the model says. Inferred in this way: the scale of each register, that a result is rounded before it is tested for being too small, which flags a comparison gives, and that the coprocessor isn't in use after a reset. Its tables hold first approximations to 1/x and 1/√x. Nobody publishes them, so the model takes any value within 1/256 of the right one. The SDK's routines give exact results for all of these.
- **What writes of more than 24 bits to an interpolator's adder do**, and its overflow flags while lanes are crossed. The model stops.
- **Whether a random number is taken before or after the generator moves on.** The model takes it before.
- **Which value an identification register has where the datasheet prints a decimal number as if it were hexadecimal**, as it does for ID_ISAR0 and ID_PFR1. The model takes the manual of Cortex-M33 and the header of `pico-sdk`.
- **The debug ports' identification registers** and some bits of CSW after a reset. The datasheet names the part, CoreSight SoC-600M, and leaves the rest to Arm. The registers' places come from Arm's manual for a close relative, and the model stops where that doesn't help.
- **A read from an empty FIFO** may give any value. Registers beyond the SIO's list stop the model.
- **What Non-secure code does to the counter of the redundancy coprocessor.** The datasheet says that such code can't raise a fault, and the ROM lets it run code that sets and checks the counter. So the model leaves the counter alone.
- **That a reset of processor 0 clears the salts of both redundancy coprocessors.** The datasheet doesn't say so, but the boot ROM sets both again after such a reset, which would fail otherwise, and a comment in its source warns of it.
- **MPU_RNR keeps three bits** on the RP2350, by the header of `pico-sdk`, so a larger number picks a region by its low bits. The boot ROM relies on that.
