#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write an image that AnTT computes to a file, as it goes into the RP2350's flash.

    rp2350/image.py OUT.bin [MODULE]

MODULE is a file in rp2350/src with the image's words as `words`, and Beacon if it isn't given.
"""
import os, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def image(module='Beacon'):
    answer = subprocess.run(
        [os.environ.get('ANTT', 'antt'), 'nf', '--whole', f'src/{module}.antt', 'words'],
        cwd=HERE, check=True, capture_output=True, text=True).stdout
    words = [int(w) for w in re.findall(r'\d+', answer.split('=')[-1])]
    return struct.pack(f'<{len(words)}I', *words)


if __name__ == '__main__':
    with open(sys.argv[1], 'wb') as out:
        out.write(image(*sys.argv[2:]))
