#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

rule_id=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --id) rule_id="$2"; shift 2 ;;
    *) shift ;;
  esac
done

if [ -z "$rule_id" ]; then
  echo "Error: --id is required" >&2
  exit 1
fi

ensure_global_dir
project_rules_path=$(get_project_rules_path)
removed=false

for target in "${OBEY_GLOBAL_RULES}" "${OBEY_STACK_RULES}" "${project_rules_path}"; do
  if [ -f "$target" ]; then
    count_before=$(jq 'length' "$target")
    jq --arg id "$rule_id" '[.[] | select(.id != $id)]' "$target" > "${target}.tmp"
    count_after=$(jq 'length' "${target}.tmp")
    if [ "$count_before" != "$count_after" ]; then
      mv "${target}.tmp" "$target"
      removed=true
      echo "Rule ${rule_id} removed."
    else
      rm -f "${target}.tmp"
    fi
  fi
done

if [ "$removed" = false ]; then
  echo "Rule not found: ${rule_id}" >&2
  exit 1
fi
