#!/usr/bin/env bash
# Install, symlink, or uninstall the obey Antigravity plugin into ~/.gemini/config/plugins/obey.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${ANTIGRAVITY_PLUGINS_DIR:-${HOME}/.gemini/config/plugins}/obey"

MODE="copy"
case "${1:-}" in
  --link) MODE="link" ;;
  --copy|"") MODE="copy" ;;
  --uninstall) MODE="uninstall" ;;
  -h|--help)
    cat <<'EOF'
Usage: ./install-antigravity.sh [--copy | --link | --uninstall]

  --copy       Copy the plugin into ~/.gemini/config/plugins/obey (default).
  --link       Symlink ~/.gemini/config/plugins/obey to this checkout (for dev).
  --uninstall  Remove ~/.gemini/config/plugins/obey (keeps ~/.config/obey rules).
EOF
    exit 0
    ;;
  *)
    echo "Unknown option: $1 (use --help)" >&2
    exit 2
    ;;
esac

if [ "$MODE" = "uninstall" ]; then
  rm -rf "$TARGET_DIR"
  echo "Removed Antigravity plugin at ${TARGET_DIR}."
  echo "Your rules in ~/.config/obey/ were kept untouched."
  exit 0
fi

mkdir -p "$(dirname "$TARGET_DIR")"
rm -rf "$TARGET_DIR"

if [ "$MODE" = "link" ]; then
  ln -s "$SCRIPT_DIR" "$TARGET_DIR"
  echo "Linked ${TARGET_DIR} -> ${SCRIPT_DIR}"
else
  mkdir -p "$TARGET_DIR"
  cp "${SCRIPT_DIR}/plugin.json" "${SCRIPT_DIR}/hooks.json" "${SCRIPT_DIR}/README.md" "${SCRIPT_DIR}/LICENSE" "$TARGET_DIR/"
  cp -R "${SCRIPT_DIR}/antigravity" "${SCRIPT_DIR}/skills" "${SCRIPT_DIR}/scripts" "$TARGET_DIR/"
  rm -rf "${TARGET_DIR}/antigravity/__pycache__"
  echo "Installed obey Antigravity plugin into ${TARGET_DIR}."
fi

echo "Existing Claude obey rules (~/.config/obey/ and .claude/obey.rules.local.json) are loaded automatically."
