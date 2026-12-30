---
name: rules
description: Show all active rules. Use when the user says "/rules", "show rules", "list rules", "what are my rules", or wants to see their current persistent instructions.
argument-hint: [--global|--local|--stack|--all]
allowed-tools: [Bash, Read]
---

# /rules — Show Active Rules

Show the user their active rules.

## Process

Run the list script:

In Claude Code:
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/rules-list.sh" --filter "all"
```

In Antigravity (using [obey_cli.py](../../antigravity/obey_cli.py) relative to this skill's plugin directory):
```bash
python3 "<plugin-dir>/antigravity/obey_cli.py" list --project-dir "$(pwd)" --filter "all"
```

If `$ARGUMENTS` contains `--global`, `--local`, `--project`, or `--stack`, pass that as the filter instead of "all".

## Format the Output

Present the rules as a clean, organized list grouped by scope:

```
# Active Rules

## Global (apply to all projects)
  1. [ID] [hook+instruction] Never push to main
     → Blocks: git push.*main
  2. [ID] [instruction] Always explain reasoning before writing code

## Stack: rust (apply to all Rust projects)
  3. [ID] [hook+instruction] Never use .unwrap() in production
     → Blocks: \.unwrap\(\)

## Project (this project only)
  4. [ID] [instruction] Use the repository pattern for data access

Detected stack: rust
Total: 4 rules (2 hook-enforced, 2 instruction-only)
```

For each rule show:
- The rule ID (for use with `/forget`)
- Enforcement type in brackets
- Rule text
- If hook-enforced: the pattern that triggers blocking (with →)

Also show the detected stack and totals.

If there are no rules, tell the user: "No rules set. Use `/remember <rule>` to add one."
