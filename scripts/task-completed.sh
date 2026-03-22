#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"

# Find completion checklist rules (same as stop rules)
stop_rules=$(jq '[.[] | select(.tool_matcher == "stop")]' "$tmp_rules")
stop_count=$(echo "$stop_rules" | jq 'length')
rm -f "$tmp_rules"

if [ "$stop_count" -eq 0 ]; then
  exit 0
fi

tmp_msg=$(mktemp)
printf "obey: Task completed. Verify checklist:\n" > "$tmp_msg"
echo "$stop_rules" | jq -r '.[] | "- [ ] " + .text' >> "$tmp_msg"

msg_json=$(jq -Rs '.' "$tmp_msg")
rm -f "$tmp_msg"

echo "{\"systemMessage\": ${msg_json}}"
exit 0
