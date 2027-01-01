<!-- SPDX-License-Identifier: Apache-2.0 -->
# Reads satisfied late

A decision to be made before more is built on `ArmM.World.WeakBoard`. Written 1 January 2027, after
`store_buffering` went in and LB would not. It is a statement of a trade, not a recommendation.

## What the present design can and cannot express

- **Can:** any outcome where a read looks *early* -- at a moment before another processor's store.
  That is MP without ordering, and SB, both proved.
- **Can:** any outcome where a barrier, a store-release and load-acquire pair, or an address dependency
  puts moments back in order. That is MP twice over, proved.
- **Cannot:** any outcome where a read is satisfied *late* -- returning a value stored after the read
  was served. That is LB, and Arm permits it.

## Why, exactly

The model is a function. `move : Choice → Machine → Machine`, and what would otherwise be a choice is
supplied up front as `luck : ℕ`. A read's answer is therefore computed at the moment the read is
served, by `Weak.held` looking the address up among the writes already in memory. LB needs each of two
loads to return what the *other* processor stores later in the same run. No value of luck produces
that, because the write is not in the list yet. `from_moment`'s bound on how far a read may look
(`suc (m.now - from)`) and `go_on`'s strict program order are each a symptom; the cause is that the
answer is fixed when the access is served.

This is the unsound direction. A model stricter than the architecture will prove things about real
programs that are false -- and while no theorem here makes such a claim today (see *What stays true*),
nothing in the design stops the next one from doing so.

## What closing it would take

**Corrected on 1 January 2027, after the decision to do it and before any of it was built.** The
mechanism below is not the one the first draft of this document described, and the difference matters
enough to record both. The first draft said: guess the value a read returns, record the guess as a
promise, and count a run only if a later write justified the guess. That works, but it is the harder
of the two ways and it changes how every read behaves. What follows is simpler and touches reads not
at all.

Running a processor ahead of an unanswered load is impossible either way, as long as `Prog`'s
`ask q k` hands the continuation an `Answer q` it does not have. But the reordering LB needs can be
had from the *other* side. A processor does not need to read late; it needs its **write to land
early**.

1. A processor may promise a write: the write goes into memory now, stamped at the present moment, as
   though it had already been performed, and the promise is recorded in `WeakBoard.Machine`.
2. Other processors read it like any other write. Nothing about reading changes.
3. The promise comes out of the list when that processor actually performs that store, in its own program
   order, where it was always going to.
4. A run counts only if every store it promised was performed.

LB follows directly. Each processor promises its store, the other reads it, and each then performs the
store it promised. `Prog` does not change, reads do not change, and no value is ever guessed.

### The part the first draft missed: out of thin air

Performing them all is not enough, and this is the real cost rather than step 4. Consider: one processor
promises `x = 1`; the other reads `x`, sees 1 and writes `y = 1`; the first reads `y`, sees 1, and
writes `x = 1`, performing what it promised. Every promised store was performed, and the value 1 was invented. Arm
forbids that, so a model admitting it would permit an outcome the hardware does not have -- by the rule
stated under *What it buys*, the unsound direction, however permissive it looks.

Excluding it needs **certification**: a processor may promise a write only if, from the state it is in
when it promises, it could reach that store on its own -- no other processor moving, no further
promises. Here that is expressible, because a run is a list of choices: certification is that some list
of `Choice.run p` moves, from the machine with the promise taken back out, has `p` perform that store.
It is an existential over lists, so it is a proof obligation rather than anything computed.

So a run-level theorem carries **two** clauses rather than one: every promised store performed, and every
promise certified when it was made. That is more than the decision was taken on and is written here
plainly for that reason. It is not more *machinery* -- the promise list is the same list -- but it is a
second hypothesis on every theorem about runs, and certification is the harder of the two to show
in any particular proof.

### How much code

The four modules are a closed island: nothing in the library imports them.

| Module | Declarations |
|---|---|
| `ArmM.World.Weak` | 38 |
| `ArmM.World.WeakBoard` | 17 |
| `ArmM.Laws.Weak` | 32 |
| `ArmM.Laws.WeakBoard` | 7 |
| **in all** | **94** of the library's 1181 |

`ArmM.World.Board` would not change, and the reason is the duplication of `go_on` and `run_processor`
that `HANDOFF.md` records as a cost: because the weak machine has its own copies, the board and
everything downstream of it -- `instances/cortex-m`, the tests, the devices and lowering libraries --
are untouched by this. The duplication contains the blast radius. That was luck, not foresight.

