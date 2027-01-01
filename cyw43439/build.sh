#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Checks the CYW43439's model with AnTT. ANTT_HOME is Rattle's `antt` folder, and ANTT names the
# program.
#
#   ./build.sh          check
#   ./build.sh check    the same. More arguments go to `antt check`, such as --no-cache.
set -eu
cd "$(dirname "$0")"
ANTT=${ANTT:-antt}
deps=../.deps
if [ -n "${ANTT_HOME:-}" ]; then
  mkdir -p "$deps"
  ln -sfn "$(realpath "$ANTT_HOME")/lib" "$deps/antt-lib"
fi
[ -e "$deps/antt-lib" ] || { echo "set ANTT_HOME to the antt folder of a checkout of Rattle" >&2; exit 1; }
[ $# -gt 0 ] && shift || true
for project in ../arm-model/peripherals .; do
  echo "== cyw43439/$project"
  report=$(cd "$project" && "$ANTT" check "$@" src 2>&1) || { echo "$report" | grep -v ': note:' >&2; exit 1; }
  echo "$report" | tail -1
done
