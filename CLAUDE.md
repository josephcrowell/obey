# obey — Claude Code Plugin

Makes Claude actually follow your rules by storing, injecting, and enforcing user instructions across sessions.

## Stack

- **Language:** Bash scripts (no compilation needed)
- **Dependencies:** jq
- **Plugin format:** Claude Code plugin (.claude-plugin/plugin.json)

## Architecture

- `skills/` — /remember, /rules, /forget slash commands
- `agents/` — rule-classifier (Haiku-based scope detection)
- `hooks/` — SessionStart, PreToolUse, PreCompact, UserPromptSubmit
- `scripts/` — bash scripts for rule CRUD, context injection, enforcement

## Key Design Decisions

- **Bash over Python**: Zero external dependencies (unlike hookify which needs Python)
- **Grep-compatible regex**: Patterns use POSIX ERE (`(a|b)` not `(?:a|b)`) for grep -iE
- **Three storage files**: global, stack, project — maps to Claude Code's scope hierarchy
- **No CLAUDE.md modification**: Rules injected via hook additionalContext, not by editing user files
- **Conservative auto-detection**: UserPromptSubmit only suggests /remember, never auto-saves

## Status: MVP

- [x] Rule storage (global/stack/project scopes)
- [x] Rule CRUD (add, remove, list)
- [x] SessionStart hook (inject rules into context)
- [x] PreCompact hook (rules survive compaction)
- [x] PreToolUse hook (block violations)
- [x] UserPromptSubmit hook (detect natural rule patterns)
- [x] /remember skill
- [x] /rules skill
- [x] /forget skill
- [x] rule-classifier agent
- [ ] README
- [ ] Testing with real Claude Code sessions
- [ ] GitHub repo + release
