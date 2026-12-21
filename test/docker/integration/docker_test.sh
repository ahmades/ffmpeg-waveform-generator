#!/usr/bin/env bash

function set_up() {
  create_test_tmp_dir
  TEST_ASSET_DIR="$TEST_TMP_DIR/assets"
  TEST_OUTPUT_DIR="$TEST_TMP_DIR/output"
  TEST_CONTAINER_OUTPUT_DIR=/tmp/ffmpeg-waveform-generator-docker-test
  mkdir -p "$TEST_ASSET_DIR" "$TEST_OUTPUT_DIR"
  cp -a "$REPO_ROOT/demo/basic/assets/." "$TEST_ASSET_DIR/"

  jq --arg output "$TEST_CONTAINER_OUTPUT_DIR/output.png" '.output = $output' \
    "$TEST_ASSET_DIR/config/config_image.json" > "$TEST_TMP_DIR/config_image.json"
  mv "$TEST_TMP_DIR/config_image.json" "$TEST_ASSET_DIR/config/config_image.json"
  jq --arg output "$TEST_CONTAINER_OUTPUT_DIR/output.mp4" '.output = $output' \
    "$TEST_ASSET_DIR/config/config_video.json" > "$TEST_TMP_DIR/config_video.json"
  mv "$TEST_TMP_DIR/config_video.json" "$TEST_ASSET_DIR/config/config_video.json"
}

function tear_down() {
  remove_test_tmp_dir
}

function test_docker_demo_generates_png_and_video() {
  unset -f docker 2> /dev/null || true
  local test_image=${DEMO_IMAGE:-}
  if [[ -z "$test_image" ]]; then
    local local_test_image=ffmpeg-waveform-generator:pre-commit
    if docker image inspect "$local_test_image" > /dev/null 2>&1; then
      test_image=$local_test_image
    else
      test_image=ghcr.io/ahmades/ffmpeg-waveform-generator:latest
    fi
  fi
  assert_exec "env DEMO_IMAGE=\"$test_image\" DEMO_ASSET_DIR=\"$TEST_ASSET_DIR\" DEMO_OUTPUT_DIR=\"$TEST_OUTPUT_DIR\" DEMO_CONTAINER_OUTPUT_DIR=\"$TEST_CONTAINER_OUTPUT_DIR\" \"$REPO_ROOT/demo/basic/docker/run.sh\""
  assert_exec "find \"$TEST_OUTPUT_DIR\" -maxdepth 1 -type f -print | wc -l" --stdout '2'
  assert_file_exists "$TEST_OUTPUT_DIR/output.png"
  assert_file_exists "$TEST_OUTPUT_DIR/output.mp4"
  assert_exec "ffprobe -v error -show_entries stream=codec_name,width,height -of csv=p=0 \"$TEST_OUTPUT_DIR/output.png\"" --stdout 'png,1600,400'
  assert_exec "ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 \"$TEST_OUTPUT_DIR/output.mp4\"" --stdout '1600,400'
  assert_exec "ffprobe -v error -show_entries stream=codec_type -of csv=p=0 \"$TEST_OUTPUT_DIR/output.mp4\"" --stdout-contains 'audio'
}
