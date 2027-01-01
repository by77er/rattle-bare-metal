#!/bin/sh
# Checks the model with AnTT, and compiles its test entries to JavaScript in `out`, where the tests in
# `tests` look for them. ANTT_HOME is Rattle's `antt` folder, and ANTT names the program.
#
#   ./build.sh          check, then compile
#   ./build.sh check    only check. More arguments go to `antt check`, such as --no-cache.
set -eu
cd "$(dirname "$0")"
ANTT=${ANTT:-antt}
if [ -n "${ANTT_HOME:-}" ]; then
  mkdir -p ../.deps
  ln -sfn "$(realpath "$ANTT_HOME")/lib" ../.deps/antt-lib
fi
[ -e ../.deps/antt-lib ] || { echo "set ANTT_HOME to the antt folder of a checkout of Rattle" >&2; exit 1; }
only=${1:-}
[ $# -gt 0 ] && shift
for project in core cortex chips/rp2350 tests; do
  echo "== arm-model/$project"
  # The last line is the verdict. The others say what is new.
  report=$(cd "$project" && "$ANTT" check "$@" src 2>&1) || { echo "$report" | grep -v ': note:' >&2; exit 1; }
  echo "$report" | tail -1
done
[ "$only" = check ] && exit
mkdir -p out
compile() {  # OUT FILE NAME
  (cd tests && "$ANTT" print --standalone "src/$2.antt" "$3" 2>/dev/null | python3 -I ../tools/to_js.py "../out/$1.js" "Tests.$2.$3")
}
compile decode Decoding decode_any
compile provided Decoding provided
compile board Board chip
compile booting Booting chip
compile samples Samples sample
for processor in m0 m3 m4 m7 m33 an505; do compile $processor Running $processor; done
cp out/m33.js out/run.js
