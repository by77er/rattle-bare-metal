# lowering

Compiling Rattle to Thumb, with a proof against [`arm-model`](../arm-model). **Work in progress: it compiles whole functions and their calls, for a part of the language, and makes an image that the RP2350 can start.**

It takes Rattle's MIR straight to Thumb, for targets with 32- or 64-bit pointers. [The design](docs/DESIGN.md) says what the theorem is, how the code looks, and what comes next. [The handoff](HANDOFF.md) is for whoever continues the work.

| Module of [`thumb`](thumb) | Holds | State |
|---|---|---|
| `World` | A processor alone with memory and devices, and the list of what it touches | proved |
| `Bytes` | Numbers in memory, and what a store leaves as it was | proved |
| `Ground` | What compiled code needs of the processor, and that it fetches its next instruction | proved |
| `Steps` | One step of the model, for any decoded instruction whose own effect is known | proved |
| `Known`, `Assembly` | The encodings that the compiler uses, and that the model decodes each to what is meant | proved |
| `Reaching`, `Effects` | What each of them does to registers, flags and memory, unaligned accesses included | proved |
| `Ops` | The instructions that the compiler emits as one type, and one step of the model for each where its code lies in memory | proved |
| `Walking` | Many steps, and one piece of code after another | proved |
| `Terms`, `Computing`, `Evaluating` | Terms over 32-bit words, and code that leaves a term's value in a register | proved |
| `Commands` | Writes to memory, one after another, and code that makes them and leaves everything else as it was | proved |
| `Copies`, `Marking`, `Blocks` | Copying values, writing a number's own bytes, and Rattle's memory laid over the chip's | proved |
| `Reaches`, `Paths` | One run of a MIR computation, with the registers it touches: to a value, a fault or an abort, a part of it, or for ever | proved |
| `Homes`, `Matching` | Where each local lives, and when the chip's memory shows what MIR has | proved |
| `Spares` | The words of a frame that no local owns, where a command may keep a part that a term needs twice | proved |
| `Numbers`, `Wides`, `Arithmetic`, `Operators`, `Operands` | Rattle's numbers and operators on them, in one or two words | proved |
| `Shifts`, `Shifting`, `Dividing`, `Extending`, `Further`, `Converting` | More of them: shifts, division, minimum and maximum, negation and casts | proved |
| `Layouts` | That a layout is the same one at any greater depth, that a field's layout is the layout of its own type, that a type with a shape is as big as the shape, that a field of a value that memory shows is shown itself, at its own offset, and that no shape the compiler has repeats a tag | proved |
| `Reading`, `Putting`, `Addressing`, `Straight`, `Filling`, `Transfers` | Operands, places, assignments, loads and stores | proved |
| `Devices`, `Touching` | Calls of [`platform`](../platform) that read or write a device register, as one load or store each | proved |
| `Branching` | Jumps, tests, and runs that are known only for so many steps | proved |
| `Rounds` | A loop that runs a command a number of times the code does not know, counting in a word of the frame | proved; nothing compiles to one yet |
| `Switching` | Whether a number is one of a switch arm's keys, as a term | proved |
| `Tagging` | Which variant a tag stands for, as a term | proved |
| `Frames`, `Threads` | The code that enters and leaves a frame, and runs of a whole MIR program through its calls | proved |
| `Instances`, `Passing` | Each copy of a generic function with its homes, and arguments written for a function that is called | proved |
| `Compile` | The compiler, from a MIR function to instructions | |
| `States` | What the chip has of MIR's state at each point | |
| `Pieces`, `Calling` | Each kind of statement, and a call from its arguments to its result | proved |
| `Correct` | That the compiler is right | proved |
| `Linking` | Several functions in one piece of memory, and that each call finds its function there | proved |
| `Stores` | That a chip's memory, kept as words, holds the bytes that the proof speaks of | proved |
| `Logs`, `Aboard` | One processor of a whole machine that runs compiled code, while devices and interrupt lines act in between | proved |
| `Chips` | That a compiled program on such a machine does what MIR may do | proved |
| `Arriving` | The same machine for code written by hand, which ends somewhere | proved |
| `Stepping` | Code from a list of steps that sets up devices: a number to a register, or a wait for a bit of one | proved |
| `Placing` | Whether the halfwords in memory are some code, as a computation | proved |
| `Examples` | The code of two small functions, one of which calls itself | |

