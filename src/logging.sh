#!/usr/bin/env bash

function log() {
  local category="$1"
  local format="$2"
  shift 2

  case "$category" in
    INFO | ERR | WARN | DEV | SYS) ;;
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

  "$@" 2>&1 \
    | while IFS= read -r line; do
      log "$category" "$label: %s" "$line"
    done
}
