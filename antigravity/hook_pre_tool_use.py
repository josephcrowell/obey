#!/usr/bin/env python3
"""Antigravity PreToolUse hook for obey: block tool calls violating hook rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from antigravity.obey_core import (  # noqa: E402
    extract_field_value,
    load_hook_rules,
    match_pattern,
    resolve_project_dirs,
)


def build_response(input_data: dict[str, Any]) -> dict[str, Any]:
    tool_call = input_data.get("toolCall")
    if not isinstance(tool_call, dict):
        return {}

    tool_name = tool_call.get("name")
    if not isinstance(tool_name, str) or not tool_name:
        return {}

    args = tool_call.get("args")
    if not isinstance(args, dict):
        args = {}

    project_dirs = resolve_project_dirs(input_data)
    hook_rules = load_hook_rules(tool_name, project_dirs)
    if not hook_rules:
        return {}

    violations: list[str] = []
    for rule in hook_rules:
        field = str(rule.get("field") or "")
        pattern = str(rule.get("pattern") or "")
        rule_text = str(rule.get("text") or "")

        if not pattern or pattern in ("none", "null"):
            continue

        value = extract_field_value(tool_name, args, field)
        if value and match_pattern(value, pattern):
            violations.append(f"Rule violated: {rule_text}")

    if not violations:
        return {}

    body = "\n".join(violations)
    reason = (
        f"**obey: BLOCKED**\n\n{body}\n\n"
        "The user has explicitly set this rule. Do NOT retry the same action.\n"
        "Ask the user if they want to make an exception."
    )
    return {
        "decision": "deny",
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
