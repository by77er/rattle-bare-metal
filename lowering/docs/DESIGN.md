# From Rattle to Thumb, with a proof

How a verified Rattle program becomes code for a Cortex-M processor, and what is proved of that code. The state of the work is in the [README](../README.md).

## The route

```
Rattle → MIR → commands → Thumb → bytes in flash
         └──── proved here ────┘
```

MIR is the language that Rattle's compiler lowers to and that its proofs are about. The lowering takes it straight to Thumb, in two parts that share one small language.

1. **Statements to commands.** A command computes with 32-bit words, and means a function of memory's bytes. This part knows MIR's types, layouts and memory, and no instruction.
2. **Commands to Thumb.** One proof against [`arm-model`](../../arm-model) covers every command. This part knows registers, encodings and the processor, and nothing of MIR.

Control flow, which is structured in MIR, is compiled directly: a block's end or a loop's start is an address, and an `exit` is a jump to it.

The split follows Rattle's own [bootstrap backend](https://github.com/anthropics/rattle/blob/main/bootstrap/BACKEND.md), which compiles whole programs to x86-64 this way with a proof. Its text can't be reused here: it is written for 64-bit words and for the target `x86_64`, down to the memory relation.

## The theorem

For the first call of a MIR program, a processor of the Arm model at the start of that function's code, and memory that holds its arguments and what MIR's memory holds:

> 1. **Safe.** For every number `n`, either the processor makes `n` steps without going wrong, or its run gets to an end that MIR can get to as well: returned with MIR's value, or at the place for MIR's kind of abort. When it has returned, memory holds what MIR's memory holds. At every step and at an end, the device accesses made so far are the first ones of a run that MIR has, in order.
> 2. **Ends with MIR.** If the processor's run gets to no end, MIR has a run that never ends.
>
> Or else MIR itself can fault, which a verified program can't.

- **The processor is the whole model,** `ArmM.Step.step`. It fetches halfwords from memory, decodes them and checks every access. The statement mentions no abstract assembly language.
- **It never faults and never does what the architecture leaves open.** Both would end the model's run, and the theorem says that the run goes on.
- **Nothing else has to stand still.** Between two steps the rest of the processor's state may change, as it does when a device asks for an interrupt. And between any two requests of the processor, devices may move by themselves. So the theorem carries over to a whole chip, for every order of its moves. One processor runs the code there, no interrupt is enabled, and the other processor is off.
- **Endless programs are covered.** Most firmware never returns. Then the first part holds for every `n`, so the processor goes on for ever without going wrong, and what it has touched is at every point the start of what MIR may touch.
- **Termination is kept.** The second part is what Rattle's own compiler proves for x86-64, for one thread: an endless run of the code is an endless run of the MIR. The proof goes from one start of a loop or a function to the next. Between the two, the processor makes a step or more and MIR passes a node or more, so neither can go on for ever without the other.
- **Running out of room is an abort.** MIR lets any call fail for lack of room, with `stack_overflow`, because it doesn't say how big a frame is. The code does that exactly when the next frame doesn't fit.
- **The direction is the right one.** What the processor does, MIR can do. So what was proved of the MIR holds of the chip, as far as the model is right.

## What can be observed

A Linux process is observed by its system calls and its exit status. A bare chip has neither. What counts here is:

1. the list of accesses to device registers, each with its address, width and value, in order;
2. how the program ends, if it does: returned or aborted, and how.

Registers, memory and time don't count. A device may answer a read with anything, and its answer may depend on all that was touched before. [`platform`](../../platform) gives Rattle the same accesses as calls of its platform, and here each becomes one load or store of that width. The target has to say that it has system calls (`has_system_calls`), because Rattle's type checker refuses such a call otherwise, and so does this compiler. Two premises tie the chip to the platform: a register that the platform has is a device's, aligned and apart from RAM, and an answer that the device gives is one that the platform allows.

## The width of a pointer

Rattle's semantics take the target as a parameter: layouts, `usize`, memory and the bounds on addresses follow its pointer size. So does the lowering. It takes any little-endian target with 32- or 64-bit pointers, and the theorem is about that target's MIR.

| Programs verified for | Work with this lowering | Cost |
|---|---|---|
| `x86_64-linux`, the only target that Rattle's compiler has today | yes, if they use nothing of Linux | `usize` and pointers take 8 bytes, and arithmetic on `usize` takes two instructions or more |
| a 32-bit target | yes, once Rattle's compiler has one | none |

Either way an address that exists is below 2^32, because the blocks of MIR's memory lie in the chip's RAM. That is a premise of the theorem, which startup code has to meet.

**What Rattle needs for a 32-bit target.** Read from its source at commit `3237c1496`, and not built:

- **The compiler** knows one target. Its name is in `compiler/resolve`, what `cfg` answers in `compiler/syntax/expand`, the limits on a type's size in `compiler/limits`, and the target, the system calls and the loader of the final statement (`IsVerified`) in the prover. These are small changes, and a patch for them would live in this repository.
- **`core` can stay as it is.** Its crate has no `#![targets]` line, so its goals already hold for a 32-bit `usize`. The exceptions are functions that ask for the host fact `Has64BitPointers`: the 64-bit atomics, and those with a `usize` or `isize` constant that needs 64 bits. A program links only the items of the standard library that its own crates reach, so they cost nothing until something uses them.

**64-bit atomics.** `core` offers `AtomicU64` and `AtomicI64` and doesn't use them itself. On a 32-bit target `max_atomic_size` is 4, so Rattle's type checker refuses them there, as Rust has none for these chips. For a program with 64-bit pointers they can't be refused, since every `AtomicUsize` is one. While one core runs with interrupts off, two loads or two stores are one step to everything that can look. With interrupts they need a short masked section, and with the second core a hardware lock. Each of these is a later step with its own proof.

