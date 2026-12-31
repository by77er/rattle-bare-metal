# x86-64

The shared definitions for x86-64, proved against [Rattle's own x86 model](https://github.com/anthropics/rattle/tree/main/x86-model). See [the design](../../docs/DESIGN.md).

| Module | Proves |
|---|---|
| `Gates` | The model reads each 16-byte entry of our interrupt table as the gate that was meant, and its two loads get those bytes |
| `Interrupts` | With the interrupt flag clear and outside virtual machines, the model accepts no external interrupt |
| `PageEntries` | The model reads each page-table entry we write as the link or the page that was meant |
| `Paging` | A memory map written as page tables is enforced: for every address below 2^47, the model's walk lets through what the map permits, at that same address, and refuses the rest. Writing the tables one after another puts all of them there |

## Limits

- Nothing here runs the model's whole delivery of an interrupt, which also reads the global descriptor table, checks the handler's segment and pushes a frame.
- Page tables here map each address to itself, in 2 MiB pages, up to 512 GiB. Every region has to be readable, since x86 can't say otherwise.
- The proof is about the walk with nothing cached. Changing a live table also needs the old entries flushed, which isn't covered.
- The mode is a premise: four-level paging, no-execute and write protection on, and SMEP, SMAP and protection keys off.
- The model stops at device memory, so nothing is proved about it.
- Startup begins in 64-bit mode. How a machine gets there isn't covered.
