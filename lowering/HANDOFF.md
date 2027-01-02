# Handoff

For whoever continues `lowering` with nothing but this repository. Written on 1 January 2027, after `switch` landed. The [README](README.md) says what is proved and tested today, and [the design](docs/DESIGN.md) says why things are as they are. This says where the work stopped, what comes next, and how to go on.

## What the owner has decided

- MIR goes straight to Thumb. Nothing goes through WebAssembly.
- Nothing is left out, except the RISC-V cores. That means all of MIR that a bare chip can run, floats, interrupts and both Arm cores. Linux's own system calls have no meaning here.
- The most provable way first, and speed later.
- Rattle's `core` is used unchanged. Rattle's compiler gets a small patch, kept in this repository, that adds a 32-bit Cortex-M target.
- The licence is Apache-2.0. Libraries get semantic versions when they are ready, and the owner pushes the tags.
- Say plainly what is proved, what is tested and what is assumed. No real chip has run any of this.

Other work happens in the same repository at the same time, mostly in `arm-model`. Pull before each push, never force-push, and keep to `lowering/`.

## Where it stands

`main` checks whole, with no hole and no axiom: 66 modules in `thumb` and 13 in `rp2350`.

| | State |
|---|---|
| Functions, calls, blocks, loops, conditions, aborts | proved and tested on QEMU |
| `switch`, on an integer | proved and tested on QEMU |
| Integers of up to 64 bits: adding, subtracting, multiplying, bitwise, shifts, minimum, maximum, comparing, `neg`, `not`, `abs`; division up to 32 bits; casts between integers and from `bool` | proved and tested on QEMU |
| Places: `deref`, `field_of`, `element_of`, `further`, `unaligned` | proved; all but `field_of` tested on QEMU |
| `extract`, a field of a struct, enum or array that a local holds | proved; not in the generator of `tests/qemu.py`, which has no type definitions yet |
| `construct`, making a struct, an array or an enum's variant whose fields are all numbers, tagged or not | proved; not in the generator of `tests/qemu.py` either |
| `variant_of`, which variant a value holds, where its shape has no tags, or has tags and no untagged variant | proved; not in the generator either |
| `variant_at`, the same through a pointer, where the shape has no tags and no tag bytes | proved; not in the generator either |
| Device registers, a whole chip with devices that act, startup and an image for the RP2350 | proved, and run on the chip model |

**How `extract` is done.** A local already holds the bytes of its layout, so the field is a copy of `field.layout.size` bytes from `home.offset + field.offset`. `Layouts.field_held` is what the compiler looks the field up with: from `shape_of` it gives the `Field` itself, with its offset and layout, and from `variants_of` the field's type. `Straight.compute` guards the copy with `same_type home.type` of that type, and with `not (is_read o target)` so that the source and the destination are different locals. `Transfers.assigns_extract` reads the source's `HasValue` out of `Matches`, hands it to `Layouts.extracted`, and copies by `Copies.copying`, as `Putting.from_bytes` does for a whole value. `Matching.field_steady` is the new `Steady`, for part of a home. MIR faults on the wrong variant, on a value that is no aggregate and on an index past the fields, so the proof need only say what the code does where MIR does not fault.

**How `construct` is done.** Only where nothing has to be copied: a struct, an array, a vector or any variant of an enum, every field of which has a type that is a number. `Straight.fields_code` puts each field with `Putting.put`, into `home.offset + field.offset`, and a variant with a tag of its own has `Marking.mark` write the tag over them afterwards, which is what `with_tag` does to the encoding. The reason for the restriction is the `nans` of `HasValue`: the whole value carries one, `encode_fields` hands each field `nans / 256 ^ field.offset`, and a field that was copied can only be shown under the `nans` its source holds, while a number that `put_number` wrote can be shown under any. `Putting.WritesBytes` is `PutsValue` with that kept — it says which bytes the command wrote, not only that the value is there — and `as_value` forgets it again, so `put_wide` and `put_right` are unchanged for everything else. `Filling.fills` walks the fields, each write leaving the others' bytes alone by `GoodVariant.apart`, with `spare` for the bytes that no field covers. `Transfers.assigns_construct` turns what it leaves behind into the whole value's `HasValue`, through `Layouts.aggregate_is` and the new `aggregate_size`.

