#!/usr/bin/env bash
set -euo pipefail

TEST_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export TEST_ROOT
REPO_ROOT=$(cd -- "$TEST_ROOT/../.." && pwd)
export REPO_ROOT
mkdir -p \
  "$REPO_ROOT/reports/ffmpeg-waveform-generator/unit" \
  "$REPO_ROOT/reports/ffmpeg-waveform-generator/integration" \
  "$REPO_ROOT/reports/ffmpeg-waveform-generator/coverage/unit" \
  "$REPO_ROOT/reports/ci_scripts/unit" \
  "$REPO_ROOT/reports/ci_scripts/coverage/unit" \
  "$REPO_ROOT/reports/docker/integration"

function source_generator() {
  source "$REPO_ROOT/src/generate_waveform.sh"
}

function create_test_tmp_dir() {
  TEST_TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/ffmpeg-waveform-test.XXXXXX")
}

function remove_test_tmp_dir() {
  if [[ -n "${TEST_TMP_DIR:-}" ]]; then
    rm -rf -- "$TEST_TMP_DIR"
    unset TEST_TMP_DIR
  fi
}
