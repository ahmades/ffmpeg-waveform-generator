#!/usr/bin/env bash

# shellcheck disable=SC2034

source_generator

function set_up() {
  INPUT='fixture.wav'
  OUTPUT='fixture.png'
  START_TIME=0
  END_TIME=
  VIDEO_DURATION=
  unset MOCK_INPUT_DURATION MOCK_RESOLVED_DURATION
}

function mock_mimetype() {
  case "${*: -1}" in
    *.avi | *.AVI | *.avif | *.AVIF | *.mkv | *.MKV | *.mov | *.MOV | *.mp4 | *.MP4 | *.webm | *.WEBM)
      printf 'video/test'
      ;;
    *)
      printf 'image/png'
      ;;
  esac
}

function test_is_video_output_recognizes_supported_extensions() {
  bashunit::mock mimetype mock_mimetype

  for output in fixture.avi fixture.avif fixture.MKV fixture.mov fixture.mp4 fixture.webm; do
    OUTPUT="$output"
    is_video_output
    assert_successful_code
  done

  for output in fixture.png fixture.jpg fixture.webp fixture.flac fixture.wav; do
    OUTPUT="$output"
    is_video_output
    assert_unsuccessful_code
  done
}

function mock_ffprobe_duration() {
  printf '%s\n' "${MOCK_INPUT_DURATION:-10}"
}

function mock_ffprobe_failure() {
  return 1
}

function mock_ffprobe_empty() {
  printf ''
}

function mock_jq_duration() {
  printf '%s\n' "${MOCK_RESOLVED_DURATION:-10}"
}

function mock_jq_failure() {
  return 1
}

function mock_ffprobe_fixture_duration() {
  printf '1.000000\n'
}

function mock_jq_fixture_resolved_duration() {
  printf '1\n'
}

function assert_resolve_video_duration_fails() {
  local expected_message="$1"
  assert_exec '(resolve_video_duration)' --exit 1 --stderr-contains "$expected_message"
}

function test_resolve_video_duration_uses_full_input() {
  MOCK_INPUT_DURATION=12.75
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=0
  END_TIME=

  resolve_video_duration

  assert_successful_code
  assert_same '12.75' "$VIDEO_DURATION"
}

function test_resolve_video_duration_applies_start_time() {
  MOCK_INPUT_DURATION=12.75
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=2.25
  END_TIME=

  resolve_video_duration

  assert_successful_code
  assert_same '10.5' "$VIDEO_DURATION"
}

function test_resolve_video_duration_caps_duration_at_end_time() {
  MOCK_INPUT_DURATION=30
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=5
  END_TIME=12

  resolve_video_duration

  assert_successful_code
  assert_same '7' "$VIDEO_DURATION"
}

function test_resolve_video_duration_caps_duration_at_input_end() {
  MOCK_INPUT_DURATION=8.5
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=2
  END_TIME=20

  resolve_video_duration

  assert_successful_code
  assert_same '6.5' "$VIDEO_DURATION"
}

function test_resolve_video_duration_accepts_integer_duration() {
  MOCK_INPUT_DURATION=10
  MOCK_RESOLVED_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  bashunit::mock jq mock_jq_duration
  START_TIME=0
  END_TIME=

  resolve_video_duration

  assert_successful_code
  assert_same '10' "$VIDEO_DURATION"
}

function test_resolve_video_duration_accepts_fractional_duration() {
  MOCK_INPUT_DURATION=10.75
  MOCK_RESOLVED_DURATION=8.125
  bashunit::mock ffprobe mock_ffprobe_duration
  bashunit::mock jq mock_jq_duration
  START_TIME=2.625
  END_TIME=10.75

  resolve_video_duration

  assert_successful_code
  assert_same '8.125' "$VIDEO_DURATION"
}

function test_resolve_video_duration_rejects_unreadable_probe_output() {
  bashunit::mock ffprobe mock_ffprobe_failure
  assert_resolve_video_duration_fails 'Could not determine input duration for the time axis or video marker.'
}

