# Parts

A chip **beside** the processor, reached over a bus.

This repository uses three neighbouring words for three different things, and they are worth keeping
apart:

| Folder | Means | Example |
|---|---|---|
| [`arm-model/chips`](../arm-model/chips) | a chip the processor lives *in* | the RP2350 |
| [`arm-model/peripherals`](../arm-model/peripherals) | the shape of a block *inside* a chip | Arm's PL022 |
| `parts` | a whole separate chip *outside* it | the CYW43439 |

A part here is modelled from its own documents, and it joins a chip of `arm-model/chips` at the pins,
not beneath it. A part may well contain a processor of its own — this one does — but not one this
repository models, so nothing here belongs under `arm-model`.

| Part | Holds | State |
|---|---|---|
| [`cyw43439`](cyw43439) | Infineon's CYW43439, the Wi-Fi and Bluetooth chip beside an RP2350 on a Pico 2 W | its gSPI bus, first version, proved; [the chip behind the bus cannot be](cyw43439/docs/COVERAGE.md#what-cannot-be-proved-about-this-part-and-why) |

Each part says where every rule it models comes from, because a part's documents are somebody else's
and are often thinner than a chip's own. What a part's datasheet states, what only a driver shows, and
what is left open are marked apart in the source and listed in the part's `docs/COVERAGE.md`.

Licence: Apache-2.0. Nothing here is copied from any part's datasheet or from any driver.
