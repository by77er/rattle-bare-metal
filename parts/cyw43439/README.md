# The CYW43439's gSPI bus

A formal model, in AnTT, of the bus between a host and Infineon's CYW43439 — the Wi-Fi and Bluetooth
combo chip that sits beside the RP2350 on a Pico 2 W — in its generic SPI (gSPI) mode.

This folder is about the **bus**, not the chip behind it. The distinction is the whole point: the gSPI
interface is hardware that the datasheet documents, while what answers behind it is Infineon's closed
firmware, which no public document describes.
[`docs/COVERAGE.md`](docs/COVERAGE.md#what-cannot-be-proved-about-this-part-and-why) says plainly how
far that lets anyone get.

## Why it sits in `parts`

[`parts`](..) means a chip beside the processor, reached over a bus. This repository already uses two
neighbouring words for other things, and the three are worth keeping apart:

- `arm-model/chips` — a chip the processor lives *in*, such as the RP2350.
- `arm-model/peripherals` — the shape of a block *inside* a chip, such as Arm's PL022.
- `parts` — a whole separate chip *outside* it. This.

The CYW43439 has an Arm core of its own — 11.2 says so — but it is not one this repository models, and
its code is closed, so nothing here may sit under `arm-model`. The part joins the RP2350 at the pins,
not beneath it.

gSPI is Infineon's own interface rather than a design several makers share, so it belongs with the part,
under [`src/Gspi`](src/Gspi).

## What is modelled

| File | Holds |
|---|---|
| [`Gspi.Command`](src/Gspi/Command.antt) | The 32-bit word that begins every transfer: its four fields, and that they are read back as they were put in |
| [`Gspi.Frame`](src/Gspi/Frame.antt) | What one transfer puts on the bus: its sections, their order and their length in bits, and which edges each side uses |
| [`Gspi.Bus`](src/Gspi/Bus.antt) | The interface as a state machine: F0's register window, the power-up handshake, and `unknown` wherever no public document reaches |
| [`Gspi.Host`](src/Gspi/Host.antt) | The host's side: that a host builds commands the device can read, keeps its frames aligned, follows 4.2.3's order, and learns the byte order from the check 4.2.3 already tells it to make |
| [`Gspi.Facts`](src/Gspi/Facts.antt) | What follows |

## What is proved

| Theorem | Says |
|---|---|
| `Command.kept` | A command's four fields come back from its word unchanged, so the word carries them and nothing besides |
| `Command.told_apart` | Two commands that go on the wire as the same word are the same command |
| `Command.some_bytes` | Every transfer carries between 1 and 2048 bytes, never none |
| `Frame.counted` | A frame's sections add up to a command, a delay, the data, and a status word where it is on |
| `Facts.aligned` | A frame is a whole number of words exactly when the response delay is — which is 4.2's claim of alignment, with the one condition it does not mention |
| `Facts.four_bytes_fit` | Table 6's own default delay for F1 meets that condition, in both word lengths |
| `Facts.one_byte_does_not` | And a delay of one byte does not, so the condition is not idle |
| `Facts.status_costs_itself` | Switching the status off shortens a frame by exactly its own 32 bits, which is 4.2.1's "without any timing overhead" |
| `Facts.a_read_costs_the_same` | The two readings of what CS does in the middle of a read are the same length, so the datasheet's contradiction there costs nothing |
| `Facts.no_answer_past_f0` | **The boundary.** No transfer on F1, F2 or F3 is answered with anything the model knows |
| `Facts.no_answer_where_table_6_is_silent` | Nor is an F0 address table 6 documents no register at |
| `Facts.unknown_before_reset` | Before the power-on reset nothing is known of any answer, which is why 4.2.3 has the host poll |
| `Facts.the_pattern_comes_back` | Once it is over, a four-byte read of 0x0014 gives `0xFEEDBEAD`, whatever else has happened — the whole of 4.2.3's check |
| `Facts.the_reset_ends` | The reset is over once and for all |
| `Facts.the_firmware_leaves_0x0000` | 0x0000 is the host's alone: the firmware cannot wake the device, put it to sleep, or change the word length or the edges under the host's feet |
| `Facts.a_write_sets_the_wake_bit` | And a one-byte write to 0x0000 puts bit 7 of what was written in the wake-up bit, which is 4.2.2's first half |
| `Facts.f1_carries_64`, `f2_carries_2048` | Table 6's defaults agree with what the datasheet says elsewhere about how much each function carries |

And about the host, each proved against a device that may answer anything — which is why they survive
the boundary: none of them says what the chip does, only what the host put on the wire.

| Theorem | Says |
|---|---|
| `Host.well_formed` | A command a host builds from a function, an address and a count of bytes in the documented ranges always fits figure 12's fields |
| `Host.asked_for` | And asks for exactly the bytes the host wanted — including the 2048 that figure 12 writes as a zero |
| `Host.a_whole_number_of_words` | A host that sets the response delay to a whole number of words keeps every frame it sends aligned, whatever it asks for |
| `Host.nothing_before_the_reset` | **4.2.3's order is forced, not advised.** A write before the reset is over has no described outcome at all, so nothing can be proved about a host that tries one |
| `Host.the_opening_goes_through` | 4.2.3's opening — wait, poll 0x0014, set the wake-up bit — runs to the end from the reset state, whatever the undocumented bits of that state hold |
| `Host.the_opening_wakes_it` | And leaves the chip awake exactly when the host asked |
| `Host.determined`, `Host.the_poll_settles_it`, `Host.the_opening_settles_the_order` | **The byte order, settled.** See below |

The two boundary theorems are the ones to read first. They say in the language of the model what the
prose above says in English: the model answers only where table 6 documents a register, and everywhere
else it admits it does not know. That is a statement about the documents, not a gap in the work.

## The byte order, and how the datasheet closes its own gap

Table 6 gives a word length at 0x0000 bit 0 and an endianness at bit 1, and nowhere says what
arrangement either value produces. A 32-bit command word in 16-bit mode is two words whose order the
datasheet never states. No amount of reading closes that, and no other public document covers it: there
is no gSPI application note. Nor should there be: the Pico SDK's C driver sets the big-endian bit in its
configuration write and Embassy's Rust driver deliberately does not, so two hosts of different lineage
choose opposite arrangements and both drive real hardware. The byte order is a *host's* choice, not a
rule the part imposes — which is why a frame here has a length and an order of sections and no order of
bytes. ([`docs/COVERAGE.md`](docs/COVERAGE.md#what-two-independent-implementations-show) records that as
`[driver]` evidence; no theorem rests on it.)

It does not need closing, because the datasheet hands the host a way to settle it at run time. 0x0014
holds `0xFEEDBEAD`, and 4.2.3 has the host poll it until the right content comes back. The pattern's
four bytes — FE, ED, BE, AD — are **all different**, and that is the whole trick: a rearrangement of a
word's four bytes that leaves such a word alone cannot have moved anything. So a host that reads the
pattern back has not merely checked that the wires work. It has proved that it and the device agree
about the byte order of *every* word.

`Host.determined` is that step, `Host.then_every_word` carries it to all words, and
`Host.the_opening_settles_the_order` wires it to the machine: the device answers the poll with the
pattern, so if the host's own reading of the four bytes reproduces it, that reading is the identity.
The one missing piece of the framing is closed by a proof rather than by a document, which is a better
outcome than waiting for one that does not exist.

## Where every rule comes from

Every rule in the source carries `[spec]`, `[driver]` or `[open]`, and no theorem here rests on
`[driver]`. [`docs/COVERAGE.md`](docs/COVERAGE.md#every-rule-carries-its-source) explains the marks,
lists what the datasheet leaves open and where it contradicts itself, and records the
[provenance](docs/COVERAGE.md#provenance) of the three copies obtained — two of Rev. *B and one of
Rev. *D — which agree on every technical line.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh check --no-cache
```

It depends on nothing else in the repository. [`src/Machine.antt`](src/Machine.antt) and
[`src/Words.antt`](src/Words.antt) are short duplicates of two modules in `arm-model/peripherals`, and
are marked in their own headers as meant to be deleted once that shape is hoisted to a library of its
own. See [`HANDOFF.md`](HANDOFF.md#the-one-structural-thing-to-decide).

No version yet, by [the rules of this repository](../../README.md#versioning). Licence: Apache-2.0.
Nothing here is copied from the CYW43439's datasheet, from `cyw43-driver`, or from the Pico SDK.
