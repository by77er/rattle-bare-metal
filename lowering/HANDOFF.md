# Handoff

For whoever continues `lowering` with nothing but this repository. Written on 1 January 2027, after commit `a6ef677`. The [README](README.md) says what is proved and tested today, and [the design](docs/DESIGN.md) says why things are as they are. This says where the work stopped, what comes next, and how to go on.

## What the owner has decided

- MIR goes straight to Thumb. Nothing goes through WebAssembly.
- Nothing is left out, except the RISC-V cores. That means all of MIR that a bare chip can run, floats, interrupts and both Arm cores. Linux's own system calls have no meaning here.
- The most provable way first, and speed later.
- Rattle's `core` is used unchanged. Rattle's compiler gets a small patch, kept in this repository, that adds a 32-bit Cortex-M target.
- The licence is Apache-2.0. Libraries get semantic versions when they are ready, and the owner pushes the tags.
- Say plainly what is proved, what is tested and what is assumed. No real chip has run any of this.

Other work happens in the same repository at the same time, mostly in `arm-model`. Pull before each push, never force-push, and keep to `lowering/`.

## Where it stands

`main` checks whole, with no hole and no axiom: 59 modules in `thumb` and 13 in `rp2350`.

| | State |
|---|---|
| Functions, calls, blocks, loops, conditions, aborts | proved and tested on QEMU |
| Integers of up to 64 bits: adding, subtracting, multiplying, bitwise, shifts, minimum, maximum, comparing, `neg`, `not`, `abs`; division up to 32 bits; casts between integers and from `bool` | proved and tested on QEMU |
| Places: `deref`, `field_of`, `element_of`, `further`, `unaligned` | proved; all but `field_of` tested on QEMU |
| Device registers, a whole chip with devices that act, startup and an image for the RP2350 | proved, and run on the chip model |

