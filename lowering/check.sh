#!/bin/sh
# Checks the compiler and its proof with AnTT. ANTT_HOME is Rattle's `antt` folder and RATTLE_WASM a
# checkout of github.com/by77er/rattle-wasm. `rattle-wasm` finds Rattle through `../ext/rattle` beside
# its own folder, as its README says. ANTT names the program. Arguments go to `antt check`, such as
# --no-cache, which trusts no earlier run.
set -eu
cd "$(dirname "$0")"
: "${ANTT_HOME:?set ANTT_HOME to the antt folder of a checkout of Rattle}"
: "${RATTLE_WASM:?set RATTLE_WASM to a checkout of rattle-wasm}"
mkdir -p ../.deps
ln -sfn "$(realpath "$ANTT_HOME")/lib" ../.deps/antt-lib
ln -sfn "$(realpath "$RATTLE_WASM")" ../.deps/rattle-wasm
for project in thumb; do
  echo "== lowering/$project"
  (cd "$project" && "${ANTT:-antt}" check "$@" src)
done
