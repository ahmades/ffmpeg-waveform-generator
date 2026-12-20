#!/usr/bin/env bash

source_generator

function test_format_axis_time_without_fraction() {
  assert_same '1m05s' "$(format_axis_time 650)"
}

function test_format_axis_time_with_fraction() {
  assert_same '0m01.5s' "$(format_axis_time 15)"
}
