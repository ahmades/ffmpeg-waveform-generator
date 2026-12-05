#!/usr/bin/env bash

set -euo pipefail

DEPENDENCIES=(yad jq mktemp dirname tail setsid flock)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_DIR=$(dirname -- "$SCRIPT_DIR")
source "$PROJECT_DIR/src/logging.sh"
source "$PROJECT_DIR/src/check_dependencies.sh"
SCRIPT_PATH="$SCRIPT_DIR/${BASH_SOURCE[0]##*/}"
GENERATOR="$PROJECT_DIR/src/generate_waveform.sh"
TITLE='FFmpeg waveform generator'

SESSION_DIR=${SESSION_DIR-}
SESSION_CONFIG=${SESSION_CONFIG-}
LOG_FILE=${LOG_FILE-}
PID_FILE=${PID_FILE-}
SAVED_PATH_FILE=${SAVED_PATH_FILE-}
LOG_WINDOW_PID_FILE=${LOG_WINDOW_PID_FILE-}

function log_message() {
  local category="$1"
  local format="$2"
  shift 2
  log "$category" "$format" "$@" >> "$LOG_FILE" 2>&1
}

function write_config() {
  local target="$1"
  shift
  local input="$1" output="$2" width="$3" height="$4" scale="$5"
  local background="$7" waveform="$9" marker="${11}" axis="${13}"
  local start="${14}" end="${15}" show_axis="${16}" split="${17}" quiet="${18}"

  [[ -n "$end" ]] || end=0
  jq -n \
    --arg input "$input" \
    --arg output "$output" \
    --arg scale "$scale" \
    --arg background "$background" \
    --arg waveform "$waveform" \
    --arg marker "$marker" \
    --arg axis "$axis" \
    --argjson width "$width" \
    --argjson height "$height" \
    --argjson start "$start" \
    --argjson end "$end" \
    --arg show_axis "$show_axis" \
    --arg split "$split" \
    --arg quiet "$quiet" \
    '{
      input: $input,
      output: $output,
      width: $width,
      height: $height,
      amplitude_scale: $scale,
      background_color: $background,
      waveform_color: $waveform,
      marker_color: $marker,
      axis_color: $axis,
      start_time: $start,
      end_time: (if $end == 0 then null else $end end),
      show_time_axis: ($show_axis | ascii_downcase == "true"),
      split_channel: ($split | ascii_downcase == "true"),
      quiet: ($quiet | ascii_downcase == "true")
    }' > "$target"
}

