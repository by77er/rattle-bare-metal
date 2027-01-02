# Handoff

For whoever goes on with the model and starts with nothing but this repository. Written on 1 January 2027. Delete it once it is no longer needed.

## The goal

A detailed formal model of the RP2350's Arm side, with **nothing left out but the RISC-V cores**, whose base other Cortex-M and small Arm cores can use, and under which Rattle's lowering to Thumb is proved. Behaviour that Arm calls UNPREDICTABLE may go on stopping the model. Everything gets a semantic version when it is ready.

## What is done

Everything below is on `main`, and every proof passes there.

- **The processors:** all of Armv8-M Mainline as the Cortex-M33 has it, with TrustZone, memory protection, floats, exceptions, sleep and debugging, and settings for Cortex-M0 to M7 that were checked against the older manuals.
- **The chip:** address map, SIO with interpolators, TMDS and platform timer, the GPIO, double-precision and redundancy coprocessors, private registers, the ports by which one processor debugs the other, two processors in any order.
- **The boot ROM** runs on it, compiled from Raspberry Pi's source: it finds an image in flash by its block of metadata, checks its hash, loads and starts it, serves Non-secure callers, and wakes the second processor. Turning away a wrong hash, the button for USB, a restart by the watchdog and `AIRCR.SYSRESETREQ` work, too.
- **Proved:** see [THEOREMS.md](docs/THEOREMS.md). **Tested:** see [DIFFERENCES.md](docs/DIFFERENCES.md). **Checked against the manuals:** see [CHECKED.md](docs/CHECKED.md). **Covered and left out:** see [COVERAGE.md](docs/COVERAGE.md) and [SCOPE.md](docs/SCOPE.md).

No real RP2350 has been compared with it. The last release is 0.2.0, and what came since is listed in [README.md](README.md#version).

Nothing is parked on another branch.

## What is left, in order

1. **Finish the boot ROM.**
   - A secure boot with a signature is written (`SIGNED=1 tests/bootrom.py`), and it needs the toolchain and Raspberry Pi's sources that *Setting up* names. `PROGRESS=n` now makes every run say on stderr, every `n` moves, where processor 0 is (named by the ROM's own code symbols, and also in the middle of a step, which is where a report usually lands), how fast it goes, how many places it has been since the last report and how much heap it holds, besides how long each stage of its setup took. The signed runs report every 250000 moves on their own. Those lines are all a run that is stopped from outside leaves behind, since the verdict comes only at the end: that is why the one stopped after eight minutes said nothing at all.
   - **It does not hang. It is slow, and eight minutes was simply too short.** A run on 1 January 2027 against a real ROM built by Arm GCC 13.2 ended with a verdict: all eight scenarios `ok`, `bootrom.py` exit 0. The signed secure boot took **22879788 moves in 788 seconds**, about thirteen minutes at some 30000 moves a second; the unsigned scenarios each finish in well under a second (123922 moves for a plain image, 32721 for the watchdog restart). So the eight-minute run that said nothing was stopped a little past half way.
   - **Where the time goes: the software P-256.** For nearly the whole run processor 0 sits between `0x214c` and `0x45f0`, about 226 distinct addresses per 250000 moves, in `_sb_fe_mont_mult_innerloop`, `_sb_fe_mont_mult_skip_mul`, `_sb_fe_mont_mult_skipstore`, `sb_fe_interp`, `sb_fe_adc_sbc` and `sb_fe_mod_sub_nostack` -- Montgomery multiplication and field arithmetic in the signature check. It is a tight loop making progress, not a livelock, and the heap moves between 34 and 170 MB with no upward trend, so `finish` is collecting as it goes.
   - **The move limit has less headroom than it looks.** The signed scenarios allow 40000000 moves and the signed boot needs 22879788 of them: about 1.7 times what it uses. A slower signature path -- a different key, a larger image, or the hardware SHA being stood in for rather than modelled -- could reach that limit, and hitting it would look like a failure rather than a timeout. Raise it before assuming a future failure is real.
   - **The toolchain and the sources were put in place on 1 January 2027 and the ROM builds** — see *Setting up* for which compiler, and why it has to be that one. A signed run against a real ROM ended the same day with a verdict, recorded above: it passes.
   - Run it with the real models of the devices once they exist, in place of the stand-ins in `tests/bootrom/devices.js`: one-time memory, boot RAM, flash and its cache, SHA-256, random numbers, watchdog, power manager, access control, clocks and resets. The power-on state machine and the watchdog should then drive `Device.holds`.
   - Images in partitions and in the second slot need the flash's address translation.
   - The ROM's own USB and UART boot (`nsboot`) isn't compiled, as Raspberry Pi's build makes it with a program of its own, and it needs the USB device. The exact image of the chip would do as well: `bootrom.py` takes a file of 32 KB, which the owner could read from a Pico 2 (`picotool save -r 0 0x8000 rom.bin`). Ours comes from another compiler, so its bytes differ.
