#!/usr/bin/env bash
set -euo pipefail

export TEST_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export REPO_ROOT="$(cd -- "$TEST_ROOT/.." && pwd)"
mkdir -p "$REPO_ROOT/reports"

function source_generator() {
  source "$REPO_ROOT/src/logging.sh"
  source "$REPO_ROOT/src/check_dependencies.sh"
  source <(sed \
    -e '/^source "\$SCRIPT_DIR\/logging.sh"$/d' \
    -e '/^source "\$SCRIPT_DIR\/check_dependencies.sh"$/d' \
    -e '/^main "\$@"$/d' \
    "$REPO_ROOT/src/generate_waveform.sh")
}
