#!/usr/bin/env python3
"""Antigravity Stop hook for obey: enforce completion checklist rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from antigravity.obey_core import (  # noqa: E402
    load_stop_rules,
    resolve_project_dirs,
)


def build_response(input_data: dict[str, Any]) -> dict[str, Any]:
    # Prevent infinite continuation loops.
    if input_data.get("continuationActive") is True:
        return {}

    # Only enforce completion checklist on normal end-of-turn stops.
    termination_reason = input_data.get("terminationReason", "NO_TOOL_CALL")
    if termination_reason != "NO_TOOL_CALL":
        return {}

    project_dirs = resolve_project_dirs(input_data)
    stop_rules = load_stop_rules(project_dirs)
    if not stop_rules:
        return {}

    checklist = "\n".join(f"- [ ] {rule.get('text', '')}" for rule in stop_rules)
    reason = (
        "obey: Before finishing, check these rules:\n"
        f"{checklist}\n\n"
        "If you haven't completed all items, do them now before stopping."
    )
    return {
        "decision": "continue",
        "reason": reason,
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
