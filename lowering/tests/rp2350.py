#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the image of rp2350/src/Beacon.antt on the modelled RP2350, whose devices move in random orders.

    tests/rp2350.py [RUNS [SEED]]

The model runs as JavaScript, which isn't proved (arm-model/tools/to_js.py). The image's half second
is shortened to 40 ticks of the timer, which changes one constant in its code. Each run watches
GPIO 25 from outside until it has changed several times, and compares when it did with the program.
"""
import concurrent.futures, json, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'rp2350'))
from image import image

CHIP = os.path.join(HERE, '..', '..', 'arm-model', 'chips', 'rp2350', 'devices')
TOOL = os.path.join(HERE, '..', '..', 'arm-model', 'tools', 'to_js.py')
PERIOD, TICKS, CHANGES = 500000, 40, 7


def shortened(data):
    """The constant is put together from its bytes: movs, then lsls and adds three times."""
    halves = list(struct.unpack(f'<{len(data) // 2}H', data))
    top = [0x20, 0x30, 0x30, 0x30]
    at = [i for i in range(len(halves) - 6)
          if all(halves[i + 2 * k] & 0xf8ff == top[k] << 8 | PERIOD >> 24 - 8 * k & 0xff
                 for k in range(4))]
    assert len(at) == 1, at
    for k in range(4):
        halves[at[0] + 2 * k] = halves[at[0] + 2 * k] & 0xff00 | TICKS >> 24 - 8 * k & 0xff
    return struct.pack(f'<{len(halves)}H', *halves)


def run(file, seed):
    out = subprocess.run(['node', 'tests/run.js', file, str(seed), '0', str(CHANGES)], cwd=CHIP,
                         env={**os.environ, 'MOVES': '300000'}, check=True, capture_output=True,
                         text=True).stdout
    times = json.loads(out)['times']
    # The pad leaves its isolation, the program drives it low, and then come the program's changes.
    # The program reads the timer between the last two of these, and adds to that.
    if len(times) < CHANGES: return f'only {len(times)} changes: {times}'
    _, driven, first, *later = times
    for k, time in enumerate(later, 1):
        if not driven + TICKS * k <= time < first + TICKS * (k + 1): return f'change {k}: {times}'


if __name__ == '__main__':
    runs, seed = (int(x) for x in (sys.argv[1:] + ['8', '1'][len(sys.argv) - 1:])[:2])
    os.makedirs(os.path.join(CHIP, 'out'), exist_ok=True)
    text = subprocess.run([os.environ.get('ANTT', 'antt'), 'print', '--standalone', 'src/Board.antt',
                           'chip'], cwd=os.path.join(CHIP, 'tests'), check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    subprocess.run([sys.executable, '-I', TOOL, os.path.join(CHIP, 'out', 'board.js'),
                    'DeviceTests.Board.chip'], input=text, check=True)
    with tempfile.NamedTemporaryFile(suffix='.bin') as file:
        file.write(shortened(image())); file.flush()
        with concurrent.futures.ThreadPoolExecutor(min(4, os.cpu_count())) as pool:
            wrong = [(s, w) for s, w in zip(range(seed, seed + runs), pool.map(
                lambda s: run(file.name, s), range(seed, seed + runs))) if w]
    for s, w in wrong: print(f'seed {s}: {w}')
    print(f'{runs} runs, {len(wrong)} of them wrong')
    sys.exit(1 if wrong else 0)
