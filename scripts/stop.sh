#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# Prevent infinite loop — if stop hook already fired, don't fire again
tmp_input=$(mktemp)
cat > "$tmp_input"
stop_active=$(jq -r '.stop_hook_active // false' "$tmp_input")
rm -f "$tmp_input"

if [ "$stop_active" = "true" ]; then
  exit 0
fi

stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"

# Find rules with tool_matcher "stop" (completion checklist rules)
stop_rules=$(jq '[.[] | select(.tool_matcher == "stop")]' "$tmp_rules")
stop_count=$(echo "$stop_rules" | jq 'length')
rm -f "$tmp_rules"

if [ "$stop_count" -eq 0 ]; then
  exit 0
fi

# Build checklist
tmp_msg=$(mktemp)
printf "obey: Before finishing, check these rules:\n" > "$tmp_msg"
echo "$stop_rules" | jq -r '.[] | "- [ ] " + .text' >> "$tmp_msg"
printf "\nIf you haven't completed all items, do them now before stopping." >> "$tmp_msg"

msg_json=$(jq -Rs '.' "$tmp_msg")
rm -f "$tmp_msg"

echo "{\"decision\": \"block\", \"reason\": ${msg_json}}" >&2
exit 2
