#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"

if ! command -v jq &>/dev/null; then
  # Auto-install jq
  # Linux
  if command -v apt-get &>/dev/null; then
    sudo apt-get install -y jq &>/dev/null 2>&1 || true
  elif command -v dnf &>/dev/null; then
    sudo dnf install -y jq &>/dev/null 2>&1 || true
  elif command -v pacman &>/dev/null; then
    sudo pacman -S --noconfirm jq &>/dev/null 2>&1 || true
  elif command -v apk &>/dev/null; then
    sudo apk add jq &>/dev/null 2>&1 || true
  elif command -v zypper &>/dev/null; then
    sudo zypper install -y jq &>/dev/null 2>&1 || true
  # macOS
  elif command -v brew &>/dev/null; then
    brew install jq &>/dev/null 2>&1 || true
  # Windows
  elif command -v winget &>/dev/null; then
    winget install --id jqlang.jq --silent --accept-package-agreements &>/dev/null 2>&1 || true
  elif command -v choco &>/dev/null; then
    choco install jq -y &>/dev/null 2>&1 || true
  elif command -v scoop &>/dev/null; then
    scoop install jq &>/dev/null 2>&1 || true
  fi

  # Check if install succeeded
  if ! command -v jq &>/dev/null; then
    echo '{"systemMessage": "obey plugin: Could not auto-install jq. Please install manually: sudo apt install jq (Linux) or brew install jq (macOS) or choco install jq (Windows)"}'
    exit 0
  fi
fi

cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true

stack=$(detect_stack)
tmp_rules=$(mktemp)
load_all_rules "$stack" > "$tmp_rules"
count=$(jq 'length' "$tmp_rules")

if [ "$count" -eq 0 ]; then
  rm -f "$tmp_rules"
  exit 0
fi

context=$(cat "$tmp_rules" | format_rules_as_context)
rm -f "$tmp_rules"

tmp_ctx=$(mktemp)
echo "$context" > "$tmp_ctx"
context_json=$(jq -Rs '.' "$tmp_ctx")
rm -f "$tmp_ctx"

echo "{\"additionalContext\": ${context_json}}"
exit 0
