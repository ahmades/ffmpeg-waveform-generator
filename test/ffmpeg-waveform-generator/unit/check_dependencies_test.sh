#!/usr/bin/env bash

source "${REPO_ROOT}/src/logging.sh"
source "${REPO_ROOT}/src/check_dependencies.sh"

function test_check_dependencies_accepts_installed_commands() {
  check_dependencies bash printf
  assert_successful_code
}

function test_check_dependencies_reports_missing_command_and_exits() {
  assert_exec '(check_dependencies definitely_missing_test_dependency)' \
    --exit 1 \
    --stderr-contains 'Missing required dependencies: definitely_missing_test_dependency'
}
