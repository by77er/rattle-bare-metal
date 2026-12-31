# Changelog

Each library has its own version. See [Versioning](README.md#versioning) for what counts as a breaking change. All were checked with AnTT from Rattle's commit `3237c1496`.

## shared 0.1.0

First release. Bit fields, codecs and tables in memory, memory maps, views, handlers, the state at startup, masked sections and device registers, with their laws.

## platform 0.1.0

First release. Device registers of 8, 16 and 32 bits as calls of Rattle's platform, proved against the machine of Rattle's semantics.

## x86-64 0.1.0

First release. Interrupt gates, the interrupt flag, and a memory map as page tables, proved against Rattle's x86 model.

## Not released

- **cortex-m:** the vector table, the MPU, `PRIMASK` and `BASEPRI`. It gets a version once `arm-model` replaces the hardware rules that it assumes.
