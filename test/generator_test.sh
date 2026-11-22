#!/usr/bin/env bash

source_generator

function set_up() {
  CONFIG_FILE=""
}

function test_is_video_output_recognizes_supported_extensions() {
  OUTPUT='fixture.MKV'
  is_video_output
  assert_successful_code

  OUTPUT='fixture.png'
  is_video_output
  assert_unsuccessful_code
}

function test_load_config_applies_defaults() {
  cat >"$TEST_ROOT/fixtures/defaults.json" <<'JSON'
{"input":"fixture.wav","output":"fixture.png"}
JSON
  CONFIG_FILE="$TEST_ROOT/fixtures/defaults.json"
  load_config

  assert_same '600' "$WIDTH"
  assert_same '200' "$HEIGHT"
  assert_same 'lin' "$AMPLITUDE_SCALE"
  assert_same 'false' "$SPLIT_CHANNEL"
  assert_same '0' "$START_TIME"
  assert_same '' "$END_TIME"
}

function test_load_config_preserves_fixture_values() {
  CONFIG_FILE="$TEST_ROOT/fixtures/image.json"
  load_config

  assert_same '64' "$WIDTH"
  assert_same '32' "$HEIGHT"
  assert_same 'lin' "$AMPLITUDE_SCALE"
  assert_same 'rgb(0,0,0)' "$BACKGROUND_COLOR"
  assert_same 'false' "$SHOW_TIME_AXIS"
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

function test_validate_dimensions_rejects_split_channel_height_one() {
  set +e
  (
    WIDTH=64
    HEIGHT=1
    SPLIT_CHANNEL=true
    SHOW_TIME_AXIS=false
    END_TIME=
    validate_dimensions
  ) >/dev/null 2>&1
  local code=$?
  set -e

  assert_same '1' "$code"
}

function test_validate_dimensions_rejects_time_axis_without_room() {
  set +e
  (
    WIDTH=64
    HEIGHT=32
    AXIS_HEIGHT=32
    SPLIT_CHANNEL=false
    SHOW_TIME_AXIS=true
    END_TIME=
    validate_dimensions
  ) >/dev/null 2>&1
  local code=$?
  set -e

  assert_same '1' "$code"
}

function test_format_axis_time_without_fraction() {
  assert_same '1m05s' "$(format_axis_time 650)"
}

function test_format_axis_time_with_fraction() {
  assert_same '0m01.5s' "$(format_axis_time 15)"
}

function test_build_color_accepts_hex() {
  build_color waveform_color '#336699'

  assert_same '0x336699@1' "$COLOR_FFMPEG"
}

function test_build_color_accepts_rgba() {
  build_color background_color 'rgba(10,20,30,0.25)'

  assert_same '0x0a141e@0.25' "$COLOR_FFMPEG"
}

function test_build_waveform_color_uses_rainbow() {
  WAVEFORM_COLOR=rainbow
  build_waveform_color

  assert_contains '255*(0.5+0.5*cos' "$WAVEFORM_GEQ_OPTIONS"
}
