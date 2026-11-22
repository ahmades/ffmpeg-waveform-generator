#!/usr/bin/env bash

function set_up_before_script() {
  mkdir -p "$TEST_ROOT/fixtures/output"
  rm -f "$TEST_ROOT/fixtures/output.png" "$TEST_ROOT/fixtures/output.mp4"
}

function test_generate_static_png_fixture() {
  src/generate_waveform.sh --config "$TEST_ROOT/fixtures/image.json" >/dev/null 2>&1
  assert_successful_code
  assert_file_exists "$TEST_ROOT/fixtures/output.png"
}

function test_generated_png_has_expected_dimensions() {
  src/generate_waveform.sh --config "$TEST_ROOT/fixtures/image.json" >/dev/null 2>&1
  assert_successful_code

  local dimensions
  dimensions=$(ffprobe -v error -show_entries stream=width,height -of csv=p=0 "$TEST_ROOT/fixtures/output.png")
  assert_same '64,32' "$dimensions"
}

function test_generate_video_fixture() {
  src/generate_waveform.sh --config "$TEST_ROOT/fixtures/video.json" >/dev/null 2>&1
  assert_successful_code
  assert_file_exists "$TEST_ROOT/fixtures/output.mp4"
}

function test_generated_video_has_audio_and_expected_dimensions() {
  src/generate_waveform.sh --config "$TEST_ROOT/fixtures/video.json" >/dev/null 2>&1
  assert_successful_code

  local dimensions streams
  dimensions=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$TEST_ROOT/fixtures/output.mp4")
  streams=$(ffprobe -v error -show_entries stream=codec_type -of csv=p=0 "$TEST_ROOT/fixtures/output.mp4")

  assert_same '64,64' "$dimensions"
  assert_contains 'audio' "$streams"
  assert_contains 'video' "$streams"
}
