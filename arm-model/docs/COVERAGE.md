# What is modelled, and what isn't

"Stops" below means that the model gives up with a reason (`stuck`), so that nothing can be proved about a program that gets there. It never makes up an answer.

## Processor

| Part | State |
|---|---|
| 16-bit and 32-bit integer instructions, IT blocks | all of Armv6-M, Armv7-M, Armv7E-M and Armv8-M (Baseline and Mainline, with DSP) |
| Exclusives, load-acquire and store-release | all. Their order needs no rule of its own here, since memory is served in program order. |
| Floats | FPv4 and FPv5, single precision, with conversions of half precision, and double precision for Cortex-M7 |
| Exceptions | entry, return, tail-chaining, late arrival, derived faults, escalation, lockup, priorities with grouping, masking registers |
| Lazy saving of floats | FPCCR, FPCAR and FPDSCR, with the rules for security, VLSTM and VLLDM |
| Security Extension | both states, banked registers, SAU, a chip's fixed attributes, SG, BXNS, BLXNS, TT, the integrity signature |
| Memory protection | regions by size (v6-M, v7-M) and by limit (v8-M), PRIVDEFENA, HFNMIENA, attributes |
| Stack limits | Armv8-M Mainline |
| NVIC, SysTick, system control space | registers that hold state, and the software trigger register |
| Sleep | WFI, WFE, SEV, sleep on exit, SEVONPEND. Deep sleep (SCR.SLEEPDEEP) is the same for the processor. What the chip switches off meanwhile belongs to its devices. |
| Debug | Armv8-M Mainline: halting, single steps and DebugMonitor, for each security state; vector catch; breakpoints (FPB); watchpoints on addresses, values, ranges and instructions (DWT); the counters, which may show any value while they run; the registers of the trace units. Cortex-M3 and M4 have the debug control block, the counters and the ITM. |
| A debugger | `ArmM.Debugger`: registers of a halted processor, and its memory and system registers as its debug port shows them |
| Bit-banding | `ArmM.World.Banding`, for a chip with Cortex-M3 or M4 that has it. Only words of the alias regions are accesses to bits. |

Left out:

- Vectors (MVE) and the other parts of Armv8.1-M.
- What the trace units send out. Their registers can be set and read, and no program sees more of them, but the packets aren't followed.
- Breakpoints and watchpoints of Armv7-M, which work in another way, and the debug registers of Armv6-M and Armv8-M Baseline, which software can't reach there. An access stops the model.
- CPPWR, which can switch a coprocessor off. A write of a non-zero value on Armv8-M stops the model (`Machine/Control.antt`, the `low` branch at offset `0xc`). **Closing it needs agreement with `chips/rp2350/devices/`, which is why it is still here.** The architectural effect is that a coprocessor's state *may* be lost, and coprocessor state does not live in this library: it sits in the world `S`, behind the `Coprocessors` interface, so only the chip's own devices can scramble it. The shape to use is the one the board already has for everything else a chip may answer freely -- `Reply.varies of ↦ good (of luck)` in `World/Board.antt` -- so that a run may have the state kept or lost and a proof has to hold either way. Writing the register and never losing the state would be the *strict* direction, which is the unsound one; see `PROMISES.md` for why that matters.
- Identification registers that a chip does not list in `Implementation.plain`. An access stops the model, and **that is deliberate rather than unfinished**: the value of an identification register is the implementer's to state, so the model refuses to invent one instead of answering zero and claiming something false about the part. The mechanism is wired -- `DebugRegisters.read` consults `i.plain o` before anything else, and `Plain` carries `value`, `writable`, `loose` (bits that may read as anything, answered through `Request.any`) and `beyond` (bits whose effect is not followed). The RP2350 fills it in: `chips/rp2350/src/Identity.antt` lists 62 registers across the instrumentation trace, the watchpoint and breakpoint units, the system control space, the trace macrocell and the cross trigger. So there is nothing outstanding here for this chip; the line is about what a *new* chip must supply.
- The moment when the cycle counter reaches a watchpoint. It may be any moment while the counter runs.
- Continuing a load or store of several registers that an interrupt cut short. The model never cuts one short itself.
- A reset that software asks for, through AIRCR. It stops the model.
- Caches and tightly coupled memories of Cortex-M7, and all of ACTLR but one bit.
- Imprecise bus faults, except from a write. A refused write to Normal memory may now be reported late: `BFSR.IMPRECISERR` is set, `BFAR` is left invalid, and BusFault is made pending so that it is taken whenever the priority allows, which may be several instructions on. Whether a given write is buffered is not something the architecture settles, so the model allows either and a proof has to hold both ways. A refused write to Device memory stays precise, since accesses there are neither repeated nor merged. A refused **read** is still always precise, which is right: the data is needed to go on. What is still missing is an error from anything other than an access of the running instruction -- a write-back by a cache, say -- which needs the device that would raise it.
- Reordering of memory accesses. `ArmM.World.Board` serves them one at a time, in each processor's program order, which is stronger than Arm promises, and barriers do nothing there. A weaker memory is being built beside it (`SCOPE.md`).
- Time.

## RP2350