**How `variant_of` is done.** Where `shape.tags` is empty, `tag_of_variant` is `none` for every variant, so `with_tag` is `only_if (is_number variant shape.untagged)`, and a value that the home encodes at all *must* hold the untagged variant. The number is then known when the code is made, so `Straight.compute` emits a plain `put_number` of `Reading.constant_wide`, with no tag read at all, and `Transfers.variant_chosen` is the step from the source's `HasValue` to `variant ≡ shape.untagged`. That covers every struct, array, vector and single-variant enum. A shape with tags is now done too, where it names no untagged variant: see `Tagging` and item 1 below.

**How `variant_at` is done.** The same constant, where besides having no tags the shape's tag has no bytes either. MIR still reads memory — `performs (on_memory (load (offset_by pointer shape.tag.start) shape.tag.size …))` — so the proof still has to step over that load, by `Blocks.loads` and `Reaches.remembers`, exactly as `assigns_load` does; the code itself reads nothing, since a load of no bytes tells it nothing. `read_digits 0` is `some 0` and `index_of_tag n 0 [] shape.untagged` is `shape.untagged` whatever `n` is, so the variant follows from the shape alone. Where MIR's load is undefined (a pointer it may not read), `Agrees` lets the code do as it likes, which is the `misuses` branch.

**How a `switch` is done.** `Switching.key_test` is a term that is 1 if the number is one of an arm's keys, and `keys_right` proves it. `Compile.arms_code` makes one `tested` piece for each arm, with the rest of the arms as its other side, so the last arm's body is what the tests fall through to. In `Pieces`, the old `test_right` became three things: `test_right`, for any term that decides, by `Tests`; `condition_right`, for a `cond`; and `arm_right`, for one arm of a switch, with `otherwise_right` for the last one. `Correct.arms_right` puts them together, over `Arms`. Only an integer can be switched on, since `as_bits` gives nothing for a `bool` or a pointer: MIR itself faults there, so `statement_code` gives `none`. `Numbers.int_few` is the small lemma that an integer's bits lie within its type's bytes.

## What comes next, in order

