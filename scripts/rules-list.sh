#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

filter="all"
search=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --filter) filter="$2"; shift 2 ;;
    --search) search="$2"; shift 2 ;;
    *) shift ;;
  esac
done

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true
ensure_global_dir

project_rules_path=$(get_project_rules_path)
stack=$(detect_stack)

tmp_global=$(mktemp)
tmp_stack=$(mktemp)
tmp_project=$(mktemp)
echo '[]' > "$tmp_global"
echo '[]' > "$tmp_stack"
echo '[]' > "$tmp_project"

if [ "$filter" = "all" ] || [ "$filter" = "global" ]; then
  [ -f "${OBEY_GLOBAL_RULES}" ] && cp "${OBEY_GLOBAL_RULES}" "$tmp_global"
fi

if [ "$filter" = "all" ] || [ "$filter" = "stack" ]; then
  if [ -f "${OBEY_STACK_RULES}" ] && [ "$stack" != "none" ]; then
    jq --arg s "$stack" '[.[] | select(.stack == $s)]' "${OBEY_STACK_RULES}" > "$tmp_stack"
  fi
fi

if [ "$filter" = "all" ] || [ "$filter" = "project" ]; then
  [ -f "${project_rules_path}" ] && cp "${project_rules_path}" "$tmp_project"
fi

if [ -n "$search" ]; then
  jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]' "$tmp_global" > "${tmp_global}.new" && mv "${tmp_global}.new" "$tmp_global"
  jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]' "$tmp_stack" > "${tmp_stack}.new" && mv "${tmp_stack}.new" "$tmp_stack"
  jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]' "$tmp_project" > "${tmp_project}.new" && mv "${tmp_project}.new" "$tmp_project"
fi

tmp_out=$(mktemp)
jq -n \
  --arg stack "$stack" \
  --slurpfile global "$tmp_global" \
  --slurpfile stack_rules "$tmp_stack" \
  --slurpfile project "$tmp_project" \
  '{detected_stack: $stack, global: $global[0], stack: $stack_rules[0], project: $project[0]}' > "$tmp_out"

cat "$tmp_out"
rm -f "$tmp_global" "$tmp_stack" "$tmp_project" "$tmp_out"
