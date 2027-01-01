#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Compiles the chip with its devices to JavaScript, which `run.js` runs, and the PIO alone for `pio.js`.
set -eu
cd "$(dirname "$0")"
mkdir -p ../out
antt print --standalone src/Board.antt chip |
  python3 -I ../../../../tools/to_js.py ../out/board.js DeviceTests.Board.chip
antt print --standalone src/Pio.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/pio.js DeviceTests.Pio.entry
