#!/usr/bin/env bash

source_generator

# shellcheck disable=SC2034
function set_up() {
  DEPENDENCIES=(getopt ffmpeg ffprobe jq mimetype)
}

function mock_main_check_dependencies() {
  printf 'check_dependencies %s\n' "$*"
}

function mock_main_parse_arguments() {
  printf 'parse_arguments %s\n' "$*"
}

function mock_main_load_config() {
  printf 'load_config\n'
}

function mock_main_validate_dimensions() {
  printf 'validate_dimensions\n'
}

function mock_main_print_config_summary() {
  printf 'print_config_summary\n'
}

function mock_main_build_colors() {
  printf 'build_colors\n'
}

function mock_main_build_filter() {
  printf 'build_filter\n'
}

function mock_main_generate_waveform() {
  printf 'generate_waveform\n'
}

function mock_main_fail_dependency_check() {
  printf 'check_dependencies %s\n' "$*"
  exit 1
}

function mock_main_fail_load_config() {
  printf 'load_config\n'
  exit 1
}

function mock_main_fail_dimension_validation() {
  printf 'validate_dimensions\n'
  exit 1
}

function mock_main_fail_build_colors() {
  printf 'build_colors\n'
  exit 1
}

function mock_main_fail_build_filter() {
  printf 'build_filter\n'
  return 1
}

function mock_main_fail_generate_waveform() {
  printf 'generate_waveform\n'
  return 1
}

function mock_all_main_functions() {
  bashunit::mock check_dependencies mock_main_check_dependencies
  bashunit::mock parse_arguments mock_main_parse_arguments
  bashunit::mock load_config mock_main_load_config
  bashunit::mock validate_dimensions mock_main_validate_dimensions
  bashunit::mock print_config_summary mock_main_print_config_summary
  bashunit::mock build_colors mock_main_build_colors
  bashunit::mock build_filter mock_main_build_filter
  bashunit::mock generate_waveform mock_main_generate_waveform
}

function test_main_runs_complete_successful_pipeline() {
  assert_exec '(mock_all_main_functions; main --config fixture.json)' \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config\nvalidate_dimensions\nprint_config_summary\nbuild_colors\nbuild_filter\ngenerate_waveform'
}

function test_main_uses_only_configured_dependencies() {
  assert_exec '(DEPENDENCIES=(getopt jq ffmpeg); mock_all_main_functions; main -c fixture.json)' \
    --stdout $'check_dependencies getopt jq ffmpeg\nparse_arguments -c fixture.json\nload_config\nvalidate_dimensions\nprint_config_summary\nbuild_colors\nbuild_filter\ngenerate_waveform'
}

function test_main_stops_when_dependency_check_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_fail_dependency_check; main --config fixture.json)' \
    --exit 1 \
    --stdout 'check_dependencies getopt ffmpeg ffprobe jq mimetype'
}

function test_main_stops_when_loading_config_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_check_dependencies; bashunit::mock parse_arguments mock_main_parse_arguments; bashunit::mock load_config mock_main_fail_load_config; main --config fixture.json)' \
    --exit 1 \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config'
}

function test_main_stops_when_dimension_validation_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_check_dependencies; bashunit::mock parse_arguments mock_main_parse_arguments; bashunit::mock load_config mock_main_load_config; bashunit::mock validate_dimensions mock_main_fail_dimension_validation; main --config fixture.json)' \
    --exit 1 \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config\nvalidate_dimensions'
}

function test_main_stops_when_building_colors_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_check_dependencies; bashunit::mock parse_arguments mock_main_parse_arguments; bashunit::mock load_config mock_main_load_config; bashunit::mock validate_dimensions mock_main_validate_dimensions; bashunit::mock print_config_summary mock_main_print_config_summary; bashunit::mock build_colors mock_main_fail_build_colors; main --config fixture.json)' \
    --exit 1 \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config\nvalidate_dimensions\nprint_config_summary\nbuild_colors'
}

function test_main_stops_when_building_filter_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_check_dependencies; bashunit::mock parse_arguments mock_main_parse_arguments; bashunit::mock load_config mock_main_load_config; bashunit::mock validate_dimensions mock_main_validate_dimensions; bashunit::mock print_config_summary mock_main_print_config_summary; bashunit::mock build_colors mock_main_build_colors; bashunit::mock build_filter mock_main_fail_build_filter; main --config fixture.json)' \
    --exit 1 \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config\nvalidate_dimensions\nprint_config_summary\nbuild_colors\nbuild_filter'
}

function test_main_stops_when_generation_fails() {
  assert_exec '(bashunit::mock check_dependencies mock_main_check_dependencies; bashunit::mock parse_arguments mock_main_parse_arguments; bashunit::mock load_config mock_main_load_config; bashunit::mock validate_dimensions mock_main_validate_dimensions; bashunit::mock print_config_summary mock_main_print_config_summary; bashunit::mock build_colors mock_main_build_colors; bashunit::mock build_filter mock_main_build_filter; bashunit::mock generate_waveform mock_main_fail_generate_waveform; main --config fixture.json)' \
    --exit 1 \
    --stdout $'check_dependencies getopt ffmpeg ffprobe jq mimetype\nparse_arguments --config fixture.json\nload_config\nvalidate_dimensions\nprint_config_summary\nbuild_colors\nbuild_filter\ngenerate_waveform'
}