| Part | State | Where the facts come from |
|---|---|---|
| Settings of the processors | 52 interrupts, 16 priorities, 8 + 8 MPU regions, 8 SAU regions, DSP, single-precision floats | datasheet 3.7.2 |
| Address map | ROM, the three windows on the flash, the window that looks after its cache, SRAM, SIO, private registers. The range 0x40000000 to 0x5fffffff is a parameter. Nothing runs from outside the memories, as the chip doesn't connect fetches there. | datasheet 2.2, 10.2.2 |
| Fixed attributes | the whole map, with the parts of the ROM that differ between fetches and data | datasheet 10.2.2 |
| SIO | processor number, GPIO outputs, enables and inputs, FIFOs, doorbells, spinlocks with erratum RP2350-E2, a second set for Non-secure code, interpolators, TMDS encoders, the timer that RISC-V specifies, interrupts 25 to 29 | datasheet 3.1, and the DVI 1.0 specification for TMDS |
| GPIO coprocessor | every operation that the datasheet lists | datasheet 3.6.1 |
| Double-precision coprocessor | every operation that the datasheet lists. Values that it leaves open are any value: two tables of first approximations within a bound, the payload of a NaN, and what comes out of instructions in an order that nobody describes. Non-secure use as coprocessor 5 stops the model. | datasheet 3.6.2, and the routines of `pico-sdk` that use it |
| Redundancy coprocessor | every operation, with the published functions for canaries and random numbers. A failed check raises the NMI of both processors. Its delays are left out. | datasheet 3.6.3 |
| Private registers: NMI masks, EPPB | yes, for privileged code, with the answer about deep sleep that comes some time later | datasheet 3.7.5 |
| Debug | 8 breakpoints and 4 watchpoints for each processor, with the identification registers of all units. Debugging starts enabled for both security states, as the chip is delivered, and `Outside.debug_signals` changes that. | datasheet 3.7.2 to 3.7.4, and the manual of Cortex-M33 |
| Debug ports | both processors' ports at 0x40142000 and 0x40144000, each with its two faces, for Secure privileged code of the other processor | datasheet 3.5.6, and Arm's manuals for such a port |
| Exclusives between the processors | a monitor over the SRAM, in blocks of 16 bytes. Elsewhere an exclusive store writes and still reports failure. | datasheet 2.1.6 |

Left out, and stopping the model:

- The trace macrocell (ETM) and the cross trigger (CTI): their registers read as after a reset, and turning either on stops the model. How the two processors' triggers are connected isn't published at hand.
- The identification registers of the debug ports, accesses through them that pack several into one, and the rest of the window from 0x40140000, with the funnel for trace.
- Any access to the SIO that isn't described, such as a read from an interpolator whose mask ends before it begins.
- The flash cache's memory, and lines pinned in it. To drop a line or write it back does nothing that shows, as the cache never holds anything but what the flash does. Writes through the flash windows go nowhere, as after a reset, even if the program opens them. Address translation stands as after a reset, too.
- The sharing of GPIO pins between the security states, which starts with none for Non-secure code.
- Coprocessor 5 from Non-secure code, after Secure code has set NSACR bit 5. Number 4 selects the running state's instance of the double-precision coprocessor and number 5 the Non-secure one, which only Secure code may reach (datasheet 3.6.2), and a Non-secure access to a coprocessor NSACR does not list already takes a No-coprocessor UsageFault, as it should. Only the branch behind a set NSACR bit 5 stops the model, and whether the part lets that bit be set is not established (`HANDOFF.md`, item 4). Not a value: the hardware faults.
- All other devices, until they are plugged in as a parameter. The access control (`ACCESSCTRL`) is one of them, so ROM, flash and SRAM are open to all, as they are after a reset.

The boot ROM's program isn't included, but [it runs](../tests/bootrom.py): compiled from Raspberry Pi's source, it finds an image by its block of metadata, checks its hash, loads it and starts it, with simple stand-ins for the devices that it uses. With `SIGNED=1` it also checks a signature against the ROM's software P-256 and boots the image, which takes some 23 million moves and thirteen minutes; that passes too. `RP2350.Chip.power_on` starts both processors in a ROM that you supply. `start_at` starts processor 0 from a vector table with every other register as after a reset, where a real boot ROM leaves some of them changed: at least the MPU, the SAU, the redundancy coprocessor and CPACR.

**Resets while it runs:** code asks for one of its processor with `AIRCR.SYSRESETREQ`, and a device can hold a processor in reset (`Device.holds`). Either comes as a `Choice.restart` at any later point, even within an instruction. The chip's private registers and coprocessors start afresh with it (`Chip.restarts`), and R0 to R12 and the floats hold anything.

A reset leaves many registers open. `ArmM.Reset.initial` puts zeros there, which is handy to run. A proof that must hold for any start uses `ArmM.Reset.warm`, which keeps what the registers held before.

`docs/CHECKED.md` says which of this was compared with the manuals, and what they leave open.

## Points that only a real chip could settle

- the region numbers that TT reports, other than that of the ROM's callable part
- which values processors leave in registers that the architecture calls UNKNOWN. The model allows any.
- what the double-precision coprocessor's tables hold, and how it treats instructions out of their order
- whether both copies of ACTLR's bit 29 exist. The model has one, which only Secure code reaches.