function color_picker_value() {
  local value="$1"
  local red green blue rgb

  if [[ "$value" =~ ^#?([[:xdigit:]]{6})([[:xdigit:]]{2})?$ ]]; then
    printf '#%s\n' "${BASH_REMATCH[1]}"
  elif [[ "$value" =~ ^rgb\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*\)$ ]] \
    || [[ "$value" =~ ^rgba\([[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*([0-9]{1,3})[[:space:]]*,[[:space:]]*[0-9]+([.][0-9]+)?[[:space:]]*\)$ ]]; then
    red=$((10#${BASH_REMATCH[1]}))
    green=$((10#${BASH_REMATCH[2]}))
    blue=$((10#${BASH_REMATCH[3]}))
    printf '#%02x%02x%02x\n' "$red" "$green" "$blue"
  elif [[ "$value" == 'rainbow' ]]; then
    printf '#ffffff\n'
  elif [[ "$value" =~ ^[[:alpha:]]+$ ]] && command -v ffmpeg > /dev/null 2>&1; then
    rgb=$(
      ffmpeg -v error -f lavfi -i "color=c=$value:s=2x2:d=1" \
        -frames:v 1 -f rawvideo -pix_fmt rgb24 - 2> /dev/null \
        | od -An -tx1 -N3 | tr -d '[:space:]'
    ) || rgb=
    if [[ "$rgb" =~ ^[[:xdigit:]]{6}$ ]]; then
      printf '#%s\n' "$rgb"
    else
      printf '%s\n' "$value"
    fi
  else
    printf '%s\n' "$value"
  fi
}

function picker_colors_match() {
  local first second first_rgb second_rgb offset first_channel second_channel delta

  first=$(color_picker_value "$1")
  second=$(color_picker_value "$2")
  first_rgb=${first#\#}
  second_rgb=${second#\#}
  if [[ ! "$first_rgb" =~ ^[[:xdigit:]]{6}$ || ! "$second_rgb" =~ ^[[:xdigit:]]{6}$ ]]; then
    [[ "$first" == "$second" ]]
    return
  fi

  for offset in 0 2 4; do
    first_channel=$((16#${first_rgb:offset:2}))
    second_channel=$((16#${second_rgb:offset:2}))
    delta=$((first_channel - second_channel))
    ((delta < 0)) && delta=$((-delta))
    ((delta <= 3)) || return 1
  done
}

function choose_load_path() {
  yad --file \
    --title='Load configuration' \
    --file-filter='JSON files | *.json' \
    --file-filter='All files | *'
}

function choose_save_path() {
  local suggested="$1"
  yad --file --save --confirm-overwrite \
    --title='Save configuration' \
    --filename="$suggested" \
    --file-filter='JSON files | *.json' \
    --file-filter='All files | *'
}

function load_config_fields() {
  local selected="$1"
  local input output width height scale background waveform marker axis
  local start end show_axis split quiet

  if ! jq -e 'type == "object"' "$selected" > /dev/null 2>&1; then
    log_message WARN 'Could not load configuration: %s is not a valid JSON object.' "$selected"
    return 1
  fi

  input=$(jq -r 'if (.input | type) == "string" then .input else "" end' "$selected")
  output=$(jq -r 'if (.output | type) == "string" then .output else "" end' "$selected")
  width=$(jq -r 'if (.width | type) == "number" then .width else 600 end' "$selected")
  height=$(jq -r 'if (.height | type) == "number" then .height else 200 end' "$selected")
  scale=$(jq -r 'if .amplitude_scale == "log" or .amplitude_scale == "sqrt" or .amplitude_scale == "cbrt" then .amplitude_scale else "lin" end' "$selected")
  background=$(jq -r '.background_color // "rgba(0,0,0,0)" | tostring' "$selected")
  waveform=$(jq -r '.waveform_color // "white" | tostring' "$selected")
  marker=$(jq -r '.marker_color // "yellow" | tostring' "$selected")
  axis=$(jq -r '.axis_color // "white" | tostring' "$selected")
  start=$(jq -r 'if (.start_time | type) == "number" then .start_time else 0 end' "$selected")
  end=$(jq -r 'if (.end_time | type) == "number" then .end_time else 0 end' "$selected")
  show_axis=$(jq -r 'if .show_time_axis == true then "TRUE" else "FALSE" end' "$selected")
  split=$(jq -r 'if .split_channel == true then "TRUE" else "FALSE" end' "$selected")
  quiet=$(jq -r 'if .quiet == false then "FALSE" else "TRUE" end' "$selected")

  FORM_VALUES=(
    "$input" "$output" "$width" "$height" "$scale"
    "$(color_picker_value "$background")" "$background"
    "$(color_picker_value "$waveform")" "$waveform"
    "$(color_picker_value "$marker")" "$marker"
    "$(color_picker_value "$axis")" "$axis"
    "$start" "$end" "$show_axis" "$split" "$quiet"
  )
}

function save_current_config() {
  local target="$1"
  if ! write_config "$target" "${FORM_VALUES[@]}"; then
    log_message ERR 'Could not save configuration to %s. Check the numeric fields.' "$target"
    return 1
  fi
  printf '%s\n' "$target" > "$SAVED_PATH_FILE"
  log_message INFO "Saved configuration: $target"
}

function run_generator() {
  local status

  printf '%s\n' "$BASHPID" > "$PID_FILE"
  log_message INFO 'Generating waveform from the current form values.'
  set +e
  "$GENERATOR" --config "$SESSION_CONFIG"
  status=$?
  set -e
  rm -f -- "$PID_FILE"
  if ((status == 0)); then
    log_message INFO 'Generation completed successfully.'
  else
    log_message ERR 'Generation failed with exit status %d.' "$status"
  fi
  exit "$status"
}

function stop_generator() {
  local pid

  if [[ ! -s "$PID_FILE" ]]; then
    log_message INFO 'No generation process is running.'
    return 0
  fi
  read -r pid < "$PID_FILE"
  if kill -0 -- "-$pid" 2> /dev/null; then
    kill -TERM -- "-$pid" 2> /dev/null || true
    log_message INFO 'Sent stop signal to the generation process.'
  else
    rm -f -- "$PID_FILE"
    log_message INFO 'The generation process has already stopped.'
  fi
}

function internal_action() {
  local action="$1"

  case "$action" in
    run-generator)
      run_generator
      ;;
    show-log)
      show_log_window
      ;;
    stop-generator)
      stop_generator
      ;;
    *)
      log_message ERR 'Unknown internal action: %s' "$action"
      return 2
      ;;
  esac
}

function cleanup() {
  local pid

  if [[ -s "$PID_FILE" ]]; then
    read -r pid < "$PID_FILE"
    kill -TERM -- "-$pid" 2> /dev/null || true
  fi
  if [[ -s "$LOG_WINDOW_PID_FILE" ]]; then
    read -r pid < "$LOG_WINDOW_PID_FILE"
    kill -TERM -- "-$pid" 2> /dev/null || kill -TERM "$pid" 2> /dev/null || true
  fi
  [[ -n "$SESSION_DIR" ]] && rm -rf -- "$SESSION_DIR"
}

function show_form() {
  local log_command log_action stop_command
  printf -v log_action 'setsid %q --action show-log >/dev/null 2>&1 </dev/null &' "$SCRIPT_PATH"
  printf -v log_command 'sh -c %q' "$log_action"
  printf -v stop_command '%q --action stop-generator' "$SCRIPT_PATH"

  yad --form \
    --title="$TITLE" \
    --separator=$'\x1f' \
    --always-print-result \
    --field='Input:SFL' "${FORM_VALUES[0]}" \
    --field='Output:SFL' "${FORM_VALUES[1]}" \
    --field='Width:NUM' "${FORM_VALUES[2]}!1..16384!1" \
    --field='Height:NUM' "${FORM_VALUES[3]}!1..16384!1" \
    --field='Amplitude scale:CB' "${FORM_VALUES[4]}!lin!log!sqrt!cbrt" \
    --field='Background color picker:CLR' "${FORM_VALUES[5]}" \
    --field='Background color value (editable)' "${FORM_VALUES[6]}" \
    --field='Waveform color picker:CLR' "${FORM_VALUES[7]}" \
    --field='Waveform color value (editable)' "${FORM_VALUES[8]}" \
    --field='Marker color picker:CLR' "${FORM_VALUES[9]}" \
    --field='Marker color value (editable)' "${FORM_VALUES[10]}" \
    --field='Axis color picker:CLR' "${FORM_VALUES[11]}" \
    --field='Axis color value (editable)' "${FORM_VALUES[12]}" \
    --field='Start time:NUM' "${FORM_VALUES[13]}!0..999999999!0.1!3" \
    --field='End time (0 = input end):NUM' "${FORM_VALUES[14]}!0..999999999!0.1!3" \
    --field='Show time axis:SW' "${FORM_VALUES[15]}" \
    --field='Split channel:SW' "${FORM_VALUES[16]}" \
    --field='Quiet:SW' "${FORM_VALUES[17]}" \
    --button='Load:10' \
    --button='Save:12' \
    --button='Save as:14' \
    --button='Generate:16' \
    --button="Stop:$stop_command" \
    --button="Log:$log_command" \
    --button='Exit:0' \
    --width=760 \
    --fixed \
    --height=700 2> >(while IFS= read -r line; do
      log WARN 'YAD: %s' "$line" >> "$LOG_FILE" 2>&1
    done)
}

function update_picked_colors() {
  local index field_index
  local -a previous_values=("$@")

  for index in 0 1 2 3; do
    case "$index" in
      0) field_index=5 ;;
      1) field_index=7 ;;
      2) field_index=9 ;;
      3) field_index=11 ;;
    esac
    if ! picker_colors_match "${previous_values[$index]}" "${FORM_VALUES[field_index]}"; then
      FORM_VALUES[field_index + 1]=${FORM_VALUES[field_index]}
    fi
  done
}

function run_form_loop() {
  local output status target selected
  local -a previous_picker_values

  while true; do
    previous_picker_values=(
      "${FORM_VALUES[5]}" "${FORM_VALUES[7]}"
      "${FORM_VALUES[9]}" "${FORM_VALUES[11]}"
    )
    if output=$(show_form); then
      status=0
    else
      status=$?
    fi
    case "$status" in
      0 | 1 | 252)
        return 0
        ;;
      10 | 12 | 14 | 16)
        IFS=$'\x1f' read -r -a FORM_VALUES <<< "$output"
        if ((${#FORM_VALUES[@]} != 18)); then
          log_message WARN 'YAD returned %d form values; expected 18.' "${#FORM_VALUES[@]}"
          continue
        fi
        update_picked_colors "${previous_picker_values[@]}"
        ;;
      *)
        log_message WARN 'YAD form exited with status %d.' "$status"
        return "$status"
        ;;
    esac

    case "$status" in
      10)
        if selected=$(choose_load_path); then
          if load_config_fields "$selected"; then
            printf '%s\n' "$selected" > "$SAVED_PATH_FILE"
            log_message INFO 'Loaded configuration: %s' "$selected"
          fi
        fi
        ;;
      12 | 14)
        if ((status == 14)) || [[ ! -s "$SAVED_PATH_FILE" ]]; then
          target=$(choose_save_path 'waveform-config.json') || continue
        else
          read -r target < "$SAVED_PATH_FILE"
        fi
        save_current_config "$target"
        ;;
      16)
        if [[ -s "$PID_FILE" ]] && kill -0 -- "-$(< "$PID_FILE")" 2> /dev/null; then
          log_message WARN 'Generation is already running; stop it before starting another run.'
        elif write_config "$SESSION_CONFIG" "${FORM_VALUES[@]}"; then
          setsid "$SCRIPT_PATH" --action run-generator >> "$LOG_FILE" 2>&1 < /dev/null &
        else
          log_message ERR 'Could not create the session config. Check the numeric fields.'
        fi
        ;;
    esac
  done
}

function show_log_window() {
  local lock_fd

  exec {lock_fd}> "$SESSION_DIR/log-window.lock"
  flock -n "$lock_fd" || return 0
  printf '%s\n' "$BASHPID" > "$LOG_WINDOW_PID_FILE"
  trap 'rm -f -- "$LOG_WINDOW_PID_FILE"' EXIT
  tail -n +1 -F "$LOG_FILE" | yad --title="$TITLE - Log" --text-info --tail --wrap --no-buttons || true
}

function main() {
  if [[ "${1-}" == '--action' ]]; then
    shift
    internal_action "$@"
    return
  fi
  check_dependencies "${DEPENDENCIES[@]}"

  SESSION_DIR=$(mktemp -d "/tmp/ffmpeg_waveform_generator-${BASHPID}-XXXXXXXXXX")
  SESSION_CONFIG="$SESSION_DIR/config.json"
  LOG_FILE="$SESSION_DIR/generator.log"
  PID_FILE="$SESSION_DIR/generator.pid"
  SAVED_PATH_FILE="$SESSION_DIR/saved-path"
  LOG_WINDOW_PID_FILE="$SESSION_DIR/log-window.pid"
  export SESSION_DIR SESSION_CONFIG LOG_FILE PID_FILE SAVED_PATH_FILE LOG_WINDOW_PID_FILE SCRIPT_PATH GENERATOR
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  : > "$LOG_FILE"

  FORM_VALUES=(
    '' '' 600 200 lin '#000000' 'rgba(0,0,0,0)'
    '#ffffff' white '#ffff00' yellow '#ffffff' white
    0 0 FALSE FALSE TRUE
  )

  run_form_loop
}

main "$@"