2. **A memory system as weak as Arm allows,** beside `ArmM.World.Board`, so that proofs about two processors assume no more than the architecture promises. **Begun.** `ArmM.World.Weak` (`core/src/World/Weak.antt`) keeps one memory and gives each processor a view of how much of it that processor has observed, since Armv8-M is multi-copy atomic and no processor needs a copy of its own; `ArmM.Laws.Weak` proves what that comes to, and `SCOPE.md` under *Memory order* describes it. Nothing rests on the module yet. What is left, in order:
   - Barriers, ordered accesses and address dependencies are all done. Each write carries the moment memory took it in; a view is a `frontier` that holds at every address, an `ahead` per address and the newest moment `most` observed anywhere; a barrier puts `most` into `frontier` (`barrier-looks_at`); and a store-release carries what its processor had observed, which a load-acquire takes into its frontier (`carried-written`, `acquire-position`), which gives the MP litmus test (`message_passing`). `Request.barrier` already reaches the board with its kind and option; DSB differs from DMB only in what none of this sees yet.
   - An address dependency (DDI 0553, B7.2) is a property of the program and not of memory, since it asks whether a read's value reached a later access's address through the instructions in between. So `depends` takes the moment the read the address came from looked at and floors the dependent access there, and leaves it to whatever drives the memory to say when there is one; the board will have to work that out from the registers a request's address came from, which is the one piece of this that is still to come. `message_passing_by_address` proves the guarantee it buys: a word written and a pointer to it published, both plainly, are both seen by a reader that has only the dependency. `depends-frontier`, `depends-position_other` and `message_passing-no_order` prove the other half, that the floor reaches that one access and nothing after it, which matters as much: a rule that looked right and was too strict would forbid runs the architecture allows and make proofs that rest on it unsound, which is the whole point of the module.
   - A board beside `ArmM.World.Board` that serves requests against this in place of one tree. **Begun:** `ArmM.World.WeakBoard` holds the ordinary machine, the weak memory and a view for each processor, and serves a read, a write and a barrier against them, with a predicate saying which addresses it holds and the chip's devices answering the rest. `ArmM.Laws.WeakBoard.reads-writes` proves a processor reads back the bytes it stored. The weak memory cannot be a device, which is the obvious thing to try: `Device.read` gives `Reply A × S`, so the device's new state is settled before `luck` is known, while which write a weak read sees — and so what the reader has observed afterwards — depends on luck. The views have to live where luck is.
   - Exclusive accesses at an address the weak memory holds are served: `reads_exclusive` and `writes_exclusive` follow `Board.serve_read_exclusive` and `Board.serve_write_exclusive` rule for rule, since the mark and the monitor are the board's and only the value comes from the weak memory. `reads_exclusive-reads` and `writes_exclusive-no_mark` prove the two halves of that.
   - **The moves are written, by copying two definitions, and that choice should be revisited.** `go_on` and `run_processor` follow `ArmM.World.Board`'s of the same names line for line and differ only in the `serve` they call; `move` hands every choice that is not a processor's own to `Board.move`, which is also what keeps `listen` round every move. The other way was to make the board's serving take its memory as a parameter and instantiate it twice, which duplicates nothing but adds an argument to `ArmM.World.Board`'s module and so reaches every caller: `instances/cortex-m`, the tests, and the devices and lowering libraries. That is a change across other people's folders, so copying two definitions was the smaller thing to do alone, and the cost is real: they must now be kept in step by hand, which is exactly what `SCOPE.md` complains of under *Why AnTT alone*. **If that module is ever parameterised over its memory, delete both copies and instantiate it instead.** Until then, a change to the board's `go_on` or `run_processor` has to be made twice.
   - What is left of the board: accesses a device makes itself, which have a `Requester` but no view, so `Choice.transfer` reaches the board's memory and not the weak one. `move-keeps_memory` states that rather than leaving it to be found out.
   - Address dependencies cannot yet be spotted from a request, so the board passes none. `Request` and `Access` carry the address a load or store worked out, not where it came from. Telling would mean the semantics recording, in the access, which registers the address was computed from, and that touches every load and store. Passing none is the permissive direction, so it is sound; it only means `message_passing_by_address` is a statement about the memory and not yet about programs.
   - A store of fewer than four bytes keeps the rest of its word as some moment the writer may look at had it, since the memory is a word at a time as the board's tree is. Two processors writing different bytes of one word can lose each other's byte, which the architecture does not allow — but that is the memory allowing more than the chip, so proofs about it still hold. Closing it means a write recording which bytes it covers and `held` assembling a word from several, and it would touch every proof in `ArmM.Laws.Weak`.
   - The proof over lists of choices that what the present board can do, the weak one can too, and that programs with the right barriers see no difference. **The memory's half is done:** `reads-now` and `settled-writes` say that the weak machine, driven with every access looking at the present moment, answers what the board's one memory answers and keeps its tree step for step. What is left of the first half is the stepping, and that waits on the moves.
   - **The promise mechanism, decided on 1 January 2027 and begun.** `docs/PROMISES.md` is the design and records two corrections made before any of it was built: the mechanism promises *writes* rather than guessing what reads return, and certification is a second hypothesis that the decision was not taken on. Landed so far: `Promise`, the `promises` field of `Machine`, `promise`, `promised`, `without`, and a store that takes a promise out of the list instead of writing (`taken` and `stored` name the two branches), and `Move` with `take` and `takes` -- a run of this machine is a list of `Move`, each either one of the board's choices or a promise. `Board.Choice` is deliberately not extended: every other part of the repository reads it. `reads-writes` and `settled-writes` gained the hypothesis that the store performs nothing it had promised -- the first two laws to pay the price the document set out. Nothing uses them yet and every earlier law still holds, since a record update carries the new field. Still to come, in order: a step that promises, discharging a promise when the processor performs the store, the predicates for every promised store having been performed and for certification, and then **LB, which is the test that it worked** -- it was impossible this morning, so proving it is how anyone will know this is not merely a bigger machine that still cannot express it.
   - **The rest of the usual litmus tests, and one of them has found a real fault.** MP is proved (`message_passing`), from the release and acquire rules and memory alone; SB is proved (`store_buffering`) from the views, needing no machine at all. **LB is impossible in this design, and Arm permits it.** A read is bounded by the present moment -- `from_moment`'s modulus is `suc (m.now - from)` -- and `WeakBoard.go_on` serves each program in order, since `ask q k` serves `q` before continuing with `k a`. So a load can only see stores stamped at or before the moment it was served, while LB needs each load to see a store made later. This bullet used to warn that "a store buffer that drains out of order would give SB and MP but not LB, so it would be too strict: the views, not a buffer, are what must allow it." The warning was right and the design has the fault anyway, reached by another road: the views do allow a read to look *early*, which is what SB needs, but nothing lets a read be satisfied *late*, which is what LB needs. Those are two different axes and only the first was built.
   - **What that does and does not cost.** No theorem is wrong: none of them says the machine forbids an outcome, so none depends on LB being unreachable. What is wrong is the module's headline claim, which should be read as: as weak as Arm allows about *when a write becomes visible*, and not about *when a read is satisfied*. Closing it needs a promise mechanism -- a read answered from a guess, recorded, and the run counting only if every guess was later justified -- because running a processor past an unanswered load is impossible while `Prog`'s `ask q k` hands the continuation an answer it does not have. **The decision is written up in `docs/PROMISES.md` with the costs; it is with the owner.** One correction to what this bullet first said: it claimed the change was bigger than the byte and dependency gaps together, and that was a guess written as a measurement. The four weak modules are a closed island of 94 declarations that nothing imports, and `ArmM.World.Board` would not change, so it may be the smaller of the two. `PROMISES.md` says what is and is not known. **Do not add theorems that assume the machine forbids a reordering,** whatever is decided.
