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
if echo "$user_prompt" | grep -qiE '^(read |show |open |fix |debug |run |build |test |create |make a |make the |make this |make it |write |edit |delete |find |search |check |look |what |how |why |where |can |could |would |is |are |do |does |explain |help |list |update |add a |remove |install |implement )'; then
  exit 0
fi

# Skip if user is explicitly using /remember (skill handles it)
if echo "$user_prompt" | grep -qiE '^/remember'; then
  exit 0
fi

# Check for rule-like language
if echo "$user_prompt" | grep -qiE "(never|always|don'?t|do not|make sure|prefer|should|must|ensure|stop doing|from now|rule[: ]|remember[: ]|important|please don)" 2>/dev/null; then
  tmp_out=$(mktemp)
  cat > "$tmp_out" <<'HOOK_EOF'
{"systemMessage": "OBEY PLUGIN: The user's message appears to contain a rule or persistent instruction. You MUST do the following:\n\n1. IMMEDIATELY use /remember to save it as a persistent rule (determine the correct scope and enforcement)\n2. After saving, tell the user: 'I saved this as a rule: [rule text]. Scope: [global/stack/project]. Want to keep it or remove it?'\n3. If the user wants to remove it, use /forget\n\nDo NOT just suggest /remember — actually run it now. The user expects rules to be saved when they state them."}
HOOK_EOF
  cat "$tmp_out"
  rm -f "$tmp_out"
  exit 0
fi

exit 0
