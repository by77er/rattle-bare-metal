# Shared building blocks for bare metal

What a kernel or a firmware has to set up before ordinary code can run, defined once for every processor. Each processor then proves that its own bits and bytes mean what the shared definition says.

This is the first version. The code below shows the intended definitions; AnTT hasn't checked it yet.

## The rule for what is shared

A piece is shared only if both x86-64 and Cortex-M can state **and prove** the same law about it, and a program can use that law without knowing the processor. A piece whose name is the same but whose law isn't stays with the processor.

| Piece | x86-64 | Cortex-M | Shared? |
|---|---|---|---|
| Which memory exists, and who owns it | RAM and device ranges | the same | yes: **memory map** |
| Which accesses the hardware lets through | page tables, which also translate | MPU regions, which don't | yes: **view** |
| A table that the processor reads | IDT, GDT, page tables | vector table | yes: **table in memory** |
| Which code runs for an event | IDT gate | vector table entry | yes: **handlers** |
| Registers of a device | ports, or device memory | device memory | yes: **device registers** |
| What holds when our code starts | set up by a loader or a stub | mostly set up by reset | yes: **startup** |
| Code that no handler interrupts | `IF` | `PRIMASK`, `BASEPRI` | yes: **masked section** |
| Segments, rings, the TSS | yes | nothing like it | no |
| Secure and Non-secure state | nothing like it | SAU | no |
| Priorities of interrupts | the APIC's classes | the NVIC's levels and preemption | no, not yet |
| Which stack a handler gets | IST, or the TSS | MSP, always | no |
| Caching and memory order | PAT and MTRRs | MPU attributes | no: only *normal* or *device* |

So a "descriptor table" isn't one primitive. It is two: a table in memory, whose law is the same for an IDT, a page table and a vector table, and the meaning of an entry, which each processor gives.

## 1. Memory map

```
record Region (A : Type 0) where start size : ℕ; what : A
Map A = List (Region A)
lookup : Map A → (address : ℕ) → Option A
Disjoint : Map A → Type 0
```

`A` is whatever a region says of itself: an owner, rights, or a kind (`normal` or `device`). Addresses are numbers, and a processor's own limit is a premise (`Within (2 ^ 32) map`).

Laws:

- In a disjoint map, an address is in at most one region, so it has one owner.
- `lookup` doesn't depend on the order of the regions, if they are disjoint.
- **Carving.** Cutting a region in two keeps the map disjoint, and every address outside the cut looks up as before. So a boot allocator can hand out memory without a new proof about the whole map.
- Whether a map is disjoint can be decided, so a board's map is checked by computing.

## 2. View

What an address means to running code: an answer, or a refusal.

```
View = (access : Access) → (address : ℕ) → Option ℕ
Access = (rights : read | write | execute) × (level : privileged | unprivileged)

record Enforces (scope : ℕ → Type 0) (view : View) (map : Map Rights) where
  lets_through : in scope, if the map allows it, the view answers with the address itself
  keeps_out    : in scope, if the map doesn't allow it, the view refuses
```

Both halves matter. A setup that maps too much is as wrong as one that maps too little, and only `keeps_out` rules it out.

- An MPU is a view that only refuses: whenever it answers, it answers with the same address. A page table is any view. So **translation is an extra, not a requirement**: code that asks for `Enforces` runs on both, and code that needs to remap asks for a processor that translates.
- Views compose, and composing is associative with a neutral element. That covers nested paging, and an MPU behind a security check.
- `scope` is there because hardware has exceptions. On Cortex-M the system region is never checked by the MPU, so no setup can enforce a map there.

## 3. Table in memory

```
record Codec (E : Type 0) where
  size : ℕ                        -- bytes in each entry
  encode : E → List ℕ
  decode : List ℕ → Option E
  fits : length (encode e) ≡ size, and each is below 256
  round_trip : decode (encode e) ≡ some e

HoldsTable codec memory base entries    -- the encoded entries lie there, one after another
```

Laws, proved once for every codec:

- Reading `size` bytes at `base + size * i` and decoding gives entry `i`, for every `i` in the table.
- Changing entry `i` leaves the others as they were. So a handler or a mapping can be replaced alone.
- A store outside the table's bytes changes no entry. With the memory map, this is why a program that owns other regions can't damage it.

Entries are built from **bit fields**, given by position and width, which device registers use too: a field reads back what was written, and writing one field leaves a disjoint one alone.

Instances: the x86-64 IDT gate (16 bytes) and page-table entry (8 bytes), and the Cortex-M vector (4 bytes). MPU regions aren't in memory, but their two registers use the same codec.

## 4. Handlers

```
record Events where Event : Type 0; vector : Event → ℕ; maskable : Event → Bool
Handlers events = Event → Option Code      -- the entry address, or none
```

The law is about the hardware: if the table in memory holds the encoded handlers, and the processor's table register points at it, then on event `e` the processor starts at the address that `handlers e` gives.

Three things stay with the processor, because programs can't treat them alike: what is saved and on which stack, what else is held back while the handler runs, and how it returns. Two traps show why. Entry 0 of a Cortex-M table isn't a handler but the first stack pointer, and the lowest bit of the others marks Thumb code and isn't part of the address. On x86-64 a gate may leave interrupts on or turn them off.

## 5. Device registers

A register has an address, a width, what may be done to it (read, write or both), and a type with a codec.

```
data Program (A) where
  done  : A → Program A
  read  : Register → (value → Program A) → Program A
  write : Register → value → Program A → Program A

Runs : Program A → (trace : List Touch) → A → Type 0
```

