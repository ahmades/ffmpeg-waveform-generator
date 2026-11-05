#!/usr/bin/env bash

set -euo pipefail

INPUT=
OUTPUT=
WIDTH=
HEIGHT=
AMPLITUDE_SCALE=
BACKGROUND_COLOR=
WAVEFORM_COLOR=
SPLIT_CHANNEL=
START_TIME=
END_TIME=

BACKGROUND_FFMPEG=
WAVEFORM_COLOR_FILTER=
SHOWWAVES_COLOR=white
FILTER=

function load_config() {
  local config_file="$1"
  INPUT=$(
    jq -er '
      if (.input | type) == "string" and (.input | test("\\S")) then
        .input
      else
        error("input must be specified as a non-empty string")
      end
    ' "$config_file"
  )
  OUTPUT=$(
    jq -er '
      if (.output | type) == "string" and (.output | test("\\S")) then
        .output
      else
        error("output must be specified as a non-empty string")
      end
    ' "$config_file"
  )
  WIDTH=$(
    jq -er '
      if .width == null then 600
      elif (.width | type) == "number" and .width > 0 then .width
      else error("width must be a non-negative number or null")
      end
    ' "$config_file"
  )
  HEIGHT=$(
    jq -er '
      if .height == null then 200
      elif (.height | type) == "number" and .height > 0 then .height
      else error("height must be a non-negative number or null")
      end
    ' "$config_file"
  )
  AMPLITUDE_SCALE=$(
    jq -er '
      (if .amplitude_scale == null then "lin" else .amplitude_scale end) as $scale
      | if ($scale | IN("lin", "log", "sqrt", "cbrt")) then $scale
        else error("amplitude_scale must be one of: lin, log, sqrt, cbrt")
        end
    ' "$config_file"
  )
  BACKGROUND_COLOR=$(
    jq -r '
      .background_color
      // .["background color"]
      // "rgba(0,0,0,0)"
    ' "$config_file"
  )
  WAVEFORM_COLOR=$(
    jq -r '
      .waveform_color
      // .["waveform_color color"]
      // "rgb(255, 255, 255)"
    ' "$config_file"
  )
  SPLIT_CHANNEL=$(
    jq -r '
      if .split_channel == null then false
      elif (.split_channel | type) == "boolean" then .split_channel
      else error("split_channel must be a boolean")
      end
    ' "$config_file"
  )
  START_TIME=$(
    jq -er '
      if .start_time == null then 0
      elif (.start_time | type) == "number" and .start_time >= 0 then .start_time
      else error("start_time must be a non-negative number")
      end
    ' "$config_file"
  )
  END_TIME=$(
    jq -er '
      if .end_time == null then ""
      elif (.end_time | type) == "number" and .end_time >= 0 then .end_time
      else error("end_time must be a non-negative number or null")
      end
    ' "$config_file"
  )
  QUIET=$(
    jq -r '
      if .quiet == null then true
      elif (.quiet | type) == "boolean" then .quiet
      else error("quiet must be a boolean")
      end
    ' "$config_file"
  )
}

function print_config_summary() {
  local end_time_label="$END_TIME"
  if [[ -z "$end_time_label" ]]; then
    end_time_label="end of input"
  fi

  printf 'Waveform configuration\n'
  printf '  %-18s %s\n' \
    'Input:' "$INPUT" \
    'Output:' "$OUTPUT" \
    'Dimensions:' "${WIDTH} x ${HEIGHT}" \
    'Amplitude scale:' "$AMPLITUDE_SCALE" \
    'Background color:' "$BACKGROUND_COLOR" \
    'Waveform color:' "$WAVEFORM_COLOR" \
    'Split channels:' "$SPLIT_CHANNEL" \
    'Time range:' "${START_TIME} to ${end_time_label}" \
    'Quiet:' "$QUIET"
}

function validate_dimensions() {
  ((WIDTH > 0 && HEIGHT > 0))
  if [[ "$SPLIT_CHANNEL" == "true" ]] && ((HEIGHT < 2)); then
    echo "Height must be at least 2 when split_channel is enabled." >&2
    exit 1
  fi
  if [[ -n "$END_TIME" ]] && jq -en --arg start "$START_TIME" --arg end "$END_TIME" '$end | tonumber > ($start | tonumber)' >/dev/null; then
    :
  elif [[ -n "$END_TIME" ]]; then
    echo "end_time must be greater than start_time." >&2
    exit 1
  fi
}

function is_ffmpeg_color_name() {
  local value="$1"
  [[ "$value" =~ ^[[:alpha:]]+$ ]] || return 1
  ffmpeg -nostdin -v error -f lavfi \
    -i "color=c=${value}:s=1x1:d=1" \
    -frames:v 1 -f null - >/dev/null 2>&1
}