1. **What is left of structs, enums and arrays as values.** `extract` is done. `construct` is done for any variant whose fields are all numbers, tagged or not. `variant_of` is done where the shape has no tags, and where it has tags but names no untagged variant. `variant_at` is done where the shape has no tags and no tag bytes. What is left of the tag is reading one **through a pointer**, and reading one out of a shape that names an untagged variant; what is left besides the tag is a field that is not a number.
   - **Writing a tag is done, and it needed no new `Command`.** `thumb/src/Marking.antt` is `Copies` without a source: `mark size n to` writes the bytes of a number it knows, words while four bytes are left and then the bytes that remain. A tag of any width is a run of ordinary stores, so nothing in `Commands` changed; this list used to say a store of any byte width was wanted, and that was reading a single store for the whole of what commands can do. `Marked` is the invariant — the bytes written so far hold the number's own, nothing outside the whole is touched, every byte is still a byte — and `marking` is the proof, by the same induction as `Copies.copying`.
   - **`Straight.compute`'s `construct` clause** now emits `body ⨾ mark shape.tag.size n (λ i. at_home home (shape.tag.start + i))` for a variant whose `tag_of_variant` is `some n`, which is exactly what `with_tag` does to the encoding: the fields first, the tag over them. `Transfers.puts_whole_tagged` proves it, and `tag_place` is where the two halves meet — a byte of the home either lies in the tag, where `Marked.same` gives it, or outside, where the tag write left what the fields wrote and `Filled.shows` gives it.
   - The cost is a store per word and then per byte, which for a 1-byte tag is one `movs` and one `strb`. A single `put_number` would be shorter for a tag of 1, 2 or 4 bytes; that is a code-size improvement with the proof shape already written, not a correctness matter.
   - **Reading a tag is done and wired**, for a shape that names no untagged variant. `Straight.compute`'s `variant_of` clause emits, where `shape.tags` is not empty and `shape.untagged` is `none`, a `put_number` of `Tagging.tag_variant` over `Wides.fetch` of the tag's own bytes in the source home, and `Transfers.assigns_variant_of`'s `by_held` proves it. The span comes from `Numbers.span_of shape.tag.size`, so a tag of 1, 2, 4 or 8 bytes; any other width is refused.
   - **`Tagging.tag_variant span a index start tags`** is the term: the untagged index plus, for each tag, whether the number is that tag times the step from the untagged index to this one — `one_tag`, built on `Switching.one_key`, which already handles a tag too large for the span. The step is taken the long way round, since a number has no sign: `index + (2 ^ 32 - start % 2 ^ 32)`, added modulo `2 ^ 32`. Nested to the left, the whole term is `Good … 5` whatever the tag count. `tags_right` is the proof: the term's `Good`, the variant that `index_of_tag` names, and that the term is that variant.
   - **What makes it right is that `index_of_tag` takes the first tag that matches while the term adds up all of them.** `Layouts.shape_tags_differ` is what reconciles them: `RattleLanguage.Layout.arrange` wraps every shape in `only_if (tags_differ shape.tags && …)`, so a shape the compiler has at all has tags that differ. `Tagging.as_otherwise` is the other half: where a tag does match, what `index_of_tag` would fall back on is never reached, so the code may name 0 in place of `shape.untagged`.
   - **`Layouts.tag_shown` is the bridge from the value to its bytes**: memory that shows an aggregate shows the tag's own bytes, and `is_recognized` gives both that the tag fits its bytes and that `variant_of_tag` sends it back to the variant. A shape that names *no* untagged variant has a tag for every variant it can hold, since `with_tag` writes none only for the untagged one, and then `only_if (is_number variant shape.untagged)` refuses the encoding outright.
   - **A shape that names an untagged variant is refused, and that is the line to hold.** There the tag bytes are some field's own, and what says they are not a tag is the *niche*: Rattle proves it, in `variant_round_trip`'s `none` branch, but only from `Avoids`, which wants byte-level agreement with provenance between the reader's bytes and the encoding. The compiler proof has `Shown`, which relates ℕ-valued memory to the encoding's bytes and drops exactly that. Widening this wants a niche argument the proof does not have, not a bigger term.
   - **The temporaries are a size win here, not a feasibility one**, and the code does without them: `depth (load _ address) ≡ depth address`, so a load of a frame offset is depth 1, and a fetch from the source home is as shallow as a word for temporaries would be. What re-emitting costs is bytes — the tag's load appears in every summand. For `variant_at`, where the address is a pointer term that can be deep, it would cost depth as well, which is where `Spares` earns its place.
   - A field of a `construct` that is not a number still needs the digit construction for `nans`, which is its own piece of work and nothing to do with tags.
   - What `construct` still refuses is a field that is not a number. Such a field has to be copied, and a copy shows only the bytes its source holds, so the whole value's `nans` would have to be built out of the fields' — the digit construction below.
   - `Addressing.field_found` gives a field's offset and type; `Layouts.field_held` gives the `Field` with it.
   - **`thumb/src/Layouts.antt` holds everything that is known about a field's bytes.** `deeper` and `as_deep` prove that `layout_within` gives the same layout at any greater depth, and `field_laid_out` is the step from a field's layout in a shape to `layout_of` of the field's type — which was needed because `shape_of` lays the fields out one level less deep than `layout_of`. `laid_by_shape` and `field_laid` carry that through a shape, variant by variant, over arrays, vectors and instances alike. `aggregate_is` says that whatever `layout_of` gives a type that has a shape encodes an aggregate exactly as `aggregate_layout` of that shape does, however `restricted` or a hidden niche narrows it afterwards. `field_bytes` pulls one field's bytes out of `encode_fields`, where the fields lie apart. `field_value` puts those together, and `extracted` is the one entry point the compiler's proof uses: from `HasValue` of a whole aggregate at `at` it gives `HasValue` of the field at `at + field.offset` with the field's own layout, the proof that that layout is the layout of the field's type, and that the field's bytes lie within the whole's. Its `by_tag` is the part that says the tag is never written over a field.
   - Rattle has most of the rest proved, in `rattle/logic/semantics/language/src/Proofs`: `Layout.shape_is_good` and `GoodShape` (fields lie apart, inside, and clear of the tag), `EveryLayout.arranged`, and `Copying.ignores_nans`.
   - `HasValue` in `Homes` has one number, `nans`, that picks the bits of every NaN. After `construct`, each field has its own. Build the whole's number from the fields' digits. `ignores_nans` says only that a layout ignores the number altogether for a value with no NaN in it, which is why `construct` takes numbers for now.
   - `construct` must not read a field from the home it writes; `fields_code` refuses that, by `not (is_read o target)` on every source. Use a temporary once there are some.
   - To test fields, the context in `tests/qemu.py` needs type definitions.
