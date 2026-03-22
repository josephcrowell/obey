#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/common.sh"
cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" 2>/dev/null || true
detect_stack