## The code

| Thing | Where it lives |
|---|---|
| A local | in the frame, as the bytes of its type's layout, at a fixed offset from R11 |
| A frame | the return address, then four words for temporaries, then the result, the arguments and the other locals |
| The room for frames | grows upwards, and R9 holds its end |
| MIR's memory | where MIR says: a block has the same addresses on the chip |
| Scratch | R0 to R7, never across two statements |
| SP | not used by compiled code, so it stays ready for interrupts |
| An abort | a jump to one address for each kind |

- **A call:** the caller checks that the next frame ends below R9, writes the arguments into their homes in that frame, and the return address before them. It adds its own frame's size to R11 and jumps. The function leaves its result in its home and jumps back. The caller then takes R11 back and copies the result.
- **A `switch`:** one arm after another, each a test of the value against that arm's keys and the next arm as its other side, so the last arm's body is what the tests fall through to. A key that is too large for the operand's type is never it. Only an integer can be switched on: `as_bits` gives nothing for a `bool` or a pointer, so MIR itself faults there and the compiler gives no code.
- **Writing a tag:** a run of stores, not a new command. `Marking.mark size n to` writes the bytes of a number the code knows — words while four bytes are left, then the bytes that remain — so a tag of any width needs nothing new in `Commands`, which stores one, two or four bytes at a time. `construct` emits the fields and then the tag over them, which is what the encoding itself does.
- **Reading a tag:** a term, not a table. `Tagging.tag_variant` adds up, for each of the shape's tags, whether the tag bytes hold that number times the step from the untagged index to that variant's. Nested to the left it stays shallow, whatever the tag count, and it needs no word for temporaries: a load is as deep as the term it loads from, so a fetch from the source home is already depth 1. What it costs is bytes — the tag's load is re-emitted in every summand. At most one summand can fire, because `shape_of` refuses a shape whose tags repeat; `index_of_tag` takes the first match, and that is the same answer. A shape that names an untagged variant is refused, since there the tag bytes are a field's own and only the niche says so.
- **A counted loop:** not a command, since a command's code is given no address and `jump` is absolute. It is its own piece: the count in a word of the frame, a test that is 1 while a round is left, the body, one off the count, and a jump back. Its run is proved in `Rounds`, by how many rounds are left; nothing compiles to one yet.
- A frame is smaller than 16 MB, and the room for frames ends 32 MB or more below the top of the address space, so that no sum of addresses wraps round.
- Locals in memory make the slow part of the code. Keeping them in registers is a later pass, and doesn't change the theorem.
- No access is checked at run time. Verified MIR makes no wrong one, and the theorem says nothing where MIR faults.
- All code is Thumb for the Main Extension (Armv7-M, Armv8-M Mainline). Cortex-M0 and M23 lack some of the encodings.

## Order of work

The aim is all of MIR that a bare chip can run, on both Arm cores. Each step comes with its proof.

1. **Bodies without calls:** integers, `bool`s and pointers, loads and stores, conditions, blocks, loops, `exit`, `return` and aborts. Done.
2. **Device registers,** one load or store each, and the list of them in the theorem. Done.
3. **Functions:** calls, arguments, results, frames and the check for room, and generic functions by copies. Done.
4. **The chip's premises:** that the RP2350 with its memory map and devices meets what the theorem asks of a processor (`Ground`) and of its devices (`Host`). Done for its flash, SRAM and first registers.
5. **The rest of the values:** structs, enums and arrays, which are bytes too, the other operators, storage on the stack, statics and tables, calls through pointers and `dyn`, and 128-bit integers and vectors as routines. `switch` is done, and so is `extract`, which takes a field out of a value, and `construct`, which makes one out of numbers, `variant_of`, which says which variant a value holds, and `variant_at`, the same through a pointer. What is left of them is reading a tag through a pointer, reading one where the shape names an untagged variant, and a field that is not a number. Every frame now keeps four words for temporaries, since a term has six registers and no name for a part it needs twice; a counted loop is proved to run as it should, in `Rounds`, though nothing compiles to one yet.
6. **Whole programs:** the claim of Rattle's verdict, `IsVerified`, carried to the chip.
7. **A bootable image:** startup code, and the block that the RP2350's boot ROM looks for. Done for a first example, which runs on the modelled chip. Next to come is `clk_sys` from the PLL.
8. **Floats:** `f32` with the processor's own instructions. `f64` by routines, or by the RP2350's coprocessor once the Arm model has it.
9. **Interrupts:** what a handler may touch, and that the code it interrupts can't tell.
10. **Both cores:** atomics as loops of `LDREX` and `STREX` or with the chip's hardware locks, against the weaker memory order of two cores. Until then, an atomic operation on one core without interrupts is a load and a store.
11. **Threads,** if a second core or an interrupt can be given the meaning of one.
12. **Rattle's compiler:** a 32-bit Cortex-M target, as a patch in this repository.
13. **Faster code:** locals in registers, and frames without copies. It doesn't change the theorem.

Linux's own system calls and the RISC-V cores are not part of this.

## What it rests on

- The Arm model says what the processor does. What it was compared with is in [its README](../../arm-model/README.md).
- Rattle's semantics say what MIR means, and its compiler makes the MIR. They are Rattle's own trusted base.
- The proofs use the Arm model's definitions in a few modules (`Ground`, `Steps`, `Reaching`, `Effects`). If a rule of the model changes, only those follow.