function test_resolve_video_duration_rejects_invalid_probe_output() {
  MOCK_INPUT_DURATION=N/A
  bashunit::mock ffprobe mock_ffprobe_duration
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_zero_duration() {
  MOCK_INPUT_DURATION=0
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=0
  END_TIME=
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_end_equal_to_start() {
  MOCK_INPUT_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=5
  END_TIME=5
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_invalid_start_time() {
  MOCK_INPUT_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=N/A
  END_TIME=
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_range_at_input_end() {
  MOCK_INPUT_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=10
  END_TIME=
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_end_before_start() {
  MOCK_INPUT_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  START_TIME=8
  END_TIME=5
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_empty_probe_output() {
  bashunit::mock ffprobe mock_ffprobe_empty
  START_TIME=0
  END_TIME=
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_rejects_jq_failure() {
  MOCK_INPUT_DURATION=10
  bashunit::mock ffprobe mock_ffprobe_duration
  bashunit::mock jq mock_jq_failure
  assert_resolve_video_duration_fails 'The selected input range has no measurable duration.'
}

function test_resolve_video_duration_with_real_audio_fixture() {
  INPUT="$TEST_ROOT/fixtures/sample.wav"
  START_TIME=0
  END_TIME=
  VIDEO_DURATION=
  assert_file_exists "$INPUT"
  resolve_video_duration

  assert_successful_code
  assert_same '1' "$VIDEO_DURATION"
}

function test_resolve_video_duration_uses_mocked_probe_and_calculation() {
  bashunit::mock ffprobe mock_ffprobe_fixture_duration
  bashunit::mock jq mock_jq_fixture_resolved_duration
  INPUT='fixture.wav'
  START_TIME=0
  END_TIME=

  resolve_video_duration

  assert_successful_code
  assert_same '1' "$VIDEO_DURATION"
}

function test_probe_input_duration_returns_ffprobe_output() {
  MOCK_INPUT_DURATION=12.75
  bashunit::mock ffprobe mock_ffprobe_duration

  local duration
  duration=$(probe_input_duration)

  assert_successful_code
  assert_same '12.75' "$duration"
}

function test_probe_input_duration_propagates_probe_failure() {
  bashunit::mock ffprobe mock_ffprobe_failure

  assert_exec 'probe_input_duration' --exit 1
}

function test_calculate_video_duration_returns_integer_duration() {
  MOCK_RESOLVED_DURATION=10
  bashunit::mock jq mock_jq_duration
  START_TIME=0
  END_TIME=

  local duration
  duration=$(calculate_video_duration 10)

  assert_successful_code
  assert_same '10' "$duration"
}

function test_calculate_video_duration_returns_fractional_duration() {
  MOCK_RESOLVED_DURATION=8.125
  bashunit::mock jq mock_jq_duration
  START_TIME=2.625
  END_TIME=10.75

  local duration
  duration=$(calculate_video_duration 10.75)

  assert_successful_code
  assert_same '8.125' "$duration"
}

function test_calculate_video_duration_propagates_calculation_failure() {
  bashunit::mock jq mock_jq_failure
  START_TIME=5
  END_TIME=5

  assert_exec 'calculate_video_duration 10' --exit 1
}

function mock_probe_duration_failure() {
  return 1
}

function mock_calculate_duration_success() {
  printf '7\n'
}

function mock_calculate_duration_failure() {
  return 1
}

function test_resolve_video_duration_stops_when_probe_fails() {
  bashunit::mock probe_input_duration mock_probe_duration_failure

  assert_exec '(resolve_video_duration)' \
    --exit 1 \
    --stderr-contains 'Could not determine input duration'
}

function test_resolve_video_duration_stops_when_calculation_fails() {
  bashunit::mock probe_input_duration mock_ffprobe_duration
  bashunit::mock calculate_video_duration mock_calculate_duration_failure

  assert_exec '(resolve_video_duration)' \
    --exit 1 \
    --stderr-contains 'The selected input range has no measurable duration'
}

function test_resolve_video_duration_assigns_calculated_duration() {
  bashunit::mock probe_input_duration mock_ffprobe_duration
  bashunit::mock calculate_video_duration mock_calculate_duration_success

  resolve_video_duration

  assert_successful_code
  assert_same '7' "$VIDEO_DURATION"
}
