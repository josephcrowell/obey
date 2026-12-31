#!/usr/bin/env python3
"""Shared rule loading, matching, formatting, and CRUD logic for obey on Antigravity.

Reads and writes the same rule files used by the Claude Code obey plugin
(~/.config/obey/global-rules.json, ~/.config/obey/stack-rules.json, and
<project>/.claude/obey.rules.local.json) plus optional Antigravity-native
<project>/.agents/obey.rules.local.json files so rules carry over seamlessly
between Claude Code and Antigravity.
"""

from __future__ import annotations

import datetime
import json
import os
import random
import re
import shlex
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_RULES_RELPATHS = (
    ".claude/obey.rules.local.json",
    ".agents/obey.rules.local.json",
)

# Maps both Antigravity tool names and Claude Code tool names to the set of
# rule tool_matcher tokens they satisfy.
TOOL_ALIASES: dict[str, frozenset[str]] = {
    "run_command": frozenset({"run_command", "Bash"}),
    "Bash": frozenset({"run_command", "Bash"}),
    "write_file": frozenset({"write_file", "write_to_file", "Write"}),
    "write_to_file": frozenset({"write_file", "write_to_file", "Write"}),
    "Write": frozenset({"write_file", "write_to_file", "Write"}),
    "edit_file": frozenset(
        {"edit_file", "replace_file_content", "multi_replace_file_content", "Edit", "MultiEdit"}
    ),
    "replace_file_content": frozenset(
        {"edit_file", "replace_file_content", "multi_replace_file_content", "Edit", "MultiEdit"}
    ),
    "multi_replace_file_content": frozenset(
        {"edit_file", "replace_file_content", "multi_replace_file_content", "Edit", "MultiEdit"}
    ),
    "Edit": frozenset(
        {"edit_file", "replace_file_content", "multi_replace_file_content", "Edit", "MultiEdit"}
    ),
    "MultiEdit": frozenset(
        {"edit_file", "replace_file_content", "multi_replace_file_content", "Edit", "MultiEdit"}
    ),
}

_GREP_BIN = shutil.which("grep")


