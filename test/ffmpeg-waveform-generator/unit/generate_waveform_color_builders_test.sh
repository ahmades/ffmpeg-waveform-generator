#!/usr/bin/env bash

# shellcheck disable=SC2034

source_generator

function set_up() {
  WAVEFORM_GEQ_OPTIONS=
  SHOWWAVES_BASE_COLOR=white
  COLOR_FFMPEG=
  BACKGROUND_COLOR=
  AXIS_COLOR=
  MARKER_COLOR=
  WAVEFORM_COLOR=
  BACKGROUND_FFMPEG=
  AXIS_FFMPEG=
  MARKER_FFMPEG=
  BUILD_COLOR_CALLS=
  BUILD_WAVEFORM_COLOR_CALLS=0
}

function test_build_color_accepts_ffmpeg_color_name() {
  bashunit::mock is_ffmpeg_color_name 0

  build_color axis_color white

  assert_successful_code
  assert_same 'white' "$COLOR_FFMPEG"
}

function test_build_color_accepts_hex_without_alpha() {
  bashunit::mock is_ffmpeg_color_name 1

  build_color waveform_color '#336699'

  assert_successful_code
  assert_same '0x336699@1' "$COLOR_FFMPEG"
}

function test_build_color_accepts_hex_with_alpha() {
  bashunit::mock is_ffmpeg_color_name 1

  build_color waveform_color '33669980'

  assert_successful_code
  assert_same '0x336699@0.5019607843137255' "$COLOR_FFMPEG"
}

function test_build_color_accepts_rgb() {
  bashunit::mock is_ffmpeg_color_name 1

  build_color marker_color 'rgb(10, 20, 30)'

  assert_successful_code
  assert_same '0x0a141e@1' "$COLOR_FFMPEG"
}

function test_build_color_accepts_rgba() {
  bashunit::mock is_ffmpeg_color_name 1

  build_color background_color 'rgba(10,20,30,0.25)'

  assert_successful_code
  assert_same '0x0a141e@0.25' "$COLOR_FFMPEG"
}

function test_build_color_rejects_invalid_format() {
  bashunit::mock is_ffmpeg_color_name 1

  assert_exec "build_color axis_color 'not a valid color'" --exit 1
}

function test_build_color_rejects_rgba_alpha_above_one() {
  bashunit::mock is_ffmpeg_color_name 1

  assert_exec "build_color axis_color 'rgba(10,20,30,1.5)'" --exit 1
}

function test_build_color_rejects_rgb_channel_above255() {
  bashunit::mock is_ffmpeg_color_name 1

  assert_exec "build_color marker_color 'rgb(256,20,30)'" --exit 1
}

function test_build_waveform_color_configures_rainbow_geq() {
  WAVEFORM_COLOR=rainbow

  build_waveform_color

  assert_same 'white' "$SHOWWAVES_BASE_COLOR"
  assert_contains "r='255*(0.5+0.5*cos(2*PI*X/W))'" "$WAVEFORM_GEQ_OPTIONS"
  assert_contains "g='255*(0.5+0.5*cos(2*PI*X/W-2*PI/3))'" "$WAVEFORM_GEQ_OPTIONS"
  assert_contains "b='255*(0.5+0.5*cos(2*PI*X/W+2*PI/3))'" "$WAVEFORM_GEQ_OPTIONS"
  assert_contains "a='alpha(X,Y)'" "$WAVEFORM_GEQ_OPTIONS"
}

function test_build_waveform_color_accepts_named_color() {
  bashunit::mock is_ffmpeg_color_name 0
  WAVEFORM_COLOR=white

  build_waveform_color

  assert_same 'white' "$SHOWWAVES_BASE_COLOR"
  assert_same '' "$WAVEFORM_GEQ_OPTIONS"
}

function test_build_waveform_color_accepts_hex_color() {
  bashunit::mock is_ffmpeg_color_name 1
  WAVEFORM_COLOR='#336699'

  build_waveform_color

  assert_same '0x336699@1' "$SHOWWAVES_BASE_COLOR"
  assert_same '' "$WAVEFORM_GEQ_OPTIONS"
}

function test_build_waveform_color_exits_for_invalid_color() {
  bashunit::mock is_ffmpeg_color_name 1
  WAVEFORM_COLOR='not a valid color'

  assert_exec '(build_waveform_color)' --exit 1
}

function mock_build_colors() {
  BUILD_COLOR_CALLS="${BUILD_COLOR_CALLS:+${BUILD_COLOR_CALLS}|}$1 $2"
  case "$1" in
    background_color) COLOR_FFMPEG='0x000000@0.25' ;;
    axis_color) COLOR_FFMPEG='white' ;;
    marker_color) COLOR_FFMPEG='yellow' ;;
  esac
}

function mock_successful_waveform_color() {
  BUILD_WAVEFORM_COLOR_CALLS=$((BUILD_WAVEFORM_COLOR_CALLS + 1))
}

function test_build_colors_resolves_all_standard_colors() {
  BACKGROUND_COLOR='rgba(0,0,0,0.25)'
  AXIS_COLOR='white'
  MARKER_COLOR='yellow'
  WAVEFORM_COLOR='rainbow'

  bashunit::mock build_color mock_build_colors
  bashunit::mock build_waveform_color mock_successful_waveform_color

  build_colors

  assert_same 'background_color rgba(0,0,0,0.25)|axis_color white|marker_color yellow' "$BUILD_COLOR_CALLS"
  assert_same '1' "$BUILD_WAVEFORM_COLOR_CALLS"
  assert_same '0x000000@0.25' "$BACKGROUND_FFMPEG"
  assert_same 'white' "$AXIS_FFMPEG"
  assert_same 'yellow' "$MARKER_FFMPEG"
}

function mock_failing_build_color() {
  BUILD_COLOR_CALLS="${BUILD_COLOR_CALLS:+${BUILD_COLOR_CALLS}|}$1 $2"
  case "$1" in
    background_color) BACKGROUND_FFMPEG='0x000000@0.25' ;;
    axis_color) AXIS_FFMPEG='white' ;;
    marker_color) return 1 ;;
  esac
}

function mock_failed_waveform_color() {
  BUILD_WAVEFORM_COLOR_CALLS=$((BUILD_WAVEFORM_COLOR_CALLS + 1))
}

function test_build_colors_stops_on_invalid_color() {
  BACKGROUND_COLOR='black'
  AXIS_COLOR='white'
  MARKER_COLOR='invalid'
  WAVEFORM_COLOR='rainbow'

  bashunit::mock build_color mock_failing_build_color
  bashunit::mock build_waveform_color mock_failed_waveform_color

  assert_exec 'build_colors' --exit 1
  assert_same 'background_color black|axis_color white|marker_color invalid' "$BUILD_COLOR_CALLS"
  assert_same '0' "$BUILD_WAVEFORM_COLOR_CALLS"
}

function test_is_ffmpeg_color_name_accepts_valid_name() {
  bashunit::mock ffmpeg 0

  is_ffmpeg_color_name white

  assert_successful_code
}

function test_is_ffmpeg_color_name_rejects_unknown_name() {
  bashunit::mock ffmpeg 1

  assert_exec 'is_ffmpeg_color_name notacolor' --exit 1
}

function test_is_ffmpeg_color_name_rejects_non_alphabetic_value() {
  bashunit::spy ffmpeg

  assert_exec "is_ffmpeg_color_name '#336699'" --exit 1
  assert_have_never_been_called ffmpeg
}