3. **Time,** apart from the model without it. Arm publishes cycle counts for Cortex-M0+, M3 and M4 in their reference manuals, but none for the Cortex-M33 in its own. The datasheet has the bus: SRAM and ROM answer in one cycle, APB takes at least three, with the order of bus masters in section 2.1 and the order within one cycle under the rules for exclusives (2.1.6). It also has the double-precision coprocessor and the flash interface. Give bounds where only bounds are published, and mark every figure that was measured, or that nobody publishes.
4. **Smaller gaps.** `COVERAGE.md` lists them, and the list reads as more work than it is. All eight were gone through on 1 January 2027 and each is marked below with what it actually is. **Check a gap is real before starting it** -- two of these are already handled and three are not this library's to fix, and the list gave no sign of that.

   | Gap | What it is |
   |---|---|
   | Identification registers a chip doesn't list in `Implementation.plain` | **Already handled, and the stop is deliberate.** `DebugRegisters.read` consults `i.plain o` first, `Plain` carries `value`, `writable`, `loose` and `beyond`, and `Identity.antt` lists 62 registers for this chip. An identification register's value is the implementer's to state; answering zero would claim something false about the part. Nothing to do. |
   | Coprocessor 5 from Non-secure code | **Narrower than it looks, and `Reply.varies` would be unsound.** The datasheet does say what CP5 is (3.6.2): each core has two DCP instances, one per security state, number 4 selecting the running state's and number 5 the Non-secure one reachable only from Secure code, so that the context need not be saved across a transition. `Chip.antt`'s `is_dcp` already matches that. The architecture's answer for a coprocessor NSACR does not list is a No-coprocessor UsageFault (3.7.4.8), and `Exec.Coprocessor.check_access` **already raises it** -- NSACR resets to zero, so Non-secure CP5 faults correctly out of reset today. The `Reply.unmodelled` stop is reached only if Secure code first sets NSACR bit 5, which `Machine/Control.antt` permits because it masks NSACR by `Implementation.coprocessors` and coprocessor 5 does exist. **What is unestablished is whether the part allows that bit to be set**, which wants a further reading; if it does not, the real fix is that `Implementation.coprocessors` conflates *exists* with *may be shared with Non-secure*, and the two want separating. Do not answer that branch with a value: the hardware faults, and `varies` would let someone prove such an access returns something. |
   | CPPWR | **Real, not this library's.** The coprocessor state it may lose lives in the world behind `Coprocessors`, so only `chips/rp2350/devices/` can scramble it. `Reply.varies` is the shape; writing the register and never losing the state would be the strict direction, which `PROMISES.md` explains is the unsound one. Needs agreement with that folder. |
   | Pinned lines of the flash cache, and its memory | **Blocked on a device that does not exist.** `COVERAGE.md` says the cache never holds anything but what the flash does, and the flash cache is one of the devices still to be plugged in as a parameter. Nothing to model here until it is, and it belongs to `chips/rp2350/devices/`. |
   | Writes through the flash windows | **Same, and the same folder.** They go nowhere, as after a reset, because the device behind them is not there. |
   | GPIO shared between the security states (`GPIO_NSMASK`) | **Blocked on `ACCESSCTRL`, another folder's.** `COVERAGE.md` lists the access control among the devices still to be plugged in, which is why ROM, flash and SRAM read as open to all. The sharing cannot be modelled before the peripheral is. |
   | ACTLR, all but one bit | **Real, and blocked on item 3.** Its bits select microarchitectural behaviours -- instruction folding, out-of-order floating point -- that mean nothing in a model with no timing. Worth nothing until item 3 exists, and then worth doing with it. |
   | Bus errors that come late (imprecise bus faults) | **Done for writes.** `Faults.record_imprecise` sets `BFSR.IMPRECISERR`, leaves `BFAR` invalid and pends BusFault, so it is taken whenever the priority allows; `Memory.bus_error_on_write` chooses between that and a precise fault with `Request.any 1`, and only for Normal memory -- to Device memory an error stays precise, because letting it be late there would have the model permit an outcome the chip does not have. Reads stay precise, which is right: the data is needed to go on. `Laws.Security.error-outside_on_write` carries the security property through the new branch. What is left is an error from something other than the running instruction's own access, which needs the device that would raise it. |
