# What is proved

AnTT checks each of these, with no axiom. They are statements about the model, not about a chip. `./build.sh check --no-cache` checks them all again.

| Theorem | Says |
|---|---|
| **The adder**, `ArmM.Laws.Arith` | |
| `sum-value`, `sum-exact` | The result is the sum modulo 2^32, and with the carry flag it is the whole sum. |
| `signed-sum`, `signed-overflow` | The overflow flag is set exactly when the sum of the signed values doesn't fit, and otherwise the result is that sum. |
| `difference`, `difference-carry` | Adding the complement and 1 subtracts, and the carry then says that nothing was borrowed. |
| **Registers**, `ArmM.Laws.Registers` | |
| `get-set`, `get-set_other` | A register gives back what was written, with SP's two lowest bits cleared, and a write changes no other register. |
| **Memory**, `ArmM.Laws.Store` | |
| `read-write` | An aligned read gives back what a write of the same size stored there. |
| `read-write_other` | A write changes nothing in any other word. |
| **Memory as weak as Arm allows**, `ArmM.Laws.Weak` | |
| `get-fold` | What the board's one memory holds at an address is what the writes to that address alone say; the writes elsewhere leave it as it was. |
| `below-order`, `by_stamp-all` | Keeping one address's writes keeps them all taken in by the same moment, and by a moment every write is in by, memory has taken in all of them. |
| `held-now` | A processor that looks at the present moment reads exactly what the board's one memory holds. It is the first step towards showing that the weak memory allows every run of the present board, which is not proved yet (`SCOPE.md`). |
| `newest_by-written`, `held-written`, `reads-written` | A write is the newest one at its address from its own moment on, so the processor that made it reads that value back whatever luck does. |
| `reads-not_back` | A read never takes a view back: what a processor has seen at an address it has seen for good, which is the coherence the manual asks for at one address. |
| `barrier-position`, `barrier-looks_at` | After a barrier, a read at any address looks at a moment no earlier than everything that processor had observed anywhere before it. |
| `carried-written`, `acquire-position` | A store-release carries everything its processor had observed, and a load-acquire that reads a write takes what it carries into its own frontier, which holds at every address. |
| `message_passing` | The MP litmus test, as far as memory alone settles it: a processor that takes a store-release with a load-acquire cannot then miss, at any address, a write the releasing processor made before the release. |
| `above-order`, `by_stamp-none`, `held-above` | By a moment that every write came in after, memory has taken in none of them, so an address then holds what it held at the start. The other side of `held-now`: a processor that has observed nothing really may see nothing. |
| `newest_by-written_other`, `held-written_other` | A write at one address leaves the coherence order of every other address as it was. |
| `depends-not_early` | An access whose address came from a read never looks at a moment before that read did. That is the whole of what an address dependency orders (DDI 0553, B7.2). |
| `depends-frontier`, `depends-position_other` | And it reaches that one access and no further: a plain dependent read leaves its processor's position at every other address exactly as free as it was, so an address dependency is not a barrier. |
| `message_passing_by_address` | MP carried by an address dependency instead of a barrier pair: one processor writes a word and then publishes a pointer to it, another reads the pointer and reads through it, every access is plain, and the dependency alone is what makes the second read see the word. |
| `message_passing-no_order` | The same two writes go wrong for a reader with no barrier and no dependency: its position at the word has not moved, so it may look at moment zero and find what the word held at the start. MP without ordering fails, exactly as the architecture allows it to. |
| `store_buffering` | SB: a processor that has written one address may still read another at what it held at the start, whatever the other processor has written in the meantime, because its own store moved its position at that one address alone. The relaxed outcome is *permitted*, which is the claim that matters -- forbidding it would promise more than Arm does. LB has no companion, and cannot have one: this memory bounds every read by the present moment and serves each program in order, so LB's outcome is unreachable though Arm permits it. That is the model being *stricter* than the architecture -- the one gap here that runs the wrong way. `SCOPE.md` under *Memory order* and the comment beside SB say what it costs to close. |
| `settled-writes_part` | A store at the present moment leaves the settled memory exactly as the board's own write would leave its tree. |
| `reads_part-writes_part`, `reads_part-now` | The same two at the size the machine asks in: a processor reads back the bytes it stored, and a processor that looks at the present moment reads the bytes the board's one memory holds. |
| **The machine with the weak memory**, `ArmM.Laws.WeakBoard` | |
| `reads-writes` | A processor of `ArmM.World.WeakBoard` reads back the bytes it stored last, through the view its own store left behind, whatever luck does, provided the store performs nothing it had promised. |
| `reads-now`, `settled-writes` | At the machine: a processor whose view is at the present moment reads exactly what the board's one memory holds there, and a store of its leaves that memory exactly as the board's own write would leave its tree -- both of a store that performs nothing it had promised, which is the hypothesis the promise mechanism adds. Between them, the weak machine driven with every access at the present moment keeps the board's tree step for step; lifting that to whole runs is what the moves are now there for. |
| `reads_exclusive-reads`, `writes_exclusive-no_mark` | An exclusive load answers what a plain load would, since only the mark tells them apart; and an exclusive store whose mark does not fit stores nothing. |
| `move-keeps_memory`, `move-keeps_views` | Only a processor's own move reaches this memory: every other kind of move is the board's alone and leaves the memory, and every processor's view of it, exactly as they were. It is what will carry the simulation through the moves that are not accesses, and it is worth stating rather than assuming, since `Choice.transfer` is a device reaching memory and does *not* reach this one. |
| `promise-keeps_board`, `move-keeps_promises` | Promising a write touches the memory, the promising processor's view and the promise list, and nothing the board holds -- the processor has not executed the store, so its registers and exception state are untouched. And a move that is not a processor's own leaves the promise list alone: only a processor performing a store can take a promise out. |
| **Programs that make requests**, `ArmM.Laws.Logic` | |
| `after`, `weaken`, `unless_fault`, `unless_stuck`, `either` | Rules for showing that every request of a program fits a condition, and that its result does. |
| **Security**, `ArmM.Laws.Security` | |
| `check-outside`, `read-outside`, `write-outside` | A load or store on behalf of Non-secure code never goes out as a Secure access, whatever the SAU, the chip's attribution, the MPU and the answers of memory are. |
| **Debugging**, `ArmM.Laws.Watching` | |
| `considers`, `accesses`, `watches` | Watchpoints make no request but for a choice, so they never cause an access to memory. |
| **Several processors**, `ArmM.Laws.Isolation` | |
| `run-undisturbed`, `tick-undisturbed`, `event-undisturbed`, `lose-undisturbed` | A move of one processor leaves every other at the same point of its program, with the same registers, for any chip. They affect each other only through memory and devices, marks for exclusives, events and interrupts, and where one debugs another through a device. |
| **Settings**, `CortexM`, `RP2350.Chip` | |
| `m0-valid` to `m33-valid`, `arch-valid` | The settings of each named processor, and of the RP2350, are a combination that the architecture allows. |

## What isn't proved

- That the model says what Arm's manual says. The manual can't be read by a proof checker, so this rests on [reading both](CHECKED.md) and on the tests.
- That the JavaScript which the tests run says what the model says. `tests/agree.py` compares them on samples.
- Anything about a whole instruction or program. The rules in `ArmM.Laws.Logic` are a start for that.
