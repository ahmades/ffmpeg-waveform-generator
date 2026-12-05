#!/usr/bin/env bash

function check_dependencies() {
  local dependency
  local missing=()

  for dependency in "$@"; do
    command -v "$dependency" > /dev/null 2>&1 || missing+=("$dependency")
  done

  if ((${#missing[@]} > 0)); then
    log ERR 'Missing required dependencies: %s' "${missing[*]}"
    log ERR 'Install the missing packages and run this script again.'
    exit 1
  fi
}
