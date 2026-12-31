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
| Sleep | WFI, WFE, SEV, sleep on exit, SEVONPEND |

Left out:

- Vectors (MVE) and the other parts of Armv8.1-M.
- Debug and trace registers, and the identification registers other than CPUID and what describes the MPU and SAU. An access stops the model.
- A reset that software asks for, through AIRCR. It stops the model.
- Bit-banding of Cortex-M3 and M4.
- Caches and tightly coupled memories of Cortex-M7, and all of ACTLR but one bit.
- Imprecise bus faults: every fault of an access is reported at that access.
- Time.

## RP2350

| Part | State | Where the facts come from |
|---|---|---|
| Settings of the processors | 52 interrupts, 16 priorities, 8 + 8 MPU regions, 8 SAU regions, DSP, single-precision floats | register list of `pico-sdk` |
| Address map | ROM, flash window, SRAM, SIO, private registers. The rest of 0x40000000 to 0x5fffffff is a parameter. | `pico-sdk` |
| Fixed attributes: ROM | exempt, Non-secure for fetches, and callable parts | comments of the boot ROM's source |
| Fixed attributes: the rest | flash and SRAM Non-secure, devices and SIO exempt | **from memory of the datasheet, not compared with it** |
| SIO | processor number, GPIO outputs, enables and inputs, FIFOs, doorbells, spinlocks, a second set for Non-secure code, interrupts 25 to 28 | `pico-sdk` |
| GPIO coprocessor | every operation that the SDK names | `pico-sdk` |
| Redundancy coprocessor | every operation that the SDK names, for Secure code. The function that makes canaries and the random numbers are parameters, since they aren't published. | `pico-sdk` |
| NMI mask registers | yes | `pico-sdk` |
| Exclusives between the processors | a monitor over the SRAM. A successful store sends an event to its own processor. | comments of `pico-sdk`. **The size of its blocks, 16 bytes, is a guess.** |

Left out, and stopping the model:

- The double-precision coprocessor. The SDK shows how its instructions are combined, but not what each one does.
- Interpolators, TMDS encoder and RISC-V timer of the SIO, and any access that the SDK doesn't describe, such as a read from an empty FIFO.
- The flash cache's maintenance and memory, and flash or RAM that can be written through the window.
- All other devices, until they are plugged in as a parameter. The access control (`ACCESSCTRL`) is one of them, so ROM, flash and SRAM are open to all, as they are after a reset.

The boot ROM's program isn't included. `RP2350.Chip.power_on` starts both processors in a ROM that you supply. `start_at` starts processor 0 from a vector table with every other register as after a reset, where a real boot ROM leaves some of them changed: at least the MPU, the SAU, the redundancy coprocessor and CPACR.

## Points that only a real chip could settle

- the fixed attributes outside the ROM, and the region numbers that TT reports
- the block size of the exclusive monitor, and what a shared exclusive access outside the SRAM does. The model allows a bus error and a store that always fails.
- which values processors leave in registers that the architecture calls UNKNOWN. The model allows any.
- whether both copies of ACTLR's bit 29 exist. The model has one, which only Secure code reaches.
