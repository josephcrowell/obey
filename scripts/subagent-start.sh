#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# Inject rules into subagent context so subagents also follow the rules
stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

if [ "$count" -eq 0 ]; then
  rm -f "$tmp_rules"
  exit 0
fi

context=$(cat "$tmp_rules" | format_rules_as_context)
rm -f "$tmp_rules"

tmp_ctx=$(mktemp)
echo "$context" > "$tmp_ctx"
context_json=$(jq -Rs '.' "$tmp_ctx")
rm -f "$tmp_ctx"

echo "{\"additionalContext\": ${context_json}}"
exit 0
