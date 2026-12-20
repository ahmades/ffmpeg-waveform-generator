#!/usr/bin/env bash

source_generator

function set_up() {
  CONFIG_FILE=""
  create_test_tmp_dir
}

function tear_down() {
  remove_test_tmp_dir
}

function write_test_config() {
  CONFIG_FILE="$TEST_TMP_DIR/load_config.json"
  printf '%s\n' "$1" > "$CONFIG_FILE"
}

function assert_load_config_fails() {
  assert_exec 'load_config' --exit 1
}

function test_load_config_applies_all_defaults() {
  write_test_config '{"input":"fixture.wav","output":"fixture.png"}'
  load_config

  assert_same 'fixture.wav' "$INPUT"
  assert_same 'fixture.png' "$OUTPUT"
  assert_same '600' "$WIDTH"
  assert_same '200' "$HEIGHT"
  assert_same 'lin' "$AMPLITUDE_SCALE"
  assert_same 'rgba(0,0,0,0)' "$BACKGROUND_COLOR"
  assert_same 'rgb(255, 255, 255)' "$WAVEFORM_COLOR"
  assert_same 'white' "$AXIS_COLOR"
  assert_same 'yellow' "$MARKER_COLOR"
  assert_same 'false' "$SPLIT_CHANNEL"
  assert_same '0' "$START_TIME"
  assert_same '' "$END_TIME"
  assert_same 'false' "$SHOW_TIME_AXIS"
  assert_same 'true' "$QUIET"
}

function test_load_config_loads_complete_config() {
  CONFIG_FILE="$TEST_ROOT/fixtures/video.json"
  load_config

  assert_same 'test/ffmpeg-waveform-generator/fixtures/sample.wav' "$INPUT"
  assert_same 'test/ffmpeg-waveform-generator/fixtures/output.mp4' "$OUTPUT"
  assert_same '64' "$WIDTH"
  assert_same '64' "$HEIGHT"
  assert_same 'sqrt' "$AMPLITUDE_SCALE"
  assert_same 'rgb(0,0,0)' "$BACKGROUND_COLOR"
  assert_same 'rainbow' "$WAVEFORM_COLOR"
  assert_same 'white' "$AXIS_COLOR"
  assert_same 'yellow' "$MARKER_COLOR"
  assert_same 'true' "$SPLIT_CHANNEL"
  assert_same '0' "$START_TIME"
  assert_same '1' "$END_TIME"
  assert_same 'true' "$SHOW_TIME_AXIS"
  assert_same 'true' "$QUIET"
}

function test_load_config_supports_legacy_background_alias() {
  write_test_config '{"input":"fixture.wav","output":"fixture.png","background color":"rgba(1,2,3,0.5)"}'
  load_config
  assert_same 'rgba(1,2,3,0.5)' "$BACKGROUND_COLOR"
}

function test_load_config_supports_legacy_waveform_alias() {
  write_test_config '{"input":"fixture.wav","output":"fixture.png","waveform_color color":"orange"}'
  load_config
  assert_same 'orange' "$WAVEFORM_COLOR"
}

function test_load_config_rejects_invalid_input() {
  write_test_config '{"input":"  ","output":"fixture.png"}'
  assert_load_config_fails
}

function test_load_config_rejects_invalid_output() {
  write_test_config '{"input":"fixture.wav","output":false}'
  assert_load_config_fails
}

function test_load_config_rejects_invalid_dimensions() {
  for config in \
    '{"input":"fixture.wav","output":"fixture.png","width":0}' \
    '{"input":"fixture.wav","output":"fixture.png","width":"64"}' \
    '{"input":"fixture.wav","output":"fixture.png","height":-1}' \
    '{"input":"fixture.wav","output":"fixture.png","height":false}'; do
    write_test_config "$config"
    assert_load_config_fails
  done
}

function test_load_config_rejects_invalid_amplitude_scale() {
  for scale in '"median"' '12' 'true'; do
    write_test_config "{\"input\":\"fixture.wav\",\"output\":\"fixture.png\",\"amplitude_scale\":$scale}"
    assert_load_config_fails
  done
}

