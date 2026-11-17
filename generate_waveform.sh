#!/usr/bin/env bash

set -euo pipefail

DEPENDENCIES=(getopt ffmpeg ffprobe jq)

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
WAVEFORM_GEQ_OPTIONS=
SHOWWAVES_BASE_COLOR=
FILTER=
VIDEO_OUTPUT=false
VIDEO_DURATION=
WAVEFORM_HEIGHT=
AXIS_HEIGHT=32
VIDEO_FPS=30
CONFIG_FILE=

function log() {
  local category="$1"
  local format="$2" 
  shift 2

  case "$category" in
    INFO|ERR|WARN|DEV|SYS) ;;
    *) category=UNKNOWN ;;
  esac

  local timestamp
  printf -v timestamp '[%(%Y:%m:%d %H:%M:%S)T][%s] ' -1 "$category"
  local message
  # shellcheck disable=SC2059
  printf -v message -- "$format" "$@"
  printf '%s%s\n' "$timestamp" "$message" >&2
}

function run_logged() {
  local label=
  local category=SYS 
  local parsed_options
  if ! parsed_options=$(getopt -o '' --long label:,category: -- "$@"); then
    log DEV 'Usage: run_logged [--label LABEL] [--category CATEGORY] -- COMMAND [ARGUMENT ...]'
    return 2
  fi
  eval set -- "$parsed_options"
  while true; do
    case "$1" in
      --label)
        label="$2"
        shift 2
        ;;
      --category)
        category="$2"
        shift 2
        ;;
      --)
        shift
        break
        ;;
    esac
  done
  (($# > 0)) || {
    log DEV 'Usage: run_logged [--label LABEL] [--category CATEGORY] -- COMMAND [ARGUMENT ...]'
    return 2
  }
  [[ -n "$label" ]] || label=${1##*/}

  "$@" 2>&1 |
    while IFS= read -r line; do
      log "$category" "$label: %s" "$line"
    done
}

function check_dependencies() {
  local dependency
  local missing=()

  for dependency in "${DEPENDENCIES[@]}"; do
    command -v "$dependency" >/dev/null 2>&1 || missing+=("$dependency")
  done

  if ((${#missing[@]} > 0)); then
    log ERR 'Missing required dependencies: %s' "${missing[*]}"
    log ERR 'Install the missing packages and run this script again.'
    exit 1
  fi
}

function usage() {
  printf 'Usage: %s --config PATH\n' "${0##*/}"
  printf '\nOptions:\n'
  printf '  -c, --config PATH  Path to the JSON configuration file\n'
  printf '  -h, --help         Show this help message\n'
}

function parse_arguments() {
  local parsed_options

  if ! parsed_options=$(getopt -o c:h --long config:,help -- "$@"); then
    run_logged --category INFO -- usage
    exit 2
  fi
  eval set -- "$parsed_options"

  while true; do
    case "$1" in
      -c|--config)
        CONFIG_FILE="$2"
        shift 2
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      --)
        shift
        break
        ;;
    esac
  done

  if (($# > 0)); then
    log ERR 'Unexpected positional argument: %s\n' "$1"
    run_logged --category INFO -- usage
    exit 2
  fi
  if [[ -z "$CONFIG_FILE" ]]; then
    log ERR 'A config path is required; use -c or --config.\n'
    run_logged --category INFO -- usage
    exit 2
  fi
}

function load_config() {
  local config="$CONFIG_FILE"
  INPUT=$(
    jq -er '
      if (.input | type) == "string" and (.input | test("\\S")) then
        .input
      else
        error("input must be specified as a non-empty string")
      end
    ' "$config"
  )
  OUTPUT=$(
    jq -er '
      if (.output | type) == "string" and (.output | test("\\S")) then
        .output
      else
        error("output must be specified as a non-empty string")
      end
    ' "$config"
  )
  WIDTH=$(
    jq -er '
      if .width == null then 600
      elif (.width | type) == "number" and .width > 0 then .width
      else error("width must be a non-negative number or null")
      end
    ' "$config"
  )
  HEIGHT=$(
    jq -er '
      if .height == null then 200
      elif (.height | type) == "number" and .height > 0 then .height
      else error("height must be a non-negative number or null")
      end
    ' "$config"
  )
  AMPLITUDE_SCALE=$(
    jq -er '
      (if .amplitude_scale == null then "lin" else .amplitude_scale end) as $scale
      | if ($scale | IN("lin", "log", "sqrt", "cbrt")) then $scale
        else error("amplitude_scale must be one of: lin, log, sqrt, cbrt")
        end
    ' "$config"
  )
  BACKGROUND_COLOR=$(
    jq -r '
      .background_color
      // .["background color"]
      // "rgba(0,0,0,0)"
    ' "$config"
  )
  WAVEFORM_COLOR=$(
    jq -r '
      .waveform_color
      // .["waveform_color color"]
      // "rgb(255, 255, 255)"
    ' "$config"
  )
  AXIS_COLOR=$(jq -r '.axis_color // "white"' "$config")
  MARKER_COLOR=$(jq -r '.marker_color // "yellow"' "$config")
  SPLIT_CHANNEL=$(
    jq -r '
      if .split_channel == null then false
      elif (.split_channel | type) == "boolean" then .split_channel
      else error("split_channel must be a boolean")
      end
    ' "$config"
  )
  START_TIME=$(
    jq -er '
      if .start_time == null then 0
      elif (.start_time | type) == "number" and .start_time >= 0 then .start_time
      else error("start_time must be a non-negative number")
      end
    ' "$config"
  )
  END_TIME=$(
    jq -er '
      if .end_time == null then ""
      elif (.end_time | type) == "number" and .end_time >= 0 then .end_time
      else error("end_time must be a non-negative number or null")
      end
    ' "$config"
  )
  SHOW_TIME_AXIS=$(
    jq -r '
      if .show_time_axis == null then false
      elif (.show_time_axis | type) == "boolean" then .show_time_axis
      else error("show_time_axis must be a boolean")
      end
    ' "$config"
  )
  QUIET=$(
    jq -r '
      if .quiet == null then true
      elif (.quiet | type) == "boolean" then .quiet
      else error("quiet must be a boolean")
      end
    ' "$config"
  )
}

function print_config_summary() {
  local end_time_label="$END_TIME"
  if [[ -z "$end_time_label" ]]; then
    end_time_label="end of input"
  fi

  log INFO 'Waveform configuration\n'
  log INFO '  %-18s %s\n' \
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
    log ERR 'Height must be at least 2 when split_channel is enabled.'
    exit 1
  fi
  if [[ "$SHOW_TIME_AXIS" == "true" ]] && ((HEIGHT <= AXIS_HEIGHT)); then
    log ERR 'Height must be greater than %d when show_time_axis is enabled.' "$AXIS_HEIGHT"
    exit 1
  fi
  if [[ -n "$END_TIME" ]] && jq -en --arg start "$START_TIME" --arg end "$END_TIME" '$end | tonumber > ($start | tonumber)' >/dev/null; then
    :
  elif [[ -n "$END_TIME" ]]; then
    log ERR 'end_time must be greater than start_time.'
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
    log ERR 'Could not determine input duration for the time axis or video marker.'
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
    log ERR 'The selected input range has no measurable duration.'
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

function build_color() {
  local label="$1"
  local value="$2"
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
      log ERR '%s alpha must be between 0 and 1.' "$label"
      return 1
    }
  else
    log ERR 'Invalid %s %q; use an FFmpeg color name, RRGGBB, RRGGBBAA, rgb(r,g,b), or rgba(r,g,b,a).' "$label" "$value"
    return 1
  fi

  if [[ "$is_preset" == "false" ]]; then
    if ((red > 255 || green > 255 || blue > 255)); then
      log ERR '%s RGB values must be between 0 and 255.' "$label"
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
  WAVEFORM_GEQ_OPTIONS=
  SHOWWAVES_BASE_COLOR=white
  if [[ "$WAVEFORM_COLOR" == "rainbow" ]]; then
    red="255*(0.5+0.5*cos(2*PI*X/W))"
    green="255*(0.5+0.5*cos(2*PI*X/W-2*PI/3))"
    blue="255*(0.5+0.5*cos(2*PI*X/W+2*PI/3))"
    WAVEFORM_GEQ_OPTIONS="
      r='$red':
      g='$green':
      b='$blue':
      a='alpha(X,Y)'
    "
  else
    build_color waveform_color "$WAVEFORM_COLOR" || exit 1
    SHOWWAVES_BASE_COLOR=$COLOR_FFMPEG
    return
  fi
}

function build_filter() {
  local waveform_audio_label
  local waveform_geq_options=""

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
    FILTER+="color=c='${BACKGROUND_FFMPEG}':"
    FILTER+="s=${WIDTH}x${HEIGHT}:r=${VIDEO_FPS}:"
    FILTER+="d=${VIDEO_DURATION},format=rgba[background];"
  else
    waveform_audio_label=trimmed_audio
    FILTER+="[${waveform_audio_label}];"
    FILTER+="color=c='${BACKGROUND_FFMPEG}':"
    FILTER+="s=${WIDTH}x${HEIGHT}:r=1:d=1,"
    FILTER+="format=rgba[background];"
  fi
  if [[ -n "$WAVEFORM_GEQ_OPTIONS" ]]; then
    waveform_geq_options+=",geq=${WAVEFORM_GEQ_OPTIONS}"
  fi
  if [[ "$SPLIT_CHANNEL" == "true" ]]; then
    local top_height=$(((WAVEFORM_HEIGHT + 1) / 2))
    local bottom_height=$((WAVEFORM_HEIGHT / 2))
    FILTER+="[${waveform_audio_label}]"
    FILTER+="channelsplit=channel_layout=stereo"
    FILTER+="[left_audio][right_audio];"
    FILTER+="[left_audio]showwavespic=s=${WIDTH}x${top_height}:"
    FILTER+="colors=${SHOWWAVES_BASE_COLOR}:scale=${AMPLITUDE_SCALE}:"
    FILTER+="filter=peak,format=rgba${waveform_geq_options}[left_waveform];"
    FILTER+="[right_audio]showwavespic=s=${WIDTH}x${bottom_height}:"
    FILTER+="colors=${SHOWWAVES_BASE_COLOR}:scale=${AMPLITUDE_SCALE}:"
    FILTER+="filter=peak,format=rgba${waveform_geq_options}[right_waveform];"
    FILTER+="[left_waveform][right_waveform]vstack=inputs=2[waveform];"
  else
    FILTER+="[${waveform_audio_label}]showwavespic=s=${WIDTH}x${WAVEFORM_HEIGHT}:"
    FILTER+="colors=${SHOWWAVES_BASE_COLOR}:scale=${AMPLITUDE_SCALE}:"
    FILTER+="filter=peak,format=rgba${waveform_geq_options}[waveform];"
  fi
  if [[ "$VIDEO_OUTPUT" == "true" ]]; then
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight,"
    FILTER+="format=yuv420p[composite];"
    FILTER+="color=c='${MARKER_FFMPEG}':s=2x${WAVEFORM_HEIGHT}:"
    FILTER+="r=${VIDEO_FPS}:d=${VIDEO_DURATION}[marker];"
    FILTER+="[composite][marker]overlay=x='(W-w)*t/${VIDEO_DURATION}':"
    FILTER+="y=0:shortest=1:format=auto[marked];"
    if [[ "$SHOW_TIME_AXIS" == "true" ]]; then
      append_time_axis marked '[video]'
    else
      FILTER+="[marked]null[video]"
    fi
  elif [[ "$SHOW_TIME_AXIS" == "true" ]]; then
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight:"
    FILTER+="shortest=1,format=rgba[composite];"
    append_time_axis composite ''
  else
    FILTER+="[background][waveform]overlay=format=auto:alpha=straight:"
    FILTER+="shortest=1,format=rgba"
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
  run_logged --label FFmpeg -- ffmpeg -y \
    -i "$INPUT" \
    -filter_complex "$FILTER" \
    "${other_args[@]}" \
    "${output_args[@]}" \
    "$OUTPUT"  2>&1
  log INFO 'Generated: %s' "$OUTPUT"
}

function build_colors() {
  build_color background_color "$BACKGROUND_COLOR"
  BACKGROUND_FFMPEG=$COLOR_FFMPEG
  build_color axis_color "$AXIS_COLOR"
  AXIS_FFMPEG=$COLOR_FFMPEG
  build_color marker_color "$MARKER_COLOR"
  MARKER_FFMPEG=$COLOR_FFMPEG
  build_waveform_color
}

function main() {
  check_dependencies
  parse_arguments "$@"
  load_config
  validate_dimensions
  print_config_summary
  build_colors
  build_filter
  generate_waveform
}

main "$@"