2. **A counted loop, whose run is proved and which nothing compiles to yet.** `thumb/src/Rounds.antt` holds it. Temporaries came first: every frame keeps four words between the word it returns through and its homes, `spare_at n` is the same offset in every frame, and `Spares.spares_term` gives back `Matches` for the bytes after a write together with `reads`, that `kept_in n` is then the term that was written. `Rounds` is the first thing to use them.
   - **It needs no new `Op` and no new `Command`.** A first reading of this list called for a `Command` constructor `repeat` with its counter in R8 or R10. Neither part is right. `code_of : Command → List Op` is given no address and emits straight-line code only, while `Op.jump` is *absolute* (`Pieces` writes `jump at`, `jump (middle + other.size)`, `jump labels.finish`), so a loop cannot be a command at all — giving `code_of` the program counter would reach `Pieces`, `Compile` and `Correct`. And the counter does not want a register: a word for temporaries holds it, so `Rounds.down n` is the ordinary command `keep n (binary subtract (kept_in n) (number 1))`, and `Rounds.left_in n` the ordinary term `binary is_below (number 0) (kept_in n)`.
   - **The op layout.** `Rounds.loop_ops n body at out`, leaving at `out`: `code t0 (left_in n) ++ test_to out ++ code_of body ++ code_of (down n) ++ [ jump at ]`. `Branching.test_to other` is `[ compare_byte t0 0, skip Cond.ne, jump other ]` and jumps when the register is **zero**; `Branching.tests` asks for `(val x t0).val ≡ cond c 1 0` and gives back `Jumped … (cond c (x.pc.val + 8) other)`, so the register has to hold a 1 or a 0 and nothing else — the count itself will not do. `left_in n` is 1 while there is a round left, which falls through into the body, and 0 at the end, which jumps to `out`. `Rounds.loop_sized` is the size, which depends neither on `at` nor on `out`, so `Piece.sized` will go through; it needs `Walking.bytes_joined` four times over, since `all_bytes` computes no further than `code_of body`.
   - **The induction is `Rounds.turning`,** by how many rounds are left. `Rounds.rounds base n body k bytes` is memory after `k` of them. `exits` is the last pass, where the count is nothing and the test jumps out; `one_round` is one round, ending back at `at`; `turning` puts them together. The weight is where this list said it would be: `Rounds.Turning` is the record that carries the invariant, and the caller's own half of it is a predicate `Good : (ℕ → ℕ) → Type 0` of its choosing, with four things asked of it — that it gives `Loaded` and `CanRun` of the body, that the body leaves the count's four bytes alone (`keeps`), and that it holds again of the bytes after a round (`again`). `Roomy`, and the two facts that the count's address is in RAM and needs no wrapping round, do not depend on memory and so are said once. The two address facts are exactly `Spares.spare_within` and `spare_address`, which is why `Rounds` needs no `Setting` of its own.
   - **Two small things were added to shared modules for it.** `Walking.onward` is `in_turn` where the second piece may end anywhere, a jump of its own included — which a loop needs, since every level of it ends at `out` and not at `pc + all_bytes`. `Branching.as_leads` turns a `Jumped` into the `Leads` that everything else is written in.
   - **What is left is the piece and the first use.** Nothing compiles to a loop yet, and nothing has had to prove a `Good` of its own, so the shape of `Turning` has not been tried against a real body. Take `copy_bytes` with a length that is not known when the code is made as the first: its `Good` is "the destination's bytes still lie in RAM and the count is at most what is left to copy", and what it has to show is that `Copies.copy` keeps the count word, which `Spares.spare_below` and `Blocks.untouched` already nearly give. The piece itself is a `Piece` whose `ops at labels` is `loop_ops n body at (at + loop_bytes n body)`, and whose proof in `Pieces` is `turning` with the count the statement asks for.
   - **Most of this list does not wait on it.** `Copies.copies` takes its count as a `ℕ` in the command and unrolls, and so can anything of a fixed width: counting bits, `bit_deposit`, `bit_extract`, carryless products, 128-bit integers, 64-bit division. Those wait on the temporaries, which are in, and on their own arithmetic — not on the loop. Only `copy_bytes`, `fill_bytes` and `compare_bytes` with a length that is not known when the code is made genuinely need a count the code does not know.
   - The four words cost every frame 16 bytes, whether or not its code uses one. Making `spares` a number per function, laid out like the homes, would pay that only where it is earned; `Matching.spares` is the single place that decides it. Not worth paying for before something uses a spare word.

   With the loop and the temporaries come:
   - saturating operators and casts, `overflowing_*`, `widening_mul`, funnel shifts
   - rotations of 64 bits. **A rotation of 32 bits needs neither**, which this list had wrong: `binary or (binary shift_right x k') (binary shift_left x (binary subtract (number 32) k'))` with `k' = binary and k (number 31)` has depth 5 against a budget of 7, and `shift_left` by 32 is already 0, so the turn by nothing comes out right with no further masking. What it does need is the bit-level step from Rattle's `rotated_right`, which is `from_places λ place. bit_at bits ((place + amount) % width)`, to a pair of shifts. The halves of a 64-bit one have to branch on whether the amount reaches 32, and those do go deep
   - counting bits. CLZ, RBIT and REV are ready as terms (`zeros`, `mirrored`, `swapped`), but nothing relates them to Rattle's `count_bits`, `bits_reversed` and `bytes_swapped` yet
   - 64-bit division, `bit_deposit`, `bit_extract`, carryless products, and 128-bit integers
   - `copy_bytes`, `fill_bytes` and `compare_bytes`
   - `f64` in software
