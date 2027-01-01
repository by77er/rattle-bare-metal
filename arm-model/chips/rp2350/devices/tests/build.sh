#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Compiles the chip with its devices to JavaScript, which `run.js` runs, and then each of the PIO, the
# DMA, PWM, the ADC, the watchdog, the always-on timer, the tick generators, an SPI block and an I2C
# block alone, for `pio.js`, `dma.js`, `pwm.js`, `adc.js`, `watchdog.js`, `alwayson.js`, `ticks.js`,
# `spi.js` and `i2c.js`.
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
antt print --standalone src/I2c.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/i2c.js DeviceTests.I2c.entry
antt print --standalone src/Adc.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/adc.js DeviceTests.Adc.entry
antt print --standalone src/Watchdog.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/watchdog.js DeviceTests.Watchdog.entry
antt print --standalone src/AlwaysOn.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/alwayson.js DeviceTests.AlwaysOn.entry
antt print --standalone src/Ticks.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/ticks.js DeviceTests.Ticks.entry
antt print --standalone src/Resets.antt entry |
  python3 -I ../../../../tools/to_js.py ../out/resets.js DeviceTests.Resets.entry
