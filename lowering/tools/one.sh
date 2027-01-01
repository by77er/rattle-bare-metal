#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Check files one after another, and stop at the first that isn't whole. Run it in a library's folder:
#   ../tools/one.sh src/Shifts.antt src/Operands.antt
# It leaves out notes, warnings and the long lists of record fields. A hole `?` shows its goal. WIDTH is
# how much of each line to show, and LINES how many.
for file in "$@"; do
  out=$(antt check "$file" 2>&1 | grep -v "warning\|: note: " | grep -v "^    [A-Za-z_'.]* :" \
    | sed 's/; from the cache ON TRUST.*//' | cut -c1-"${WIDTH:-900}" | head -"${LINES:-60}")
  echo "$out"
  echo "$out" | grep -q "0 rejected, 0 with holes" || exit 1
done
