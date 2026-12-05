#!/usr/bin/env bash

source_generator

function set_up() {
  CONFIG_FILE=""
}

function test_parse_arguments_succeeds() {
  parse_arguments --config "$TEST_ROOT/fixtures/image.json"

  assert_successful_code
  assert_same "$TEST_ROOT/fixtures/image.json" "$CONFIG_FILE"
}

function test_parse_arguments_fails_due_to_invalid_option() {
  assert_exec '(parse_arguments --invalid-option)' \
    --exit 1 \
    --stderr-contains 'Usage:'
}

function test_parse_arguments_fails_due_to_positional_argument() {
  assert_exec "(parse_arguments --config '$TEST_ROOT/fixtures/image.json' extra)" \
    --exit 2 \
    --stderr-contains 'Unexpected positional argument: extra'
}

function test_parse_arguments_prints_usage_on_help() {
  assert_exec '(parse_arguments --help)' --exit 0 --stdout-contains 'Usage:'
  assert_exec '(parse_arguments --help)' --exit 0 --stdout-contains '--config PATH'
  assert_exec '(parse_arguments --help)' --exit 0 --stdout-contains '--help'
}

function test_parse_arguments_fails_without_config() {
  assert_exec '(parse_arguments)' \
    --exit 2 \
    --stderr-contains 'A config path is required'
}

function test_script_entry_point_prints_usage_for_help() {
  assert_exec "\"$REPO_ROOT/src/generate_waveform.sh\" --help" \
    --exit 0 \
    --stdout-contains 'Usage:'
}
