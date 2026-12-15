#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/../../.." && pwd)
CONFIG_DIR="$SCRIPT_DIR/../assets/config"
OUTPUT_DIR=/tmp/ffmpeg-wave-form-generator-demo-basic

mkdir -p "$OUTPUT_DIR"
cd "$CONFIG_DIR"

# Generate image
"$REPO_ROOT/src/generate_waveform.sh" --config ./config_image.json

# Generate video
"$REPO_ROOT/src/generate_waveform.sh" --config ./config_video.json
