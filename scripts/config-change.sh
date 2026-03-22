#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# When settings change, re-inject rules in case they were affected
stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

if [ "$count" -eq 0 ]; then
  rm -f "$tmp_rules"
  exit 0
fi

tmp_msg=$(mktemp)
printf "obey: Settings changed. Reminder — %d rule(s) are active. Run /rules to review." "$count" > "$tmp_msg"
msg_json=$(jq -Rs '.' "$tmp_msg")
rm -f "$tmp_msg" "$tmp_rules"

echo "{\"systemMessage\": ${msg_json}}"
exit 0
