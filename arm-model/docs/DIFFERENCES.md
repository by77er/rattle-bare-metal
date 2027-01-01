# How it was tested, and where it differs from simulators

No real processor was at hand. Three tools stood in: LLVM 18 for encodings, Unicorn 2.1.4 for single instructions, and QEMU 8.2.2 for programs. QEMU and Unicorn share code, so for behaviour they are one witness.

| Test | Compares | Last run |
|---|---|---|
| `decoding.py` | the decoder with LLVM's | every 16-bit and 386,000 32-bit encodings: no difference but those below |
| `provided.py` | which instructions each processor has, with LLVM | 77,000 encodings for Cortex-M0, M3, M4, M23 and M33: none |
| `single.py` | one instruction or IT block from a random state, with Unicorn | over 220,000 for Cortex-M33, 50,000 of floats, and samples for M0, M3, M4 and M7: none unexplained |
| `lockstep.py` | every register after every step of random programs with faults, interrupts and changes of security state, with QEMU's `mps2-an505` | over 3,000 programs of about 150 steps: none unexplained |
| `one.py` | a compiled C program with two threads, supervisor calls and faults, with QEMU | Cortex-M0, M3, M4, M7 and M33, each at four levels of optimization: all results the same |
| `hardware/simulator.py` | short programs with every register compared, in a form that [a Pico 2 can run too](../tests/hardware/README.md), with QEMU | 3,300 programs: all the same |
| `agree.py` | the compiled model, which the other tests run, with AnTT's own evaluation of single steps | 1,900 steps: all the same |
| `board.py` | a C program for both processors of the RP2350, in random orders, with the results that it should have | 30 orders: all right |

A test leaves a case out where the model stops, and accepts the simulator's value where the architecture leaves one open.

All were run again on version 0.1.0, in smaller samples for the slow ones.

## Where the model follows the manual and a simulator doesn't

QEMU:

- sets FAULTMASK by MSR at a negative priority, where Armv8-M ignores that
- lets the Non-secure alias of the software trigger register pend a Secure interrupt
- shows HFSR to Non-secure code while BFHFNMINS is 0
- lets unaligned accesses to device memory pass while the MPU is off
- keeps bit 1 of EXC_RETURN
- makes SecureFault less urgent under PRIS, as if it were Non-secure
- answers 0 to a read of a part of a system register that only takes words. The model stops, as this is UNPREDICTABLE.
- loses the last value of a register if a trapped division should have overwritten it, unless it runs one instruction at a time

Unicorn:

- doesn't check that LDM, STM, LDRD and the like are aligned, and keeps the two lowest bits of SP
- runs some undefined stores (0xf9x0, 0xf98x, 0xf80f) and 64-bit exclusives, and instructions that Cortex-M0 and M3 lack
- rounds conversions from fixed point as FPSCR says, where the architecture always rounds to the nearest
- has no double precision for Cortex-M7

LLVM:

- reads nothing for hints in the space of byte and halfword loads, which the manual says do nothing
- reads coprocessor loads and stores with numbers 10 and 11 in the second space, where no float instruction is
- takes BXNS, BLXNS and TT for processors without the Security Extension

## Open: where code may run

With the MPU on, the model never runs code from 0x40000000 to 0x5FFFFFFF or from 0xA0000000 up, even where a region allows it (`default_runs` in `ArmM.Machine.Protection`). QEMU refuses only from 0xE0000000 up. None of the tests above tries this, so they say nothing about it.

It isn't settled which is right. The model may be too strict: these ranges may be closed only in the default map, so that a region can open them below 0xE0000000. Whether code can run from a region of device memory belongs to the same question. Only Arm's manual can answer both, and it is the first thing to check there. Until then, don't rest a proof on either answer. A proof that a fetch is refused in these ranges may have to change.

The RP2350 has its devices in the first range and no memory for code there, so this matters more for other chips.

## What the comparisons found

Some of the mistakes that they turned up, all fixed: compiled C showed that subtractions of some constants were read as float instructions, which the random tests had excused as floats without access; and one run of `board.py` that never ended was right, since the test program could sleep through its last interrupt.
