#!/usr/bin/env bash
set -euo pipefail

input=$(cat)
user_prompt=$(echo "$input" | jq -r '.prompt // ""')

# Check for natural rule patterns (case insensitive)
# Only trigger on clear rule statements, not questions
if echo "$user_prompt" | grep -qiE "^(remember[: ]+|from now on[,: ]+|rule[: ]+|never\s+|always\s+|don'?t ever\s+)" 2>/dev/null; then
  # Exclude questions
  if ! echo "$user_prompt" | grep -qE '\?\s*$' 2>/dev/null; then
    context="The user appears to be stating a rule or persistent instruction. You should use the /remember skill to save this as a persistent rule that will be enforced across sessions. Suggest: Would you like me to save this as a persistent rule with /remember?"
    context_json=$(echo "$context" | jq -Rs .)

    cat <<EOF
{"systemMessage": ${context_json}}
EOF
    exit 0
  fi
fi

exit 0
