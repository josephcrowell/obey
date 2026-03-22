#!/usr/bin/env bash
set -euo pipefail

# Log subagent completion to audit
audit_dir="${HOME}/.config/obey/audit"
mkdir -p "$audit_dir"
audit_file="${audit_dir}/$(date +%Y-%m-%d).log"
timestamp=$(date +%H:%M:%S)

tmp_input=$(mktemp)
cat > "$tmp_input"
session_id=$(jq -r '.session_id // "unknown"' "$tmp_input")
rm -f "$tmp_input"

echo "${timestamp} [${session_id:0:8}] SUBAGENT STOP" >> "$audit_file" 2>/dev/null || true
exit 0
