#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

input=$(cat)
tool_name=$(echo "$input" | jq -r '.tool_name // ""')

stack=$(detect_stack)
rules=$(load_hook_rules "$tool_name" "$stack")
count=$(echo "$rules" | jq 'length')

if [ "$count" -eq 0 ]; then
  exit 0
fi

violations=""

for i in $(seq 0 $((count - 1))); do
  field=$(echo "$rules" | jq -r ".[$i].field")
  pattern=$(echo "$rules" | jq -r ".[$i].pattern")
  rule_text=$(echo "$rules" | jq -r ".[$i].text")

  if [ "$pattern" = "none" ] || [ "$pattern" = "null" ] || [ -z "$pattern" ]; then
    continue
  fi

  value=""
  case "$field" in
    command)
      value=$(echo "$input" | jq -r '.tool_input.command // ""')
      ;;
    file_path)
      value=$(echo "$input" | jq -r '.tool_input.file_path // ""')
      ;;
    content)
      value=$(echo "$input" | jq -r '(.tool_input.content // "") + (.tool_input.new_string // "")')
      edits=$(echo "$input" | jq -r '[.tool_input.edits[]?.new_string // ""] | join(" ")' 2>/dev/null || echo "")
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

if [ -n "$violations" ]; then
  message=$(printf "**obey: BLOCKED**\n\n%b\n\nThe user has explicitly set this rule. Do NOT retry the same action.\nAsk the user if they want to make an exception." "$violations")

  echo "$message" >&2
  exit 2
fi

exit 0