3. **The small rvalues:** `size_of`, `align_of`, `const_value`, `is_same`, `address_of` (the high word is missing for 64-bit pointers), `transmute`, `select`, `offset`, `distance`, and the address intrinsics.
4. **Memory that MIR makes:** `with_storage` on the stack, statics with their first values in flash, and thread locals.
5. **Calls through pointers and tables:** `function_pointer`, `indirect`, `method`, `table_pointer`, `read_constant`, `with_witness`. `never_late` in `Correct` rules out tables that are made while the program runs, and has to go or be extended.
6. **Vectors,** lane by lane.
7. **Whole programs:** carry the claim of Rattle's verdict, `IsVerified`, to the chip. Prove `Beacon` never at fault, which its theorem still asks for.
8. **Floats:** `f32` by the processor's FPU, which the Arm model has. Startup has to turn it on. `f64` by routines, or by the RP2350's coprocessor, which the Arm model has a test for (`arm-model/tests/dcp.py`).
9. **Interrupts:** what a handler may touch, and that the code it interrupts can't tell. SP is unused by compiled code for this reason.
10. **Both cores and atomics:** first as a load and a store on one core without interrupts, then LDREX and STREX or hardware locks. Threads only if the design gives them a meaning on a bare chip.
11. **The clock:** `clk_sys` from the PLL, in `rp2350/src/Setup.antt`. And registers that only take writes, such as those that set GPIO bits: `platform` has one list for reads and writes, so that needs a change there.
12. **The patch to Rattle's compiler.** [The design](docs/DESIGN.md#the-width-of-a-pointer) names the places. Begin with `BuildTarget` in `rattle/compiler/resolve/src/collect/options.rt`.
13. **A version and a changelog entry** for `lowering`, by the rules in the top [README](../README.md), whose table still says "later" for `lowering`. Then faster code.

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
| Control flow and calls | `Branching`, `Rounds`, `Pieces`, `Calling`, `Compile` | `Right`: a piece of code does what a MIR tree does, wherever it lies and whatever follows |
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

