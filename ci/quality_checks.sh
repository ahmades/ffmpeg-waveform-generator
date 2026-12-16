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
  static-analysis)
    shellcheck --severity style "${shell_scripts[@]}"
    ;;
  *)
    printf 'Usage: %s {syntax|spelling|formatting|static-analysis}\n' "${0##*/}" >&2
    exit 2
    ;;
esac
