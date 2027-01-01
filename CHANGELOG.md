# Changelog

Each library has its own version. See [Versioning](README.md#versioning) for what counts as a breaking change. All were checked with AnTT from Rattle's commit `3237c1496`.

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
