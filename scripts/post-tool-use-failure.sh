#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

tmp_input=$(mktemp)
cat > "$tmp_input"

tool_name=$(jq -r '.tool_name // ""' "$tmp_input")
stack=$(detect_stack)

# Check if the failure might be related to a rule violation
tmp_rules=$(mktemp)
load_hook_rules "$tool_name" "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

if [ "$count" -gt 0 ]; then
  # Check if the failed command would have been blocked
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
      content) value=$(jq -r '(.tool_input.content // "") + (.tool_input.new_string // "")' "$tmp_input") ;;
    esac

    if [ -n "$value" ] && echo "$value" | grep -qiE "$pattern" 2>/dev/null; then
      tmp_msg=$(mktemp)
      printf "obey: This failure may be related to a rule violation: %s\nConsider this rule before retrying." "$rule_text" > "$tmp_msg"
      msg_json=$(jq -Rs '.' "$tmp_msg")
      rm -f "$tmp_msg" "$tmp_input" "$tmp_rules"
      echo "{\"systemMessage\": ${msg_json}}"
      exit 0
    fi
  done
fi

# Log failure to audit
audit_dir="${HOME}/.config/obey/audit"
mkdir -p "$audit_dir"
audit_file="${audit_dir}/$(date +%Y-%m-%d).log"
timestamp=$(date +%H:%M:%S)
session_id=$(jq -r '.session_id // "unknown"' "$tmp_input")
command=$(jq -r '.tool_input.command // .tool_input.file_path // ""' "$tmp_input" | head -c 200)
echo "${timestamp} [${session_id:0:8}] FAILED ${tool_name}: ${command}" >> "$audit_file" 2>/dev/null || true

rm -f "$tmp_input" "$tmp_rules"
exit 0
