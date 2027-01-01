# CYW43439: where this stands

Worktree `C:\Users\bit\Claude\rbm-cyw43439`, branch `cyw43439/gspi`. Everything is in `parts/cyw43439/`
and `parts/README.md`; no other folder of the repository was touched but the top-level `README.md` and
`CHANGELOG.md`, which every library here has a row in.

## Read this first: the sources, and a mistake worth not repeating

The datasheet and the driver live **outside** the repository and must never be committed. The
datasheet is copyrighted; `cyw43-driver` carries `LICENSE.RP`, which permits use only in conjunction
with Raspberry Pi silicon. Both were read as evidence and nothing was taken from either.

- **Datasheet:** `~/rbm-docs/cyw43439/cyw43439-datasheet.pdf`, with a text rendering beside it at
  `ds.txt` (4,304 lines). Infineon/Cypress document **002-30348 Rev. \*B**, revised 22 March 2021,
  1,391,542 bytes, sha256 `98bd69129fe8d1857a5fb0fc95258ecdf33d0229c6dc01dd93a6a80db07d63a9`.
- **Driver:** `~/rbm-tools/sources/cyw43/cyw43-driver`, pinned to
  `dd7568229f3bf7a37737b9e1ef250c26efe75b23`, the commit the Pico SDK's submodule names. The SDK's own
  glue is under `~/rbm-tools/sources/rom-libs/sdk/src/rp2_common/pico_cyw43_arch/` and
  `pico_cyw43_driver/`. **Stay out of `firmware/`** — it is binary blobs as C headers.

Three provenance caveats, all of which will otherwise be rediscovered the hard way:

1. **Both copies came from distributors' mirrors**, not from Infineon. Infineon's own product page
   returned nothing to automated fetches and Farnell timed out repeatedly.
