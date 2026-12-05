#!/usr/bin/env bash

# shellcheck disable=SC2034

source_generator

function set_up() {
  FILTER=
  WIDTH=280
  HEIGHT=132
  WAVEFORM_HEIGHT=100
  AXIS_HEIGHT=32
  AXIS_FFMPEG=white
  BACKGROUND_FFMPEG='0x000000@0'
  MARKER_FFMPEG=yellow
  WAVEFORM_GEQ_OPTIONS=
  SHOWWAVES_BASE_COLOR=white
  AMPLITUDE_SCALE=lin
  SPLIT_CHANNEL=false
  SHOW_TIME_AXIS=false
  VIDEO_OUTPUT=false
  VIDEO_DURATION=65
  VIDEO_FPS=30
  START_TIME=1.25
  END_TIME=
}

function test_append_time_axis_builds_ticks_labels_and_minor_marks() {
  START_TIME=1.25
  VIDEO_DURATION=65
  WIDTH=280
  WAVEFORM_HEIGHT=100
  AXIS_FFMPEG=white
  FILTER='[marked]'

  append_time_axis marked '[video]'

  assert_successful_code
  assert_contains "drawbox=x=0:y=100:w=280:h=2" "$FILTER"
  assert_contains "text='0m01.3s'" "$FILTER"
  assert_contains "text='1m01.3s'" "$FILTER"
  assert_contains "x=w-text_w-2" "$FILTER"
  assert_contains "text='1m06.3s'" "$FILTER"
  assert_contains "null[video]" "$FILTER"
}

function test_append_time_axis_handles_fractional_duration_and_start_time() {
  START_TIME=0
  VIDEO_DURATION=8.5
  WIDTH=140
  WAVEFORM_HEIGHT=68
  FILTER=

  append_time_axis input '[axis]'

  assert_successful_code
  assert_contains "drawbox=x=0:y=68:w=140:h=2" "$FILTER"
  assert_contains "text='0m08.5s'" "$FILTER"
  assert_contains "null[axis]" "$FILTER"
}

function mock_not_video_output() {
  return 1
}

function test_build_filter_builds_static_image_filter() {
  bashunit::mock is_video_output mock_not_video_output

  OUTPUT='fixture.png'
  INPUT='fixture.wav'
  START_TIME=0
  END_TIME=
  SHOW_TIME_AXIS=false
  SPLIT_CHANNEL=false
  WIDTH=280
  HEIGHT=100

  build_filter

  assert_successful_code
  assert_same 'false' "$VIDEO_OUTPUT"
  assert_same '100' "$WAVEFORM_HEIGHT"
  assert_contains '[0:a:0]atrim=start=0' "$FILTER"
  assert_contains 'showwavespic=s=280x100' "$FILTER"
  assert_contains 'overlay=format=auto:alpha=straight' "$FILTER"
  assert_contains 'format=rgba' "$FILTER"
}

function test_build_filter_applies_end_time_and_geq_for_static_split_channels() {
  bashunit::mock is_video_output mock_not_video_output

  INPUT='fixture.wav'
  OUTPUT='fixture.png'
  START_TIME=2
  END_TIME=7
  SHOW_TIME_AXIS=false
  SPLIT_CHANNEL=true
  WIDTH=280
  HEIGHT=101
  WAVEFORM_HEIGHT=
  WAVEFORM_GEQ_OPTIONS="r='red':g='green':b='blue':a='alpha(X,Y)'"
  SHOWWAVES_BASE_COLOR=white

  build_filter

  assert_successful_code
  assert_contains '[0:a:0]atrim=start=2:end=7' "$FILTER"
  assert_contains 'channelsplit=channel_layout=stereo' "$FILTER"
  assert_contains 'showwavespic=s=280x51' "$FILTER"
  assert_contains 'showwavespic=s=280x50' "$FILTER"
  assert_contains 'vstack=inputs=2[waveform]' "$FILTER"
  assert_contains "geq=" "$FILTER"
}

