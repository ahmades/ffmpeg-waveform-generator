#!/usr/bin/env bash

# shellcheck disable=SC2034

source_generator

function assert_dimensions_rejects() {
  local width="$1"
  local height="$2"
  local split_channel="$3"
  local show_time_axis="$4"

  assert_exec "bash -c 'set -e; source \"\$REPO_ROOT/src/generate_waveform.sh\"; WIDTH=$width; HEIGHT=$height; SPLIT_CHANNEL=$split_channel; SHOW_TIME_AXIS=$show_time_axis; END_TIME=; validate_dimensions'" --exit 1
}

function test_validate_dimensions_accepts_regular_image() {
  WIDTH=64
  HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  END_TIME=
  START_TIME=0

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_accepts_split_channel_height_two() {
  WIDTH=64
  HEIGHT=2
  SPLIT_CHANNEL=true
  SHOW_TIME_AXIS=false
  END_TIME=

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_accepts_time_axis_with_room() {
  WIDTH=64
  HEIGHT=33
  AXIS_HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=true
  END_TIME=

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_accepts_end_time_after_start() {
  WIDTH=64
  HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  START_TIME=2.5
  END_TIME=7.75

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_rejects_zero_or_negative_width() {
  for width in 0 -1; do
    assert_dimensions_rejects "$width" 32 false false
  done
}

function test_validate_dimensions_rejects_zero_or_negative_height() {
  for height in 0 -1; do
    assert_dimensions_rejects 64 "$height" false false
  done
}

function test_validate_dimensions_rejects_equal_end_time() {
  WIDTH=64
  HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  START_TIME=5
  END_TIME=5

  assert_exec '(validate_dimensions)' \
    --exit 1 \
    --stderr-contains 'end_time must be greater than start_time'
}

function test_validate_dimensions_rejects_end_time_before_start() {
  WIDTH=64
  HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  START_TIME=8
  END_TIME=3

  assert_exec '(validate_dimensions)' \
    --exit 1 \
    --stderr-contains 'end_time must be greater than start_time'
}

function test_validate_dimensions_accepts_disabled_optional_constraints() {
  WIDTH=64
  HEIGHT=1
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  END_TIME=
  START_TIME=0

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_accepts_split_channel_with_large_height() {
  WIDTH=64
  HEIGHT=100
  SPLIT_CHANNEL=true
  SHOW_TIME_AXIS=false
  END_TIME=

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_accepts_time_axis_with_exact_extra_height() {
  WIDTH=64
  HEIGHT=33
  AXIS_HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=true
  END_TIME=

  validate_dimensions
  assert_successful_code
}

function test_validate_dimensions_rejects_split_channel_height_one() {
  WIDTH=64
  HEIGHT=1
  SPLIT_CHANNEL=true
  SHOW_TIME_AXIS=false
  END_TIME=
  assert_exec '(validate_dimensions)' \
    --exit 1 \
    --stderr-contains 'Height must be at least 2 when split_channel is enabled.'
}

function test_validate_dimensions_rejects_time_axis_without_room() {
  WIDTH=64
  HEIGHT=32
  AXIS_HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=true
  END_TIME=
  assert_exec '(validate_dimensions)' \
    --exit 1 \
    --stderr-contains 'Height must be greater than 32 when show_time_axis is enabled.'
}

function test_validate_dimensions_rejects_invalid_end_time_even_when_jq_returns_no_result() {
  bashunit::mock jq 1
  WIDTH=64
  HEIGHT=32
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  START_TIME=2
  END_TIME=invalid

  assert_exec '(validate_dimensions)' \
    --exit 1 \
    --stderr-contains 'end_time must be greater than start_time'
}
