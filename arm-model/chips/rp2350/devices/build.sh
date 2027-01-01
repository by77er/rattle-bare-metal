#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Checks the devices, the tests' chip and the proof about the example with AnTT, and compiles the
# chip to JavaScript in `out`. ANTT_HOME is Rattle's `antt` folder, and ANTT names the program.
#
#   ./build.sh          check, then compile
#   ./build.sh check    only check. More arguments go to `antt check`, such as --no-cache.
set -eu
cd "$(dirname "$0")"
ANTT=${ANTT:-antt}
deps=../../../../.deps
if [ -n "${ANTT_HOME:-}" ]; then
  mkdir -p "$deps"
  ln -sfn "$(realpath "$ANTT_HOME")/lib" "$deps/antt-lib"
fi
[ -e "$deps/antt-lib" ] || { echo "set ANTT_HOME to the antt folder of a checkout of Rattle" >&2; exit 1; }
only=${1:-}
[ $# -gt 0 ] && shift
for project in ../../../peripherals . tests hello; do
  echo "== devices/$project"
  report=$(cd "$project" && "$ANTT" check "$@" src 2>&1) || { echo "$report" | grep -v ': note:' >&2; exit 1; }
  echo "$report" | tail -1
done
[ "$only" = check ] && exit
tests/build.sh
