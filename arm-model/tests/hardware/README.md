# Cases for a real chip

These compare the model with a real Cortex-M33. Each case is a start state, a short program made of random instructions, and the end state that the model computes. Where the architecture allows several ends, the case lists them all.

**They have only run on QEMU so far, where over 3,000 cases agree.** They also compile for a Pico 2, but none was at hand.

| File | Does |
|---|---|
| `generate.js` | makes the cases on the model, and writes `cases.h` |
| `block.S` | puts the state into the registers, runs the program, and writes the state down |
| `run.h` | runs all cases and prints every end that isn't allowed, on any Cortex-M33 with floats |
| `simulator.py` | makes cases, and runs them on QEMU's `mps2-an505` |
| `pico` | the same for a Pico 2, printing over USB |

## On a Pico 2

It needs the Pico SDK 2.0 or later, with its submodules. First make the model's test files with `../../build.sh`, then:

```sh
python3 simulator.py --pico "$PWD/cases/cases.h" 1 400   # after mkdir cases; 1 is the seed, 400 the count
PICO_SDK_PATH=/path/to/pico-sdk cmake -S pico -B build -DCASES_FOLDER="$PWD/cases"
cmake --build build
```

Copy `build/model_cases.uf2` to the board, and open its serial port. It ends with a line such as `400 cases, 0 different`. With a debug probe, `-DOVER_UART=1` prints on GPIO 0 instead.

The program uses 2 KiB of SRAM at 0x20070000 and changes nothing that lasts beyond a reset.

## What the cases leave out

Branches, faults, interrupts, changes of state between Secure and Non-secure, and special registers. Those are compared with QEMU alone, in `lockstep.py`.
