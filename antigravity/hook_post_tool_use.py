#!/usr/bin/env python3
"""Antigravity PostToolUse hook for obey: write audit trail entries."""

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from antigravity.obey_core import (  # noqa: E402
    extract_field_value,
    get_audit_dir,
)

_TOOL_LABELS: dict[str, tuple[str, str]] = {
    "run_command": ("BASH", "command"),
    "Bash": ("BASH", "command"),
    "write_file": ("WRITE", "file_path"),
    "write_to_file": ("WRITE", "file_path"),
    "Write": ("WRITE", "file_path"),
    "edit_file": ("EDIT", "file_path"),
    "replace_file_content": ("EDIT", "file_path"),
    "multi_replace_file_content": ("EDIT", "file_path"),
    "Edit": ("EDIT", "file_path"),
    "MultiEdit": ("EDIT", "file_path"),
}


def record_audit_entry(input_data: dict[str, Any]) -> None:
    tool_call = input_data.get("toolCall")
    if not isinstance(tool_call, dict):
        return

    tool_name = tool_call.get("name")
    if not isinstance(tool_name, str) or tool_name not in _TOOL_LABELS:
        return

    label, field = _TOOL_LABELS[tool_name]
    args = tool_call.get("args")
    if not isinstance(args, dict):
        args = {}

    detail = extract_field_value(tool_name, args, field)
    if field == "command":
        detail = detail.replace("\n", " ")[:200]

    conv_id = str(input_data.get("conversationId") or "unknown")[:8]
    now = datetime.datetime.now()
    audit_dir = get_audit_dir()
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_file = audit_dir / f"{now.strftime('%Y-%m-%d')}.log"
    error = input_data.get("error")
    suffix = f" [ERROR: {error}]" if isinstance(error, str) and error else ""
    line = f"{now.strftime('%H:%M:%S')} [{conv_id}] {label}: {detail}{suffix}\n"
    with audit_file.open("a", encoding="utf-8") as fh:
        fh.write(line)


def build_response(input_data: dict[str, Any]) -> dict[str, Any]:
    try:
        record_audit_entry(input_data)
    except OSError:
        pass
    return {}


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
