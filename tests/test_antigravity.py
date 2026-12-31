#!/usr/bin/env python3
"""Tests for the Antigravity port of obey."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from antigravity import (  # noqa: E402
    hook_post_tool_use,
    hook_pre_invocation,
    hook_pre_tool_use,
    hook_session_start,
    hook_stop,
    obey_cli,
    obey_core,
)


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


@pytest.fixture
def env_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    global_dir = tmp_path / "obey-global"
    project_dir = tmp_path / "workspace"
    global_dir.mkdir()
    project_dir.mkdir()
    monkeypatch.setenv("OBEY_GLOBAL_DIR", str(global_dir))
    monkeypatch.delenv("OBEY_PROJECT_DIR", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return global_dir, project_dir


def test_plugin_and_hooks_manifests_are_valid():
    plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
    allowed_keys = {
        "name",
        "displayName",
        "version",
        "description",
        "logo",
        "suggestedPrompts",
        "author",
        "homepage",
        "repository",
        "disabled",
    }
    assert set(plugin.keys()).issubset(allowed_keys)
    assert plugin["name"] == "obey"

    hooks = json.loads((REPO_ROOT / "hooks.json").read_text(encoding="utf-8"))
    assert "obey" in hooks
    spec = hooks["obey"]
    assert isinstance(spec["SessionStart"], list)
    assert isinstance(spec["PreInvocation"], list)
    assert isinstance(spec["Stop"], list)
    assert isinstance(spec["PreToolUse"], list)
    assert "matcher" in spec["PreToolUse"][0]
    assert "hooks" in spec["PreToolUse"][0]
    assert isinstance(spec["PostToolUse"], list)
    assert "matcher" in spec["PostToolUse"][0]
    assert "hooks" in spec["PostToolUse"][0]


def test_session_start_injects_global_stack_and_project_rules(env_dirs: tuple[Path, Path]):
    global_dir, project_dir = env_dirs
    (project_dir / "Cargo.toml").write_text("[package]\nname = 'demo'\n", encoding="utf-8")

    _write_json(
        global_dir / "global-rules.json",
        [
            {
                "id": "1",
                "text": "Never force push",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Bash",
                "field": "command",
                "pattern": r"push\s+--force",
            }
        ],
    )
    _write_json(
        global_dir / "stack-rules.json",
        [
            {
                "id": "2",
                "text": "Never use unwrap in Rust",
                "scope": "stack",
                "stack": "rust",
                "mechanism": "both",
                "tool_matcher": "Write|Edit|MultiEdit",
                "field": "content",
                "pattern": r"\.unwrap\(\)",
            },
            {
                "id": "3",
                "text": "Node only rule",
                "scope": "stack",
                "stack": "node",
                "mechanism": "instruction",
                "tool_matcher": "none",
                "field": "none",
                "pattern": "none",
            },
        ],
    )
    _write_json(
        project_dir / ".claude" / "obey.rules.local.json",
        [
            {
                "id": "4",
                "text": "Use port 4000 here",
                "scope": "project",
                "stack": "none",
                "mechanism": "instruction",
                "tool_matcher": "none",
                "field": "none",
                "pattern": "none",
            }
        ],
    )

    resp = hook_session_start.build_response(
        {"workspacePaths": [str(project_dir)], "cwd": str(project_dir)}
    )
    assert set(resp.keys()) == {"injectSteps"}
    msg = resp["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "3 active" in msg
    assert "Never force push" in msg
    assert "Never use unwrap in Rust" in msg
    assert "Use port 4000 here" in msg
    assert "Node only rule" not in msg


def test_session_start_returns_empty_when_no_rules(env_dirs: tuple[Path, Path]):
    _, project_dir = env_dirs
    resp = hook_session_start.build_response(
        {"workspacePaths": [str(project_dir)], "cwd": str(project_dir)}
    )
    assert resp == {}


def test_pre_tool_use_blocks_bash_and_unwraps_token_saver(env_dirs: tuple[Path, Path]):
    global_dir, project_dir = env_dirs
    _write_json(
        global_dir / "global-rules.json",
        [
            {
                "id": "10",
                "text": "Never use git push",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Bash",
                "field": "command",
                "pattern": r"git\s+(-C\s+\S+\s+)?push\b",
            },
            {
                "id": "11",
                "text": "POSIX space class check",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Bash",
                "field": "command",
                "pattern": r"^[^[:space:]]*forbidden_cmd\b",
            },
        ],
    )

    # Direct Antigravity run_command
    resp = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "t1",
                "name": "run_command",
                "args": {"CommandLine": "git -C /repo push origin main"},
            },
        }
    )
    assert resp["decision"] == "deny"
    assert "Never use git push" in resp["reason"]

    # Wrapped by token-saver wrap.py
    wrapped = "python3 /home/user/.gemini/config/plugins/token-saver/scripts/wrap.py --platform antigravity --session abc 'git push origin main'"
    resp_wrapped = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "t2",
                "name": "run_command",
                "args": {"CommandLine": wrapped},
            },
        }
    )
    assert resp_wrapped["decision"] == "deny"
    assert "Never use git push" in resp_wrapped["reason"]

    # POSIX [:space:] character class pattern
    resp_posix = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "t3",
                "name": "run_command",
                "args": {"CommandLine": "forbidden_cmd --now"},
            },
        }
    )
    assert resp_posix["decision"] == "deny"
    assert "POSIX space class check" in resp_posix["reason"]

    # Safe command passes through with empty dict
    resp_ok = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "t4",
                "name": "run_command",
                "args": {"CommandLine": "git status"},
            },
        }
    )
    assert resp_ok == {}


def test_pre_tool_use_blocks_write_and_edit_file_path_and_content(env_dirs: tuple[Path, Path]):
    global_dir, project_dir = env_dirs
    _write_json(
        global_dir / "global-rules.json",
        [
            {
                "id": "20",
                "text": "Never write under /tmp",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Write|Edit|MultiEdit",
                "field": "file_path",
                "pattern": r"^/tmp(/|$)",
            },
            {
                "id": "21",
                "text": "Never use QTest::qWait()",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Write|Edit|MultiEdit",
                "field": "content",
                "pattern": r"QTest::qWait\(|\bqWait\(",
            },
        ],
    )

    resp_path = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "w1",
                "name": "write_file",
                "args": {"Path": "/tmp/foo.txt", "Content": "hello"},
            },
        }
    )
    assert resp_path["decision"] == "deny"
    assert "Never write under /tmp" in resp_path["reason"]

    resp_edit = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "e1",
                "name": "edit_file",
                "args": {
                    "Path": str(project_dir / "test.cpp"),
                    "Edits": [{"Target": "a", "Replacement": "QTest::qWait(100);"}],
                },
            },
        }
    )
    assert resp_edit["decision"] == "deny"
    assert "Never use QTest::qWait()" in resp_edit["reason"]

    # Safe edit passes
    resp_ok = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "e2",
                "name": "edit_file",
                "args": {
                    "Path": str(project_dir / "test.cpp"),
                    "Target": "a",
                    "Replacement": "QTRY_VERIFY(ready);",
                },
            },
        }
    )
    assert resp_ok == {}

    # Editing around an existing violation without adding new ones passes (net-diff check)
    resp_context = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "e3",
                "name": "edit_file",
                "args": {
                    "Path": str(project_dir / "test.cpp"),
                    "Target": "QTest::q" + "Wait(100);\nold_line();\n",
                    "Replacement": "QTest::q" + "Wait(100);\nnew_line();\n",
                },
            },
        }
    )
    assert resp_context == {}

    # Removing one of two occurrences passes (net count decreases)
    resp_remove = hook_pre_tool_use.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "toolCall": {
                "id": "e4",
                "name": "edit_file",
                "args": {
                    "Path": str(project_dir / "test.cpp"),
                    "Target": "QTest::q" + "Wait(100);\nQTest::q" + "Wait(200);\n",
                    "Replacement": "QTest::q" + "Wait(100);\nQTRY_VERIFY(ok);\n",
                },
            },
        }
    )
    assert resp_remove == {}


def test_pre_invocation_debounces_and_detects_rule_statements(env_dirs: tuple[Path, Path]):
    # Natural rule statement on invocationNum == 0 triggers
    resp = hook_pre_invocation.build_response(
        {"invocationNum": 0, "lastUserInput": "Never force push to main on this repo"}
    )
    assert set(resp.keys()) == {"injectSteps"}
    assert "OBEY PLUGIN" in resp["injectSteps"][0]["systemMessage"]["systemMessage"]

    # Follow-up invocation in same turn must NOT re-trigger
    assert (
        hook_pre_invocation.build_response(
            {"invocationNum": 1, "lastUserInput": "Never force push to main on this repo"}
        )
        == {}
    )

    # Questions, short prompts, casual mid-sentence words, and /remember do NOT trigger
    for skipped in (
        "short",
        "Should we always run tests?",
        "fix the failing build always",
        "/remember never force push",
        "add 192.168.1.28 to rule 17982023296941",
        "we should probably add a block mode",
    ):
        assert hook_pre_invocation.build_response({"invocationNum": 0, "lastUserInput": skipped}) == {}

    # Explicit standing-rule "make sure you always..." triggers conservative suggestion
    resp_ms = hook_pre_invocation.build_response(
        {"invocationNum": 0, "lastUserInput": "make sure you always run pytest before staging"}
    )
    assert "injectSteps" in resp_ms
    assert "Ask whether they want it saved" in resp_ms["injectSteps"][0]["systemMessage"]["systemMessage"]


def test_post_tool_use_writes_audit_log_and_returns_empty(env_dirs: tuple[Path, Path]):
    global_dir, _ = env_dirs
    resp = hook_post_tool_use.build_response(
        {
            "conversationId": "12345678-abcd",
            "toolCall": {
                "id": "c1",
                "name": "run_command",
                "args": {"CommandLine": "pytest tests/"},
            },
        }
    )
    assert resp == {}
    logs = list((global_dir / "audit").glob("*.log"))
    assert len(logs) == 1
    content = logs[0].read_text(encoding="utf-8")
    assert "[12345678] BASH: pytest tests/" in content


def test_stop_hook_enforces_checklist_with_loop_and_reason_guards(env_dirs: tuple[Path, Path]):
    global_dir, project_dir = env_dirs
    _write_json(
        global_dir / "global-rules.json",
        [
            {
                "id": "30",
                "text": "Stop after every tested change set",
                "scope": "global",
                "stack": "none",
                "mechanism": "instruction",
                "tool_matcher": "stop",
                "field": "none",
                "pattern": "none",
            }
        ],
    )

    resp = hook_stop.build_response(
        {
            "workspacePaths": [str(project_dir)],
            "continuationActive": False,
            "terminationReason": "NO_TOOL_CALL",
        }
    )
    assert resp["decision"] == "continue"
    assert "- [ ] Stop after every tested change set" in resp["reason"]

    # Already continued once -> must allow stop
    assert (
        hook_stop.build_response(
            {
                "workspacePaths": [str(project_dir)],
                "continuationActive": True,
                "terminationReason": "NO_TOOL_CALL",
            }
        )
        == {}
    )

    # User canceled or error -> must allow stop
    for reason in ("USER_CANCELED", "ERROR", "MAX_INVOCATIONS"):
        assert (
            hook_stop.build_response(
                {
                    "workspacePaths": [str(project_dir)],
                    "continuationActive": False,
                    "terminationReason": reason,
                }
            )
            == {}
        )


def test_cli_crud_and_project_rule_compatibility(env_dirs: tuple[Path, Path], capsys: pytest.CaptureFixture[str]):
    _, project_dir = env_dirs
    (project_dir / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")

    # Add global, stack, and project rules
    assert (
        obey_cli.main(
            [
                "add",
                "--project-dir",
                str(project_dir),
                "--scope",
                "global",
                "--mechanism",
                "hook",
                "--tool-matcher",
                "Bash",
                "--field",
                "command",
                "--pattern",
                r"\bsudo\b",
                "--text",
                "Never use sudo",
            ]
        )
        == 0
    )
    assert (
        obey_cli.main(
            [
                "add",
                "--project-dir",
                str(project_dir),
                "--scope",
                "project",
                "--mechanism",
                "instruction",
                "--text",
                "Keep functions short",
            ]
        )
        == 0
    )
    capsys.readouterr()

    # Verify project rule landed in shared .claude/obey.rules.local.json
    assert (project_dir / ".claude" / "obey.rules.local.json").is_file()

    # List rules
    assert obey_cli.main(["list", "--project-dir", str(project_dir), "--filter", "all"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["detected_stack"] == "python"
    assert len(listed["global"]) == 1
    assert len(listed["project"]) == 1

    # Remove project rule by ID
    proj_id = listed["project"][0]["id"]
    assert obey_cli.main(["remove", "--project-dir", str(project_dir), "--id", proj_id]) == 0
    capsys.readouterr()

    assert obey_cli.main(["list", "--project-dir", str(project_dir), "--filter", "project"]) == 0
    listed_after = json.loads(capsys.readouterr().out)
    assert listed_after["project"] == []


def test_hook_scripts_execute_via_stdin_stdout_subprocess(env_dirs: tuple[Path, Path]):
    global_dir, project_dir = env_dirs
    _write_json(
        global_dir / "global-rules.json",
        [
            {
                "id": "99",
                "text": "Never run rm -rf /",
                "scope": "global",
                "stack": "none",
                "mechanism": "hook",
                "tool_matcher": "Bash",
                "field": "command",
                "pattern": r"rm\s+-rf\s+/",
            }
        ],
    )

    env = dict(os.environ)
    env["OBEY_GLOBAL_DIR"] = str(global_dir)

    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "antigravity" / "hook_pre_tool_use.py")],
        input=json.dumps(
            {
                "workspacePaths": [str(project_dir)],
                "toolCall": {
                    "id": "sub1",
                    "name": "run_command",
                    "args": {"CommandLine": "rm -rf /etc"},
                },
            }
        ),
        text=True,
        capture_output=True,
        env=env,
        cwd=str(REPO_ROOT),
        check=True,
    )
    out = json.loads(proc.stdout)
    assert out["decision"] == "deny"
    assert "Never run rm -rf /" in out["reason"]
