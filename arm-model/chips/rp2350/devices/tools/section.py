# SPDX-License-Identifier: Apache-2.0
# Prints one section of the datasheet, from a copy of your own that `pdftotext -layout` has turned into
# text. Never commit that copy, or what this prints.
#   DATASHEET=rp2350-datasheet.txt python3 -I section.py 12.9 [FROM TO]
#   DATASHEET=rp2350-datasheet.txt python3 -I section.py -l 12     the headings that begin so
import os, re, sys
lines = open(os.environ['DATASHEET'], encoding='utf8').read().split('\n')
heads = [(i, m[1]) for i, l in enumerate(lines)
         if (m := re.match(r'^\s{0,12}(\d+(?:\.\d+)+)\.\s+\S', l)) and '. . .' not in l and i > 700]
if sys.argv[1] == '-l':
    for i, k in heads:
        if k.startswith(sys.argv[2]): print(i, lines[i].strip()[:100])
    sys.exit()
name = sys.argv[1]
# A sentence can begin with a section's number too, so take the longest piece.
pieces = [(next((a for a, b in heads[j + 1:] if not b.startswith(name + '.')), len(lines)), i)
          for j, (i, k) in enumerate(heads) if k == name]
if not pieces: sys.exit('no such section')
end, start = max(pieces, key=lambda p: p[0] - p[1])
out = [re.sub(r' {3,}', '  ', l.rstrip()) for l in lines[start:end]
       if l.strip() and not re.match(r'^\s*(RP2350 Datasheet\s*$|\d+\.\d+\. .{0,60}\s\d{2,4}\s*$)', l)]
a, b = (int(x) for x in (sys.argv[2:4] + [0, 400][len(sys.argv) - 2:]))
print('\n'.join(out[a:b])); print('--', len(out))
