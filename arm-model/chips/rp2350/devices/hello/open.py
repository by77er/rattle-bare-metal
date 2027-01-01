#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Writes src/Open.antt: one name for everything that the model lets its users unfold, so that the
kernel can run the machine inside a proof. Run it again when the model gains or loses a definition."""
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
devices = here.parent
libraries = [('ArmM', devices.parents[2] / 'core'), ('Peripherals', devices.parents[2] / 'peripherals'),
    ('RP2350', devices.parent), ('RP2350Devices', devices)]
uses, names = [], []
for library, root in libraries:
    for file in sorted((root / 'src').rglob('*.antt')):
        parts = file.relative_to(root / 'src').with_suffix('').parts
        if parts == ('Lib',) or 'Laws' in parts:
            continue
        found = []
        for line in file.read_text().splitlines():
            m = re.match(r'\s*(?:infix\S* \d+ )?unfoldable pub (?!from|mutual)(\S+)', line)
            if m and m[1] not in found:
                found.append(m[1])
        if found:
            alias = f'M{len(uses)}'
            uses.append(f'use {".".join((library,) + parts)} as {alias}')
            names += [f'    {alias}.{n},' for n in found]
(here / 'src' / 'Open.antt').write_text('\n'.join([
    '-- SPDX-License-Identifier: Apache-2.0',
    '-- Written by open.py: all that the model lets its users unfold.', *uses, '',
    'pub unfolding Model = (', *names, ')', '']))