### A correction to an earlier estimate

Commit `5d39ecf` says closing this is "bigger than the byte gap and the dependency gap together". That
sentence should not be relied on. The byte gap changes `Write` and `Weak.held`, which nearly every one
of the 32 laws in `ArmM.Laws.Weak` unfolds; the promise mechanism adds a field to a record, a branch to
`go_on` and a predicate, and leaves `held` alone. It may well be the smaller of the two. **The cost is
not known to better than an order of magnitude** and the earlier sentence was a guess written as though
it were a measurement.

What is genuinely unknown: whether the existing laws survive. The memory-level ones -- the dependency
laws, both message-passing results, `store_buffering` -- are about `Weak.Memory` and `Weak.View` and
never mention a run, so they should be untouched. "Should be" is a prediction. The machine-level ones
are few, and the simulation that would carry the new hypothesis is not written yet, which is the
cheapest moment to change the shape.

## What stays true either way

Every one of the 1181 declarations as they stand. Every memory-level law. The memory half of the
Board-into-Weak simulation (`reads-now`, `settled-writes`). The signed boot and its instrumentation,
which have nothing to do with this. Nothing here is being called into question; the choice is only
about what is built next.

## What it buys beyond LB

- LB is one of a family, not a curiosity: every test that needs a read satisfied late is out of reach,
  which includes the out-of-thin-air question -- the thing that makes address dependencies worth
  modelling at all. At present the dependency laws can show that a dependency *adds* order and cannot
  show what goes wrong without one.
- It is the difference between "as weak as Arm allows" being a claim and being a slogan. `SCOPE.md`
  now has to qualify it, and that qualification is permanent without this.

### The rule that decides which way a gap may err

**Permissive is only safe when the permitted outcome is one the hardware actually has.**

Most of this model's gaps are deliberately permissive: a memory that allows more than the chip does
costs proving power and keeps every proof true of the chip. That makes "let it vary" look like the
safe answer to any gap, and for the sub-word writes and the missing address dependencies it is. It is
not a general rule, and reading it as one is how a gap comes to err the wrong way.

A reply of *any value* asserts that the machine has an outcome for every value. Where the hardware
answers deterministically -- or faults -- that is a claim about outcomes the part does not have, and a
proof may then rest on one of them. The test to apply is not "does this permit more?" but "is each
thing it now permits something the chip can do?".

Coprocessor 5 is the worked example. A Non-secure access to it stops the model, and answering *any
value* looks like the faithful, permissive repair; the hardware takes a No-coprocessor UsageFault every
time, so `varies` would let someone prove such an access returns something. The mirror case is CPPWR,
where the cheap repair errs the other way: accepting the write and keeping the coprocessor's state
asserts the machine never loses it, when the architecture says it may. Two gaps, two cheap repairs,
unsound in opposite directions. The out-of-thin-air problem above is the same rule again, in the
largest instance: a promise mechanism without certification permits runs the hardware has not got.
- **The class of result it unlocks is the one a verification project wants.** While the model may be
  stricter than the architecture, no theorem of the form *the machine cannot do X* can be trusted of
  real hardware. Only *permits* results are safe, and those are the weaker half. This is the strongest
  argument for doing it and is stated here as an argument, not as a conclusion.

Against that: it buys nothing for items 1, 3, 4 or 5 of `HANDOFF.md`, and the present design is
sufficient for everything proved so far.

## The decision

**Taken on 1 January 2027: option 1, do it**, before the device views and the stepping, paying the
hypothesis on every run-level theorem from here on. What follows is the trade as it was put, kept
because the reasoning still applies and because two things have changed since: the mechanism is the
write-promising one above rather than the read-guessing one first written here, and certification
turned out to be a second hypothesis that the decision was not taken on. Both were found before any of
it was built, and both are recorded above rather than discovered later.

1. **Do it**, before the device views and the stepping, and pay the hypothesis on every run-level
   theorem from here on.
2. **Do not**, keep the narrowed claim that `SCOPE.md` and `HANDOFF.md` now carry, and accept that only
   *permits* results are available from this model.
3. **Defer**, and build the device views and the stepping on the present shape, knowing that some of
   that is rework if 1 is chosen later.

Until it is decided, the rule in `SCOPE.md` and `HANDOFF.md` stands either way: **do not add theorems
that assume the machine forbids a reordering.** That is what stops the problem growing while the
question is open, and it should stay whatever is decided.
