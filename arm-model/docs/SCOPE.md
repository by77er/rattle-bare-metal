# Scope

A formal model, in AnTT, of the Arm side of the RP2350: two Cortex-M33 processors and the parts of the chip that their instructions reach directly. It is built so that other Cortex-M processors can use the same core.

## Three layers

| Layer | Folder | Holds |
|---|---|---|
| Core, `ArmM` | `core` | What Armv6-M, Armv7-M and Armv8-M share: registers, Thumb decoding, instructions, exceptions, memory protection, security states, and a machine of one or more processors. Every rule takes the settings `Arch`. |
| Processor, `CortexM` | `cortex` | Values of `Arch`, and what an architecture leaves to the implementer, for named processors. |
| Chip, `RP2350` | `chips/rp2350` | Memory map, fixed security attributes, coprocessors, the monitor for exclusives between the two cores, and the start state. |

A layer imports only those above it.

The devices of the RP2350 beyond its core, such as its timers, UARTs, PIO and DMA, are [a library of their own](../chips/rp2350/devices). `ArmM.World.Device` says what a device is, and the chip takes one as a parameter for the addresses from 0x40000000 to 0x5fffffff. A device has a state of its own, answers reads and writes, raises interrupts, changes by itself between two steps of the processors, and can reach memory as another requester, as DMA does. Small devices combine into a large one.

### What a setting can do

The versions are not subsets of each other, so `Arch` works in two ways.

- **Presence:** an instruction, register or extension is there or not. Examples are divide, IT blocks, the DSP instructions, BASEPRI and the security extension.
- **Choice of rule:** the same event has different rules. Examples are:
  - memory protection: regions of a power of two with subregions (v6-M, v7-M), or a base and a limit where an overlap faults (v8-M);
  - exception return: the meaning of the EXC_RETURN bits, the integrity signature, and the checks;
  - stack limits, which only v8-M has;
  - what an unaligned access does, and which faults escalate to HardFault.

`Arch.Valid` says which combinations exist. Theorems about the core are stated over every valid setting where they hold.

### Which processors it is meant for

| Processor | Version | Still needed beyond the RP2350 |
|---|---|---|
| Cortex-M33, M35P | v8-M Mainline | nothing in the core; its own settings |
| Cortex-M23 | v8-M Baseline | tests of its security |
| Cortex-M0, M0+ | v6-M | tests of the MPU on that version. The RP2040 would add a chip layer of its own, a small one. |
| Cortex-M3, M4 | v7-M, v7E-M | nothing in the core; a chip's own memory map |
| Cortex-M7 | v7E-M | as M4, and also caches and TCMs |
| Cortex-M52, M55, M85 | v8.1-M | vectors (MVE), low-overhead loops, PXN and more. Not planned here. |

Cortex-A and Cortex-R share only the lower part: words, shifts, flags, and most Thumb encodings. Their modes, banked registers, exceptions, page tables and memory order are different, so they need a core of their own.

## What is covered

For the RP2350, in the order of building:

1. **Integers:** all of Armv8-M Mainline's integer and DSP instructions, with IT blocks, exclusives, load-acquire and store-release.
2. **System:** exception entry, return, tail-chaining, priorities and escalation; faults; NVIC, SysTick and system registers; sleep and events. Debug: halting, stepping, breakpoints and watchpoints, by a debugger or by DebugMonitor.
3. **Security and protection:** Secure and Non-secure state, SAU and the chip's fixed attributes, SG, BXNS, BLXNS, TT; the MPU; stack limits.
4. **Floats:** the single-precision extension FPv5, with lazy stacking.
5. **Chip:** address map, fixed attribution, the single-cycle IO block, the GPIO, double-precision and redundancy coprocessors, two processors with a shared monitor for exclusives, and the ports by which each can debug the other.

`docs/COVERAGE.md` has the details, with what is left out.

## What is left out

The goal is the whole RP2350 but its Hazard3 (RISC-V) processors. Two things stay out for good:

- Behaviour that Arm calls UNPREDICTABLE. The model stops there and names the reason, so a proof about a program has to rule it out.
- Voltage, glitches and radiation.

A debugger that hangs on the chip's pins isn't part of the model. What one does is the same as what a processor does to the other through the chip's own ports, so a chip layer can add it as a device.

The boot ROM's code isn't included either, since it is a program and not a part of the processors. The model [runs it](../tests/bootrom.py) from its published source.

These are still missing, and are being added in this order:

1. A memory system that is as weak as Arm allows, beside the present one. Begun: see *Memory order* below.
2. Time: cycles, wait states and bus priority. A run says which steps happen, not when.

Devices outside the processors are [a library of their own](../chips/rp2350/devices).

## Memory order

Armv8-M allows more reordering than a simple interleaving. `ArmM.World.Board` serves accesses one at a time, each processor's in program order, and any processor may be next. That is stronger than the architecture promises, so a proof about two cores that rests on it also rests on the assumption that the chip behaves so, or on barriers.

