#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT=$(git rev-parse --show-toplevel)
cd "$REPO_ROOT"

mapfile -d '' -t tracked_files < <(git ls-files -z)
shell_scripts=()
while IFS= read -r -d '' script; do
  [[ -f "$script" ]] && shell_scripts+=("$script")
done < <(git ls-files -z -- '*.sh')

case "${1:-}" in
  syntax)
    for script in "${shell_scripts[@]}"; do
      bash -n "$script"
    done
    ;;
  spelling)
    codespell "${tracked_files[@]}"
    ;;
  formatting)
    shfmt --diff "${shell_scripts[@]}"
    ;;
  shellcheck)
    shellcheck --severity style "${shell_scripts[@]}"
    ;;
  unit_test_and_coverage)
    BASHUNIT="$HOME/.local/bin/bashunit"
    if [[ ! -x "$BASHUNIT" ]]; then
      printf 'Error: Bashunit not found. Install it with:\n' >&2
      printf '  curl -fsSL https://bashunit.com/install.sh | bash -s "%s/.local/bin"\n' "$HOME" >&2
      exit 1
    fi
    "$BASHUNIT" --suite unit
    ;;
  *)
    printf 'Usage: %s {syntax|spelling|formatting|shellcheck|unit_test_and_coverage}\n' "${0##*/}" >&2
    exit 2
    ;;
esac
