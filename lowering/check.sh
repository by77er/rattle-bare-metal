#!/bin/sh
# Checks the compiler and its proof with AnTT. ANTT_HOME is Rattle's `antt` folder, and
# RATTLE_SEMANTICS its `rattle/logic/semantics`, from that same checkout (found beside ANTT_HOME by
# default). ANTT names the program. Arguments go to `antt check`, such as --no-cache, which trusts no
# earlier run.
set -eu
cd "$(dirname "$0")"
: "${ANTT_HOME:?set ANTT_HOME to the antt folder of a checkout of Rattle}"
RATTLE_SEMANTICS=${RATTLE_SEMANTICS:-$ANTT_HOME/../rattle/logic/semantics}
mkdir -p ../.deps
ln -sfn "$(realpath "$ANTT_HOME")/lib" ../.deps/antt-lib
ln -sfn "$(realpath "$RATTLE_SEMANTICS")" ../.deps/rattle-semantics
for project in thumb rp2350; do
  echo "== lowering/$project"
  (cd "$project" && "${ANTT:-antt}" check "$@" src)
done