A weaker memory is being built beside it. `ArmM.World.Weak` keeps one memory — what the addresses held at the start, and every write since — and stamps each write with the moment it took it in, so that writes to different addresses can be compared. Armv8-M is multi-copy atomic (DDI 0553, B7.2), so one memory and a view for each processor is enough, and no processor needs a copy of its own. A view is three things: every moment below its `frontier` is observed at every address; `ahead` holds, for each address, a later moment it has looked at there; and `most` is the newest moment it has observed anywhere. A read looks at any moment from its position on, so it may miss what it has not observed; a write takes the next moment, which its own processor has then observed. Stamps start at one, so that a processor which has observed nothing has really observed nothing: were the first write stamped zero, no observer could ever look before it, and at that one write the memory would promise more than the architecture does.

Two things put moments back in order. A barrier — DMB, and DSB, which does more besides that none of this sees — puts `most` into `frontier`. That is what makes it a barrier: afterwards no access of that processor can see anything older than what it had already observed, at any address at all. And a store-release carries everything its processor had observed, which a load-acquire that reads it takes into its own `frontier`, so that one processor hands another all it had seen. `Access.ordered` is what says which accesses those are.

The third thing is an address dependency: DDI 0553, B7.2 orders an access after the read whose value its address was worked out from. Whether one exists is a question about the program and not about memory — it asks whether a value reached an address through the instructions in between — so memory offers the ordering and is told when to apply it. `depends` takes the moment the read the address came from looked at, and floors the dependent access there. The floor reaches that one access and no further: putting it into the `frontier` would make it a barrier, which an address dependency is not.

`ArmM.Laws.Weak` proves all of that, and that a view never goes back, that a processor reads back its own last write whatever luck does, and that looking at the present moment gives exactly what the board's one memory holds. Two litmus tests are proved. In `message_passing` a processor that takes a store-release with a load-acquire cannot then miss, at any address, a write the releasing processor made before it. In `message_passing_by_address` one processor writes a word and then publishes a pointer to it, and another reads the pointer and reads through it: every access is plain and there is no barrier anywhere, and the address dependency alone is what makes the second read see the word.

Proving what the memory allows matters as much as proving what it orders, since a rule that looks right and is too strict would forbid runs the architecture allows and make every proof resting on this module unsound. So `depends-frontier` and `depends-position_other` show that a dependent read leaves its processor exactly as free at every other address as it was, and `message_passing-no_order` shows the same two writes going wrong for a reader with no barrier and no dependency: its position at the word has not moved, so it may look at moment zero and find what the word held at the start.

`ArmM.World.WeakBoard` is the machine that serves accesses against it: the ordinary machine of `ArmM.World.Board`, and beside it the weak memory with a view for each processor. A predicate says which addresses it holds; the chip's devices answer the rest, exactly as before. A read answers at once, since `Prog` asks and waits, so what `luck` leaves open is which write it sees and not when it happens, and `reads-writes` proves that a processor reads back the bytes it stored whatever luck does.

The weak memory cannot be one of the chip's devices, which is worth saying because it is the obvious thing to try. `Device.read` gives `Reply A × S`: the device's new state is settled before `luck` is known, and `Board.from_device` applies `luck` to the answer alone. But which write a weak read sees depends on luck, and so therefore does what the reader has observed afterwards. The views must live where luck is, which is the board.

**The one gap that runs the wrong way: no load-store reordering, so LB is impossible.** The two gaps below are this memory allowing *more* than the chip does, which costs proving power but keeps every proof true of the chip. This one is the opposite, and so is the only one that matters for soundness. Two things cause it together. `from_moment` bounds a read by the present: its modulus is `suc (m.now - from)`, so however lucky a read is it lands between its position and `m.now`, never later. And `WeakBoard.go_on` serves a program's accesses strictly in the order the program asks them, because `ask q k` serves `q` before continuing with `k a`. So in any run a load is served at some moment and can only see stores stamped at or before it. LB -- each of two processors loading what the other later stores -- needs exactly the forbidden thing, and Arm permits it: nothing orders a store before a load of another address without a barrier or a dependency (DDI 0553, B7.2), and multi-copy atomicity does not forbid LB, only the IRIW-shaped cycles. **On this test the model is stricter than the architecture.**

What it does not spoil: no theorem in `ArmM.Laws.Weak` or `ArmM.Laws.WeakBoard` is wrong, because none of them says the machine *forbids* an outcome -- they say what a barrier, a dependency or a processor's own store gives you, and those hold for every value of luck. What it does spoil is the module's headline claim. This memory is as weak as Arm allows *about when a write becomes visible*, and not about when a read is satisfied; the second is a different axis and this design has no room for it. Closing it needs a promise mechanism -- a read answered from a guess, the guess recorded, and a run counting only if every guess was later justified by a write -- because running a processor past an unanswered load is impossible while `Prog`'s `ask q k` hands the continuation an answer it does not have. **`PROMISES.md` sets out that trade for a decision**, including a correction to an earlier guess at its cost; the choice is with the owner. Nothing should be built on the present design expecting LB to arrive cheaply.

