#!/usr/bin/env bash
set -euo pipefail

# Read input to temp file (avoids pipe/fd issues on Windows)
tmp_input=$(mktemp)
cat > "$tmp_input"

user_prompt=$(jq -r '.prompt // ""' "$tmp_input")
rm -f "$tmp_input"

length=${#user_prompt}
if [ "$length" -lt 10 ]; then
  exit 0
fi

# Skip pure questions
if echo "$user_prompt" | grep -qE '\?\s*$'; then
  exit 0
fi

# Skip obvious code/tool requests
if echo "$user_prompt" | grep -qiE '^(read |show |open |fix |debug |run |build |test |create |make |write |edit |delete |find |search |check |look |what |how |why |where |can |could |would |is |are |do |does |explain |help |list |update |add a |remove |install |implement )'; then
  exit 0
fi

# Check for rule-like language
if echo "$user_prompt" | grep -qiE "(never|always|don'?t|do not|make sure|prefer|should|must|ensure|stop doing|from now|rule|remember|important|please don)" 2>/dev/null; then
  tmp_out=$(mktemp)
  echo '{"systemMessage": "The user'\''s message may contain a rule or persistent instruction. If it genuinely contains a behavioral instruction (not a one-time request), suggest saving it with /remember so it persists across sessions and gets actively enforced."}' > "$tmp_out"
  cat "$tmp_out"
  rm -f "$tmp_out"
  exit 0
fi

exit 0