`qemu.py` ends by printing which kinds of statement its programs held, so that a claim in the table
above that something is under test can be read off a run instead of taken on trust. A construct that
is only proved will not be in that list.



For work on one library, in `thumb` or `rp2350`:

```sh
../tools/one.sh src/Further.antt src/Operands.antt   # errors and holes only, and stops at the first
antt fmt src/Further.antt
../tools/unused.py                                   # removes imports that nothing uses
```

Run `unused.py` **in the library's folder**, never in `lowering`: it looks at `src/*.antt` relative to
where it is run, and from `lowering` that matches nothing. It used to print nothing and exit 0 there,
which reads exactly like a clean run; it now stops with a message instead. Don't run `antt fmt` over a
file you have not changed — the sources here are not in its layout, and it rewrites about half the
lines of a large one.

## Pitfalls

- **Recheck `rp2350` after every pull.** Other work adds devices to the chip's model, and `Happenings`, `Board` and `Preparing` speak of all of them. Don't write a list of cases over `Resets.Name`, since it grows.
- **AnTT trusts its cache.** Only `--no-cache` is a verdict.
- A hole is `?`, and AnTT prints its goal. Write the whole proof with holes first. A file in `src` has to be named in `src/Lib.antt`.
- Tuples are flat: of `(a, b, c)` the parts are `.0`, `.1` and `.2`. A type `A × (B × C)` with its own brackets is another type, and `antt fmt` may take such brackets away.
- `where` can't hold `unfolding` or `abbrev`, and can't call the function it belongs to, nor any other function of its `mutual` block. Make that call in the clause's own right-hand side and pass it in, as the `switch` case of `Correct.statement_right` passes `arms_right`. A definition that others compute with has to be `abbrev`.
- To use what a test came to, pass it on with its equation: `by_test (ltb a b) refl`.
- Implicit arguments that `omega` or a path should decide have to be written out, such as `{bytes = bytes}`. Most of the errors "was not determined" are this.
- `omega` wants numbers, so make the cases of a type or a span first. With `omega only (…)` it reads nothing else, which helps when it finds too much. It treats a product of two unknowns as one unknown.
- To rewrite deep in a term, write the path: `λ j. f (is j)`.
- A `_` for the continuation of a `bind` that a `where` block reads is not decided by what the clause is for. Give the continuation a name of its own, as an `abbrev` beside the module, the way `Transfers.extracting` spells out what MIR makes of the value it reads for an `extract`.
- A name in a pattern that is a constructor's, or near one, is read as a constructor, not as a binder: `values` beside `no_values` is a warning, and `no` is an error that says a match on constructors stands where a variable belongs. Take another name.
- `[]` in a pattern needs `from std.List use []`. Without it, it is read as a variable, and two of them in one left-hand side are "bound twice"; where the case it catches has such a constructor, AnTT says to write `std.List.[]`.
- `std.Nat.suc_inj` is for the unary `Nat`. For `ℕ`, `omega` does it: from `suc z ≡ suc x` it gives `z ≡ x`.
- Keep terms nested to the left. The right side of a binary term takes one register more than it has itself.
- The right amount of a shift is taken modulo 256, as the processor does, and not modulo 32.
- A constant as a key or an operand may be larger than its type's bytes. `Switching.one_key` shows what to do.
- Registers in `tests/qemu.py` are ordinary memory, so it says nothing of the order or number of accesses.
- Arm's manual and the RP2350's datasheet are public, but their text must not be copied into the repository.