Two further things are missing from the memory itself, both of them in the permissive direction. An access of fewer than four bytes has to say what the rest of its word holds, since the memory is a word at a time as the board's tree is, so it keeps the rest as some moment the writing processor may look at had them. Two processors writing different bytes of one word can therefore lose each other's byte, which the architecture does not allow. That is the memory allowing more than the chip does, not less, so a proof about it still holds of the chip; it is a gap in what can be proved, and closing it means a write recording which bytes it covers and `held` assembling a word from several. And an address dependency cannot yet be spotted from a request: `Request` and `Access` carry the address a load or store worked out, not where it came from, so nothing downstream can tell whether a value from an earlier read reached it. The board therefore passes no dependency, which is again the permissive direction and so sound. Telling would mean the load and store semantics recording, in the access, which registers the address was computed from, which touches every one of them.

Exclusive accesses are served too, following the board's rules for the mark and the monitor, since those are the board's and only the value comes from the weak memory. The moves are written: `go_on` and `run_processor` follow the board's of the same names line for line, differing only in the `serve` they call, and `move` hands every choice that is not a processor's own to `Board.move`. Those two are the one part of the board written twice. It did not have to be that way: `ArmM.World.Board`'s serving is not a parameter of it, so there is nothing to instantiate, and parameterising it would add an argument to its module and so reach every caller, the instances, the tests and the other libraries included. Copying two definitions was the smaller change, and the cost is that they must be kept in step by hand, which is the very thing *Why AnTT alone* complains of. If that module is ever parameterised over its memory, these two should go.

What is left of the board: accesses that a device makes itself, which have a `Requester` but no view. `Choice.transfer` therefore goes to the board's memory and not to this one -- `move-keeps_memory` says so outright rather than leaving it to be discovered. Then the proof over lists of choices that every run of `ArmM.World.Board` is a run of the weak machine too. The memory's half of that is done: `reads-now` says a processor whose view is at the present moment reads exactly what the board's one memory holds, and `settled-writes` that a store of its leaves that memory exactly as the board's own write would leave its tree, so the weak machine driven with every access at the present moment keeps the board's tree step for step. What is left is the stepping, and `move-keeps_memory` and `move-keeps_views` are what will carry it through the moves that are not accesses. SB is proved (`store_buffering`): its relaxed outcome needs only that each read may look early, which is a fact about views. LB is not, and cannot be without the change described above -- it is the gap that runs the wrong way, not a test still to be written.

## Why AnTT alone

Rattle's own x86 model is written in Lean and AnTT. The proof of Rattle's compiler uses the AnTT one, so a model for Rattle has to be in AnTT. A second version in Lean would have to be kept in step by hand, and nothing here needs it. The cost is speed: the AnTT checker runs programs much more slowly than compiled Lean would.

## For a compiler proof

A proof that compiled code does what its source says would need these from the model, and they shape it:

- An instruction is a tree of requests to memory and the system, so other cores and interrupts can come between any two.
- Decoding is a function on halfwords, so a proof can start from the bytes of a file. An encoder with a proof that decoding undoes it would save much work.
- The subset of instructions that a compiler emits can be stated as a predicate on decoded instructions.
- The start state, vector table and stack are definitions, not prose.

It would also need things that this model doesn't give: a statement of what can be observed of a program on a bare chip, where Rattle's current one is about a Linux process, and a meaning in Rattle for device memory, volatile accesses and interrupts.

## Evidence

| Kind | What it says |
|---|---|
| Proved | Theorems that AnTT checks, listed in `docs/THEOREMS.md`. They are about the model. |
| Tested | That the model agrees with other tools: LLVM for encodings, QEMU and Unicorn for behaviour. |
| Assumed | That the model agrees with the chip. No RP2350 was at hand, so nothing has been compared with one. |
| Read | That the model says what Arm's manual and the chip's datasheet say. The rules were compared one by one, by reading, and `docs/CHECKED.md` lists which. |

QEMU and Unicorn share code, so they count as one witness, and QEMU has known gaps for this processor. Where they differ from Arm's manual the model follows the manual and `docs/DIFFERENCES.md` says so.

## Sources

- *Armv8-M Architecture Reference Manual*, Arm DDI 0553B.y. Arm doesn't permit copying it, so the rules here are in words of their own and refer to it by name.
- *RP2350 Datasheet*, Raspberry Pi, build of 19 November 2026, and the headers of `pico-sdk` (BSD-3-Clause).
- The same manuals for Armv7-M (DDI 0403E.e) and Armv6-M (DDI 0419E), and the technical reference manuals of Arm's processors. `docs/CHECKED.md` names them.
- The structure follows Rattle's `x86-model` (Apache-2.0).
