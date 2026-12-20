#!/usr/bin/env bash

set -euo pipefail

REPOSITORY=
KEEP_COUNT=5
MAX_AGE_DAYS=7
MODE=dry-run
VERSIONS_ENDPOINT=
VERSIONS_JSON=
CANDIDATES=
ATTESTATION_CANDIDATES=
PROTECTED_ATTESTATIONS=

function usage() {
  printf '%s\n' \
    'Usage: cleanup_ghcr.sh --repository OWNER/REPOSITORY [options]' \
    '' \
    'Options:' \
    '  -r, --repository OWNER/REPOSITORY  GHCR package owner and repository' \
    '  -c, --keep-count NUMBER            Maximum number of recent SHA-only versions to keep (default: 5)' \
    '  -a, --max-age-days NUMBER          Maximum age for SHA-only versions (default: 7)' \
    '  -m, --mode MODE                    Set mode to dry-run (default) or delete' \
    '  -h, --help                     Show this help' \
    '' \
    'GH_TOKEN must be available to the gh CLI for package API access. Docker Buildx' \
    'must be authenticated to ghcr.io so the script can inspect image manifests.'
}

function parse_arguments() {
  local parsed_arguments
  local mode_provided=false

  if ! parsed_arguments=$(getopt \
    --options hr:c:a:m: \
    --longoptions help,repository:,keep-count:,max-age-days:,mode: \
    --name "${0##*/}" \
    -- "$@"); then
    usage >&2
    return 1
  fi

  eval set -- "$parsed_arguments"
  while true; do
    case "$1" in
      -r | --repository)
        REPOSITORY="$2"
        shift 2
        ;;
      -c | --keep-count)
        KEEP_COUNT="$2"
        shift 2
        ;;
      -a | --max-age-days)
        MAX_AGE_DAYS="$2"
        shift 2
        ;;
      -m | --mode)
        if [[ "$mode_provided" == "true" ]]; then
          printf '%s\n' '--mode may only be specified once.' >&2
          return 1
        fi
        MODE="$2"
        mode_provided=true
        shift 2
        ;;
      -h | --help)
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
    printf 'Unexpected positional arguments: %s\n' "$*" >&2
    return 1
  fi
}

