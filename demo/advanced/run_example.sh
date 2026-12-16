#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

# shellcheck disable=SC1091
source "$SCRIPT_DIR/../../src/check_dependencies.sh"

ASSET_DIR="$SCRIPT_DIR/assets"
ASSET_SAMPLE_DIR="$ASSET_DIR/sample"
ASSET_CONFIG_DIR="$ASSET_DIR/config"

DEPENDENCIES=(abc2midi fluidsynth ffmpeg envsubst parallel jq)

: "${VIDEO_END_TIME:=10}"
: "${MAX_PARALLEL_JOBS:=1}"

WORK_DIR=""
INPUT_AUDIO_FORMATS=("wav" "mp3" "ogg" "flac")
OUTPUT_IMAGE_FORMATS=("png" "jpeg" "webp" "avif")
OUTPUT_VIDEO_FORMATS=("avi" "mkv" "mov" "mp4" "webm")

function generate_input() {
  # convert sample from abc to midi
  abc2midi "$ASSET_SAMPLE_DIR/sample.abc" -o "$WORK_SAMPLE_DIR/sample.mid"

  # convert midi to wav
  fluidsynth \
    --no-midi-in \
    --no-shell \
    --fast-render "$WORK_INPUT_DIR/sample.wav" \
    --sample-rate 44100 \
    "$SOUNDFONT" \
    "$WORK_SAMPLE_DIR/sample.mid"

  # convert wav to the remaining input formats
  for format in "${INPUT_AUDIO_FORMATS[@]}"; do
    if [[ "$format" != "wav" ]]; then
      ffmpeg -y -i "$WORK_INPUT_DIR/sample.wav" "$WORK_INPUT_DIR/sample.$format"
    fi
  done
}

function generate_configs() {
  for input_audio_format in "${INPUT_AUDIO_FORMATS[@]}"; do
    export INPUT_AUDIO_FORMAT="$input_audio_format"
    # images
    for output_image_format in "${OUTPUT_IMAGE_FORMATS[@]}"; do
      export OUTPUT_IMAGE_FORMAT="$output_image_format"
      # shellcheck disable=SC2016
      envsubst '$WORK_DIR_JSON $INPUT_AUDIO_FORMAT $OUTPUT_IMAGE_FORMAT' \
        < "$ASSET_CONFIG_DIR/config_image_template.json" \
        > "$WORK_CONFIG_DIR/config_${input_audio_format}_to_${output_image_format}.json"
      unset OUTPUT_IMAGE_FORMAT
    done
    # videos
    export VIDEO_END_TIME
    for output_video_format in "${OUTPUT_VIDEO_FORMATS[@]}"; do
      export OUTPUT_VIDEO_FORMAT="$output_video_format"
      # shellcheck disable=SC2016
      envsubst '$WORK_DIR_JSON $INPUT_AUDIO_FORMAT $OUTPUT_VIDEO_FORMAT' \
        < "$ASSET_CONFIG_DIR/config_video_template.json" \
        | jq --argjson end_time "$VIDEO_END_TIME" '.end_time = $end_time' \
          > "$WORK_CONFIG_DIR/config_${input_audio_format}_to_${output_video_format}.json"
      unset OUTPUT_VIDEO_FORMAT
    done
  done
}

function generate_waveforms() {
  parallel \
    --jobs "$MAX_PARALLEL_JOBS" \
    --group \
    "$SCRIPT_DIR/../../src/generate_waveform.sh" --config {} \
    ::: "$WORK_CONFIG_DIR"/config_*_to_*.json
}

