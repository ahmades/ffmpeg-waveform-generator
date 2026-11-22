#!/usr/bin/env bash

source "${REPO_ROOT}/src/logging.sh"

function test_log_formats_category_and_timestamp() {
  local output
  output=$(log INFO 'Generated: %s' 'wave.png' 2>&1)

  assert_matches '^\[[0-9]{4}:[0-9]{2}:[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}\]\[INFO\] Generated: wave\.png$' "$output"
  assert_contains '[INFO]' "$output"
  assert_contains 'Generated: wave.png' "$output"
}

function test_log_unknown_category_as_unknown() {
  local output
  output=$(log NOTICE 'message' 2>&1)

  assert_contains '[UNKNOWN]' "$output"
  assert_contains 'message' "$output"
}

function test_run_logged_uses_command_label_and_category() {
  local output
  output=$(run_logged --label Probe --category DEV -- printf 'fixture output\n' 2>&1)

  assert_contains '[DEV]' "$output"
  assert_contains 'Probe: fixture output' "$output"
}

function test_run_logged_uses_executable_name_as_default_label() {
  local output
  output=$(run_logged --category SYS -- printf 'ok\n' 2>&1)

  assert_contains 'printf: ok' "$output"
}

function test_run_logged_rejects_missing_command() {
  assert_exec 'run_logged' --exit 2 --stderr-contains 'Usage: run_logged'
}

function test_run_logged_rejects_invalid_options() {
  assert_exec 'run_logged --invalid-option' --exit 2 --stderr-contains 'Usage: run_logged'
}
