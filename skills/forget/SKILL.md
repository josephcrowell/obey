---
name: forget
description: Remove a rule. Use when the user says "/forget", "forget rule", "remove rule", "delete rule", or wants to stop a rule from being enforced.
argument-hint: <rule-id or keyword>
allowed-tools: [Bash, Read]
---

# /forget — Remove a Rule

The user wants to remove a rule. Input: $ARGUMENTS

## Process

### If the input looks like a rule ID (a long number):

```bash
bash ${CLAUDE_PLUGIN_ROOT}/scripts/rules-remove.sh --id "$ARGUMENTS"
```

### If the input is text (keyword search):

First search for matching rules:
```bash
bash ${CLAUDE_PLUGIN_ROOT}/scripts/rules-list.sh --search "$ARGUMENTS"
```

If exactly one match across all scopes, remove it directly using its ID.
If multiple matches, show them and ask the user which one to remove.
If no matches, tell the user no rule was found with that keyword.

### Confirm

Tell the user which rule was removed and from which scope.
