#!/usr/bin/env bash

source "${REPO_ROOT}/src/logging.sh"
source "${REPO_ROOT}/src/check_dependencies.sh"

function test_check_dependencies_accepts_installed_commands() {
  check_dependencies bash printf
  assert_successful_code
}

function test_check_dependencies_reports_missing_command_and_exits() {
  local output code
  set +e
  output=$(check_dependencies definitely_missing_test_dependency 2>&1)
  code=$?
  set -e

  assert_same '1' "$code"
  assert_contains 'Missing required dependencies:' "$output"
  assert_contains 'definitely_missing_test_dependency' "$output"
}
