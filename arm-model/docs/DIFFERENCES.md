# How it was tested, and where it differs from simulators

No real processor was at hand. Three tools stood in: LLVM 18 for encodings, Unicorn 2.1.4 for single instructions, and QEMU 8.2.2 for programs. QEMU and Unicorn share code, so for behaviour they are one witness.

| Test | Compares | Last run |
|---|---|---|
| `decoding.py` | the decoder with LLVM's | every 16-bit and 386,000 32-bit encodings: no difference but those below |
| `provided.py` | which instructions each processor has, with LLVM | 77,000 encodings for Cortex-M0, M3, M4, M23 and M33: none |
| `single.py` | one instruction or IT block from a random state, with Unicorn | 9,000 for Cortex-M33, 20,000 of floats, and 25,000 for M0, M3, M4 and M7: none unexplained |
| `lockstep.py` | every register after every step of random programs with faults, interrupts and changes of security state, with QEMU's `mps2-an505` | 2,300 programs of about 150 steps, half of them with floats: none unexplained |
| `one.py` | a compiled C program with two threads, supervisor calls and faults, with QEMU | Cortex-M0, M3, M4, M7 and M33, each at four levels of optimization: all results the same |
| `PROGRAM=regions one.py` | random MPU regions of every size, set up in each way that Armv7-M has, with accesses at their edges and both kinds of stack alignment, with QEMU | 11 programs of 960 accesses each, on Cortex-M3, M4 and M7: all the same |
| `src/Banding.antt` | bit-banding, on the examples that Arm gives for Cortex-M3 and a few more | AnTT computes them: all right |
| `hardware/simulator.py` | short programs with every register compared, in a form that [a Pico 2 can run too](../tests/hardware/README.md), with QEMU | 2,400 programs: all the same |
| `agree.py` | the compiled model, which the other tests run, with AnTT's own evaluation of single steps | 800 steps: all the same |
| `dcp.py` | the SDK's 40 routines for the double-precision coprocessor, with exact arithmetic | 12,000 results, with 1,300 interrupts that use it meanwhile: all right |
| `sio.py` | the SIO's interpolators, TMDS encoder and timer, with the values that the datasheet prints, and with a second description on random accesses | 4,700 values: all the same |
| `board.py` | two C programs for both processors of the RP2350, in random orders, with the results that they should have. In one of them processor 0 debugs processor 1 through its port. | 12 orders of each: all right |
| `bootrom.py` | the RP2350's boot ROM, compiled from Raspberry Pi's source, which both processors run from reset to an image in flash, with what the image should find. The image then asks the ROM from Secure and Non-secure code, and wakes the second processor. | a plain image, one with a hash and a part for the RAM, a wrong hash, an image that resets its processor once, a restart by the watchdog, and the button for USB: all right |
| `debug.py` | random watchpoints with a second description of what Arm's manual says they find, and breakpoints and stepping by DebugMonitor with known results | 24,000 watchpoints, and 30 runs of the rest: all right |

A test leaves a case out where the model stops, and accepts the simulator's value where the architecture leaves one open.

Those are the runs on version 0.2.0, or close to its end. Version 0.1.0 passed larger ones of `single.py`: over 220,000, and 50,000 of floats.

No simulator at hand has breakpoints, watchpoints or DebugMonitor, so nothing but the manual stands behind that part. What only Non-secure code or a debugger without leave would see of it, and the debug units of Cortex-M3 and M4, were read but not run.

None of the tests runs code from a region above 0x40000000, or checks the MPU of Armv6-M.

## Where the model follows the manual and a simulator doesn't

QEMU:

- sets FAULTMASK by MSR at a negative priority, where Armv8-M ignores that
- lets the Non-secure alias of the software trigger register pend a Secure interrupt
- shows HFSR to Non-secure code while BFHFNMINS is 0
- sends a BKPT of Secure code to Non-secure state while BFHFNMINS is 1
- reads CCR.BFHFNMIGN as 0 for Non-secure code, and ignores that bit in handlers of NMI and HardFault
- ignores CCR.STKOFHFNMIGN
- lets Secure code end a Non-secure exception with an EXC_RETURN that says R4 to R11 were left to the handler
- keeps SP_NS from unprivileged Secure code in MRS
- clears the float registers under CLRONRET even if the return from the exception fails
- asks NSACR before a write to CONTROL_NS can change FPCA
- lets unaligned accesses to device memory pass
- keeps bit 1 of EXC_RETURN
- has no debug units, whose registers read as zero there
- makes SecureFault less urgent under PRIS, as if it were Non-secure
- answers 0 to a read of a part of a system register that only takes words. The model stops, as this is UNPREDICTABLE.
- loses the last value of a register if a trapped division should have overwritten it, unless it runs one instruction at a time

- forgets that a subregion smaller than 1 KB is off, until a register of the MPU is written

Unicorn:

- doesn't check that LDM, STM, LDRD and the like are aligned, and keeps the two lowest bits of SP
- runs some undefined stores (0xf9x0, 0xf98x, 0xf80f) and 64-bit exclusives, and instructions that Cortex-M0 and M3 lack
- rounds conversions from fixed point as FPSCR says, where the architecture always rounds to the nearest
- has no double precision for Cortex-M7

LLVM:

- reads nothing for hints in the space of byte and halfword loads, which the manual says do nothing
- reads coprocessor loads and stores with numbers 10 and 11 in the second space, where no float instruction is
- takes BXNS, BLXNS and TT for processors without the Security Extension

## Mistakes found so far

**By the boot ROM, since 0.2.0.** The numbers of MPU and SAU regions didn't ignore the upper bits of what is written. A read from the SIO's empty FIFO, the flash cache's maintenance and Non-secure code that uses the redundancy coprocessor's counter stopped the model, and the boot ROM does all three.

**By `debug.py`, since 0.2.0.** When DebugMonitor stepped code, each step ended with the return from its handler, before any instruction had run.

**By reading the older manuals, in 0.2.0.** About 70 points differed for Cortex-M0 to M7. The ones that matter most to a user: MPU_RBAR ignored its VALID bit and region number, which is the usual way to set regions up, its copies picked other regions, and some cached memory counted as device memory. New floats lost the flags of FPSCR, and the address of a fault could be read while it was invalid.

**By the tests, before 0.1.0.** Compiled C showed that subtractions of some constants were read as float instructions, which the random tests had excused as floats without access. One run of `board.py` that never ended was right, since the test program could sleep through its last interrupt.

**By reading the manuals, in 0.1.0.** About 70 points differed, and the tests had shown none of them. They were fixed in 0.2.0. The ones that matter most to a user:

- Code could not run from 0x40000000 to 0x5FFFFFFF or from 0xA0000000 up, even where an MPU region allowed it. Only 0xE0000000 and up is closed like that. The RP2350 closes its own device ranges, in the chip and not in the processor.
- Interrupts of the RP2350's devices from 30 up never arrived.
- A fault while an exception was being entered or left could be taken in the wrong order, or be reported in the wrong register or to the wrong security state.
- MPU regions of Armv6-M and Armv7-M from 512 bytes to 64 KB, or from 32 MB up, came out too small.
- A fetch by Non-secure code across the edge of Secure memory, stack limit checks on some writes to SP, and loads that fault after changing their base register went wrong in rare cases.
- WFE and WFI woke up under slightly wrong conditions.
- Several dozen uses that the manual calls UNPREDICTABLE got a definite answer. They stop the model now.
- On the RP2350: a failed check of the redundancy coprocessor has to reach both processors, an exclusive store outside the SRAM writes, and some writes to the SIO free a spinlock (erratum RP2350-E2).
