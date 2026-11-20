#!/usr/bin/env bash

set -euo pipefail

SF2="${SOUNDFONT:-}"
if [[ -z "$SF2" ]]; then
  printf 'Error SOUNDFONT is not set. It must point to a valid sound font file.\n'
  exit 1
fi

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
SAMPLE_DIR="$SCRIPT_DIR/sample"
INPUT_DIR="$SCRIPT_DIR/input"
OUTPUT_DIR="$SCRIPT_DIR/output"
CONFIG_DIR="$SCRIPT_DIR/config"

source "$SCRIPT_DIR/../src/check_dependencies.sh"

DEPENDENCIES=(abc2midi fluidsynth ffmpeg envsubst)

INPUT_AUDIO_FORMATS=("wav" "mp3" "ogg" "flac")
OUTPUT_IMAGE_FORMATS=("png" "jpeg" "webp" "avif")
OUTPUT_VIDEO_FORMATS=("avi" "mkv" "mov" "mp4" "webm")

# create output dirs (they are all ignored in the root .gitignore)
mkdir -p "$SAMPLE_DIR/midi"
mkdir -p "$INPUT_DIR"
mkdir -p "$OUTPUT_DIR"
mkdir -p "$CONFIG_DIR/matrix"


check_dependencies "${DEPENDENCIES[@]}"

cd "$SCRIPT_DIR" || exit 1

# convert sample from abc to midi
abc2midi "$SAMPLE_DIR/abc/sample.abc" -o "$SAMPLE_DIR/midi/sample.mid"

# convert midi to wav
fluidsynth \
  --no-midi-in \
  --no-shell \
  --fast-render "$INPUT_DIR/sample.wav" \
  --sample-rate 44100 \
  "$SF2" \
  "$SAMPLE_DIR/midi/sample.mid"

# convert wav to the remaining input formats
for format in "${INPUT_AUDIO_FORMATS[@]}"; do
  if [[ "$format" != "wav" ]]; then
    ffmpeg -y -i "$INPUT_DIR/sample.wav" "$INPUT_DIR/sample.$format"
  fi
done

# generate config matrix
for input_audio_format in "${INPUT_AUDIO_FORMATS[@]}"; do
  export INPUT_AUDIO_FORMAT="$input_audio_format"
  # images
  for output_image_format in "${OUTPUT_IMAGE_FORMATS[@]}"; do
    export OUTPUT_IMAGE_FORMAT="$output_image_format"
    envsubst '$INPUT_AUDIO_FORMAT $OUTPUT_IMAGE_FORMAT' \
		  <"$CONFIG_DIR/template/config_image_template.json" \
		  >"$CONFIG_DIR/matrix/config_${input_audio_format}_to_${output_image_format}.json"
  done
  # videos
  for output_video_format in "${OUTPUT_VIDEO_FORMATS[@]}"; do
    export OUTPUT_VIDEO_FORMAT="$output_video_format"
    envsubst '$INPUT_AUDIO_FORMAT $OUTPUT_VIDEO_FORMAT' \
		  <"$CONFIG_DIR/template/config_video_template.json" \
		  >"$CONFIG_DIR/matrix/config_${input_audio_format}_to_${output_video_format}.json"
  done
done

for config in "$CONFIG_DIR"/matrix/config_*_to_*.json; do
  "$SCRIPT_DIR/../src/generate_waveform.sh" --config "$config"
done
