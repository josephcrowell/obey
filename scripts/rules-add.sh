#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

scope="project"
stack="none"
mechanism="instruction"
tool_matcher="none"
field="none"
pattern="none"
text=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --scope) scope="$2"; shift 2 ;;
    --stack) stack="$2"; shift 2 ;;
    --mechanism) mechanism="$2"; shift 2 ;;
    --tool-matcher) tool_matcher="$2"; shift 2 ;;
    --field) field="$2"; shift 2 ;;
    --pattern) pattern="$2"; shift 2 ;;
    --text) text="$2"; shift 2 ;;
    *) shift ;;
  esac
done

if [ -z "$text" ]; then
  echo "Error: --text is required" >&2
  exit 1
fi

ensure_global_dir

rule_id=$(next_rule_id)
created=$(date -Iseconds 2>/dev/null || date +%Y-%m-%dT%H:%M:%S)

rule_json=$(jq -n \
  --arg id "$rule_id" \
  --arg text "$text" \
  --arg scope "$scope" \
  --arg stack "$stack" \
  --arg mechanism "$mechanism" \
  --arg tool_matcher "$tool_matcher" \
  --arg field "$field" \
  --arg pattern "$pattern" \
  --arg created "$created" \
  '{id: $id, text: $text, scope: $scope, stack: $stack, mechanism: $mechanism, tool_matcher: $tool_matcher, field: $field, pattern: $pattern, created: $created}')

case "$scope" in
  global) target="${OBEY_GLOBAL_RULES}" ;;
  stack) target="${OBEY_STACK_RULES}" ;;
  project)
    ensure_project_rules
    target=$(get_project_rules_path)
    ;;
  *) echo "Error: unknown scope: $scope" >&2; exit 1 ;;
esac

# Check for duplicate (same text, same scope)
if [ -f "$target" ]; then
  dup_count=$(jq --arg t "$text" '[.[] | select(.text == $t)] | length' "$target")
  if [ "$dup_count" -gt 0 ]; then
    echo "Rule already exists in ${scope} scope: ${text}"
    echo "Use /forget to remove it first if you want to change it."
    exit 0
  fi
fi

tmp_rule=$(mktemp)
echo "$rule_json" > "$tmp_rule"

if [ -f "$target" ]; then
  jq --slurpfile rule "$tmp_rule" '. + [$rule[0]]' "$target" > "${target}.tmp" && mv "${target}.tmp" "$target"
else
  echo "[$rule_json]" > "$target"
fi

rm -f "$tmp_rule"

echo "Rule saved:"
echo "  Text: ${text}"
echo "  Scope: ${scope}"
echo "  Mechanism: ${mechanism}"
echo "  ID: ${rule_id}"
[ "$pattern" != "none" ] && echo "  Pattern: ${pattern}" || true
[ "$stack" != "none" ] && echo "  Stack: ${stack}" || true
