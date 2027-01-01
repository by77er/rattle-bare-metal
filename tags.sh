#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Pushes the tags of the releases below that the remote doesn't have yet. A tag that it has stays as it is.
#
#   ./tags.sh [REMOTE]      origin, if none is named
#   DRY_RUN=1 ./tags.sh     only say what is missing
set -eu
cd "$(dirname "$0")"
remote=${1:-origin}

# Whoever releases a version adds a line: the tag and the full commit.
releases='
shared-v0.1.0 fdc0543689f668304e74c30b95f9c466ab8f6ad9
platform-v0.1.0 fdc0543689f668304e74c30b95f9c466ab8f6ad9
x86-64-v0.1.0 fdc0543689f668304e74c30b95f9c466ab8f6ad9
arm-model-v0.1.0 70519de75f835815fe1a11e4d4e40744e69fff34
cortex-m-v0.1.0 f8175f8c7d836f839f4bc729b630e8ec91124845
arm-model-v0.2.0 227fdfbad5c08fa18a3138f78805ec445cf92da9
cortex-m-v0.2.0 5e5e0d9bed272d0a3705d38dd700ad5072f81d6a
rp2350-devices-v0.1.0 bf13f34eccb7108e487ccd6e83579bc8d08a68e0
peripherals-v0.1.0 c88c24441879037f5323edcdbceaee5af0e7ea00
rp2350-devices-v0.2.0 c88c24441879037f5323edcdbceaee5af0e7ea00
'

there=$(git ls-remote --tags --refs "$remote")
set --
while read -r tag commit; do
  [ -n "$tag" ] || continue
  at=$(printf '%s\n' "$there" | awk -v ref="refs/tags/$tag" '$2 == ref { print $1 }')
  if [ -n "$at" ]; then
    # An annotated tag has an object of its own, which may not be here.
    found=$(git rev-parse -q --verify "$at^{commit}" 2>/dev/null || echo "$commit")
    [ "$found" = "$commit" ] || echo "$tag is at $found and not at $commit: left as it is" >&2
    continue
  fi
  git cat-file -e "$commit^{commit}" 2>/dev/null || { echo "$tag: commit $commit isn't here; run git fetch" >&2; exit 1; }
  echo "$tag $commit"
  set -- "$@" "$commit:refs/tags/$tag"
done <<END
$releases
END

[ $# -gt 0 ] || { echo "no tag is missing"; exit 0; }
[ -n "${DRY_RUN:-}" ] || git push "$remote" "$@"
