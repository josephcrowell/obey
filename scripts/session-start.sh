#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

# Check jq dependency
if ! command -v jq &>/dev/null; then
  echo '{"systemMessage": "obey plugin: jq is required but not installed. Install with: sudo apt install jq (Linux) or brew install jq (macOS)"}'
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

stack=$(detect_stack)
rules=$(load_all_rules "$stack")
count=$(echo "$rules" | jq 'length')

if [ "$count" -eq 0 ]; then
  exit 0
fi

context=$(format_rules_as_context "$rules")
context_json=$(echo "$context" | jq -Rs .)

cat <<EOF
{"additionalContext": ${context_json}}
EOF

exit 0
