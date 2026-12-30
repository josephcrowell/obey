#!/usr/bin/env python3
"""Command-line interface for obey rule management on Antigravity (and standalone)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from antigravity.obey_core import (  # noqa: E402
    add_rule,
    detect_stacks,
    list_rules,
    remove_rule,
    resolve_project_dirs,
)


def _resolve_dirs(project_dir: str | None) -> list[Path]:
    if project_dir:
        return resolve_project_dirs({"workspacePaths": [project_dir], "cwd": project_dir})
    return resolve_project_dirs(None)


def cmd_list(args: argparse.Namespace) -> int:
    project_dirs = _resolve_dirs(args.project_dir)
    result = list_rules(
        project_dirs=project_dirs,
        filter_scope=args.filter,
        search=args.search or "",
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    project_dirs = _resolve_dirs(args.project_dir)
    created, rule = add_rule(
        text=args.text,
        scope=args.scope,
        stack=args.stack,
        mechanism=args.mechanism,
        tool_matcher=args.tool_matcher,
        field=args.field,
        pattern=args.pattern,
        project_dir=project_dirs[0],
    )
    if not created:
        print(f"Rule already exists in {args.scope} scope: {args.text}")
        print("Use /forget to remove it first if you want to change it.")
        return 0

    print("Rule saved:")
    print(f"  Text: {rule['text']}")
    print(f"  Scope: {rule['scope']}")
    print(f"  Mechanism: {rule['mechanism']}")
    print(f"  ID: {rule['id']}")
    if rule["pattern"] != "none":
        print(f"  Pattern: {rule['pattern']}")
    if rule["stack"] != "none":
        print(f"  Stack: {rule['stack']}")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    project_dirs = _resolve_dirs(args.project_dir)
    removed, scope_name = remove_rule(args.id, project_dirs=project_dirs)
    if not removed:
        print(f"Rule not found: {args.id}", file=sys.stderr)
        return 1
    print(f"Rule {args.id} removed from {scope_name} scope.")
    return 0


def cmd_detect_stack(args: argparse.Namespace) -> int:
    project_dirs = _resolve_dirs(args.project_dir)
    stacks = detect_stacks(project_dirs)
    print(stacks[0] if stacks else "none")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="obey_cli", description="Manage obey rules")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List active rules as JSON")
    p_list.add_argument("--filter", default="all", choices=("all", "global", "stack", "project", "local"))
    p_list.add_argument("--search", default="")
    p_list.add_argument("--project-dir", default=None)
    p_list.set_defaults(func=cmd_list)

    p_add = sub.add_parser("add", help="Add a persistent rule")
    p_add.add_argument("--scope", default="project", choices=("global", "stack", "project"))
    p_add.add_argument("--stack", default="none")
    p_add.add_argument("--mechanism", default="instruction", choices=("hook", "instruction", "both"))
    p_add.add_argument("--tool-matcher", default="none")
    p_add.add_argument("--field", default="none")
    p_add.add_argument("--pattern", default="none")
    p_add.add_argument("--text", required=True)
    p_add.add_argument("--project-dir", default=None)
    p_add.set_defaults(func=cmd_add)

    p_rm = sub.add_parser("remove", help="Remove a rule by ID")
    p_rm.add_argument("--id", required=True)
    p_rm.add_argument("--project-dir", default=None)
    p_rm.set_defaults(func=cmd_remove)

    p_stack = sub.add_parser("detect-stack", help="Detect project language stack")
    p_stack.add_argument("--project-dir", default=None)
    p_stack.set_defaults(func=cmd_detect_stack)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