function build_background_color() {
  local red
  local green
  local blue
  local alpha
  local rgb
  if [[ "$BACKGROUND_COLOR" =~ ^#?([[:xdigit:]]{6})([[:xdigit:]]{2})?$ ]]; then
    local hex=${BASH_REMATCH[1]}
    red=$((16#${hex:0:2}))
    green=$((16#${hex:2:2}))
    blue=$((16#${hex:4:2}))
    if [[ -n "${BASH_REMATCH[2]}" ]]; then
      alpha=$(jq -en --arg alpha "$((16#${BASH_REMATCH[2]}))" '$alpha | tonumber / 255')
    else
      alpha=1
    fi
  elif [[ "$BACKGROUND_COLOR" =~ ^rgb\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
    alpha=1
  elif [[ "$BACKGROUND_COLOR" =~ ^rgba\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]+([.][0-9]+)?)[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
    alpha=$(jq -en --arg alpha "${BASH_REMATCH[4]}" '$alpha | tonumber | select(. >= 0 and . <= 1)') || {
      echo "Background alpha must be between 0 and 1." >&2
      exit 1
    }
  elif is_ffmpeg_color_name "$BACKGROUND_COLOR"; then
    BACKGROUND_FFMPEG="$BACKGROUND_COLOR"
    return
  else
    echo "Invalid background_color '$BACKGROUND_COLOR'; use an FFmpeg color name, #RRGGBB, #RRGGBBAA, rgb(r,g,b), or rgba(r,g,b,a)." >&2
    exit 1
  fi

  if ((red > 255 || green > 255 || blue > 255)); then
    echo "Background RGB values must be between 0 and 255." >&2
    exit 1
  fi

  printf -v rgb '%02x%02x%02x' "$red" "$green" "$blue"
  BACKGROUND_FFMPEG="0x${rgb}@${alpha}"
}

function build_waveform_color() {
  local red
  local green
  local blue
  WAVEFORM_COLOR_FILTER=
  SHOWWAVES_COLOR=white
  if [[ "$WAVEFORM_COLOR" == "rainbow" ]]; then
    red="255*(0.5+0.5*cos(2*PI*X/W))"
    green="255*(0.5+0.5*cos(2*PI*X/W-2*PI/3))"
    blue="255*(0.5+0.5*cos(2*PI*X/W+2*PI/3))"
  elif [[ "$WAVEFORM_COLOR" =~ ^#?([[:xdigit:]]{6})$ ]]; then
    local hex=${BASH_REMATCH[1]}
    red=$((16#${hex:0:2}))
    green=$((16#${hex:2:2}))
    blue=$((16#${hex:4:2}))
  elif [[ "$WAVEFORM_COLOR" =~ ^rgb\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
  elif is_ffmpeg_color_name "$WAVEFORM_COLOR"; then
    SHOWWAVES_COLOR="$WAVEFORM_COLOR"
    return
  else
    echo "Invalid waveform_color '$WAVEFORM_COLOR'; use an FFmpeg color name, rainbow, rgb(r,g,b), or #RRGGBB." >&2
    exit 1
  fi

  if ((red > 255 || green > 255 || blue > 255)); then
    echo "Wave color RGB values must be between 0 and 255." >&2
    exit 1
  fi

  WAVEFORM_COLOR_FILTER="
    r='$red':
    g='$green':
    b='$blue':
    a='alpha(X,Y)'
  "
}

function build_filter() {
  local waveform_color_filter=",format=rgba"
  if [[ -n "$WAVEFORM_COLOR_FILTER" ]]; then
    waveform_color_filter+=",geq=${WAVEFORM_COLOR_FILTER}"
  fi

  FILTER="[0:a:0]atrim=start=${START_TIME}"
  if [[ -n "$END_TIME" ]]; then
    FILTER+=":end=${END_TIME}"
  fi
  FILTER+=",asetpts=PTS-STARTPTS[trimmed_audio];"
  FILTER+="color=c=${BACKGROUND_FFMPEG}:s=${WIDTH}x${HEIGHT}:r=1:d=1,format=rgba[background];"
  if [[ "$SPLIT_CHANNEL" == "true" ]]; then
    local top_height=$(((HEIGHT + 1) / 2))
    local bottom_height=$((HEIGHT / 2))
    FILTER+="[trimmed_audio]channelsplit=channel_layout=stereo[left_audio][right_audio];"
    FILTER+="[left_audio]showwavespic=s=${WIDTH}x${top_height}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[left_waveform];"
    FILTER+="[right_audio]showwavespic=s=${WIDTH}x${bottom_height}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[right_waveform];"
    FILTER+="[left_waveform][right_waveform]vstack=inputs=2[waveform];"
  else
    FILTER+="[trimmed_audio]showwavespic=s=${WIDTH}x${HEIGHT}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[waveform];"
  fi
  FILTER+="[background][waveform]overlay=format=auto:alpha=straight:shortest=1,format=rgba"
}

function generate_waveform() {
  local other_args=()
  if [[ "$QUIET" == "true" ]]; then
    other_args+=("-loglevel" "quiet")
  fi
  ffmpeg -y \
    -i "$INPUT" \
    -filter_complex "$FILTER" \
    -frames:v 1 \
    -update 1 \
    "${other_args[@]}" \
    "$OUTPUT"
  echo "Generated: $OUTPUT"
}

function main() {
  load_config "$1"
  validate_dimensions
  print_config_summary
  build_background_color
  build_waveform_color
  build_filter
  generate_waveform
}

main "$@"
