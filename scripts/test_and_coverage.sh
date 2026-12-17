#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT=$(git rev-parse --show-toplevel)
cd "$REPO_ROOT"

if [[ $# -ne 1 ]]; then
  printf 'Usage: %s <suite>\n' "${0##*/}" >&2
  exit 2
fi

suite=$1

BASHUNIT="$HOME/.local/bin/bashunit"

if [[ ! -x "$BASHUNIT" ]]; then
  printf 'Error: Bashunit not found. Install it with:\n' >&2
  printf '  curl -fsSL https://bashunit.com/install.sh | bash -s "%s/.local/bin"\n' "$HOME" >&2
  exit 1
fi

"$BASHUNIT" --suite "$suite"
