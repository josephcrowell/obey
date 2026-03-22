#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# When Claude is idle/waiting, remind about active rules
stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")
rm -f "$tmp_rules"

if [ "$count" -gt 0 ]; then
  echo "{\"systemMessage\": \"obey: ${count} rule(s) active. Run /rules to review.\"}"
fi

exit 0
