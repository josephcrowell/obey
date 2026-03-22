#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# Read input to temp file (avoids pipe/fd issues on Windows)
tmp_input=$(mktemp)
cat > "$tmp_input"

tool_name=$(jq -r '.tool_name // ""' "$tmp_input")
stack=$(detect_stack)

# --- Check hook rules (block violations) ---
tmp_rules=$(mktemp)
load_hook_rules "$tool_name" "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

violations=""

if [ "$count" -gt 0 ]; then
  for i in $(seq 0 $((count - 1))); do
    field=$(jq -r ".[$i].field" "$tmp_rules")
    pattern=$(jq -r ".[$i].pattern" "$tmp_rules")
    rule_text=$(jq -r ".[$i].text" "$tmp_rules")

    if [ "$pattern" = "none" ] || [ "$pattern" = "null" ] || [ -z "$pattern" ]; then
      continue
    fi

    value=""
    case "$field" in
      command)
        value=$(jq -r '.tool_input.command // ""' "$tmp_input")
        ;;
      file_path)
        value=$(jq -r '.tool_input.file_path // ""' "$tmp_input")
        ;;
      content)
        value=$(jq -r '(.tool_input.content // "") + (.tool_input.new_string // "")' "$tmp_input")
        edits=$(jq -r '[.tool_input.edits[]?.new_string // ""] | join(" ")' "$tmp_input" 2>/dev/null || echo "")
        value="${value} ${edits}"
        ;;
    esac

    if [ -n "$value" ] && echo "$value" | grep -qiE "$pattern" 2>/dev/null; then
      if [ -n "$violations" ]; then
        violations="${violations}\n"
      fi
      violations="${violations}Rule violated: ${rule_text}"
    fi
  done
fi

rm -f "$tmp_rules"

# If violations found, block
if [ -n "$violations" ]; then
  message=$(printf "**obey: BLOCKED**\n\n%b\n\nThe user has explicitly set this rule. Do NOT retry the same action.\nAsk the user if they want to make an exception." "$violations")
  echo "$message" >&2
  rm -f "$tmp_input"
  exit 2
fi

# --- Check instruction rules (gentle reminders, no blocking) ---
tmp_reminders=$(mktemp)
load_reminder_rules "$tool_name" "$stack" > "$tmp_reminders"
reminder_count=$(jq 'length' "$tmp_reminders")

if [ "$reminder_count" -gt 0 ]; then
  reminder_text=$(jq -r '.[] | "- " + .text' "$tmp_reminders")
  tmp_msg=$(mktemp)
  printf "obey reminder:\n%s" "$reminder_text" > "$tmp_msg"
  msg_json=$(jq -Rs '.' "$tmp_msg")
  rm -f "$tmp_msg"

  echo "{\"systemMessage\": ${msg_json}}"
  rm -f "$tmp_reminders" "$tmp_input"
  exit 0
fi

rm -f "$tmp_reminders" "$tmp_input"
exit 0
