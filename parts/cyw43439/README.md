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

The two boundary theorems are the ones to read first. They say in the language of the model what the
prose above says in English: the model answers only where table 6 documents a register, and everywhere
else it admits it does not know. That is a statement about the documents, not a gap in the work.

## Where every rule comes from

Every rule in the source carries `[spec]`, `[driver]` or `[open]`, and no theorem here rests on
`[driver]`. [`docs/COVERAGE.md`](docs/COVERAGE.md#every-rule-carries-its-source) explains the marks,
lists what the datasheet leaves open and where it contradicts itself, and records the
[provenance](docs/COVERAGE.md#provenance) of the copy it was read from — which matters, because that
copy came from a distributor's mirror and a newer revision exists that we have not seen.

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