function test_load_config_rejects_invalid_boolean_fields() {
  for field in split_channel show_time_axis quiet; do
    write_test_config "{\"input\":\"fixture.wav\",\"output\":\"fixture.png\",\"$field\":\"true\"}"
    assert_load_config_fails
  done
}

function test_load_config_rejects_invalid_time_ranges() {
  for config in \
    '{"input":"fixture.wav","output":"fixture.png","start_time":-1}' \
    '{"input":"fixture.wav","output":"fixture.png","start_time":"0"}' \
    '{"input":"fixture.wav","output":"fixture.png","end_time":-1}' \
    '{"input":"fixture.wav","output":"fixture.png","end_time":"1"}'; do
    write_test_config "$config"
    assert_load_config_fails
  done
}

function test_print_config_summary_displays_complete_configuration() {
  INPUT='fixture.wav'
  OUTPUT='fixture.mp4'
  WIDTH=128
  HEIGHT=64
  AMPLITUDE_SCALE='cbrt'
  BACKGROUND_COLOR='rgb(0,0,0)'
  WAVEFORM_COLOR='rainbow'
  AXIS_COLOR='#FFFFFF'
  MARKER_COLOR='yellow'
  SPLIT_CHANNEL=true
  START_TIME=5
  END_TIME=15
  SHOW_TIME_AXIS=true
  QUIET=false

  local output
  output=$(print_config_summary 2>&1)

  assert_contains 'Waveform configuration' "$output"
  assert_contains 'Input:' "$output"
  assert_contains 'fixture.wav' "$output"
  assert_contains 'Output:' "$output"
  assert_contains 'fixture.mp4' "$output"
  assert_contains 'Dimensions:' "$output"
  assert_contains '128 x 64' "$output"
  assert_contains 'Amplitude scale:' "$output"
  assert_contains 'cbrt' "$output"
  assert_contains 'Background color:' "$output"
  assert_contains 'rgb(0,0,0)' "$output"
  assert_contains 'Waveform color:' "$output"
  assert_contains 'rainbow' "$output"
  assert_contains 'Axis color:' "$output"
  assert_contains '#FFFFFF' "$output"
  assert_contains 'Marker color:' "$output"
  assert_contains 'yellow' "$output"
  assert_contains 'Split channels:' "$output"
  assert_contains 'true' "$output"
  assert_contains 'Time range:' "$output"
  assert_contains '5 to 15' "$output"
  assert_contains 'Time axis:' "$output"
  assert_contains 'Quiet:' "$output"
  assert_contains 'false' "$output"
}

function test_print_config_summary_uses_end_of_input_for_null_end_time() {
  INPUT='fixture.wav'
  OUTPUT='fixture.png'
  WIDTH=600
  HEIGHT=200
  AMPLITUDE_SCALE='lin'
  BACKGROUND_COLOR='rgba(0,0,0,0)'
  WAVEFORM_COLOR='rgb(255, 255, 255)'
  AXIS_COLOR='white'
  MARKER_COLOR='yellow'
  SPLIT_CHANNEL=false
  START_TIME=0
  END_TIME=
  SHOW_TIME_AXIS=false
  QUIET=true

  local output
  output=$(print_config_summary 2>&1)

  assert_contains 'Time range:' "$output"
  assert_contains '0 to end of input' "$output"
}

function mock_incomplete_jq_output() {
  printf 'incomplete\n'
}

function test_load_config_accepts_all_amplitude_scales() {
  for scale in lin log sqrt cbrt; do
    write_test_config "{\"input\":\"fixture.wav\",\"output\":\"fixture.png\",\"amplitude_scale\":\"$scale\"}"
    load_config
    assert_same "$scale" "$AMPLITUDE_SCALE"
  done
}

function test_load_config_rejects_incomplete_jq_output() {
  bashunit::mock jq mock_incomplete_jq_output
  write_test_config '{"input":"fixture.wav","output":"fixture.png"}'
  assert_load_config_fails
}
