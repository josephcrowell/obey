#!/usr/bin/env python3
"""Antigravity PreInvocation hook for obey: detect natural rule statements.

Runs only on invocationNum == 0 (the start of a user turn) so it behaves like
Claude Code's UserPromptSubmit hook without repeating after tool calls.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any

_SKIP_PREFIX_RE = re.compile(
    r"^(read |show |open |fix |debug |run |build |test |create |make a |make the "
    r"|make this |make it |write |edit |delete |find |search |check |look |what "
    r"|how |why |where |can |could |would |is |are |do |does |explain |help |list "
    r"|update |add a |remove |install |implement )",
    re.IGNORECASE,
)

_SKIP_COMMAND_RE = re.compile(r"^/(remember|forget|rules)\b", re.IGNORECASE)

_RULE_SIGNAL_RE = re.compile(
    r"(never|always|don'?t|do not|make sure|prefer|should|must|ensure"
    r"|stop doing|from now|rule[: ]|remember[: ]|important|please don)",
    re.IGNORECASE,
)

_REMINDER_TEXT = (
    "OBEY PLUGIN: The user's message appears to contain a rule or persistent instruction. "
    "You MUST do the following:\n\n"
    "1. IMMEDIATELY use /remember to save it as a persistent rule "
    "(determine the correct scope and enforcement)\n"
    "2. After saving, tell the user: "
    "'I saved this as a rule: [rule text]. Scope: [global/stack/project]. "
    "Want to keep it or remove it?'\n"
    "3. If the user wants to remove it, use /forget\n\n"
    "Do NOT just suggest /remember - actually run it now. "
    "The user expects rules to be saved when they state them."
)


def is_rule_like_prompt(prompt: str) -> bool:
    text = prompt.strip()
    if len(text) < 10:
        return False
    if text.endswith("?"):
        return False
    if _SKIP_PREFIX_RE.search(text):
        return False
    if _SKIP_COMMAND_RE.search(text):
        return False
    return _RULE_SIGNAL_RE.search(text) is not None


def build_response(input_data: dict[str, Any]) -> dict[str, Any]:
    # Only fire once at the start of each user turn, never on tool-result follow-ups.
    if input_data.get("invocationNum", 0) != 0:
        return {}

    prompt = input_data.get("lastUserInput")
    if not isinstance(prompt, str) or not is_rule_like_prompt(prompt):
        return {}

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": _REMINDER_TEXT,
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