2. **Three copies now exist and they agree on every technical line**, including a Rev. \*D that turns
   out to be a reactivation and nothing more. [`docs/COVERAGE.md`](docs/COVERAGE.md#provenance) has the
   table, with bytes, hashes and mirrors. Two things not to repeat: `CYW43439_DataSheet_v03_00` is
   Infineon's own filename but the file behind it is **Rev. \*B** with a Mouser banner page, so it is a
   third distributor copy and not a cleaner source; and every contradiction recorded in the coverage
   note is live in the current revision, so none of them is an artefact of an old copy. **Do not go
   looking for \*D, or for a cleaner copy, again.**
3. **Document 002-14943 is the CYW43340, not this part.** It was downloaded by mistake first, and its
   revision history says gSPI sections were removed throughout — which is why the first thing done
   with this copy was to confirm, by extracting its text, that it really is the CYW43439 and really is
   002-30348, and that it really does document gSPI (39 mentions, including 4.2.2 and 18.3). **Check
   the part number yourself on anything you rely on.**

## What is here

Five modules under `src/Gspi`, and two short duplicates beside them (below). 120 declarations, all
admitted with `--no-cache`, no warnings.

- `Command.antt` — the 32-bit command word (figure 12). Pure `[spec]`. Its fields round-trip, two
  commands with the same word are the same command, and every transfer carries 1 to 2048 bytes.
- `Frame.antt` — what one transfer puts on the bus: `Kind` (write, write/read, read), `Setting` (what
  0x0000, 0x0002 and the response-delay registers hold), `Section`, `sections`, `bits`, and a closed
  form `closed` with `counted` proving the two agree. Also the edge rules from 18.3 and 4.2.1.
- `Bus.antt` — the interface as a `Machine`: F0's registers as table 6 gives them, the
  defaults after a reset, `place` (which address and width names which register), `held`, `put`, the
  three inputs (`starts`, `transfer`, `stirs`) and `answer`.
- `Host.antt` — **the host's side**, and the part of this work that survives the boundary untouched.
  Every theorem in it is proved against a device free to answer anything, so none of them needs a fact
  about the firmware: that a host builds commands figure 12 can carry, asks for the bytes it meant
  (including the 2048 written as a zero), keeps its frames a whole number of words, and that 4.2.3's
  order is forced rather than advised. It also holds **the byte-order result** -- see below.
- `Facts.antt` — seventeen theorems. `README.md` lists them all, and the host's.

Every rule in the source carries `[spec]`, `[driver]` or `[open]`, and **no theorem rests on
`[driver]`**. That convention is explained at the top of `Frame.antt` and in
[`docs/COVERAGE.md`](docs/COVERAGE.md#every-rule-carries-its-source). Keep it up: it is the reason this
folder can be trusted at all, and it is easy to lose by adding one rule from the driver without a mark.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./build.sh check --no-cache
```

Run the repository's root `./check.sh` once first: besides checking the shared libraries it makes the
`.deps` symlinks that every project resolves its libraries through. This project mounts nothing but
AnTT's own libraries, so that is all it needs.

## What the driver cross-check changed

**Two independent drivers have been compared, and it is worth knowing what that did and did not
change.** [`docs/COVERAGE.md`](docs/COVERAGE.md#what-two-independent-implementations-show) records it
all as `[driver]`, which still carries no theorem. The one that matters: the C driver sets the
big-endian bit in its configuration write and Embassy deliberately does not, so two hosts of different
lineage choose opposite byte orders and both work. That is not a gap in the datasheet -- it is a host's
choice, so there was never anything for the datasheet to state, and the model's decision to give a frame
no order of bytes is right for a better reason than when it was made. The same comparison also moved
two of the recorded contradictions onto the datasheet's side (status bit 7, and 0x0003).

## Two things about this setup that cost time to find

**Git Bash mangles `$HOME` and `$ANTT_HOME`** when they are passed through `wsl.exe ... bash -lc '...'`,
and a quoted heredoc inside such a command does not protect them either. Put them in a file and source
it. The same goes for any shell variable in a loop.

**Pushing from inside a worktree does not work here.** This workstream has its own worktree, made with
`git worktree add` from the main checkout, which is better than sharing another session's folder. But
the worktree's `.git` file names the main checkout with a Windows path, which WSL cannot resolve, so
`git -C <worktree> push` fails with "not a git repository". Commit in the worktree with Windows git,
which needs no network, then push the branch **by ref from the main checkout**, which has a real `.git`
directory:

```sh
git -C /mnt/c/Users/bit/Claude/rattle-bare-metal \
  push git@github.com:by77er/rattle-bare-metal.git cyw43439/gspi:main
```

Fetch the same way before every push, and rebase rather than force.

## The boundary — read before planning more work

[`docs/COVERAGE.md`](docs/COVERAGE.md#what-cannot-be-proved-about-this-part-and-why) has the long
version. In short: **the bus is a real specification and everything past F0 is not.** The datasheet
gives not one address reachable through F1, no framing at all for F2 or F3 (11.2 names the format
"a propriety Cypress format" and leaves it there), and nothing about the firmware. So:

- the bus can be proved, and is;
- a host's use of the bus can be proved against a device that may answer anything, and now is
  (`Host.antt`) — this is where the remaining value is, and it is not small;
- nothing can be proved about what the chip computes, and nothing behind F1 without an axiom resting
  on a driver licensed for Raspberry Pi silicon only;
- "the Pico 2 W joins a network" will not become a provable statement from public documents.

Two theorems say this inside the model rather than only in prose: `no_answer_past_f0` and
`no_answer_where_table_6_is_silent`. **If you extend the model, keep them true** — if a new rule makes
either fail to compile, that is the model quietly claiming to know something it does not.

## Open questions, in the order they would pay off

The first two were the ones a document was wanted for. One is closed by a proof and the other is not
closable at all; neither is worth more searching.

1. ~~**The order of bytes within a word.**~~ **Closed, by proof rather than by document.** No document
   will settle it: Rev. \*D says nothing more, and there is no public gSPI application note (Infineon's
   product page lists twelve documents and not one covers the host interface; two extended searches
   found none). It did not need one. 0x0014 holds `0xFEEDBEAD`, whose four bytes are all different, and
   4.2.3 has the host read it back before it does anything else. A rearrangement of a word's four bytes
   that fixes such a word cannot have moved anything, so the documented check proves host and device
   agree about *every* word: `Host.determined`, `Host.then_every_word`,
   `Host.the_opening_settles_the_order`. The frame still carries no order of bytes, and nothing now
   rests on that. The driver cross-check then showed there was never anything to close: two hosts choose
   opposite arrangements on purpose and both work, so it is a host's choice and not a property of the
   part. See "What the driver cross-check changed" above.
2. **What 0x0000 bits 2 and 3 hold after a reset.** Table 6 lists no such bits; the driver calls them a
   clock phase and a clock polarity and changes the host's polarity right after the configuration
   write. So a host cannot know, from public documents, which edges the device is using before it has
   configured it. This is the sharpest gap in the bus's own specification, and it is now the only one
   left that a document could fix: Rev. \*D does not list those bits either, and there is no application
   note to consult. Measurement against real silicon is the one route, which would make it *tested*
   rather than *proved*.
3. **Which interrupt says the device is awake.** 4.2.2 says the wake-up write is followed by an F2
   interrupt; 4.2.3 says the interrupt comes only after the PLL locks, which needs a crystal-frequency
   register the datasheet never identifies. Not modellable here: the register is behind F1.
4. **Joining the RP2350 at the pins.** The natural next piece, and it needs nothing new from Infineon.
   The Pico 2 W ties DI and DO to one GPIO, so the bus is half-duplex on a shared line and the host
   must turn it around during the response delay — which is what makes the delay registers matter. The
   SDK drives it with a PIO program (`cyw43_bus_pio_spi.pio`) that clocks out, sets the pin to an
   input, and clocks in. **This would want `arm-model/chips/rp2350/devices` to offer something that
   can be wired to**, so it is not work to start without asking first: that folder has its own session.
5. **A test entry and JS suite**, as the other projects have, to run frames through the machine. There
   is none yet. `arm-model/chips/rp2350/devices/tests` is the pattern.

## The one structural thing to decide

`src/Machine.antt` and `src/Words.antt` are **short duplicates** of
`arm-model/peripherals/src/Machine.antt` and `src/Words.antt`. Both of their headers say so and say to
delete them. Read this before adding anything to either file.

The shape in `peripherals` is the right one and this project wants it: a record of `State`, `Input`,
`Output`, `initial`, a `step` giving one next state at most, and an `output`, with `always` for proving
an invariant holds wherever the machine gets. It is genuinely processor-independent — its project file
mounts `ArmM` and **no module under it references `ArmM` at all**, so the dependency is declared and
unused. The only reason it is not imported is where it sits: inside the Arm model, and a chip reached
over a bus has no Arm core this repository models, so importing it would put a `parts/` library under
`arm-model/`. That is the same wrongness that kept this folder out of `arm-model/chips`.

So the duplicate is deliberate, and it is the smaller of two wrongs rather than a good thing. What was
taken: the `Machine` record, `run`, `Goes`, `Reaches`, `Invariant`, `always` and the two lemmas `always`
needs; and five word operations, `only_if`, `clear`, `flag`, `field` and `bit`. Nothing else, and
nothing was changed — the names are spelled as `peripherals` spells them, so hoisting it later means
changing one `use` line per file and deleting two files.

**Do not let the copies drift.** If a proof here needs something more of the shape, take it from
`peripherals` unchanged rather than inventing it, so that the two stay swappable.

Hoisting the shape to a top-level library is the right eventual answer and it is the owner's call for a
quiet moment: `instances/cortex-m` and `arm-model/chips/rp2350/devices` both depend on `peripherals`
0.1, so it is a breaking change for both.