- **Exactly once, in order.** A run's trace has one entry for each `read` and `write`, in program order, with the register's own width. Nothing may drop, repeat, merge, split or swap them.
- A read may answer anything that the device allows. A program that assumes more has to say so, as a premise about the device.
- Running one program after another gives one trace after the other.

In Rattle, each access becomes a named call of the platform, as system calls are now, and its trace is Rattle's own. This needs no change to Rattle's semantics. A compiler has to lower each to one load or store.

## 6. Startup

```
record Boot where
  map : Map Purpose     -- code, constants, data, stack, table, device, free
  entry stack_top : ℕ

record Ready boot state where
  disjoint         : the map is disjoint, and its normal memory exists
  stack_is_ours    : the stack is in a normal, writable region, and aligned as calls need
  image_is_loaded  : code and constants hold the program's bytes, and data its first values
  table_is_set     : the handler table is in its own region and in use
  nothing_pending  : no maskable event can start a handler yet
```

What follows from it, on any processor: the `free` regions belong to no one, so they can be given to `Arena::from_block`, and code, stack, tables and devices can't overlap them.

`nothing_pending` is worded by its effect on purpose. After a reset, x86-64 has interrupts turned off, but Cortex-M has them turned on and each source turned off. "Interrupts are off" would be false for one of the two.

Reaching `Ready` is each processor's own theorem. On Cortex-M, reset does most of it, and a stub copies the data. On x86-64 a loader or a stub has to have entered 64-bit mode with paging on first, so the first x86 theorem starts there and says so.

## 7. Masked section

```
mask : State → Saved × State
restore : Saved → State → State
```

- Between `mask` and its `restore`, no maskable event starts a handler.
- `restore` puts back what `mask` found, so sections nest, and an inner one can't turn interrupts on early.
- **Not everything can be masked.** A non-maskable interrupt can still come, and so can a fault of the code itself. So the law names the events that remain, and a proof about shared data has to show that their handlers don't touch it.
- It protects against handlers on the same core only. A second core needs a lock, and this isn't one.

## How each processor is tied in

| | x86-64 | Cortex-M |
|---|---|---|
| Model | Rattle's `x86-model`, which exists | `arm-model`, which is being written |
| Handlers | decoding our 16 bytes with the model's `Gate.ofEntry` gives our gate | our 4 bytes, read as the model reads a vector |
| View | walking our page tables with the model's `Walk.next` enforces the map | the MPU's check with our regions enforces the map |
| Device registers | ports only: **the model stops at device memory** | loads and stores to device memory, once the model has them |
| Startup | from 64-bit mode on | from reset |

Until `arm-model` has the parts that are needed, the Cortex-M instance states them itself, from Arm's manual in its own words, and marks them as assumed. They are replaced by imports later.

## Order of work

1. Bit fields, codecs, tables in memory. The rest uses them.
2. Memory maps and carving, then views.
3. x86-64: the IDT gate, then an identity map with page tables. Cortex-M: the vector table, then the MPU.
4. Device registers, with the bridge to Rattle's platform calls.
5. Startup and masked sections, for one core.

The second processor comes right after the first at each step, because a mistake in what is shared shows only then.

## Left out for now

- **Several cores**, and starting them.
- **DMA**, and the order between device registers and ordinary memory. A driver that hands a device a buffer needs barriers and this order.
- **Preemption by priority:** a handler that interrupts another.
- **Switching between programs** and entering unprivileged code.
- **Caches** and write-combining memory.
- **Time:** nothing says how soon a handler starts, or how long a masked section may be.
- **Changing a view while it is in use.** On x86-64 that needs invalidations, and the first theorems are about tables that are set up before they are switched on.

## What others did, and what is taken from it

Ideas only: no code or text was copied from these.

| Work | Taken | Not taken |
|---|---|---|
| [Decoding nets](https://arxiv.org/abs/1703.06571) (Achermann et al.) | An address space is a function that accepts, passes on or refuses. A view is one node of such a net | Whole nets, with several masters and buses |
| [TickTock](https://cseweb.ucsd.edu/~dstefan/pubs/rindisbacher:2025:ticktock.pdf) (Rindisbacher et al.) | State what a protected region lets through *and* what it keeps out, and prove the register bits against that. Keep a processor's limits on size and alignment out of the shared part | Its layout of processes |
| [Sockeye](https://arxiv.org/abs/2510.27485) | Chips differ mostly outside the processor, so a chip's map is data to compute with | A language of its own |
| [The lightbulb](https://adam.chlipala.net/papers/LightbulbPLDI21/) (Erbsen et al.) | What can be observed of a bare-metal program is its trace of device reads and writes | |
| [`critical-section`](https://docs.rs/critical-section) for Rust | Leaving a section takes back the state that entering it gave | One global section for all cores |

## Open questions

- **Rattle's system-call names.** One name for each register is simple, but a chip has thousands. One name for each width, with the address as an argument, is fewer. The second is the plan, since the trace shows the address either way.
- **32-bit pointers.** Rattle's semantics and much of `core` are proved for 32 and 64 bits, and `core`'s README names only the 64-bit atomics as needing 64. Its logic's README still says that `core` needs 64 bits. Which holds has to be settled by proving a small program for a 32-bit target. In any case the compiler's only target is `x86_64-linux`, so running one on Cortex-M waits for `lowering`. The definitions and proofs here don't depend on it.
