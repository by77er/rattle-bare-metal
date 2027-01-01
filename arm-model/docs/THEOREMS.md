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
