#!/usr/bin/env bash
# Common functions for obey plugin scripts
# Cross-platform: Linux, macOS, Windows (Git Bash/MSYS2/WSL)
# NOTE: Avoids pipe-based jq operations — uses temp files instead
# because jq uses /proc/fd/ internally which doesn't exist on Windows
set -euo pipefail

OBEY_GLOBAL_DIR="${HOME}/.config/obey"
OBEY_GLOBAL_RULES="${OBEY_GLOBAL_DIR}/global-rules.json"
OBEY_STACK_RULES="${OBEY_GLOBAL_DIR}/stack-rules.json"
OBEY_PROJECT_RULES=".claude/obey.rules.local.json"

ensure_global_dir() {
  mkdir -p "${OBEY_GLOBAL_DIR}"
  [ -f "${OBEY_GLOBAL_RULES}" ] || echo '[]' > "${OBEY_GLOBAL_RULES}"
  [ -f "${OBEY_STACK_RULES}" ] || echo '[]' > "${OBEY_STACK_RULES}"
}

ensure_project_rules() {
  local project_dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
  local rules_file="${project_dir}/${OBEY_PROJECT_RULES}"
  mkdir -p "${project_dir}/.claude"
  if [ ! -f "${rules_file}" ]; then
    echo '[]' > "${rules_file}"
  fi
  # Auto-add to .gitignore if git repo
  local gitignore="${project_dir}/.gitignore"
  if [ -d "${project_dir}/.git" ] && [ -f "$gitignore" ]; then
    if ! grep -q "obey.rules.local.json" "$gitignore" 2>/dev/null; then
      printf '\n# obey plugin (personal rules)\n.claude/obey.rules.local.json\n' >> "$gitignore"
    fi
  elif [ -d "${project_dir}/.git" ] && [ ! -f "$gitignore" ]; then
    printf '# obey plugin (personal rules)\n.claude/obey.rules.local.json\n' > "$gitignore"
  fi
}

get_project_rules_path() {
  local project_dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
  echo "${project_dir}/${OBEY_PROJECT_RULES}"
}

detect_stack() {
  local project_dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
  if [ -f "${project_dir}/Cargo.toml" ]; then echo "rust"
  elif [ -f "${project_dir}/package.json" ]; then echo "node"
  elif [ -f "${project_dir}/pyproject.toml" ] || [ -f "${project_dir}/setup.py" ] || [ -f "${project_dir}/requirements.txt" ]; then echo "python"
  elif [ -f "${project_dir}/go.mod" ]; then echo "go"
  elif [ -f "${project_dir}/pom.xml" ] || [ -f "${project_dir}/build.gradle" ] || [ -f "${project_dir}/build.gradle.kts" ]; then echo "java"
  else echo "none"
  fi
}

# Load all applicable rules as a JSON array
# Uses temp files instead of pipes to avoid /proc/fd/ issues on Windows
load_all_rules() {
  local stack="${1:-none}"
  local tmp
  tmp=$(mktemp)
  echo '[]' > "$tmp"

  ensure_global_dir

  # Global rules
  if [ -f "${OBEY_GLOBAL_RULES}" ]; then
    jq -s '.[0] + .[1]' "$tmp" "${OBEY_GLOBAL_RULES}" > "${tmp}.new" && mv "${tmp}.new" "$tmp"
  fi

  # Stack rules (filtered by current stack)
  if [ -f "${OBEY_STACK_RULES}" ] && [ "$stack" != "none" ]; then
    local tmp_stack
    tmp_stack=$(mktemp)
    jq --arg s "$stack" '[.[] | select(.stack == $s)]' "${OBEY_STACK_RULES}" > "$tmp_stack"
    jq -s '.[0] + .[1]' "$tmp" "$tmp_stack" > "${tmp}.new" && mv "${tmp}.new" "$tmp"
    rm -f "$tmp_stack"
  fi

  # Project rules
  local project_rules_path
  project_rules_path=$(get_project_rules_path)
  if [ -f "${project_rules_path}" ]; then
    jq -s '.[0] + .[1]' "$tmp" "${project_rules_path}" > "${tmp}.new" && mv "${tmp}.new" "$tmp"
  fi

  cat "$tmp"
  rm -f "$tmp"
}

# Load only hook-enforceable rules for a specific tool
load_hook_rules() {
  local tool_name="${1}"
  local stack="${2:-none}"
  local tmp
  tmp=$(mktemp)

  load_all_rules "$stack" > "$tmp"

  jq --arg tool "$tool_name" '[.[] | select(
    (.mechanism == "hook" or .mechanism == "both") and
    (.tool_matcher == $tool or .tool_matcher == "*" or
     (.tool_matcher | split("|") | any(. == $tool)))
  )]' "$tmp"

  rm -f "$tmp"
}

# Load instruction rules that should be reminded for a specific tool
load_reminder_rules() {
  local tool_name="${1}"
  local stack="${2:-none}"
  local tmp
  tmp=$(mktemp)

  load_all_rules "$stack" > "$tmp"

  jq --arg tool "$tool_name" '[.[] | select(
    (.mechanism == "instruction" or .mechanism == "both") and
    .tool_matcher != "none" and
    (.tool_matcher == $tool or .tool_matcher == "*" or
     (.tool_matcher | split("|") | any(. == $tool)))
  )]' "$tmp"

  rm -f "$tmp"
}

# Format rules as context text for injection
format_rules_as_context() {
  local tmp
  tmp=$(mktemp)
  # Write rules to temp file to avoid pipe issues
  cat > "$tmp"

  local count
  count=$(jq 'length' "$tmp")

  if [ "$count" -eq 0 ]; then
    rm -f "$tmp"
    return
  fi

  echo "=== OBEY: USER RULES (${count} active) ==="
  echo "The user has set the following rules. You MUST follow them."
  echo "Violating these rules damages user trust. When in doubt, ASK."
  echo ""

  local global_rules stack_rules project_rules
  global_rules=$(jq -r '[.[] | select(.scope == "global")] | .[] | "- [" + .mechanism + "] " + .text' "$tmp")
  stack_rules=$(jq -r '[.[] | select(.scope == "stack")] | .[] | "- [" + .mechanism + "] (" + .stack + ") " + .text' "$tmp")
  project_rules=$(jq -r '[.[] | select(.scope == "project")] | .[] | "- [" + .mechanism + "] " + .text' "$tmp")

  if [ -n "$global_rules" ]; then
    echo "Global rules (always apply):"
    echo "$global_rules"
    echo ""
  fi

  if [ -n "$stack_rules" ]; then
    echo "Stack rules (language-specific):"
    echo "$stack_rules"
    echo ""
  fi

  if [ -n "$project_rules" ]; then
    echo "Project rules (this project only):"
    echo "$project_rules"
    echo ""
  fi

  echo "=== END OBEY RULES ==="
  rm -f "$tmp"
}

next_rule_id() {
  local ts
  ts=$(date +%s)
  local rand
  rand=$((RANDOM % 10000))
  printf "%s%04d" "$ts" "$rand"
}
