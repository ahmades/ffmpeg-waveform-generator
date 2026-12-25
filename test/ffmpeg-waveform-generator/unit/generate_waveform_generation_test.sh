#!/usr/bin/env bash

# shellcheck disable=SC2034

source_generator

# shellcheck disable=SC2034
function set_up() {
  GENERATE_WAVEFORM_CALLS=()
}

function mock_run_logged_capture() {
  GENERATE_WAVEFORM_CALLS+=("run_logged $*")
}

function mock_run_logged_failure() {
  return 1
}

function mock_log_capture() {
  GENERATE_WAVEFORM_CALLS+=("log $*")
}

function test_generate_waveform_builds_static_image_command_quietly() {
  QUIET=true
  VIDEO_OUTPUT=false
  INPUT='fixture.wav'
  FILTER='fixture-filter'
  OUTPUT='fixture.png'
  bashunit::mock run_logged mock_run_logged_capture
  bashunit::mock log mock_log_capture

  generate_waveform

  assert_same '2' "${#GENERATE_WAVEFORM_CALLS[@]}"
  assert_same 'run_logged --label FFmpeg -- ffmpeg -y -i fixture.wav -filter_complex fixture-filter -loglevel quiet -frames:v 1 -update 1 fixture.png' "${GENERATE_WAVEFORM_CALLS[0]}"
  assert_same 'log INFO Generated: %s fixture.png' "${GENERATE_WAVEFORM_CALLS[1]}"
}

function test_generate_waveform_builds_static_image_command_verbose() {
  QUIET=false
  VIDEO_OUTPUT=false
  INPUT='fixture.wav'
  FILTER='fixture-filter'
  OUTPUT='fixture.png'
  bashunit::mock run_logged mock_run_logged_capture
  bashunit::mock log mock_log_capture

  generate_waveform

  assert_same '2' "${#GENERATE_WAVEFORM_CALLS[@]}"
  assert_same 'run_logged --label FFmpeg -- ffmpeg -y -i fixture.wav -filter_complex fixture-filter -frames:v 1 -update 1 fixture.png' "${GENERATE_WAVEFORM_CALLS[0]}"
  assert_same 'log INFO Generated: %s fixture.png' "${GENERATE_WAVEFORM_CALLS[1]}"
}

function test_generate_waveform_builds_video_command() {
  QUIET=true
  VIDEO_OUTPUT=true
  INPUT='fixture.mp3'
  FILTER='video-filter'
  OUTPUT='fixture.mp4'
  bashunit::mock run_logged mock_run_logged_capture
  bashunit::mock log mock_log_capture

  generate_waveform

  assert_same '2' "${#GENERATE_WAVEFORM_CALLS[@]}"
  assert_same 'run_logged --label FFmpeg -- ffmpeg -y -i fixture.mp3 -filter_complex video-filter -loglevel quiet -map [video] -map [output_audio] -shortest fixture.mp4' "${GENERATE_WAVEFORM_CALLS[0]}"
  assert_same 'log INFO Generated: %s fixture.mp4' "${GENERATE_WAVEFORM_CALLS[1]}"
}

function test_generate_waveform_accepts_case_insensitive_rainbow_color() {
  assert_exec \
    "(WAVEFORM_COLOR=RaINbOW; build_waveform_color; printf \"%s\" \"\$WAVEFORM_GEQ_OPTIONS\")" \
    --exit 0 \
    --stdout-contains "r='255*(0.5+0.5*cos(2*PI*X/W))'"
}

function test_generate_waveform_propagates_ffmpeg_failure() {
  local status=0
  QUIET=true
  VIDEO_OUTPUT=false
  INPUT='missing.wav'
  FILTER='fixture-filter'
  OUTPUT='fixture.png'
  bashunit::mock run_logged mock_run_logged_failure
  bashunit::mock log mock_log_capture

  generate_waveform || status=$?

  assert_same '1' "$status"
  assert_same '0' "${#GENERATE_WAVEFORM_CALLS[@]}"
}