function parse_run_args() {
  local parsed_options

  if ! parsed_options=$(
    getopt \
      -o w:a:i:v: \
      --long work-dir:,input-audio-formats:,output-image-formats:,output-video-formats: \
      -- "$@"
  ); then
    run_logged --category INFO -- usage
    exit 1
  fi
  eval set -- "$parsed_options"

  while [[ "$1" != "--" ]]; do
    case "$1" in
      -w | --work-dir)
        WORK_DIR="$2"
        shift 2
        ;;
      -a | --input-audio-formats)
        IFS=',' read -r -a INPUT_AUDIO_FORMATS <<< "$2"
        shift 2
        ;;
      -i | --output-image-formats)
        IFS=',' read -r -a OUTPUT_IMAGE_FORMATS <<< "$2"
        shift 2
        ;;
      -v | --output-video-formats)
        IFS=',' read -r -a OUTPUT_VIDEO_FORMATS <<< "$2"
        shift 2
        ;;
    esac
  done

  shift
  if [[ $# -ne 0 ]]; then
    printf 'Unexpected positional argument: %s\n' "$1" >&2
    usage >&2
    exit 2
  fi

  configure_work_dir
}

function parse_clean_args() {
  local parsed_options

  if ! parsed_options=$(getopt -o w: --long work-dir: -- "$@"); then
    usage >&2
    exit 2
  fi
  eval set -- "$parsed_options"

  while [[ "$1" != "--" ]]; do
    case "$1" in
      -w | --work-dir)
        WORK_DIR="$2"
        shift 2
        ;;
    esac
  done

  shift
  if [[ $# -ne 0 ]]; then
    printf 'Unexpected positional argument: %s\n' "$1" >&2
    usage >&2
    exit 2
  fi

  configure_work_dir
}

function configure_work_dir() {
  if [[ -z "$WORK_DIR" ]]; then
    printf 'Error: --work-dir is required.\n' >&2
    usage >&2
    exit 2
  fi

  WORK_DIR=$(realpath -m -- "$WORK_DIR")
  if [[ "$WORK_DIR" == "/" ]]; then
    printf 'Error: work directory cannot be /.\n' >&2
    exit 2
  fi

  WORK_INPUT_DIR="$WORK_DIR/input"
  WORK_OUTPUT_DIR="$WORK_DIR/output"
  WORK_CONFIG_DIR="$WORK_DIR/config"
  WORK_SAMPLE_DIR="$WORK_DIR/sample"
}

function clean_generated_files() {
  local directory="$1"
  local pattern="$2"

  if [[ -d "$directory" ]]; then
    find "$directory" -maxdepth 1 -type f -name "$pattern" -print -delete
  fi
}

function clean() {
  parse_clean_args "$@"

  printf 'Cleaning generated files in %s...\n' "$WORK_DIR"
  clean_generated_files "$WORK_SAMPLE_DIR" 'sample.mid'
  clean_generated_files "$WORK_INPUT_DIR" 'sample.*'
  clean_generated_files "$WORK_CONFIG_DIR" 'config_*_to_*.json'
  clean_generated_files "$WORK_OUTPUT_DIR" 'waveform_from_*.*'
  printf 'Done\n'
}

function run() {
  parse_run_args "$@"

  if [[ -z "${SOUNDFONT:-}" ]]; then
    printf 'Error SOUNDFONT is not set. It must point to a valid sound font file.\n'
    exit 1
  fi

  check_dependencies "${DEPENDENCIES[@]}"

  WORK_DIR_JSON=$(jq -rn --arg path "$WORK_DIR" '$path | @json | ltrimstr("\"") | rtrimstr("\"")')
  export WORK_DIR_JSON

  # Create generated-artifact directories under the selected work directory.
  mkdir -p "$WORK_SAMPLE_DIR" "$WORK_INPUT_DIR" "$WORK_OUTPUT_DIR" "$WORK_CONFIG_DIR"

  cd "$SCRIPT_DIR" || exit 1
  generate_input
  generate_configs
  generate_waveforms
}

function usage() {
  printf '\nUsage: %s clean --work-dir PATH | run --work-dir PATH [OPTIONS] | help\n' "${0##*/}"

  printf '\nCommands (mutually exclusive):\n'
  printf '  clean --work-dir PATH  Remove generated files from PATH\n'
  printf '  run --work-dir PATH    Generate waveforms under PATH\n'
  printf '  help                   Show this help message\n'

  printf '\nOptions:\n'
  printf '  -w, --work-dir PATH                Required for clean and run; no default\n'
  printf '  -a, --input-audio-formats  FORMATS  Comma-separated input formats (default: wav,mp3,ogg,flac)\n'
  printf '  -i, --output-image-formats FORMATS  Comma-separated image formats (default: png,jpeg,webp,avif)\n'
  printf '  -v, --output-video-formats FORMATS  Comma-separated video formats (default: avi,mkv,mov,mp4,webm)\n'
}

function main() {
  case "${1:-}" in
    clean)
      shift
      clean "$@"
      exit 0
      ;;
    run)
      shift
      run "$@"
      exit 0
      ;;
    help)
      shift
      if [[ $# -ne 0 ]]; then
        usage
        exit 2
      fi
      usage
      exit 0
      ;;
    *)
      run_logged --category INFO -- usage
      exit 1
      ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