function mock_video_output() {
  return 0
}

function mock_resolve_video_duration() {
  VIDEO_DURATION=10
}

function test_build_filter_builds_video_filter_with_marker() {
  bashunit::mock is_video_output mock_video_output
  bashunit::mock resolve_video_duration mock_resolve_video_duration

  INPUT='fixture.wav'
  OUTPUT='fixture.mp4'
  START_TIME=0
  END_TIME=
  SHOW_TIME_AXIS=false
  SPLIT_CHANNEL=false
  WIDTH=280
  HEIGHT=100

  build_filter

  assert_successful_code
  assert_same 'true' "$VIDEO_OUTPUT"
  assert_contains 'asplit=2[waveform_audio][output_audio]' "$FILTER"
  assert_contains 'd=10' "$FILTER"
  assert_contains "color=c='yellow':s=2x100" "$FILTER"
  assert_contains '(W-w)*t/10' "$FILTER"
  assert_contains '[marked]null[video]' "$FILTER"
}

function test_build_filter_builds_split_channel_video_filter() {
  bashunit::mock is_video_output mock_video_output
  bashunit::mock resolve_video_duration mock_resolve_video_duration

  INPUT='fixture.wav'
  OUTPUT='fixture.mkv'
  START_TIME=0
  END_TIME=
  SHOW_TIME_AXIS=false
  SPLIT_CHANNEL=true
  WIDTH=280
  HEIGHT=100

  build_filter

  assert_successful_code
  assert_contains 'channelsplit=channel_layout=stereo' "$FILTER"
  assert_contains 'showwavespic=s=280x50' "$FILTER"
  assert_contains 'vstack=inputs=2[waveform]' "$FILTER"
  assert_contains '[marked]null[video]' "$FILTER"
}

function mock_append_time_axis() {
  APPEND_AXIS_CALLS="${APPEND_AXIS_CALLS:+${APPEND_AXIS_CALLS}|}$1|$2"
  FILTER+="[axis-marker]"
}

function test_build_filter_uses_time_axis_for_static_output() {
  bashunit::mock is_video_output mock_not_video_output
  bashunit::mock resolve_video_duration mock_resolve_video_duration
  bashunit::mock append_time_axis mock_append_time_axis

  INPUT='fixture.wav'
  OUTPUT='fixture.png'
  START_TIME=5
  END_TIME=15
  SHOW_TIME_AXIS=true
  SPLIT_CHANNEL=false
  WIDTH=280
  HEIGHT=132
  AXIS_HEIGHT=32
  APPEND_AXIS_CALLS=

  build_filter

  assert_successful_code
  assert_same '100' "$WAVEFORM_HEIGHT"
  assert_same 'composite|' "$APPEND_AXIS_CALLS"
  assert_contains '[background][waveform]overlay=format=auto:alpha=straight' "$FILTER"
  assert_contains '[axis-marker]' "$FILTER"
}

function test_build_filter_uses_time_axis_for_video_output() {
  bashunit::mock is_video_output mock_video_output
  bashunit::mock resolve_video_duration mock_resolve_video_duration
  bashunit::mock append_time_axis mock_append_time_axis

  INPUT='fixture.wav'
  OUTPUT='fixture.webm'
  START_TIME=5
  END_TIME=15
  SHOW_TIME_AXIS=true
  SPLIT_CHANNEL=false
  WIDTH=280
  HEIGHT=132
  AXIS_HEIGHT=32
  APPEND_AXIS_CALLS=

  build_filter

  assert_successful_code
  assert_same 'true' "$VIDEO_OUTPUT"
  assert_same '100' "$WAVEFORM_HEIGHT"
  assert_same 'marked|[video]' "$APPEND_AXIS_CALLS"
  assert_contains '[composite][marker]overlay' "$FILTER"
  assert_contains '[axis-marker]' "$FILTER"
}
