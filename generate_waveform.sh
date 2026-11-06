#!/usr/bin/env bash

set -euo pipefail

INPUT=
OUTPUT=
WIDTH=
HEIGHT=
AMPLITUDE_SCALE=
BACKGROUND_COLOR=
WAVEFORM_COLOR=
AXIS_COLOR=
MARKER_COLOR=
SPLIT_CHANNEL=
START_TIME=
END_TIME=
SHOW_TIME_AXIS=false

BACKGROUND_FFMPEG=
AXIS_FFMPEG=
MARKER_FFMPEG=
COLOR_FFMPEG=
WAVEFORM_COLOR_FILTER=
SHOWWAVES_COLOR=white
FILTER=
VIDEO_OUTPUT=false
VIDEO_DURATION=
WAVEFORM_HEIGHT=
AXIS_HEIGHT=32
VIDEO_FPS=60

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
  AXIS_COLOR=$(jq -r '.axis_color // "white"' "$config_file")
  MARKER_COLOR=$(jq -r '.marker_color // "yellow"' "$config_file")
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
  SHOW_TIME_AXIS=$(
    jq -r '
      if .show_time_axis == null then false
      elif (.show_time_axis | type) == "boolean" then .show_time_axis
      else error("show_time_axis must be a boolean")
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
    'Axis color:' "$AXIS_COLOR" \
    'Marker color:' "$MARKER_COLOR" \
    'Split channels:' "$SPLIT_CHANNEL" \
    'Time range:' "${START_TIME} to ${end_time_label}" \
    'Time axis:' "$SHOW_TIME_AXIS" \
    'Quiet:' "$QUIET"
}