## What is proved

Two theorems in [`Correct`](thumb/src/Correct.antt) are about the first call of any program whose functions the compiler takes. Say their code lies in memory, and the processor starts at that function with its arguments in its frame and memory that shows MIR's blocks. Say also that the chip has each register where MIR's platform has it, and that it gives only answers that the platform allows.

- **`safe`:** for every `n`, the processor makes `n` steps without going wrong, or it gets to an end within its run. After `n` steps, the device accesses it has made are the first ones of a run that MIR has: the same registers, widths and values, in the same order. At an end, MIR can end the same way: with the same accesses, and the same result or kind of abort. Or else MIR can be at fault, so the program was wrong already.
- **`ends_with_it`:** if the processor gets to no end, MIR has a run that never ends either. So code of a program that always ends gets to an end.

A third, `on_chip` in [`Chips`](thumb/src/Chips.antt), is about a whole chip with devices that act by themselves. Take any chip that keeps a list of promises (`Host`), a program that is never at fault, and any order of the chip's moves: steps of the processor, of its devices, of its timers' clocks, and interrupt requests that aren't enabled. Then the processor is still in the code, and the accesses so far are how a run of MIR begins. Or it has been at an end, and MIR ends the same way.

Calls may go as deep as the room for frames allows. Where it runs out, the code aborts with `stack_overflow`, as MIR may at any call. No frame is written beyond its room.

So far the compiler takes:

- functions that call each other and themselves by name, with arguments and results of any type that can be copied. A generic function gets a copy for each of its types;
- numbers of up to 64 bits, booleans and pointers: copies, constants, adding, subtracting, multiplying, shifts, bitwise operators, negation, absolute values, minimum, maximum and comparing. Other types can be copied;
- division and remainders of up to 32 bits, by the processor's own instructions;
- casts from integers and booleans to integers, which keep the number or cut it;
- loads and stores through pointers, also of fields of structs and enums, of elements of arrays and vectors, and so many steps further on;
- reads and writes of device registers of 8, 16 and 32 bits, for a target whose system calls are `platform`'s;
- a field of a struct, an enum or an array that a local holds, by `extract`;
- making a struct, an array, a vector or any variant of an enum out of numbers, by `construct`, the tag included;
- which variant a value holds, by `variant_of`, where its type's shape has no tags, or has tags and
  names no untagged variant, and by `variant_at` where the shape has no tag bytes either;
- conditions, switches on an integer, blocks, loops, returns and aborts.

It gives no code for anything else, such as saturating arithmetic, rotations, counting bits, dividing 64-bit numbers, floats, reading a tag through a pointer or out of a shape that names an untagged variant, and calls through pointers. Those come next.

Proved means that AnTT checks it, with no axiom. It is about the Arm model, which was compared with simulators and not with a chip. What the theorems ask of the chip is a premise (`Running` in [`States`](thumb/src/States.antt), and `Host` in [`Aboard`](thumb/src/Aboard.antt)). [`rp2350`](rp2350) has its own part below.

## On the RP2350

[`rp2350`](rp2350) has the code that starts a program on this chip, and a theorem about the whole of it, from the chip's reset on: `whole_story` in [`Booting`](rp2350/src/Booting.antt). Take a compiled program whose first function has no arguments and is never at fault, an image of it in flash, and any order of the chip's moves, while its clocks, UARTs, PIO and other devices do what the model lets them. Then the startup code still runs, and has done with devices only what its list of steps says. Or the program runs, and all that `on_chip` says holds: its accesses so far are how a run of MIR begins, and it ends only as MIR can.

