#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Checks every project that a change of the devices reaches, side by side, and prints only what is wrong
# and how much was accepted. Arguments go to `antt check`, such as --no-cache.
cd "$(dirname "$0")/../../../../.."
out=$(mktemp -d)
for project in arm-model/peripherals arm-model/chips/rp2350/devices arm-model/chips/rp2350/devices/tests \
  arm-model/chips/rp2350/devices/hello lowering/rp2350; do
  (
    cd "$project" || exit
    report=$("${ANTT:-antt}" check "$@" src 2>&1)
    echo "== $project"
    echo "$report" | grep "Mismatch\|Scope\|Parse\|rejected" | grep -v " 0 rejected" | cut -c1-300 | head -8
    echo "$report" | tail -1 | grep -o "[0-9]* declaration.*not"
  ) >"$out/$(echo "$project" | tr / _)" &
done
wait
cat "$out"/*
rm -r "$out"
