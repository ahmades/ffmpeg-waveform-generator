#!/usr/bin/env bash

source "$(pwd)/src/logging.sh"

function test_log_formats_category_and_timestamp() {
  local output
  output=$(log INFO 'Generated: %s' 'wave.png' 2>&1)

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
  local output_file="$TEST_ROOT/fixtures/run_logged_label.txt"
  run_logged --label Probe --category DEV -- printf 'fixture output\n' >"$output_file" 2>&1
  local output
  output=$(cat "$output_file")

  assert_contains '[DEV]' "$output"
  assert_contains 'Probe: fixture output' "$output"
}

function test_run_logged_uses_executable_name_as_default_label() {
  local output_file="$TEST_ROOT/fixtures/run_logged_default.txt"
  run_logged --category SYS -- printf 'ok\n' >"$output_file" 2>&1
  local output
  output=$(cat "$output_file")

  assert_contains 'printf: ok' "$output"
}

function test_run_logged_rejects_missing_command() {
  local code
  set +e
  run_logged >/dev/null 2>&1
  code=$?
  set -e

  assert_same '2' "$code"
}