function validate_arguments() {
  if [[ ! "$REPOSITORY" =~ ^[^/]+/[^/]+$ ]]; then
    printf '%s\n' '--repository must use OWNER/REPOSITORY format.' >&2
    return 1
  fi

  if [[ ! "$KEEP_COUNT" =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' '--keep-count must be a positive integer.' >&2
    return 1
  fi

  if [[ ! "$MAX_AGE_DAYS" =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' '--max-age-days must be a positive integer.' >&2
    return 1
  fi

  if [[ "$MODE" != "dry-run" && "$MODE" != "delete" ]]; then
    printf '%s\n' '--mode must be either dry-run or delete.' >&2
    return 1
  fi
}

function fetch_versions() {
  local repository owner package owner_type authenticated_login

  repository="${REPOSITORY,,}"
  owner="${repository%%/*}"
  package="${repository#*/}"
  owner_type=$(gh api "users/${owner}" --jq .type)

  case "$owner_type" in
    Organization)
      VERSIONS_ENDPOINT="orgs/${owner}/packages/container/${package}/versions"
      ;;
    User)
      authenticated_login=$(gh api user --jq .login)
      if [[ "${owner,,}" != "${authenticated_login,,}" ]]; then
        printf 'Cannot access a user package owned by %s with the authenticated account %s.\n' "$owner" "$authenticated_login" >&2
        return 1
      fi
      VERSIONS_ENDPOINT="user/packages/container/${package}/versions"
      ;;
    *)
      printf 'Cannot determine whether %s is a GitHub user or organization.\n' "$owner" >&2
      return 1
      ;;
  esac

  VERSIONS_JSON=$(gh api --paginate --slurp "$VERSIONS_ENDPOINT")
}

function select_candidates() {
  local now_epoch cutoff_epoch

  now_epoch=$(date -u +%s)
  cutoff_epoch=$((now_epoch - MAX_AGE_DAYS * 86400))
  CANDIDATES=$(jq -r \
    --argjson keep_count "$KEEP_COUNT" \
    --argjson cutoff_epoch "$cutoff_epoch" '
      [ .[][]
        | (.metadata.container.tags // []) as $tags
        | select(($tags | length) > 0)
        | select(all($tags[]; test("^sha-[0-9a-f]{12}$")))
      ]
      | sort_by(.created_at | fromdateiso8601)
      | reverse
      | to_entries[]
      | select(.key >= $keep_count or (.value.created_at | fromdateiso8601) < $cutoff_epoch)
      | [.value.id, (.value.metadata.container.tags | join(",")), .value.created_at]
      | @tsv
    ' <<< "$VERSIONS_JSON")
}

function get_attestation_digests() {
  local tag="$1"
  local manifest

  manifest=$(docker buildx imagetools inspect --raw "ghcr.io/${REPOSITORY}:${tag}") || return
  jq -r '
    .manifests[]?
    | select(.annotations["vnd.docker.reference.type"] == "attestation-manifest")
    | .digest
  ' <<< "$manifest"
}

function collect_attestation_candidates() {
  local candidate_ids retained_tags tag digests digest version_id
  local -A scheduled_attestation_ids=()

  if [[ -z "$CANDIDATES" ]]; then
    return
  fi

  candidate_ids=$(jq -Rn '[inputs | split("\t")[0] | tonumber]' <<< "$CANDIDATES")
  retained_tags=$(jq -r --argjson candidate_ids "$candidate_ids" '
    [ .[][]
      | . as $version
      | (.metadata.container.tags // []) as $tags
      | select(($tags | length) > 0)
      | select(($candidate_ids | index($version.id)) == null)
      | $tags[]
    ]
    | unique[]
  ' <<< "$VERSIONS_JSON")

  while IFS= read -r tag; do
    [[ -n "$tag" ]] || continue
    digests=$(get_attestation_digests "$tag") || return
    while IFS= read -r digest; do
      [[ -n "$digest" ]] || continue
      PROTECTED_ATTESTATIONS+="${digest}"$'\n'
    done <<< "$digests"
  done <<< "$retained_tags"
  PROTECTED_ATTESTATIONS=$(printf '%s' "$PROTECTED_ATTESTATIONS" | sort -u)

  while IFS=$'\t' read -r _ tags created_at; do
    local sha_tag="${tags%%,*}"
    digests=$(get_attestation_digests "$sha_tag") || return
    while IFS= read -r digest; do
      [[ -n "$digest" ]] || continue
      if grep -Fqx "$digest" <<< "$PROTECTED_ATTESTATIONS"; then
        printf 'Keeping shared attestation %s; a retained image references it.\n' "$digest"
        continue
      fi

      version_id=$(jq -r --arg digest "$digest" '
        [ .[][] | select(.name == $digest) | .id ] | first // empty
      ' <<< "$VERSIONS_JSON")
      if [[ -z "$version_id" ]]; then
        printf 'Cannot map attestation %s to a GHCR package version; refusing cleanup.\n' "$digest" >&2
        return 1
      fi

      if [[ -z "${scheduled_attestation_ids[$version_id]+x}" ]]; then
        if [[ -n "$ATTESTATION_CANDIDATES" ]]; then
          ATTESTATION_CANDIDATES+=$'\n'
        fi
        ATTESTATION_CANDIDATES+="${version_id}"$'\t'"${digest}"
        scheduled_attestation_ids[$version_id]=1
      fi
    done <<< "$digests"
  done <<< "$CANDIDATES"
}

function process_candidates() {
  if [[ -z "$CANDIDATES" ]]; then
    printf '%s\n' 'No GHCR versions match the cleanup policy.'
    return
  fi

  while IFS=$'\t' read -r version_id tags created_at; do
    if [[ "$MODE" == "dry-run" ]]; then
      printf '[DRY-RUN] Would delete version %s (tags: %s, created: %s)\n' "$version_id" "$tags" "$created_at"
    else
      gh api --method DELETE "${VERSIONS_ENDPOINT}/${version_id}"
      printf 'Deleted version %s (tags: %s, created: %s)\n' "$version_id" "$tags" "$created_at"
    fi
  done <<< "$CANDIDATES"

  if [[ -z "$ATTESTATION_CANDIDATES" ]]; then
    printf '%s\n' 'No unreferenced BuildKit provenance versions match the deleted images.'
    return
  fi

  while IFS=$'\t' read -r version_id digest; do
    if [[ "$MODE" == "dry-run" ]]; then
      printf '[DRY RUN] Would delete provenance attestation %s (version: %s)\n' "$digest" "$version_id"
    else
      gh api --method DELETE "${VERSIONS_ENDPOINT}/${version_id}"
      printf 'Deleted provenance attestation %s (version: %s)\n' "$digest" "$version_id"
    fi
  done <<< "$ATTESTATION_CANDIDATES"
}

function main() {
  parse_arguments "$@" || return
  validate_arguments || return
  fetch_versions
  select_candidates
  collect_attestation_candidates
  process_candidates
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
