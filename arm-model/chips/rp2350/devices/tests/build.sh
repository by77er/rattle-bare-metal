#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Compiles the chip with its devices to JavaScript, which `run.js` runs, and the PIO, the DMA,
# the PWM and an SPI block alone for `pio.js`, `dma.js`, `pwm.js` and `spi.js`.
set -eu
cd "$(dirname "$0")"
mkdir -p ../out
antt print --standalone src/Board.antt chip |
  python3 -I ../../../../tools/to_js.py ../out/board.js DeviceTests.Board.chip
antt print --standalone src/Pio.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/pio.js DeviceTests.Pio.entry
antt print --standalone src/Dma.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/dma.js DeviceTests.Dma.entry
antt print --standalone src/Pwm.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/pwm.js DeviceTests.Pwm.entry
antt print --standalone src/Spi.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/spi.js DeviceTests.Spi.entry
