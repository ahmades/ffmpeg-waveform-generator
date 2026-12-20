#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ASSET_DIR=${DEMO_ASSET_DIR:-$(cd -- "$SCRIPT_DIR/../assets" && pwd)}
OUTPUT_DIR=${DEMO_OUTPUT_DIR:-/tmp/ffmpeg-wave-form-generator-demo-basic}
CONTAINER_OUTPUT_DIR=${DEMO_CONTAINER_OUTPUT_DIR:-/tmp/ffmpeg-wave-form-generator-demo-basic}
IMAGE=${DEMO_IMAGE:-ghcr.io/ahmades/ffmpeg-waveform-generator:latest}

mkdir -p "$OUTPUT_DIR"

# Generate image
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --volume "$ASSET_DIR:/assets:ro" \
  --volume "$OUTPUT_DIR:$CONTAINER_OUTPUT_DIR" \
  --workdir /assets/config \
  "$IMAGE" \
  --config /assets/config/config_image.json

# Generate video
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --volume "$ASSET_DIR:/assets:ro" \
  --volume "$OUTPUT_DIR:$CONTAINER_OUTPUT_DIR" \
  --workdir /assets/config \
  "$IMAGE" \
  --config /assets/config/config_video.json
