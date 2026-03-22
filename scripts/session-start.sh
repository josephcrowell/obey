#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

if ! command -v jq &>/dev/null; then
  echo '{"systemMessage": "obey plugin: jq is required. Install with: sudo apt install jq (Linux) or brew install jq (macOS) or choco install jq (Windows)"}'
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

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
