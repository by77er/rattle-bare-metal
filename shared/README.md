# shared

Definitions for any processor, and their laws. See [the design](../docs/DESIGN.md) for why they are as they are.

| Module | Defines | Proves |
|---|---|---|
| `Fields` | A word as a list of bit fields | A field reads back as it was written, and an encoding loses nothing |
| `Codec` | How a value is written as bytes, and words of any size | The bytes of a word give the word back |
| `Table` | A table of encoded entries in memory | A lookup finds the entry that was put there. Replacing one keeps the rest, and a write elsewhere changes nothing |
| `Map` | Regions of memory, and a lookup | In a disjoint map an address has one owner. Cutting a region in two keeps the map disjoint, and changes no lookup |
| `View` | Where an access leads, or that it is refused | Views compose. One that enforces a map lets through what the map permits and nothing else, and two that enforce one map agree |
| `Handlers` | Which code runs for an event | With the table in memory, each event starts its handler |
| `Startup` | What holds when a program starts | It still holds after any write to free memory |
| `Masking` | Sections that hold events back | In a section, nested ones included, only events that can't be masked are handled |
| `Registers` | Programs that touch a device's registers | Each access shows once and in order. Changing one field keeps the others |

`Masking` takes a handler as one step, which leaves the mask as it found it. It covers one core.
