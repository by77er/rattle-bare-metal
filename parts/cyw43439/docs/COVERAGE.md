# What the gSPI model covers, and where every rule comes from

Sections, figures and tables are those of the *CYW43439 Datasheet*, Infineon/Cypress document
002-30348 Rev. \*B, revised 22 March 2021. See [Provenance](#provenance) before trusting any of them:
the copy this was read from came from a distributor's mirror, and a newer revision exists that we have
not seen.

"Stops" means that the model gives up with no next state, so that nothing can be proved about a host
that gets there. It is kept for outcomes that are **nowhere described**.

## Every rule carries its source

This matters more here than anywhere else in the repository, because the part runs Infineon's closed
firmware and much of what happens behind the bus cannot be derived from any public document. Each rule
in the model carries one of three marks, and each mark means something different for a proof:

| Mark | Means | What a proof may do with it |
|---|---|---|
| `[spec]` | the datasheet states it | rest on it, and say which section |
| `[driver]` | only `cyw43-driver` shows it | nothing, without saying so: it is evidence of how the part is *driven*, not of what the part *is* |
| `[open]` | the datasheet allows more than one reading, or contradicts itself | the model allows every reading it permits, so a proof covers all of them |

The rule for `[open]` is [the one the RP2350's devices
follow](../../../arm-model/chips/rp2350/devices/docs/COVERAGE.md#choices-that-the-datasheet-leaves-open),
and it fits here well: leaving a reading out would make the proofs unsound, so a choice has to cover
them all, and a stop is for where the outcome itself is nowhere described. What does **not** carry over
is the idea that a stop and an open choice are the only two cases. This part needs the third,
`[driver]`, which the RP2350 has no use for: Raspberry Pi's datasheet describes its own silicon, while
`cyw43-driver` describes somebody else's and may simply be wrong about it.

Nothing in the repository is copied from either source. The datasheet is copyrighted and is cited by
section number only. `cyw43-driver` carries a licence (`LICENSE.RP`) that permits use only in
conjunction with Raspberry Pi silicon, so it was read as evidence and nothing was taken from it.

## What is modelled

| Part | Modelled | Sections | Stops at |
|---|---|---|---|
| The command word | all four fields, the four function numbers, a length of zero meaning 2048 | 4.2.1, figure 12 | |
| A frame's sections and length | the three kinds of transfer, the command, the response delay, the data, the status word, and CS | 4.2, 4.2.1, figures 10, 11, 13, 14, note 58 | the order of bytes within a word (below) |
| The edges | the device samples on the rising edge always; which edge it drives on follows 0x0000 bit 4; the host drives on falling edges and reads on rising | 4.2.1, 18.3, table 6 | |
| F0's registers | 0x0000, 0x0002, 0x0004, 0x0006, 0x0008, 0x000C, 0x000E, 0x0014, 0x0018, 0x001C to 0x001F, with table 6's defaults | table 6 | a write to a register the host may only read, a transfer whose length does not match a register's width, a transfer down a fixed address |
| The power-up handshake | the end of the reset, the poll of 0x0014, the wake-up bit, and that 4.2.3's order is forced -- a write before the reset is over has no described outcome, so the model gives it no next state | 4.2.2, 4.2.3 | everything after the wake-up bit (below) |
| The host's side of it | that a host builds well-formed commands, asks for the bytes it meant, keeps its frames aligned, and learns the byte order from 4.2.3's own check | 4.2.1, 4.2.3, table 6, figure 12 | anything that needs the device to answer a particular way |
| F1, F2 and F3 | nothing: a transfer is answered with `unknown` | 4.1 names them | — |

`Gspi.Facts.no_answer_past_f0` and `no_answer_where_table_6_is_silent` make the F1/F2/F3 row a theorem
rather than a remark: every answer the model knows is a read of a register table 6 documents.

The host-side row is the part of the work that survives the boundary untouched. Its theorems are about
what a host puts on the wire, proved against a device free to answer anything at all, so none of them
needs a fact about the firmware. `Gspi/Host.antt` holds them.

## What cannot be proved about this part, and why

This is the honest answer to "how far can this go", and it is worth having early.

**The bus is a real specification.** The command word, the three kinds of transfer, the framing, the
response delay, the status word, the edges, the clock's limits and F0's thirty-two bytes of registers
are all described well enough to model and to prove things about. The gSPI interface is hardware, and
the datasheet documents it. Everything in this folder is of that kind.

**Almost nothing else is.** Past F0 the datasheet stops:

- It gives **not one address** reachable through F1, the function whose whole purpose (4.1) is to reach
  "the internal System-on-a-Chip address space". This is literal, and was checked: searching the whole
  document for a hexadecimal number of four digits or more returns **nothing at all**. Every address in
  it is one of table 6's own, `x0000` to `x001F` — thirty-two bytes, in a part with 512 KB of SRAM and
  640 KB of ROM (10.1).
- The registers 4.2.3 tells the host to program — "a PMU register to set the crystal frequency", "the
  PLL registers" — are named in prose, four times between 4.2.3 and figure 15, and identified nowhere.
  **A host cannot follow 4.2.3 from the datasheet alone.** 10.3 likewise speaks of "the GPIO control
  register" and gives no address.
- It names the processor that answers — an **Arm Cortex-M3** (10.1), v7-M with Thumb-2 — and says
  nothing of its memory map. Note what that means for this repository in particular: `arm-model` could
  model that core, and it would not help. What runs on it is closed and nothing says where anything is,
  so the core being one we could model changes nothing about what is provable.
- It describes **no framing at all** for F2 or F3. 11.2 says the format is BDC/LMAC, "a propriety
  Cypress format", run by a Cypress operating system called HNDRTE on the chip's own Arm processor.
  Naming a format is not documenting one.
- It says **nothing about the firmware** beyond that the host downloads it (11.2.1, figure 15).
- So Wi-Fi and Bluetooth themselves are entirely out of reach. The radio chapters give RF performance
  figures, not behaviour a proof could use.

What follows, concretely:

1. **The bus can be proved.** Framing, alignment, the register window, the handshake's first half.
   That is what this folder does.
2. **A host's use of the bus can be proved** *against a device that may answer anything* — that a host
   never sends a malformed command, never loses a word, keeps the frame aligned, and obeys the
   handshake's order. These are worth proving and they hold whatever the firmware does.
3. **Nothing can be proved about what the chip computes**, and nothing that depends on a register
   behind F1 without assuming `cyw43-driver` is right about it. Such an assumption would have to be
   stated as an axiom, and it would rest on a driver licensed for use only with Raspberry Pi silicon.
4. **"The Pico 2 W joins a network" is not a provable statement** and will not become one from public
   documents. The most that is reachable is "the host drives the bus correctly, and if the firmware
   behaves as the driver supposes, then …", with the supposition written down as an assumption.

A sense of proportion: of the datasheet's 87 pages, the host interface gets about nine (4.1, 4.2 and
18.3), and they are the only pages that specify behaviour a proof can use. Chapters 13 to 17, about
twenty pages, are DC, RF and power characterisation -- numbers for a board designer, not behaviour.
The Bluetooth and radio chapters describe features and conformance, not state. This is a datasheet
written for somebody choosing and wiring the part, which is what a datasheet is for. It was never meant
to let anyone reimplement the host driver, and it does not.

If more is wanted, the routes that looked open are now closed. Rev. \*D was obtained and says nothing
new; no gSPI application note exists publicly (see Provenance for both). What is left is measurement
against real silicon, which would make claims *tested* rather than *proved* -- the repository's own
distinction -- or a document Infineon has not published.

## Choices that the datasheet leaves open

The model lets any of them happen.

- **When the power-on reset ends.** 4.2.3 has the host wait 50 ms; the note under figure 15 holds the
  device for at most 3 ms after the supplies pass their threshold. The two are about different
  instants and neither fixes the other, so the end of the reset is an input of its own.
- **What bits 2, 3 and 6 of 0x0000 and bits 2 to 7 of 0x0002 hold after a reset.** Table 6 lists no
  such bits at all. `cyw43-driver` names a clock phase at 0x0000 bit 2, a clock polarity at bit 3, and
  four more flags in 0x0002 (whether the response delay applies to every function, whether the length
  is counted in words, and two error checks). So a host that has to talk to the device *before* it has
  configured it cannot know, from public documents, which edges the device is using. This is the
  sharpest gap in the bus's own specification.
- **Whether CS goes high in the middle of a read.** 4.2.1 under "Read" says chip selects go high
  between the command and the data; note 58 under table 42 says CS stays active for the entire
  duration of a read. They say opposite things. Either way no clock runs while CS is high, so
  `a_read_costs_the_same` shows the two readings are the same length.
- **How long a read's gap lasts.** 4.2.1 says the interval is not fixed, and table 42 gives "Clock to
  CSX" neither a minimum nor a maximum.
- **What bits 4, 6 and 20 to 31 of the status word mean.** Table 5 lists bits 0, 1, 2, 3, 5, 8 and
  9:19 and marks bit 7 "Reserved". `cyw43-driver` fills in bit 4 as an F3 interrupt, bit 6 as F3 RX
  ready, bit 20 as an F3 packet available and bits 31:21 as its length — and bit 7 as a host command or
  data error, which contradicts table 5 outright.
- **What the firmware does to the registers it may write.** Table 6 marks the interrupt register, the
  status word and parts of the two function-information registers writable by the chip's own processor,
  and says nothing about when. The model lets them change at any time, to anything.

## Where the datasheet contradicts itself

- **Which interrupt tells the host the device is awake.** 4.2.2 and table 6's entry for 0x0000 bit 7
  both say the wake-up write "will be followed by an F2 interrupt ... indicating device awake status".
  4.2.3 says the interrupt — there called chipActive — comes only after the PLL has locked, which it
  does only once the host has programmed a crystal-frequency register the datasheet never identifies.
  One says the write is enough and the other says it is not. Neither can be modelled here, because the
  register 4.2.3 depends on is behind F1.
- **Bit 7 of the status word**, as above: "Reserved" in table 5, a host command or data error in the
  driver.
- **0x0003.** Table 6 says "Reserved". `cyw43-driver` calls it a backplane reset for core revisions
  from 1 on. The model answers `unknown` there.
- **Whether 0x0004 is one register or two.** Table 6 presents 0x0004 and 0x0005 as two registers, each
  with bit numbers from 0, and both named "Interrupt register". The enable register beside them settles
  it: it is one register of sixteen bits whose default, `16'hE0E7`, sets exactly the bits the pair
  documents, with 0x0005's numbered eight higher. The model holds one word of sixteen bits, which is
  the only reading that fits both entries.

## Assumptions

Each is a place where the datasheet says less than the model needs. None is an axiom: each is a rule
the model takes, and each is marked `[driver]` or `[open]` where it is used.

- **The data of a transfer takes whole words,** so a byte count that does not fill its last word is
  rounded up. Figure 12 counts the length in bytes and 4.2 says a frame is aligned to 16 or 32 bits,
  and nowhere says which gives way. `cyw43-driver` rounds the length up to four bytes, and 0x0002 has
  a bit, undocumented in table 6, that counts the length in words instead. `[driver]`
- **Multi-byte registers are reached at their lowest address and span their width.** Table 6 gives
  address ranges; it never says that a two-byte register is read by a command naming its first address
  with a length of two. This is the obvious reading and the driver's. `[driver]`
- **F1's maximum packet size is 64 bytes and F2's is 2048,** which is what table 6's defaults hold.
  `f1_carries_64` and `f2_carries_2048` check that they agree with 4.1's block size for F1 and with
  figure 12's length field for F2. 4.1's 512 bytes for F2 is SDIO's block size, a different quantity,
  and is not compared. `[spec]`

## What is deliberately not modelled

**The order of bytes within a word.** Table 6 gives a word length at 0x0000 bit 0 and an endianness at
bit 1, and never says what arrangement either value produces. A 32-bit command in 16-bit word mode is
two words whose order is nowhere stated. `cyw43-driver` has two code paths for a 32-bit register
access, one used before the word length is set and one after, which is evidence that the arrangement
differs between them — and evidence of a *host's* choice, not of a rule the part imposes. So a frame
here has a length and an order of sections and no order of bytes. Modelling it would mean either
guessing, or allowing every arrangement, which would make the handshake unprovable for no gain.

This is the one piece of the bus's framing that the datasheet does not state, and **no document will
close it**: Rev. *D says nothing more than Rev. *B, and there is no gSPI application note (see
Provenance). It is closed instead by a proof, in `Gspi/Host.antt`. 0x0014's pattern `0xFEEDBEAD` has
four distinct bytes, so a rearrangement of a word's bytes that fixes it fixes every word
(`Host.determined`, `Host.then_every_word`), and 4.2.3 already has the host read that register back
before it does anything else (`Host.the_opening_settles_the_order`). The arrangement is therefore not
something the model has to guess: it is something the documented handshake establishes at run time, and
the model can say so. The frame still carries a length and an order of sections and no order of bytes—
that part is unchanged — but nothing now rests on the gap.

**Timing in nanoseconds.** 18.3's table 42 constrains the host's clock generator: a period of at least
20.8 ns (50 MHz), a high or low time between 0.45 and 0.55 of the period less the rise time, rise and
fall times of at most 2.5 ns, and setup and hold times of 5 ns on both directions. The model counts
clocks, not nanoseconds, and these are recorded here rather than in it. Note that the four bounds are
independent limits and not a partition of the period: high, low, rise and fall at their extremes do not
add up to it, so no internal-consistency theorem can be read off them.

## Provenance

Read this before relying on any section number above.

- The copy read from is **Rev. \*B of 22 March 2021**, 1,391,542 bytes, sha256
  `98bd69129fe8d1857a5fb0fc95258ecdf33d0229c6dc01dd93a6a80db07d63a9`. It came from a **distributor's
  mirror (hestore.eu)**, not from Infineon: Infineon's own product page returned nothing to automated
  fetches and Farnell timed out repeatedly.
- **Rev. \*D of 17 April 2023 was since obtained and is technically identical.** 2,366,775 bytes, sha256
  `8040ff339b0cea84d2aa19c0afec8295150be49947488416370514ad960356eb`, also from a distributor's mirror
  (media.amperka.com). 87 page footers read "Document Number: 002-30348 Rev. *D" and "Revised April 17,
  2023". A full text diff with page furniture stripped shows the only differences to be the mirror's
  cover page, extraction layout jitter, the copyright year, and the revision history itself, which
  records \*C as "Obsolete document. Completing sunset review." and \*D as "Reactivating the datasheet."
  **Not one technical word changed, and the gSPI sections are byte-for-byte the same.** Every open
  question and contradiction below and above survives into the current revision; none of them is an
  artefact of reading an old copy.
- **There is no public gSPI application note**, for this part or the family. Infineon's CYW43439 product
  page lists twelve documents — a Wi-Fi software user guide (AN232689), a module selection guide, a
  Linux technical brief, FMAC and Bluetooth release notes, an STM32 expansion-pack guide, the CLM
  regulatory manual (AN225347), a product brief, the datasheet and two FIT reports — and not one covers
  the generic SPI host interface or the SDIO/SPI host protocol. Two extended web searches found none
  either. The datasheet's nine pages are the whole public account of this bus.
- The part number and document number were verified by extracting the text and reading them, **after a
  first download of document 002-14943 turned out to be the CYW43340** — a different chip, whose own
  revision history says gSPI sections were removed throughout. Check the part number on anything you
  rely on. The CYW43439's document does document gSPI.
- The datasheet and the driver live outside the repository, under `~/rbm-docs/cyw43439/` and
  `~/rbm-tools/sources/cyw43/cyw43-driver` (pinned to `dd7568229f3bf7a37737b9e1ef250c26efe75b23`, the
  commit the Pico SDK's submodule names). Neither may be committed. The driver's `firmware/` directory
  holds binary blobs as C headers and is not to be opened at all.
