#!/usr/bin/env bash

function set_up() {
  create_test_tmp_dir
  TEST_IMAGE_CONFIG="$TEST_TMP_DIR/image.json"
  TEST_VIDEO_CONFIG="$TEST_TMP_DIR/video.json"
  TEST_IMAGE_OUTPUT="$TEST_TMP_DIR/output.png"
  TEST_VIDEO_OUTPUT="$TEST_TMP_DIR/output.mp4"
  jq --arg input "$TEST_ROOT/fixtures/sample.wav" --arg output "$TEST_IMAGE_OUTPUT" \
    '.input = $input | .output = $output' \
    "$TEST_ROOT/fixtures/image.json" > "$TEST_IMAGE_CONFIG"
  jq --arg input "$TEST_ROOT/fixtures/sample.wav" --arg output "$TEST_VIDEO_OUTPUT" \
    '.input = $input | .output = $output' \
    "$TEST_ROOT/fixtures/video.json" > "$TEST_VIDEO_CONFIG"
}

function tear_down() {
  remove_test_tmp_dir
}

function test_generate_static_png_fixture() {
  assert_exec "\"$REPO_ROOT/src/generate_waveform.sh\" --config \"$TEST_IMAGE_CONFIG\""
  assert_file_exists "$TEST_IMAGE_OUTPUT"
}

function test_generated_png_has_expected_dimensions() {
  assert_exec "\"$REPO_ROOT/src/generate_waveform.sh\" --config \"$TEST_IMAGE_CONFIG\""
  assert_exec "ffprobe -v error -show_entries stream=width,height -of csv=p=0 \"$TEST_IMAGE_OUTPUT\"" --stdout '64,32'
}

function test_generate_video_fixture() {
  assert_exec "\"$REPO_ROOT/src/generate_waveform.sh\" --config \"$TEST_VIDEO_CONFIG\""
  assert_file_exists "$TEST_VIDEO_OUTPUT"
}

function test_generated_video_has_audio_and_expected_dimensions() {
  assert_exec "\"$REPO_ROOT/src/generate_waveform.sh\" --config \"$TEST_VIDEO_CONFIG\""
  assert_exec "ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 \"$TEST_VIDEO_OUTPUT\"" --stdout '64,64'
  assert_exec "ffprobe -v error -show_entries stream=codec_type -of csv=p=0 \"$TEST_VIDEO_OUTPUT\"" --stdout-contains 'audio'
  assert_exec "ffprobe -v error -show_entries stream=codec_type -of csv=p=0 \"$TEST_VIDEO_OUTPUT\"" --stdout-contains 'video'
}

function test_example_runner_generates_requested_formats() {
  local work_dir="$TEST_TMP_DIR/example-work"
  local input_format output_format expected_format output_file
  local image_formats=(png jpeg)
  local image_media_formats=(PNG JPEG)
  local video_formats=(avi mkv mov mp4)
  local video_media_formats=(AVI Matroska 'MPEG-4' 'MPEG-4')

  assert_file_exists '/usr/share/soundfonts/FluidR3_GM.sf2'
  assert_command_available mediainfo
  assert_exec "SOUNDFONT=/usr/share/soundfonts/FluidR3_GM.sf2 VIDEO_END_TIME=1 MAX_PARALLEL_JOBS=3 \"$REPO_ROOT/example/run_example.sh\" run --work-dir \"$work_dir\" -a wav,mp3,ogg,flac -i png,jpeg -v avi,mkv,mov,mp4"

  for input_format in wav mp3 ogg flac; do
    for index in "${!image_formats[@]}"; do
      output_format="${image_formats[$index]}"
      expected_format="${image_media_formats[$index]}"
      output_file="$work_dir/output/waveform_from_${input_format}.${output_format}"

      assert_file_exists "$output_file"
      assert_exec "mediainfo --Inform=\"General;%Format%\" \"$output_file\"" --stdout "$expected_format"
    done

    for index in "${!video_formats[@]}"; do
      output_format="${video_formats[$index]}"
      expected_format="${video_media_formats[$index]}"
      output_file="$work_dir/output/waveform_from_${input_format}.${output_format}"

      assert_file_exists "$output_file"
      assert_exec "mediainfo --Inform=\"General;%Format%\" \"$output_file\"" --stdout "$expected_format"
    done
  done
}