5. **Release 0.3.0:** it breaks code, and the README lists how. Add it to the table in the top README, to `CHANGELOG.md` and to `tags.sh`. Pushing tags was refused (HTTP 403) from where this was written, so the tags that `tags.sh` lists may still be missing: `DRY_RUN=1 ./tags.sh` says which.

6. **A comparison against other emulators,** approved by the owner on 1 January 2027 for two of them and no others: [picoem](https://github.com/0x4D44/picoem) (Rust, MIT or Apache-2.0, pinned at `8e20a82e64ef0a416e21af20edd964138ecd41be`) and [rp2350sim](https://github.com/akhenakh/rp2350sim) (Go, Apache-2.0, pinned at `49d9d917016c3e1f65fe7e255e32a28b6ca61125`). Both are cloned shallowly outside this repository. Neither has been built or run: that is a separate permission and is not covered by the one above. **Read their coverage before planning anything against them, because it is narrower than it sounds.**
   - **Neither can cross-check the secure boot, which is the part most worth a second opinion.** picoem's own README says TrustZone (SAU, ACCESSCTRL) is "design seams only -- v1 treats everything as Secure". rp2350sim has no processor security state at all: every mention of `SAU`, `NonSecure` or `ACCESSCTRL` in its Go source is about OTP page-lock permissions, not the Security Extension, and it loads firmware ELFs rather than a ROM image, so its "bootrom flash services" are models of the ROM's flash API and not the ROM. The signed boot this model runs has no counterpart in either.
   - **What they can check differs, so it is not one battery but two.** picoem covers the ISA, the FPU, the coprocessors (GPIO/CP0, DCP, RCP), dual-core SIO, the clock tree and exceptions and NVIC, but UART, SPI, I2C, DMA and the timers are **stubs** -- so it cannot be compared on serial output at all. rp2350sim has the real peripherals, including UART, SHA-256, OTP, the watchdog and flash with XIP timing, so the order of pin and serial output can only be compared against that one. Treat the comparison as the model against each separately, not a three-way vote.
   - Both were **differentially tested against QEMU** by their own authors, so agreement between them, or with QEMU, is weak evidence: it can be one mistake repeated. A disagreement is the interesting result; the test is not equality but whether each run is one this model permits, since the model admits several.
   - picoem needs no new toolchain (Rust is on the machine). rp2350sim needs Go 1.27.3+, which is not, and that is another rootless install to plan. picoem's `epio-sys` wants submodules and `clang`, but it is outside `default-members`, so a plain build does not need either. Build one at a time and clear the artifacts: WSL has room but the C: drive underneath is the ceiling.
   - Record what comes of it in `DIFFERENCES.md` and `tests/hardware`, not somewhere new. Nothing is recorded there yet, because nothing has been run.

The devices (`chips/rp2350/devices`, `peripherals`) and the lowering (`../lowering`) are separate pieces of work with [a handoff](chips/rp2350/devices/HANDOFF.md) [of their own](../lowering/HANDOFF.md), and others may be pushing to them. Keep `SCOPE.md` and `COVERAGE.md` true as things change.

## Setting up

AnTT comes from Rattle at commit `3237c1496`, and its own toolchain file names the Rust that it wants:

```sh
git clone https://github.com/anthropics/rattle && git -C rattle checkout 3237c1496
cd rattle/antt && cargo build --release --locked -p antt -p antt-core
export PATH="$PWD/target/release:$PATH" ANTT_HOME="$PWD"
```

The tests were run with Node.js 22, Python 3.13 with `unicorn` 2.1.4 and `capstone` 5.0.9, GCC 13.2 (`arm-none-eabi-gcc`), LLVM 18 (`llvm-mc`) and QEMU 8.2.2 (`qemu-system-arm`). `dcp.py` needs `PICO_SDK_PATH`, for which `pico-sdk` at `079c6f39` was used. `tests/bootrom/build.py` also wants `cmake` and `ninja`, which nothing else here does.

**The boot ROM needs GCC 13, and Arm's own build of it.** Arm's GNU Toolchain 13.2.Rel1 builds it: `bootrom.bin` comes out at exactly 32768 bytes and the last line of `build.py` reads `282 bytes of table of 284`. Put that toolchain's `bin` *first* on `PATH`, ahead of any distribution wrappers, and set `PICO_SDK_PATH` to the `rom-libs/sdk` checkout below. Arm's releases are self-contained and want no sysroot patching.

With arm-none-eabi GCC 14.2.1 and binutils 2.44 instead, every one of the 28 objects compiles and then the link fails: 38 × `Unknown destination type (ARM/Thumb)` and 38 × `dangerous relocation: unsupported relocation`, all at calls between the Cortex-M23 (`varm_*`) and Cortex-M33 (`arm8_*`) objects, which `-flto` resolves across. Nothing in this repository is wrong; it is the ROM's mixed-architecture build against a newer toolchain than it was written for.

**Do not try to fix that by dropping `-flto`.** It was tried, and LTO is load-bearing in the ROM's own source, not an optimisation: without it the build fails earlier and worse, in the assembler, on deliberate guards that Raspberry Pi put there for exactly this — `Error: bad instruction 'this should not be compiled'` and `Error: bad instruction 'hello, I am a bad instruction'`, besides a scatter of `invalid constant after fixup`. Those guards fire when a function the ROM needs folded away survives. The compiler version is the thing to change, not the flags.

The whole toolchain installs without root, if there is no password to be had: `apt-get download` each package from the distribution's signed archive and unpack it with `dpkg-deb -x` into one folder, then put its `usr/bin` on `PATH` and its `usr/lib/x86_64-linux-gnu` on `LD_LIBRARY_PATH`. The LLVM tools land in `usr/lib/llvm-*/bin` and `qemu-system-arm` wants `-L .../usr/share/qemu` for its firmware. Python's bindings need a virtual environment, since `ensurepip` wants a package that wants root; bootstrap `pip` from the distribution's own `python3-pip-whl`.

For the boot ROM, put these side by side, and give `bootrom.py` the folder above them:

| Folder | From | Commit |
|---|---|---|
| `pico-bootrom` | `https://github.com/raspberrypi/pico-bootrom-rp2350` | `c6cdb171` |
| `rom-libs/sdk` | `https://github.com/raspberrypi/pico-sdk` | `a1438dff` |
| `rom-libs/rpi-sweet-b` | `https://github.com/raspberrypi/sweet-b` | `824183c4` |

`tests/bootrom/build.py` compiles them without running any of their scripts.

## Checking

Each of these has to end without an error and with `0 not` admitted. The first three take a few minutes each without the cache.

```sh
arm-model/build.sh check --no-cache
./check.sh --no-cache                                  # the shared libraries and both instances
lowering/check.sh --no-cache
arm-model/chips/rp2350/devices/build.sh check --no-cache
```

`arm-model/build.sh` without arguments also compiles the model for the tests. Then, in `arm-model/tests`, where the numbers are seeds and counts:

```sh
for c in m0 m3 m4 m7 m33; do CPU=$c python3 single.py 21 4000; done
python3 agree.py 31
python3 lockstep.py 41 30
python3 dcp.py 1 12000   # 1200 cases by default; 12000 is the figure DIFFERENCES.md records
python3 dcp.py
python3 sio.py
python3 debug.py 11 4000
python3 board.py 21 12
python3 bootrom.py /path/to/the/folder
python3 provided.py
python3 decoding.py                                    # ends with 1 for LLVM's known differences in hints
python3 hardware/simulator.py
LEVELS=-O1 python3 one.py
PROGRAM=regions LEVELS=-O1 python3 one.py
```

They don't depend on each other, so run a few side by side.

## What to know before you change something

- **A change to the model reaches four places.** A new request, choice, field or constructor usually needs a case in `core/src/Laws/Isolation.antt`, in `../lowering` (`Aboard.antt`, `Board.antt`, `Arrival.antt`), in `chips/rp2350/devices/hello` (`Engine.antt`, `Steps.antt`, `Promise.antt`) and in `../instances/cortex-m`. Repair them in the same push.
- **`hello/src/Open.antt` is written by `hello/open.py`.** Run that again when an `unfoldable` definition comes or goes, and never merge the file by hand.
- **Proofs about a program assume that nothing but the program acts on the processor:** `Debug.is_idle` says that no debugger, watchpoint or reset is on its way. A new thing of that kind fits there, and then old proofs hold as they are.
- **In the address map (`RP2350.Bus.place`), new places go behind SRAM,** since a proof in the lowering works through the first cases.
- **What the manual leaves open:** UNPREDICTABLE ends in `stuck`. An UNKNOWN value is a question (`Request.any`, `Request.unknown`, or `Reply.varies` from a device), so that a theorem covers every answer. Where Arm settled a choice for its own processors, `Arch.part` picks it.
- **AnTT:** it trusts its cache, so finish with `--no-cache`. `unfolding` can't stand in a `where` block. What a proof elsewhere must compute has to be `unfoldable pub`. A new module has to be listed in its `Lib.antt`. Projections of nested pairs are safest with explicit parentheses in the type. Its error messages usually name the missing import or `unfolding` line.
- **The compiled model** is JavaScript made by `tools/to_js.py`. Values are lazy, so a harness has to work them out after each move (`finish` in `tests/bootrom/run.js`), or memory fills up. A device written in JavaScript needs every field of `Device`.
- **How a device resets a processor:** `Device.holds p` says that it holds processor `p` in reset. A later `Choice.restart p luck` makes that take effect (`Running.held`), and another one lets it start again once it is no longer held, with any values in its registers. The devices' watchdog, power-on state machine and chip resets can use that as it is.
- **Two open points from the work on the devices:** `tools/to_js.py` mixes up a constructor with something else of the same short name in one module, and takes a record field called `symbol` for a keyword, and only the JavaScript shows it. And `RP2350.Bus` stops the model when the DMA reaches for the SIO, where section 2.1 of the datasheet may mean a bus error.
- **Reading found more than testing.** The tests had shown none of the 140 points that differed from the manuals, and real code (the boot ROM) then found four more. Do both.

## The manuals

They are copyrighted. **Never commit them, or text, tables or pseudocode copied from them.** Rules here are in our own words and name the section or rule. The same goes for code of other projects whose licence doesn't allow it.

| Manual | Number | From |
|---|---|---|
| Armv8-M Architecture Reference Manual | DDI 0553B.y | <https://developer.arm.com/documentation/ddi0553/latest> |
| Armv7-M Architecture Reference Manual | DDI 0403E.e | <https://developer.arm.com/documentation/ddi0403/latest> |
| Armv6-M Architecture Reference Manual | DDI 0419E | <https://developer.arm.com/documentation/ddi0419/latest> |
| Technical reference manuals of Cortex-M0+ (r0p1), M3 (r2p1), M4 (r0p1), M7 (r1p1) and M33 (r1p0) | | <https://developer.arm.com/documentation> |
| RP2350 Datasheet, the build of 19 November 2026 | | <https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf> |

`pdftotext -layout` makes them searchable. If a network refuses these sites, ask the owner to allow them, and don't use copies from elsewhere.

## Ask the owner first

Before you run another emulator, run Raspberry Pi's own build scripts or any other downloaded program, install what a project's files ask for, create a repository, open a pull request, or publish anything outside this repository. Work goes to `main` by ordinary pushes, never forced, after a fetch and a rebase.
