#!/usr/bin/env python3
"""Antigravity PreInvocation hook for obey: conservative rule-statement detection.

Runs only on invocationNum == 0 (the start of a user turn) and triggers only on
explicit standing-rule phrasing so normal task prompts do not cause rule-pollution
fatigue. Suggests /remember rather than silently auto-saving one-off instructions.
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
    r"|update |add |remove |install |implement |port |status\b)",
    re.IGNORECASE,
)

_SKIP_COMMAND_RE = re.compile(r"^/(remember|forget|rules)\b", re.IGNORECASE)

# Explicit standing-rule phrasing at the start of the prompt (avoids false triggers
# on casual mid-sentence words like "should", "important", or "rule 12345").
_RULE_SIGNAL_RE = re.compile(
    r"^(?:"
    r"(?:please\s+)?(?:never|always|do not|don't)\s+"
    r"|from now on\b"
    r"|going forward\b"
    r"|stop doing\b"
    r"|remember:\s*"
    r"|remember to (?:always|never)\b"
    r"|rule:\s*"
    r"|make sure (?:you )?(?:always|never)\b"
    r")",
    re.IGNORECASE,
)

_REMINDER_TEXT = (
    "OBEY PLUGIN: The user's message looks like a standing rule or persistent instruction. "
    "Ask whether they want it saved as a persistent rule with /remember (stating the proposed "
    "scope and enforcement) rather than silently auto-saving a one-off task instruction."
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