**In progress, on the branch [`lowering-switch-wip`](https://github.com/by77er/rattle-bare-metal/tree/lowering-switch-wip):** `switch`. The branch does **not** check as a whole.

- `thumb/src/Switching.antt` is finished. `key_test` is a term that is 1 if the number is one of an arm's keys, and `keys_right` proves it.
- `thumb/src/Pieces.antt` is being changed. The old `test_right` became three things: `test_right` for any term that decides, by `Tests`; `condition_right` for a `cond`; and `arm_right` for one arm of a switch. Left there: a few names to import (`Term`, `value`, `value_number`, `Span`, `span_of`, `is_some`, `find`, `eqb`, `as_bits`), another name for `chosen`, which clashes with one from `Paths`, and three holes. Two of the holes are the case where MIR has no value and faults (see how the old `test_right` did it). The third is the case with a value, by `keys_right`.
- Then `Compile.antt`: a third function in the `mutual` block, `arms_code : Span → Wide → Arms → Option Piece`. An arm is `tested (code t0 (key_test span wide keys)) body rest`, and `otherwise` is its body.
- Then `Correct.antt`: `condition_right` in place of `test_right` for `cond`, and an `arms_right` in the `mutual` block. For the last arm, show that a switch whose value isn't there faults, and otherwise is its body.

## What comes next, in order

1. **Finish `switch`,** as above, and add it to the generator in `tests/qemu.py`.
2. **Structs, enums and arrays as values:** `extract`, `variant_of`, `variant_at` and `construct`. A local already has the bytes of its layout in the frame, so `extract` is a copy from `home + offset`, `variant_of` reads the tag and turns it into an index, and `construct` writes each field and then the tag.
   - `Addressing.field_found` gives a field's offset and type.
   - A field's layout in `shape_of` comes from `layout_within` at one level less than `layout_of`. So first prove that `layout_within` gives the same layout at any greater depth.
   - Rattle has most of the rest proved, in `rattle/logic/semantics/language/src/Proofs`: `Layout.shape_is_good` and `GoodShape` (fields lie apart, inside, and clear of the tag), `EveryLayout.arranged`, and `Copying.ignores_nans`.
   - `HasValue` in `Homes` has one number, `nans`, that picks the bits of every NaN. After `construct`, each field has its own. Build the whole's number from the fields' digits. `ignores_nans` says that a layout looks only at its own digits.
   - `construct` must not read a field from the home it writes. Refuse that first, and use a temporary once there are some.
   - A term for the variant from its tag: add up, for each tag, whether it is equal, times the difference of the indices. Nested to the left, this stays shallow.
   - To test fields, the context in `tests/qemu.py` needs type definitions.
3. **Temporaries and a counted loop in `Commands`.** Terms have at most 6 registers, and there is no name for a part that is used twice. Two additions open up most of what is left: a few words of each frame for temporaries, and a command `repeat`, which runs a command so many times with its counter in a register that terms don't use (R8 or R10). With them come:
   - rotations, saturating operators and casts, `overflowing_*`, `widening_mul`, funnel shifts
   - counting bits. CLZ, RBIT and REV are ready as terms (`zeros`, `mirrored`, `swapped`), but nothing relates them to Rattle's `count_bits`, `bits_reversed` and `bytes_swapped` yet
   - 64-bit division, `bit_deposit`, `bit_extract`, carryless products, and 128-bit integers
   - `copy_bytes`, `fill_bytes` and `compare_bytes`
   - `f64` in software
4. **The small rvalues:** `size_of`, `align_of`, `const_value`, `is_same`, `address_of` (the high word is missing for 64-bit pointers), `transmute`, `select`, `offset`, `distance`, and the address intrinsics.
5. **Memory that MIR makes:** `with_storage` on the stack, statics with their first values in flash, and thread locals.
6. **Calls through pointers and tables:** `function_pointer`, `indirect`, `method`, `table_pointer`, `read_constant`, `with_witness`. `never_late` in `Correct` rules out tables that are made while the program runs, and has to go or be extended.
7. **Vectors,** lane by lane.
8. **Whole programs:** carry the claim of Rattle's verdict, `IsVerified`, to the chip. Prove `Beacon` never at fault, which its theorem still asks for.
9. **Floats:** `f32` by the processor's FPU, which the Arm model has. Startup has to turn it on. `f64` by routines, or by the RP2350's coprocessor, which the Arm model has a test for (`arm-model/tests/dcp.py`).
10. **Interrupts:** what a handler may touch, and that the code it interrupts can't tell. SP is unused by compiled code for this reason.
11. **Both cores and atomics:** first as a load and a store on one core without interrupts, then LDREX and STREX or hardware locks. Threads only if the design gives them a meaning on a bare chip.
12. **The clock:** `clk_sys` from the PLL, in `rp2350/src/Setup.antt`. And registers that only take writes, such as those that set GPIO bits: `platform` has one list for reads and writes, so that needs a change there.
13. **The patch to Rattle's compiler.** [The design](docs/DESIGN.md#the-width-of-a-pointer) names the places. Begin with `BuildTarget` in `rattle/compiler/resolve/src/collect/options.rt`.
14. **A version and a changelog entry** for `lowering`, by the rules in the top [README](../README.md), whose table still says "later" for `lowering`. Then faster code.

## How the proof is organised

Read these in order, top to bottom:

| Step | Modules | What a proof there gives |
|---|---|---|
| One instruction | `Assembly`, `Effects`, `Ops`, `Steps` | what it is encoded as, that the model decodes it so, and what it does |
| A term in a register | `Terms`, `Computing`, `Evaluating` | `evaluates`: the code leaves `value t` in a register |
| A store | `Commands` | `runs`: the code changes memory as `after` says |
| Rattle's numbers | `Wides`, `Numbers`, `Arithmetic`, `Operators` and the modules beside them | `Delivers w v`: two words that hold the value `v` |
| A local or a place | `Homes`, `Matching`, `Reading`, `Putting`, `Addressing` | `HasValue`, `AtHand`, `Located`, `PutsValue` |
| A statement that only computes | `Straight`, `Transfers` | `Agrees`: MIR is at fault, or both do the same |
| Control flow and calls | `Branching`, `Pieces`, `Calling`, `Compile` | `Right`: a piece of code does what a MIR tree does, wherever it lies and whatever follows |
| The theorem | `Correct`, `Linking` | `safe` and `ends_with_it` |
| A whole chip | `Aboard`, `Chips`, `Arriving`, then `rp2350` | `on_chip`, `whole_story` |

What isn't compiled gives `none`, and then there is nothing to prove. So each addition is small, and `main` can stay whole.

**To add an operator on two integers:** write its term in `Further.further_operate`, and a clause of `further_right`. The proof ends in `gives_int`, which wants three things: the registers each word needs (`with_both`, at most 6), what the words come to modulo the type's size, and that these are the bits of MIR's result (`strictly` or `wrapped_round` say which result that is). Work on plain numbers first, where `omega` does nearly all of it, as `Dividing` and `Shifts` do. `Extending.extended_is` gives any integer as 64 bits, which is the easiest start. Operators on one value go into `Converting`, in the same way.

**To add an instruction:** a constructor and its encoding in `Assembly.Single`, its effect in `Effects.single_of`, a line in each list in `Ops`, and a `Binary` in `Terms` with its clause in `Computing.computes`.

**To add an rvalue that takes one operand:** a clause of `Straight.compute`, and `assigns_one`, which does all but the value. Then a clause of `by_rvalue` in `Transfers.straight_right`.

**To add a statement with its own control flow:** a piece in `Compile`, `Right` for it in `Pieces`, and a clause in the `mutual` block of `Correct`.

After each: a case in the generator of `tests/qemu.py`, in its own interpreter of MIR, and in its printer. Write the interpreter from Rattle's semantics and not from the compiler, since it is there to find mistakes in what the proof takes for granted.

## Setting it up

On x86-64 Linux, with rustup, a C compiler, git and Python 3:

```sh
git clone https://github.com/anthropics/rattle && git -C rattle checkout 3237c1496
(cd rattle/antt && cargo build --release --locked -p antt -p antt-core)   # about 15 minutes and 9 GB of memory
export PATH=$PWD/rattle/antt/target/release:$PATH ANTT_HOME=$PWD/rattle/antt

git clone https://github.com/by77er/rattle-bare-metal && cd rattle-bare-metal/lowering
./check.sh              # the first run also checks the libraries, and later ones take seconds
./check.sh --no-cache   # before every push
```

`antt` has to be on the `PATH` for the tests too. `check.sh` makes links in `../.deps`, so it has to run once before anything else.

The tests need clang, lld, `qemu-system-arm` and node (on Ubuntu, the packages `clang`, `lld`, `qemu-system-arm` and `nodejs`; node 22 was used so far):

```sh
tests/qemu.py 40 1      # programs and seed: a few seconds. Run several seeds, a few at a time
tests/rp2350.py 4 1     # the image on the chip model: under a minute
```

For work on one library, in `thumb` or `rp2350`:

```sh
../tools/one.sh src/Further.antt src/Operands.antt   # errors and holes only, and stops at the first
antt fmt src/Further.antt
../tools/unused.py                                   # removes imports that nothing uses
```

## Pitfalls

- **Recheck `rp2350` after every pull.** Other work adds devices to the chip's model, and `Happenings`, `Board` and `Preparing` speak of all of them. Don't write a list of cases over `Resets.Name`, since it grows.
- **AnTT trusts its cache.** Only `--no-cache` is a verdict.
- A hole is `?`, and AnTT prints its goal. Write the whole proof with holes first. A file in `src` has to be named in `src/Lib.antt`.
- Tuples are flat: of `(a, b, c)` the parts are `.0`, `.1` and `.2`. A type `A × (B × C)` with its own brackets is another type, and `antt fmt` may take such brackets away.
- `where` can't hold `unfolding` or `abbrev`, and can't call the function it belongs to. A definition that others compute with has to be `abbrev`.
- To use what a test came to, pass it on with its equation: `by_test (ltb a b) refl`.
- Implicit arguments that `omega` or a path should decide have to be written out, such as `{bytes = bytes}`. Most of the errors "was not determined" are this.
- `omega` wants numbers, so make the cases of a type or a span first. With `omega only (…)` it reads nothing else, which helps when it finds too much. It treats a product of two unknowns as one unknown.
- To rewrite deep in a term, write the path: `λ j. f (is j)`.
- Keep terms nested to the left. The right side of a binary term takes one register more than it has itself.
- The right amount of a shift is taken modulo 256, as the processor does, and not modulo 32.
- A constant as a key or an operand may be larger than its type's bytes. `Switching.one_key` shows what to do.
- Registers in `tests/qemu.py` are ordinary memory, so it says nothing of the order or number of accesses.
- Arm's manual and the RP2350's datasheet are public, but their text must not be copied into the repository.
