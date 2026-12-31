#!/bin/sh
# Checks every library with AnTT. ANTT_HOME is Rattle's `antt` folder, and X86_MODEL its `x86-model`
# folder (by default beside it), and RATTLE_SEMANTICS its `rattle/logic/semantics`, from that same
# checkout. ANTT names the program, by default `antt` on the PATH.
set -eu
cd "$(dirname "$0")"
: "${ANTT_HOME:?set ANTT_HOME to the antt folder of a checkout of Rattle}"
X86_MODEL=${X86_MODEL:-$ANTT_HOME/../x86-model}
RATTLE_SEMANTICS=${RATTLE_SEMANTICS:-$ANTT_HOME/../rattle/logic/semantics}
mkdir -p .deps
# The x86 model finds AnTT's libraries through a link of its own.
[ -e "$X86_MODEL/antt.lib" ] || ln -s "$(realpath "$ANTT_HOME")/lib" "$X86_MODEL/antt.lib"
ln -sfn "$(realpath "$ANTT_HOME")/lib" .deps/antt-lib
ln -sfn "$(realpath "$X86_MODEL")" .deps/x86-model
ln -sfn "$(realpath "$RATTLE_SEMANTICS")" .deps/rattle-semantics
for project in shared platform instances/x86-64 instances/cortex-m; do
  [ -f "$project/antt-project.json" ] || continue
  echo "== $project"
  (cd "$project" && "${ANTT:-antt}" check "$@" src)
done
