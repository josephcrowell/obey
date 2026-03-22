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

ensure_global_dir
project_rules_path=$(get_project_rules_path)
stack=$(detect_stack)

global_rules="[]"
stack_rules="[]"
project_rules="[]"

if [ "$filter" = "all" ] || [ "$filter" = "global" ]; then
  [ -f "${OBEY_GLOBAL_RULES}" ] && global_rules=$(cat "${OBEY_GLOBAL_RULES}")
fi

if [ "$filter" = "all" ] || [ "$filter" = "stack" ]; then
  if [ -f "${OBEY_STACK_RULES}" ] && [ "$stack" != "none" ]; then
    stack_rules=$(jq --arg s "$stack" '[.[] | select(.stack == $s)]' "${OBEY_STACK_RULES}")
  fi
fi

if [ "$filter" = "all" ] || [ "$filter" = "project" ]; then
  [ -f "${project_rules_path}" ] && project_rules=$(cat "${project_rules_path}")
fi

# Apply search filter
if [ -n "$search" ]; then
  global_rules=$(echo "$global_rules" | jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]')
  stack_rules=$(echo "$stack_rules" | jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]')
  project_rules=$(echo "$project_rules" | jq --arg s "$search" '[.[] | select(.text | test($s; "i"))]')
fi

jq -n \
  --arg stack "$stack" \
  --argjson global "$global_rules" \
  --argjson stack_rules "$stack_rules" \
  --argjson project "$project_rules" \
  '{detected_stack: $stack, global: $global, stack: $stack_rules, project: $project}'
