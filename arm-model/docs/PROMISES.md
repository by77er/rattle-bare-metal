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

One mechanism is known to work, and it is not the one this repository's own notes guessed at. Running a
processor ahead of an unanswered load is impossible as long as `Prog`'s `ask q k` hands the
continuation an `Answer q` it does not have. The way round that is to **guess**:

1. At an `ask` whose request is a read, answer it from a guessed value rather than from memory -- luck
   can supply the guess, so `Prog` itself does not change.
2. Record the guess in `WeakBoard.Machine` as an outstanding promise: address, value, who, when.
3. A later write discharges a promise if it justifies the value that was guessed.
4. A run counts only if every promise it made was discharged.

Step 4 is the cost, and it is permanent rather than one-off. The model stops being *every run is a run
of the machine* and becomes *a run is a run of the machine if its promises came good*. **Every
run-level theorem gains that as a hypothesis**, for good, in the same way that `Addressed` and `Below`
are carried through the memory laws now.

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
- **The class of result it unlocks is the one a verification project wants.** While the model may be
  stricter than the architecture, no theorem of the form *the machine cannot do X* can be trusted of
  real hardware. Only *permits* results are safe, and those are the weaker half. This is the strongest
  argument for doing it and is stated here as an argument, not as a conclusion.

Against that: it buys nothing for items 1, 3, 4 or 5 of `HANDOFF.md`, and the present design is
sufficient for everything proved so far.

## The decision

1. **Do it**, before the device views and the stepping, and pay the hypothesis on every run-level
   theorem from here on.
2. **Do not**, keep the narrowed claim that `SCOPE.md` and `HANDOFF.md` now carry, and accept that only
   *permits* results are available from this model.
3. **Defer**, and build the device views and the stepping on the present shape, knowing that some of
   that is rework if 1 is chosen later.

Until it is decided, the rule in `SCOPE.md` and `HANDOFF.md` stands either way: **do not add theorems
that assume the machine forbids a reordering.** That is what stops the problem growing while the
question is open, and it should stay whatever is decided.
