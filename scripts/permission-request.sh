#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# Read input
tmp_input=$(mktemp)
cat > "$tmp_input"

tool_name=$(jq -r '.tool_name // ""' "$tmp_input")
stack=$(detect_stack)

# Check if any hook rule would block this — auto-deny instead of prompting
tmp_rules=$(mktemp)
load_hook_rules "$tool_name" "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

if [ "$count" -eq 0 ]; then
  rm -f "$tmp_input" "$tmp_rules"
  exit 0
fi

# Check each rule against the tool input
for i in $(seq 0 $((count - 1))); do
  field=$(jq -r ".[$i].field" "$tmp_rules")
  pattern=$(jq -r ".[$i].pattern" "$tmp_rules")
  rule_text=$(jq -r ".[$i].text" "$tmp_rules")

  if [ "$pattern" = "none" ] || [ "$pattern" = "null" ] || [ -z "$pattern" ]; then
    continue
  fi

  value=""
  case "$field" in
    command) value=$(jq -r '.tool_input.command // ""' "$tmp_input") ;;
    file_path) value=$(jq -r '.tool_input.file_path // ""' "$tmp_input") ;;
    content)
      value=$(jq -r '(.tool_input.content // "") + (.tool_input.new_string // "")' "$tmp_input")
      ;;
  esac

  if [ -n "$value" ] && echo "$value" | grep -qiE "$pattern" 2>/dev/null; then
    rm -f "$tmp_input" "$tmp_rules"
    # Auto-deny the permission request
    cat <<EOF
{
  "hookSpecificOutput": {
    "hookEventName": "PermissionRequest",
    "decision": {
      "behavior": "deny",
      "message": "obey: Auto-denied by rule: ${rule_text}"
    }
  }
}
EOF
    exit 0
  fi
done

rm -f "$tmp_input" "$tmp_rules"
exit 0
