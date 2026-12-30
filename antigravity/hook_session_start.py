#!/usr/bin/env python3
"""Antigravity SessionStart hook for obey: inject all active user rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from antigravity.obey_core import (  # noqa: E402
    format_rules_as_context,
    load_all_rules,
    resolve_project_dirs,
)


def build_response(input_data: dict[str, Any]) -> dict[str, Any]:
    project_dirs = resolve_project_dirs(input_data)
    rules = load_all_rules(project_dirs)
    context = format_rules_as_context(rules)
    if not context:
        return {}
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": context,
                }
            }
        ]
    }


def main() -> None:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        reply = build_response(data) if isinstance(data, dict) else {}
    except Exception:
        reply = {}
    json.dump(reply, sys.stdout)
    sys.exit(0)


if __name__ == "__main__":
    main()