function validate_dimensions() {
  ((WIDTH > 0 && HEIGHT > 0))
  if [[ "$SPLIT_CHANNEL" == "true" ]] && ((HEIGHT < 2)); then
    echo "Height must be at least 2 when split_channel is enabled." >&2
    exit 1
  fi
  if [[ "$SHOW_TIME_AXIS" == "true" ]] && ((HEIGHT <= AXIS_HEIGHT)); then
    echo "Height must be greater than ${AXIS_HEIGHT} when show_time_axis is enabled." >&2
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

function is_video_output() {
  local extension="${OUTPUT##*.}"
  extension=${extension,,}
  [[ "$extension" =~ ^(avi|m4v|mkv|mov|mp4|webm)$ ]]
}

function resolve_video_duration() {
  local input_duration
  input_duration=$(ffprobe -v error -show_entries format=duration \
    -of default=noprint_wrappers=1:nokey=1 "$INPUT") || {
    echo "Could not determine input duration for the time axis or video marker." >&2
    exit 1
  }
  VIDEO_DURATION=$(jq -ner \
    --arg input "$input_duration" \
    --arg start "$START_TIME" \
    --arg end "$END_TIME" \
    '($input | tonumber) as $input_duration
     | ($start | tonumber) as $start
     | (if $end == "" then $input_duration else [$input_duration, ($end | tonumber)] | min end) as $finish
     | select($finish > $start)
     | $finish - $start' 2>/dev/null) || {
    echo "The selected input range has no measurable duration." >&2
    exit 1
  }
}

function format_axis_time() {
  local total_tenths="$1"
  local total_seconds=$((total_tenths / 10))
  local fraction=$((total_tenths % 10))
  if ((fraction == 0)); then
    printf '%dm%02ds' "$((total_seconds / 60))" "$((total_seconds % 60))"
  else
    printf '%dm%02d.%ds' "$((total_seconds / 60))" "$((total_seconds % 60))" "$fraction"
  fi
}

function append_time_axis() {
  local input_label="$1"
  local output_label="$2"
  local duration_seconds target_ticks raw_step tick_step candidate
  local tick position label_time label x_expression previous_position minor_position

  duration_seconds=$(jq -nr --arg duration "$VIDEO_DURATION" '$duration | tonumber | floor')
  target_ticks=$((WIDTH / 140))
  ((target_ticks >= 2)) || target_ticks=2
  raw_step=$(jq -nr --arg duration "$VIDEO_DURATION" --arg ticks "$target_ticks" '($duration | tonumber) / ($ticks | tonumber) | ceil')
  tick_step=$raw_step
  for candidate in 1 2 5 10 15 30 60 120 300 600 900 1800 3600 7200 18000 36000; do
    if ((candidate >= raw_step)); then
      tick_step=$candidate
      break
    fi
  done
  FILTER+="[${input_label}]drawbox=x=0:y=${WAVEFORM_HEIGHT}:w=${WIDTH}:h=2:color='${AXIS_FFMPEG}':t=fill,"
  previous_position=0
  for ((tick = 0; tick < duration_seconds; tick += tick_step)); do
    position=$(jq -nr --arg tick "$tick" --arg duration "$VIDEO_DURATION" --arg width "$WIDTH" '($tick | tonumber) / ($duration | tonumber) * ($width | tonumber) | round')
    FILTER+="drawbox=x=${position}:y=${WAVEFORM_HEIGHT}:w=2:h=9:color='${AXIS_FFMPEG}':t=fill,"
    if ((tick == 0)); then
      label_time=$(jq -nr --arg start "$START_TIME" '($start | tonumber) * 10 | round')
      x_expression=2
    else
      label_time=$(jq -nr --arg start "$START_TIME" --arg tick "$tick" '(($start | tonumber) + ($tick | tonumber)) * 10 | round')
      x_expression="${position}-text_w/2"
    fi
    label=$(format_axis_time "$label_time")
    FILTER+="drawtext=text='${label}':x=${x_expression}:y=${WAVEFORM_HEIGHT}+12:fontsize=12:fontcolor='${AXIS_FFMPEG}':box=1:boxcolor=black@0.55:boxborderw=2,"

    if ((tick > 0)); then
      for minor in 1 2 3; do
        minor_position=$((previous_position + (position - previous_position) * minor / 4))
        FILTER+="drawbox=x=${minor_position}:y=${WAVEFORM_HEIGHT}:w=1:h=5:color='${AXIS_FFMPEG}':t=fill,"
      done
    fi
    previous_position=$position
  done

  for minor in 1 2 3; do
    minor_position=$((previous_position + (WIDTH - previous_position) * minor / 4))
    FILTER+="drawbox=x=${minor_position}:y=${WAVEFORM_HEIGHT}:w=1:h=5:color='${AXIS_FFMPEG}':t=fill,"
  done
  label_time=$(jq -nr --arg start "$START_TIME" --arg duration "$VIDEO_DURATION" '(($start | tonumber) + ($duration | tonumber)) * 10 | round')
  label=$(format_axis_time "$label_time")
  FILTER+="drawbox=x=${WIDTH}-2:y=${WAVEFORM_HEIGHT}:w=2:h=9:color='${AXIS_FFMPEG}':t=fill,"
  FILTER+="drawtext=text='${label}':x=w-text_w-2:y=${WAVEFORM_HEIGHT}+12:fontsize=12:fontcolor='${AXIS_FFMPEG}':box=1:boxcolor=black@0.55:boxborderw=2,"
  FILTER+="null${output_label}"
}

function build_ffmpeg_color() {
  local value="$1"
  local label="$2"
  local red green blue alpha=1 rgb is_preset=false

  if is_ffmpeg_color_name "$value"; then
    COLOR_FFMPEG="$value"
    is_preset=true
  elif [[ "$value" =~ ^#?([[:xdigit:]]{6})([[:xdigit:]]{2})?$ ]]; then
    local hex=${BASH_REMATCH[1]}
    red=$((16#${hex:0:2}))
    green=$((16#${hex:2:2}))
    blue=$((16#${hex:4:2}))
    if [[ -n "${BASH_REMATCH[2]}" ]]; then
      alpha=$(jq -en --arg alpha "$((16#${BASH_REMATCH[2]}))" '$alpha | tonumber / 255') || return 1
    fi
  elif [[ "$value" =~ ^rgb\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
  elif [[ "$value" =~ ^rgba\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]+([.][0-9]+)?)[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
    alpha=$(jq -en --arg alpha "${BASH_REMATCH[4]}" '$alpha | tonumber | select(. >= 0 and . <= 1)') || {
      echo "${label} alpha must be between 0 and 1." >&2
      return 1
    }
  else
    echo "Invalid ${label} '$value'; use an FFmpeg color name, RRGGBB, RRGGBBAA, rgb(r,g,b), or rgba(r,g,b,a)." >&2
    return 1
  fi

  if [[ "$is_preset" == "false" ]]; then
    if ((red > 255 || green > 255 || blue > 255)); then
      echo "${label} RGB values must be between 0 and 255." >&2
      return 1
    fi
    printf -v rgb '%02x%02x%02x' "$red" "$green" "$blue"
    COLOR_FFMPEG="0x${rgb}@${alpha}"
  fi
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

  if [[ "$WAVEFORM_COLOR" != "rainbow" ]] && ((red > 255 || green > 255 || blue > 255)); then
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
  local waveform_audio_label=trimmed_audio
  if [[ -n "$WAVEFORM_COLOR_FILTER" ]]; then
    waveform_color_filter+=",geq=${WAVEFORM_COLOR_FILTER}"
  fi

  VIDEO_OUTPUT=false
  if is_video_output || [[ "$SHOW_TIME_AXIS" == "true" ]]; then
    resolve_video_duration
  fi
  WAVEFORM_HEIGHT=$HEIGHT
  if [[ "$SHOW_TIME_AXIS" == "true" ]]; then
    WAVEFORM_HEIGHT=$((HEIGHT - AXIS_HEIGHT))
  fi
  FILTER="[0:a:0]atrim=start=${START_TIME}"
  if [[ -n "$END_TIME" ]]; then
    FILTER+=":end=${END_TIME}"
  fi
  FILTER+=",asetpts=PTS-STARTPTS"
  if is_video_output; then
    VIDEO_OUTPUT=true
    waveform_audio_label=waveform_audio
    FILTER+=",asplit=2[waveform_audio][output_audio];"
    FILTER+="color=c='${BACKGROUND_FFMPEG}':s=${WIDTH}x${HEIGHT}:r=${VIDEO_FPS}:d=${VIDEO_DURATION},format=rgba[background];"
  else
    FILTER+="[trimmed_audio];"
    FILTER+="color=c='${BACKGROUND_FFMPEG}':s=${WIDTH}x${HEIGHT}:r=1:d=1,format=rgba[background];"
  fi
  if [[ "$SPLIT_CHANNEL" == "true" ]]; then
    local top_height=$(((WAVEFORM_HEIGHT + 1) / 2))
    local bottom_height=$((WAVEFORM_HEIGHT / 2))
    FILTER+="[${waveform_audio_label}]channelsplit=channel_layout=stereo[left_audio][right_audio];"
    FILTER+="[left_audio]showwavespic=s=${WIDTH}x${top_height}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[left_waveform];"
    FILTER+="[right_audio]showwavespic=s=${WIDTH}x${bottom_height}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[right_waveform];"
    FILTER+="[left_waveform][right_waveform]vstack=inputs=2[waveform];"
  else
    FILTER+="[${waveform_audio_label}]showwavespic=s=${WIDTH}x${WAVEFORM_HEIGHT}:colors=${SHOWWAVES_COLOR}:scale=${AMPLITUDE_SCALE}:filter=peak${waveform_color_filter}[waveform];"
  fi
  if [[ "$VIDEO_OUTPUT" == "true" ]]; then
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight,format=yuv420p[composite];"
    FILTER+="color=c='${MARKER_FFMPEG}':s=2x${WAVEFORM_HEIGHT}:r=${VIDEO_FPS}:d=${VIDEO_DURATION}[marker];"
    FILTER+="[composite][marker]overlay=x='(W-w)*t/${VIDEO_DURATION}':y=0:shortest=1:format=auto[marked];"
    if [[ "$SHOW_TIME_AXIS" == "true" ]]; then
      append_time_axis marked '[video]'
    else
      FILTER+="[marked]null[video]"
    fi
  elif [[ "$SHOW_TIME_AXIS" == "true" ]]; then
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight:shortest=1,format=rgba[composite];"
    append_time_axis composite ''
  else
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight:shortest=1,format=rgba"
  fi
}

function generate_waveform() {
  local other_args=()
  local output_args=()
  if [[ "$QUIET" == "true" ]]; then
    other_args+=("-loglevel" "quiet")
  fi
  if [[ "$VIDEO_OUTPUT" == "true" ]]; then
    output_args+=("-map" "[video]" "-map" "[output_audio]" "-shortest")
  else
    output_args+=("-frames:v" "1" "-update" "1")
  fi
  ffmpeg -y \
    -i "$INPUT" \
    -filter_complex "$FILTER" \
    "${other_args[@]}" \
    "${output_args[@]}" \
    "$OUTPUT"
  echo "Generated: $OUTPUT"
}

function main() {
  load_config "$1"
  validate_dimensions
  print_config_summary
  build_ffmpeg_color "$BACKGROUND_COLOR" background_color
  BACKGROUND_FFMPEG=$COLOR_FFMPEG
  build_ffmpeg_color "$AXIS_COLOR" axis_color
  AXIS_FFMPEG=$COLOR_FFMPEG
  build_ffmpeg_color "$MARKER_COLOR" marker_color
  MARKER_FFMPEG=$COLOR_FFMPEG
  build_waveform_color
  build_filter
  generate_waveform
}

main "$@"
