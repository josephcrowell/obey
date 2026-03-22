#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

# Read input
tmp_input=$(mktemp)
cat > "$tmp_input"

tool_name=$(jq -r '.tool_name // ""' "$tmp_input")

# Log to audit file (async, non-blocking)
audit_dir="${HOME}/.config/obey/audit"
mkdir -p "$audit_dir"

audit_file="${audit_dir}/$(date +%Y-%m-%d).log"
timestamp=$(date +%H:%M:%S)
session_id=$(jq -r '.session_id // "unknown"' "$tmp_input")

case "$tool_name" in
  Bash)
    command=$(jq -r '.tool_input.command // ""' "$tmp_input" | head -c 200)
    echo "${timestamp} [${session_id:0:8}] BASH: ${command}" >> "$audit_file" 2>/dev/null || true
    ;;
  Write)
    file_path=$(jq -r '.tool_input.file_path // ""' "$tmp_input")
    echo "${timestamp} [${session_id:0:8}] WRITE: ${file_path}" >> "$audit_file" 2>/dev/null || true
    ;;
  Edit|MultiEdit)
    file_path=$(jq -r '.tool_input.file_path // ""' "$tmp_input")
    echo "${timestamp} [${session_id:0:8}] EDIT: ${file_path}" >> "$audit_file" 2>/dev/null || true
    ;;
esac

# Check post-tool rules (rules that check output/results)
stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"

# Find rules with tool_matcher "post:<tool>" pattern
post_rules=$(jq --arg tool "post:${tool_name}" '[.[] | select(.tool_matcher == $tool)]' "$tmp_rules")
post_count=$(echo "$post_rules" | jq 'length')
rm -f "$tmp_rules"

if [ "$post_count" -gt 0 ]; then
  # Check tool output against post-rules
  tool_output=$(jq -r '.tool_output // ""' "$tmp_input" | head -c 5000)

  for i in $(seq 0 $((post_count - 1))); do
    pattern=$(echo "$post_rules" | jq -r ".[$i].pattern")
    rule_text=$(echo "$post_rules" | jq -r ".[$i].text")

    if [ "$pattern" != "none" ] && [ "$pattern" != "null" ] && [ -n "$pattern" ]; then
      if echo "$tool_output" | grep -qiE "$pattern" 2>/dev/null; then
        tmp_msg=$(mktemp)
        printf "obey warning: Post-tool rule triggered after %s:\n- %s" "$tool_name" "$rule_text" > "$tmp_msg"
        msg_json=$(jq -Rs '.' "$tmp_msg")
        rm -f "$tmp_msg"
        echo "{\"systemMessage\": ${msg_json}}"
        rm -f "$tmp_input"
        exit 0
      fi
    fi
  done
fi

rm -f "$tmp_input"
exit 0
