#!/usr/bin/env bash
set -euo pipefail

input=$(cat)
user_prompt=$(echo "$input" | jq -r '.prompt // ""')

# Skip very short messages, questions, and obvious non-rule messages
length=${#user_prompt}
if [ "$length" -lt 10 ]; then
  exit 0
fi

# Skip pure questions (end with ?)
if echo "$user_prompt" | grep -qE '\?\s*$'; then
  exit 0
fi

# Skip obvious code/tool requests that are never rules
if echo "$user_prompt" | grep -qiE '^(read |show |open |fix |debug |run |build |test |create |make |write |edit |delete |find |search |check |look |what |how |why |where |can |could |would |is |are |do |does |explain |help |list |update |add a |remove |install |implement )'; then
  exit 0
fi

# Quick pre-filter: does this message contain language that MIGHT be a rule?
# This catches both explicit ("never push to main") and implicit ("i prefer tabs", "make sure to test")
if echo "$user_prompt" | grep -qiE "(never|always|don'?t|do not|make sure|prefer|should|must|ensure|stop doing|from now|rule|remember|important|please don)" 2>/dev/null; then
  context="The user's message may contain a rule or persistent instruction they want you to follow. If it does, suggest saving it with /remember so it persists across sessions and gets actively enforced. Ask: \"Would you like me to save this as a persistent rule with /remember?\" Only suggest this if the message genuinely contains a behavioral instruction — not if it's just a one-time request."
  context_json=$(echo "$context" | jq -Rs .)

  cat <<EOF
{"systemMessage": ${context_json}}
EOF
  exit 0
fi

exit 0
