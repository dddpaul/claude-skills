---
id: TASK-83
title: >-
  Let the which-channel-when table allow a project's own room for internal
  content
status: Done
assignee: []
created_date: '2026-12-19T16:37:49Z'
updated_date: '2026-12-19T16:54:49Z'
labels: []
dependencies: []
priority: medium
ordinal: 83000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

TASK-82 added a "### Which channel when" subsection to both plugin READMEs. Its internal-content row says such content goes over a local channel only, never the room or the hub. The owner has since changed that rule: content that must stay within one project may also go to that project's own agent-chat room, because the project's agents on other hosts need it there. It must still never go to the hub or to another project's room, whose readers include other projects' agents. The owner was told that the room keeps its history on the homeserver and approved the rule as written. The agterm configuration repo aligns its own table separately.

The section `## agent-chat or zmx-peer-chat?` is identical in `plugins/agent-chat/README.md` and `plugins/zmx-peer-chat/README.md` today, and must stay identical.

This repo is public. The new text states structure only: no host name, user name, account name, home path, employer or internal system name, and no statement about one machine's current state.

## What to change

1. In both READMEs, in the "### Which channel when" table, replace this row:

```markdown
| pass on content that must stay internal, such as an internal model's output or data from internal tools | a local channel only | never the room or the hub: agents on other hosts and in other projects read them |
```

with this row (one line, byte-identical in both files):

```markdown
| pass on content that must stay within one project, such as an internal model's output or data from internal tools | a local channel, or that project's own room | never the hub or another project's room: other projects' agents read them |
```

2. Nothing else in the section changes: the other five rows, the introduction and the five rules stay as they are.

3. Patch version bumps (docs change):
   - agent-chat 0.6.2 to 0.6.3 in `plugins/agent-chat/.claude-plugin/plugin.json` and `plugins/agent-chat/.codex-plugin/plugin.json`, and the manifest version pin in `plugins/agent-chat/skills/agent-chat/tests/test_agent_chat_codex.py` (the line `assert codex["version"] == claude["version"] == "0.6.2"`).
   - zmx-peer-chat 0.2.2 to 0.2.3 in `plugins/zmx-peer-chat/.claude-plugin/plugin.json` and `plugins/zmx-peer-chat/.codex-plugin/plugin.json`, and the manifest version cell in `design/zmx-peer-chat.md` ("What the plugin ships": "Manifest, version `0.2.2`").

## Files

- `plugins/agent-chat/README.md` (exists)
- `plugins/zmx-peer-chat/README.md` (exists)
- `plugins/agent-chat/.claude-plugin/plugin.json` (exists)
- `plugins/agent-chat/.codex-plugin/plugin.json` (exists)
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json` (exists)
- `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exists)
- `plugins/agent-chat/skills/agent-chat/tests/test_agent_chat_codex.py` (exists): version pin only
- `design/zmx-peer-chat.md` (exists): manifest version cell only

## Out of scope

- Code changes of any kind, including any check that refuses or filters content by kind.
- The four SKILL.md files: none of them states the internal-content rule today; do not add it.
- The agterm configuration repo's README; it is that repo's own task.
- Any statement of one host's current state.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Both READMEs hold the new row exactly once: rg -c -F "| a local channel, or that project's own room | never the hub or another project's room: other projects' agents read them |" plugins/agent-chat/README.md plugins/zmx-peer-chat/README.md prints 1 for each file
- [x] #2 The old row is gone: rg -F 'a local channel only' plugins/agent-chat/README.md plugins/zmx-peer-chat/README.md prints nothing
- [x] #3 The section stays identical in both READMEs: for each file, awk '/^## agent-chat or zmx-peer-chat\?/{p=1;print;next} p&&/^## /{exit} p' <file> | shasum prints the same hash
- [x] #4 agent-chat is 0.6.3 in both of its plugin.json files and in the version pin of test_agent_chat_codex.py
- [x] #5 zmx-peer-chat is 0.2.3 in both of its plugin.json files and in the manifest version cell of design/zmx-peer-chat.md
- [x] #6 git diff --name-only master..HEAD lists only the eight files of the Files section and this task's file
- [x] #7 uv run ruff check . passes and uv run pytest plugins/agent-chat plugins/zmx-peer-chat passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: replace the internal-content row in both READMEs with the new row, bump agent-chat 0.6.3 / zmx-peer-chat 0.2.3 in manifests, test pin and design cell; run ruff+pytest.

Commit: `df738c8` - task-83: let the which-channel-when table allow a project's own room for internal content

Replaced the internal-content row in both READMEs (section hash identical: 14657ae6…). Bumped agent-chat 0.6.3, zmx-peer-chat 0.2.3 (manifests, test pin, design cell). ruff clean; pytest plugins/agent-chat plugins/zmx-peer-chat: 455 passed, 7 skipped. One transport timing test flaked once during review under load and passed on rerun; no transport code was touched. Review: ralph:task-reviewer APPROVED (0 findings).
<!-- SECTION:NOTES:END -->