def get_global_dir() -> Path:
    env_dir = os.environ.get("OBEY_GLOBAL_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    return Path.home() / ".config" / "obey"


def get_global_rules_path() -> Path:
    return get_global_dir() / "global-rules.json"


def get_stack_rules_path() -> Path:
    return get_global_dir() / "stack-rules.json"


def get_audit_dir() -> Path:
    return get_global_dir() / "audit"


def ensure_global_dir() -> None:
    global_dir = get_global_dir()
    global_dir.mkdir(parents=True, exist_ok=True)
    for path in (get_global_rules_path(), get_stack_rules_path()):
        if not path.exists():
            path.write_text("[]\n", encoding="utf-8")


def _find_git_root(directory: Path) -> Path | None:
    current = directory
    while True:
        if (current / ".git").exists():
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent


def resolve_project_dirs(input_data: dict[str, Any] | None = None) -> list[Path]:
    """Resolve candidate workspace/project root directories from hook input."""
    candidates: list[Path] = []
    seen: set[str] = set()

    def _add(raw_path: str | Path | None) -> None:
        if not raw_path:
            return
        try:
            resolved = Path(raw_path).expanduser().resolve()
        except OSError:
            return
        if not resolved.is_dir():
            return
        key = str(resolved)
        if key not in seen:
            seen.add(key)
            candidates.append(resolved)

    if isinstance(input_data, dict):
        ws_paths = input_data.get("workspacePaths")
        if isinstance(ws_paths, list):
            for entry in ws_paths:
                if isinstance(entry, str):
                    _add(entry)
        cwd = input_data.get("cwd")
        if isinstance(cwd, str):
            _add(cwd)
            cwd_path = Path(cwd).expanduser()
            if cwd_path.is_dir():
                git_root = _find_git_root(cwd_path.resolve())
                if git_root is not None:
                    _add(git_root)

    env_project = os.environ.get("OBEY_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR")
    if env_project:
        _add(env_project)

    if not candidates:
        _add(Path.cwd())

    return candidates


def detect_stack_in_dir(project_dir: Path) -> str:
    if (project_dir / "Cargo.toml").is_file():
        return "rust"
    if (project_dir / "package.json").is_file():
        return "node"
    if (
        (project_dir / "pyproject.toml").is_file()
        or (project_dir / "setup.py").is_file()
        or (project_dir / "requirements.txt").is_file()
    ):
        return "python"
    if (project_dir / "go.mod").is_file():
        return "go"
    if (
        (project_dir / "pom.xml").is_file()
        or (project_dir / "build.gradle").is_file()
        or (project_dir / "build.gradle.kts").is_file()
    ):
        return "java"
    return "none"


def detect_stacks(project_dirs: list[Path]) -> list[str]:
    stacks: list[str] = []
    for d in project_dirs:
        stack = detect_stack_in_dir(d)
        if stack != "none" and stack not in stacks:
            stacks.append(stack)
    return stacks


def _read_rules_file(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _write_rules_file(path: Path, rules: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp_path.write_text(json.dumps(rules, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def _deduplicate_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    for rule in rules:
        rule_id = rule.get("id")
        scope = str(rule.get("scope", ""))
        text = str(rule.get("text", ""))
        if isinstance(rule_id, str) and rule_id:
            if rule_id in seen_ids:
                continue
            seen_ids.add(rule_id)
        key = (scope, text)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        result.append(rule)
    return result


def get_project_rule_files(project_dirs: list[Path]) -> list[Path]:
    files: list[Path] = []
    seen: set[str] = set()
    for project_dir in project_dirs:
        for rel in PROJECT_RULES_RELPATHS:
            candidate = project_dir / rel
            if candidate.is_file():
                key = str(candidate.resolve())
                if key not in seen:
                    seen.add(key)
                    files.append(candidate)
    return files


def load_rules_by_scope(
    project_dirs: list[Path], stacks: list[str] | None = None
) -> dict[str, list[dict[str, Any]]]:
    if stacks is None:
        stacks = detect_stacks(project_dirs)

    global_rules = _read_rules_file(get_global_rules_path())

    all_stack_rules = _read_rules_file(get_stack_rules_path())
    stack_set = set(stacks)
    stack_rules = [r for r in all_stack_rules if r.get("stack") in stack_set]

    project_rules: list[dict[str, Any]] = []
    for path in get_project_rule_files(project_dirs):
        project_rules.extend(_read_rules_file(path))

    return {
        "global": _deduplicate_rules(global_rules),
        "stack": _deduplicate_rules(stack_rules),
        "project": _deduplicate_rules(project_rules),
    }


def load_all_rules(
    project_dirs: list[Path], stacks: list[str] | None = None
) -> list[dict[str, Any]]:
    scoped = load_rules_by_scope(project_dirs, stacks=stacks)
    return _deduplicate_rules(scoped["global"] + scoped["stack"] + scoped["project"])


def rule_matches_tool(rule: dict[str, Any], tool_name: str) -> bool:
    matcher = str(rule.get("tool_matcher") or "")
    if not matcher or matcher == "none":
        return False
    if matcher == "*":
        return True
    aliases = TOOL_ALIASES.get(tool_name, frozenset({tool_name}))
    tokens = {tok.strip() for tok in matcher.split("|") if tok.strip()}
    return bool(tokens & aliases)


def load_hook_rules(
    tool_name: str, project_dirs: list[Path], stacks: list[str] | None = None
) -> list[dict[str, Any]]:
    return [
        rule
        for rule in load_all_rules(project_dirs, stacks=stacks)
        if rule.get("mechanism") in ("hook", "both") and rule_matches_tool(rule, tool_name)
    ]


def load_stop_rules(
    project_dirs: list[Path], stacks: list[str] | None = None
) -> list[dict[str, Any]]:
    return [
        rule
        for rule in load_all_rules(project_dirs, stacks=stacks)
        if rule.get("tool_matcher") == "stop"
    ]


def unwrap_token_saver(command: str) -> str:
    """If token-saver wrapped CommandLine via wrap.py, unwrap the original command."""
    if "wrap.py" not in command:
        return command
    try:
        tokens = shlex.split(command)
    except ValueError:
        return command
    for idx, tok in enumerate(tokens):
        if tok.endswith("wrap.py") and idx + 1 < len(tokens):
            return tokens[-1]
    return command


def extract_field_value(tool_name: str, args: dict[str, Any], field: str) -> str:
    """Extract the target field value from Antigravity or Claude Code tool args."""
    if not isinstance(args, dict):
        return ""

    if field == "command":
        raw = args.get("CommandLine") or args.get("command") or ""
        return unwrap_token_saver(raw) if isinstance(raw, str) else ""

    if field == "file_path":
        raw = args.get("Path") or args.get("TargetFile") or args.get("file_path") or ""
        return raw if isinstance(raw, str) else ""

    if field == "content":
        return extract_added_content(tool_name, args)

    return ""


def _added_lines(old: str, new: str) -> list[str]:
    """Return lines whose count increased from old to new."""
    old_counts = Counter(old.splitlines())
    new_counts = Counter(new.splitlines())
    added: list[str] = []
    for line, count in (new_counts - old_counts).items():
        added.extend([line] * count)
    return added


def extract_added_content(tool_name: str, args: dict[str, Any]) -> str:
    """Extract only net-added content lines from write/edit tool arguments.

    Prevents false positives when editing existing files that already contain a
    disallowed token on untouched context lines or when removing occurrences.
    """
    if not isinstance(args, dict):
        return ""

    pairs: list[tuple[str, str]] = []
    if tool_name in ("write_file", "write_to_file", "Write"):
        raw_path = args.get("Path") or args.get("TargetFile") or args.get("file_path") or ""
        old = ""
        if isinstance(raw_path, str) and raw_path:
            try:
                old = Path(raw_path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                old = ""
        new = args.get("Content") or args.get("CodeContent") or args.get("content") or ""
        if isinstance(new, str) and new:
            pairs.append((old, new))
    elif tool_name in ("edit_file", "Edit", "MultiEdit"):
        edits = args.get("Edits") or args.get("edits")
        if isinstance(edits, list):
            for item in edits:
                if isinstance(item, dict):
                    old = str(item.get("Target") or item.get("old_string") or "")
                    new = str(item.get("Replacement") or item.get("new_string") or "")
                    if new:
                        pairs.append((old, new))
        else:
            old = str(args.get("Target") or args.get("old_string") or "")
            new = str(args.get("Replacement") or args.get("new_string") or "")
            if new:
                pairs.append((old, new))
    elif tool_name == "replace_file_content":
        old = str(args.get("TargetContent") or "")
        new = str(args.get("ReplacementContent") or "")
        if new:
            pairs.append((old, new))
    elif tool_name == "multi_replace_file_content":
        chunks = args.get("ReplacementChunks")
        if isinstance(chunks, list):
            for chunk in chunks:
                if isinstance(chunk, dict):
                    old = str(chunk.get("TargetContent") or "")
                    new = str(chunk.get("ReplacementContent") or "")
                    if new:
                        pairs.append((old, new))

    added_all: list[str] = []
    for old, new in pairs:
        if old:
            added_all.extend(_added_lines(old, new))
        else:
            added_all.append(new)
    return "\n".join(added_all)


def match_pattern(value: str, pattern: str) -> bool:
    """Match a rule's POSIX ERE pattern against a value (case-insensitive).

    Uses GNU/POSIX `grep -qiE` when available so rules written for Claude Code's
    obey plugin (including POSIX classes like [:space:] and GNU \\b/\\s/\\S)
    evaluate identically on Antigravity.
    """
    if not value or not pattern or pattern in ("none", "null"):
        return False

    if _GREP_BIN:
        try:
            proc = subprocess.run(
                [_GREP_BIN, "-qiE", "--", pattern],
                input=value,
                text=True,
                capture_output=True,
                timeout=3,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass

    try:
        return re.search(pattern, value, re.IGNORECASE | re.MULTILINE) is not None
    except re.error:
        return False


def format_rules_as_context(rules: list[dict[str, Any]]) -> str:
    if not rules:
        return ""

    lines: list[str] = [
        f"=== OBEY: USER RULES ({len(rules)} active) ===",
        "The user has set the following rules. You MUST follow them.",
        "Violating these rules damages user trust. When in doubt, ASK.",
        "",
    ]

    global_rules = [r for r in rules if r.get("scope") == "global"]
    stack_rules = [r for r in rules if r.get("scope") == "stack"]
    project_rules = [r for r in rules if r.get("scope") == "project"]

    if global_rules:
        lines.append("Global rules (always apply):")
        for r in global_rules:
            lines.append(f"- [{r.get('mechanism', 'instruction')}] {r.get('text', '')}")
        lines.append("")

    if stack_rules:
        lines.append("Stack rules (language-specific):")
        for r in stack_rules:
            lines.append(
                f"- [{r.get('mechanism', 'instruction')}] ({r.get('stack', 'none')}) {r.get('text', '')}"
            )
        lines.append("")

    if project_rules:
        lines.append("Project rules (this project only):")
        for r in project_rules:
            lines.append(f"- [{r.get('mechanism', 'instruction')}] {r.get('text', '')}")
        lines.append("")

    lines.append("=== END OBEY RULES ===")
    return "\n".join(lines)


def next_rule_id() -> str:
    return f"{int(time.time())}{random.randint(0, 9999):04d}"


def _is_git_ignored(project_dir: Path, rel_path: str) -> bool:
    if not (project_dir / ".git").exists():
        return False
    try:
        proc = subprocess.run(
            ["git", "-C", str(project_dir), "check-ignore", "-q", rel_path],
            capture_output=True,
            timeout=3,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def get_project_rules_write_path(project_dir: Path) -> Path:
    """Return the project rules file to write to, preferring an existing file."""
    claude_path = project_dir / ".claude" / "obey.rules.local.json"
    agents_path = project_dir / ".agents" / "obey.rules.local.json"
    if claude_path.is_file():
        return claude_path
    if agents_path.is_file():
        return agents_path
    return claude_path


def ensure_project_rules_file(project_dir: Path) -> Path:
    rules_path = get_project_rules_write_path(project_dir)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    if not rules_path.exists():
        rules_path.write_text("[]\n", encoding="utf-8")

    rel_path = str(rules_path.relative_to(project_dir))
    gitignore = project_dir / ".gitignore"
    if (project_dir / ".git").exists() and not _is_git_ignored(project_dir, rel_path):
        entry = f"# obey plugin (personal rules)\n{rel_path}\n"
        if gitignore.is_file():
            existing = gitignore.read_text(encoding="utf-8")
            if "obey.rules.local.json" not in existing:
                prefix = "\n" if existing and not existing.endswith("\n") else ""
                gitignore.write_text(existing + prefix + "\n" + entry, encoding="utf-8")
        else:
            gitignore.write_text(entry, encoding="utf-8")

    return rules_path


def add_rule(
    *,
    text: str,
    scope: str = "project",
    stack: str = "none",
    mechanism: str = "instruction",
    tool_matcher: str = "none",
    field: str = "none",
    pattern: str = "none",
    project_dir: Path | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Add a rule to global, stack, or project storage. Returns (created, rule)."""
    ensure_global_dir()
    if scope == "global":
        target = get_global_rules_path()
    elif scope == "stack":
        target = get_stack_rules_path()
    elif scope == "project":
        target = ensure_project_rules_file(project_dir or Path.cwd())
    else:
        raise ValueError(f"Unknown scope: {scope}")

    rules = _read_rules_file(target)
    for existing in rules:
        if existing.get("text") == text:
            return False, existing

    rule = {
        "id": next_rule_id(),
        "text": text,
        "scope": scope,
        "stack": stack,
        "mechanism": mechanism,
        "tool_matcher": tool_matcher,
        "field": field,
        "pattern": pattern,
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    rules.append(rule)
    _write_rules_file(target, rules)
    return True, rule


def remove_rule(rule_id: str, project_dirs: list[Path] | None = None) -> tuple[bool, str | None]:
    """Remove a rule by ID from global, stack, or project storage."""
    ensure_global_dir()
    targets: list[tuple[str, Path]] = [
        ("global", get_global_rules_path()),
        ("stack", get_stack_rules_path()),
    ]
    for path in get_project_rule_files(project_dirs or [Path.cwd()]):
        targets.append(("project", path))

    for scope_name, target in targets:
        if not target.is_file():
            continue
        rules = _read_rules_file(target)
        remaining = [r for r in rules if str(r.get("id")) != rule_id]
        if len(remaining) != len(rules):
            _write_rules_file(target, remaining)
            return True, scope_name

    return False, None


def list_rules(
    *,
    project_dirs: list[Path],
    filter_scope: str = "all",
    search: str = "",
) -> dict[str, Any]:
    ensure_global_dir()
    stacks = detect_stacks(project_dirs)
    scoped = load_rules_by_scope(project_dirs, stacks=stacks)

    out_global = scoped["global"] if filter_scope in ("all", "global") else []
    out_stack = scoped["stack"] if filter_scope in ("all", "stack") else []
    out_project = scoped["project"] if filter_scope in ("all", "project", "local") else []

    if search:
        needle = search.lower()
        out_global = [r for r in out_global if needle in str(r.get("text", "")).lower()]
        out_stack = [r for r in out_stack if needle in str(r.get("text", "")).lower()]
        out_project = [r for r in out_project if needle in str(r.get("text", "")).lower()]

    return {
        "detected_stack": stacks[0] if stacks else "none",
        "detected_stacks": stacks,
        "global": out_global,
        "stack": out_stack,
        "project": out_project,
        "sources": {
            "global": str(get_global_rules_path()),
            "stack": str(get_stack_rules_path()),
            "project": [str(p) for p in get_project_rule_files(project_dirs)],
        },
    }
