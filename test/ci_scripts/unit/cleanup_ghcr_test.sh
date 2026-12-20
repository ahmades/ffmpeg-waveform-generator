#!/usr/bin/env bash

source "$REPO_ROOT/scripts/cleanup_ghcr.sh"

function set_up() {
  create_test_tmp_dir
  GH_CALL_LOG="$TEST_TMP_DIR/gh-calls.log"
  : > "$GH_CALL_LOG"
  GH_OWNER_TYPE=Organization
  GH_LOGIN=org-owner
  GH_FAIL_VERSIONS=false
  GH_VERSIONS_JSON='[]'
  DOCKER_FAIL=false
  DOCKER_MANIFEST='{"manifests":[]}'
  REPOSITORY=
  KEEP_COUNT=5
  MAX_AGE_DAYS=7
  MODE=dry-run
  VERSIONS_ENDPOINT=
  VERSIONS_JSON=
  CANDIDATES=
  ATTESTATION_CANDIDATES=
  PROTECTED_ATTESTATIONS=
  export GH_CALL_LOG GH_OWNER_TYPE GH_LOGIN GH_FAIL_VERSIONS GH_VERSIONS_JSON
  export DOCKER_FAIL
}

function tear_down() {
  remove_test_tmp_dir
}

function mock_gh() {
  printf '%s\n' "$*" >> "$GH_CALL_LOG"

  if [[ "$1" == api && "$2" == users/* ]]; then
    printf '%s\n' "$GH_OWNER_TYPE"
  elif [[ "$1" == api && "$2" == user && "$3" == --jq ]]; then
    printf '%s\n' "$GH_LOGIN"
  elif [[ "$1" == api && "$2" == --paginate ]]; then
    [[ "$GH_FAIL_VERSIONS" == false ]] || return 1
    printf '%s\n' "$GH_VERSIONS_JSON"
  elif [[ "$1" == api && "$2" == --method && "$3" == DELETE ]]; then
    return 0
  else
    return 99
  fi
}

function mock_docker() {
  printf 'docker %s\n' "$*" >> "$GH_CALL_LOG"
  [[ "$DOCKER_FAIL" == false ]] || return 1
  printf '%s\n' "$DOCKER_MANIFEST"
}

function set_up_before_script() {
  export -f mock_gh mock_docker
  bashunit::mock gh mock_gh
  bashunit::mock docker mock_docker
}

function test_parse_arguments_sets_all_options() {
  parse_arguments --repository owner/repo --keep-count 3 --max-age-days 14 --mode delete

  assert_same 'owner/repo' "$REPOSITORY"
  assert_same '3' "$KEEP_COUNT"
  assert_same '14' "$MAX_AGE_DAYS"
  assert_same 'delete' "$MODE"
}

function test_parse_arguments_accepts_short_options() {
  parse_arguments -r owner/repo -c 3 -a 14 -m delete

  assert_same 'owner/repo' "$REPOSITORY"
  assert_same '3' "$KEEP_COUNT"
  assert_same '14' "$MAX_AGE_DAYS"
  assert_same 'delete' "$MODE"
}

function test_parse_arguments_rejects_duplicate_mode() {
  local result=0
  parse_arguments --mode delete --mode dry-run || result=$?

  assert_same '1' "$result"
}

function test_parse_arguments_rejects_positional_arguments() {
  local result=0
  parse_arguments --repository owner/repo extra || result=$?

  assert_same '1' "$result"
}

function test_parse_arguments_rejects_unknown_option() {
  local result=0
  parse_arguments --unknown || result=$?

  assert_same '1' "$result"
}

function test_validate_arguments_accepts_valid_options() {
  REPOSITORY=owner/repo
  validate_arguments

  assert_same 'dry-run' "$MODE"
}

function test_validate_arguments_rejects_invalid_repository() {
  REPOSITORY=owner
  local result=0
  validate_arguments || result=$?

  assert_same '1' "$result"
}

function test_validate_arguments_rejects_invalid_keep_count() {
  REPOSITORY=owner/repo
  KEEP_COUNT=0
  local result=0
  validate_arguments || result=$?

  assert_same '1' "$result"
}

function test_validate_arguments_rejects_invalid_max_age() {
  REPOSITORY=owner/repo
  MAX_AGE_DAYS=-1
  local result=0
  validate_arguments || result=$?

  assert_same '1' "$result"
}

function test_validate_arguments_rejects_invalid_mode() {
  REPOSITORY=owner/repo
  MODE=preview
  local result=0
  validate_arguments || result=$?

  assert_same '1' "$result"
}

function test_fetch_versions_uses_organization_endpoint() {
  REPOSITORY='org-owner/waveform'

  fetch_versions

  assert_same 'orgs/org-owner/packages/container/waveform/versions' "$VERSIONS_ENDPOINT"
  if grep -Fq 'user/packages' "$GH_CALL_LOG"; then
    return 1
  fi
}

function test_fetch_versions_uses_user_endpoint_for_authenticated_owner() {
  REPOSITORY='ahmades/waveform'
  GH_OWNER_TYPE=User
  GH_LOGIN=AhMaDeS

  fetch_versions

  assert_same 'user/packages/container/waveform/versions' "$VERSIONS_ENDPOINT"
}

function test_fetch_versions_rejects_a_different_user_owner() {
  REPOSITORY='other-user/waveform'
  GH_OWNER_TYPE=User
  GH_LOGIN=ahmades

  local result=0 package_request=not-attempted
  fetch_versions || result=$?
  if grep -Fq -- '--paginate' "$GH_CALL_LOG"; then
    package_request=attempted
  fi

  assert_same '1' "$result"
  assert_same 'not-attempted' "$package_request"
}

function test_fetch_versions_does_not_fall_back_after_organization_api_failure() {
  REPOSITORY='org-owner/waveform'
  GH_FAIL_VERSIONS=true

  local result=0 fallback_request=not-attempted
  fetch_versions || result=$?
  if grep -Fq 'user/packages' "$GH_CALL_LOG"; then
    fallback_request=attempted
  fi

  assert_same '1' "$result"
  assert_same 'not-attempted' "$fallback_request"
}

function test_fetch_versions_rejects_unknown_owner_type() {
  REPOSITORY='unknown-owner/waveform'
  GH_OWNER_TYPE=Unknown

  local result=0 package_request=not-attempted
  fetch_versions || result=$?
  if grep -Fq -- '--paginate' "$GH_CALL_LOG"; then
    package_request=attempted
  fi

  assert_same '1' "$result"
  assert_contains "api users/${REPOSITORY%%/*} --jq .type" "$(cat "$GH_CALL_LOG")"
  assert_same 'not-attempted' "$package_request"
}

function test_select_candidates_keeps_newest_sha_and_non_sha_versions() {
  local newest recent old
  newest=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  recent=$(date -u -d '1 day ago' +%Y-%m-%dT%H:%M:%SZ)
  old='2000-01-01T00:00:00Z'
  KEEP_COUNT=1
  MAX_AGE_DAYS=7
  VERSIONS_JSON=$(jq -cn \
    --arg newest "$newest" \
    --arg recent "$recent" \
    --arg old "$old" '[ [
      {id: 1, created_at: $old, metadata: {container: {tags: ["sha-aaaaaaaaaaaa"]}}},
      {id: 2, created_at: $newest, metadata: {container: {tags: ["sha-bbbbbbbbbbbb"]}}},
      {id: 3, created_at: $recent, metadata: {container: {tags: ["latest", "sha-cccccccccccc"]}}},
      {id: 4, created_at: $recent, metadata: {container: {tags: []}}}
    ] ]')

  select_candidates

  assert_contains $'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z' "$CANDIDATES"
  assert_not_contains $'2\tsha-bbbbbbbbbbbb' "$CANDIDATES"
  assert_not_contains $'3\tlatest' "$CANDIDATES"
  assert_not_contains $'4\t' "$CANDIDATES"
}

function test_get_attestation_digests_reads_attestation_manifests() {
  DOCKER_MANIFEST='{"manifests":[{"digest":"sha256:attest","annotations":{"vnd.docker.reference.type":"attestation-manifest"}},{"digest":"sha256:image","annotations":{"vnd.docker.reference.type":"image-manifest"}}]}'

  local digests
  digests=$(get_attestation_digests sha-aaaaaaaaaaaa)

  assert_same 'sha256:attest' "$digests"
}

function test_collect_attestation_candidates_maps_unreferenced_attestations() {
  REPOSITORY=org-owner/waveform
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  VERSIONS_JSON='[[{"id":91,"name":"sha256:attest","metadata":{"container":{"tags":[]}}}]]'
  DOCKER_MANIFEST='{"manifests":[{"digest":"sha256:attest","annotations":{"vnd.docker.reference.type":"attestation-manifest"}}]}'

  collect_attestation_candidates

  assert_same $'91\tsha256:attest' "$ATTESTATION_CANDIDATES"
}

function test_collect_attestation_candidates_preserves_shared_attestations() {
  REPOSITORY=org-owner/waveform
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  VERSIONS_JSON='[[{"id":2,"name":"sha-retained","metadata":{"container":{"tags":["sha-bbbbbbbbbbbb"]}}},{"id":91,"name":"sha256:attest","metadata":{"container":{"tags":[]}}}]]'
  DOCKER_MANIFEST='{"manifests":[{"digest":"sha256:attest","annotations":{"vnd.docker.reference.type":"attestation-manifest"}}]}'

  local output
  output=$(collect_attestation_candidates 2>&1)

  assert_contains 'Keeping shared attestation sha256:attest' "$output"
  assert_same '' "$ATTESTATION_CANDIDATES"
}

function test_collect_attestation_candidates_fails_when_digest_is_unmapped() {
  REPOSITORY=org-owner/waveform
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  VERSIONS_JSON='[[]]'
  DOCKER_MANIFEST='{"manifests":[{"digest":"sha256:missing","annotations":{"vnd.docker.reference.type":"attestation-manifest"}}]}'
  assert_same '[[]]' "$VERSIONS_JSON"

  local result=0
  collect_attestation_candidates || result=$?

  assert_same '1' "$result"
}

function test_collect_attestation_candidates_stops_when_manifest_inspection_fails() {
  REPOSITORY=org-owner/waveform
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  VERSIONS_JSON='[[]]'
  DOCKER_FAIL=true

  local result=0
  collect_attestation_candidates || result=$?

  assert_same '1' "$result"
}

function test_collect_attestation_candidates_returns_when_no_candidates_exist() {
  collect_attestation_candidates

  assert_same '' "$ATTESTATION_CANDIDATES"
  assert_same '' "$PROTECTED_ATTESTATIONS"
}

function test_process_candidates_reports_no_candidates() {
  local output
  output=$(process_candidates)

  assert_contains 'No GHCR versions match' "$output"
}

function test_process_candidates_dry_run_reports_images_and_attestations() {
  MODE=dry-run
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  ATTESTATION_CANDIDATES=$'91\tsha256:attest'

  local output
  output=$(process_candidates)

  assert_contains '[DRY-RUN] Would delete version 1' "$output"
  assert_contains '[DRY RUN] Would delete provenance attestation sha256:attest' "$output"
  assert_not_contains 'gh api --method DELETE' "$(cat "$GH_CALL_LOG")"
}

function test_process_candidates_deletes_images_and_attestations() {
  MODE=delete
  VERSIONS_ENDPOINT=orgs/org-owner/packages/container/waveform/versions
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'
  ATTESTATION_CANDIDATES=$'91\tsha256:attest'

  local output
  output=$(process_candidates)

  assert_contains 'Deleted version 1' "$output"
  assert_contains 'Deleted provenance attestation sha256:attest' "$output"
  assert_contains 'api --method DELETE orgs/org-owner/packages/container/waveform/versions/1' "$(cat "$GH_CALL_LOG")"
  assert_contains 'api --method DELETE orgs/org-owner/packages/container/waveform/versions/91' "$(cat "$GH_CALL_LOG")"
}

function test_process_candidates_reports_missing_attestations() {
  MODE=dry-run
  CANDIDATES=$'1\tsha-aaaaaaaaaaaa\t2000-01-01T00:00:00Z'

  local output
  output=$(process_candidates)

  assert_contains 'No unreferenced BuildKit provenance versions' "$output"
}

function test_main_runs_dry_run_for_empty_registry() {
  GH_VERSIONS_JSON='[]'

  local output
  output=$(main --repository org-owner/waveform)

  assert_contains 'No GHCR versions match' "$output"
  assert_same 'dry-run' "$MODE"
}