- **Startup:** [`Setup`](rp2350/src/Setup.antt) lists what it does. It starts the crystal and lets `clk_ref` come from it, gives `TIMER0` a tick of 12 of its cycles, lets the pins, their pads and `TIMER0` out of their resets, and gives each pin that the image names its function. Then [`Startup`](rp2350/src/Startup.antt) sets the limit of the stack and goes to the first function. That the chip takes each of these steps is proved in [`Preparing`](rp2350/src/Preparing.antt), in any order of what else happens. That each wait ends isn't proved, because nothing promises when a crystal is stable.
- **Time:** the tick is a microsecond with a crystal of 12 MHz, as on a Pico 2. The theorem says nothing about how long anything takes. `clk_sys` stays at the ring oscillator, so the processor is slow for now.
- **Registers:** the program uses only those in [`Registers`](rp2350/src/Registers.antt), a word at a time: the GPIO's inputs, outputs and output enables, and the raw time of `TIMER0`. What one answers isn't promised, so a program must be right for any answer.
- **The chip before:** as its reset leaves it (`fresh` in [`Arrival`](rp2350/src/Arrival.antt)), which the boot ROM may change in ways that the model doesn't have yet. No debugger has turned itself on at processor 0. The DMA stays in its reset, because it would move data on its own, and the other processor stays off.
- **Memory:** code is in the first 32 MB of flash, and the stack is in the SRAM. A program has no statics yet.

[`Beacon`](rp2350/src/Beacon.antt) is a first example, which changes the level of GPIO 25 every half second. `flashed` proves that its image of 712 bytes has what the theorem asks of the flash. That the program is never at fault, which the theorem also asks, isn't proved for it yet. The image begins with a vector table and has the block that the boot ROM looks for. This writes it to a file:

```sh
rp2350/image.py beacon.bin
```

Registers that only take writes, such as those that set and clear GPIO bits, can't be listed yet, because Rattle's platform has one list for reads and writes.

## What is tested

[`tests/qemu.py`](tests/qemu.py) makes random programs, compiles them with the compiler that the proof is about, and runs the code on QEMU's Cortex-M33 (`mps2-an505`). A program has up to four functions, which call each other and themselves, one of them generic. The test compares where the code ends, its result, every local of the first function and memory with a small interpreter of MIR, written separately, and checks that nothing outside the room for frames was written. Half the programs have 32-bit pointers and half 64-bit ones, and a third have little room, so that some run out of it.

In the last runs, 2400 programs over 60 seeds all agreed — 2034 returned, 348 ran out of room where they should, and 18 ended in an abort, over 5.7 MB of code and 40,490 calls. Each always ends, after at most 4000 statements.

Every run prints which kinds of statement its programs held, so that what is under test can be read off rather than taken on trust. The last runs held sixteen: `abort`, `block`, `call`, `cast`, `exit`, `if`, `load`, `loop`, `op`, `peek`, `poke`, `return`, `set`, `store`, `switch` and `unary`. **Switches are among them.** None of the programs has a field of a struct or an enum, nor makes one, and none asks which variant a value holds: those four are only proved, since the generated programs have no type definitions, so nothing in them has a field.

Register accesses in them go to ordinary memory. So the test sees their addresses, widths and values, and not their order or number.

[`tests/rp2350.py`](tests/rp2350.py) runs the image of `Beacon` on the modelled RP2350, compiled to JavaScript, from its reset on. The devices move in an order that a seed picks, and the half second is shortened to 40 ticks of the timer. It watches GPIO 25 from outside. In all 12 runs so far, the pin changed when the program says.

This checks what the proof takes for granted: that the Arm model and Rattle's semantics, as used here, mean what they should. No chip has run any of this code.

## Checking it

```sh
ANTT_HOME=/path/to/rattle/antt ./check.sh --no-cache
```

It needs AnTT and a checkout of Rattle at commit `3237c1496`. The first test also needs clang, lld and `qemu-system-arm`:

```sh
tests/qemu.py 60 1    # how many programs, 60 at most, and a seed
tests/rp2350.py 8 1   # how many runs, and the first seed. It needs node
```
