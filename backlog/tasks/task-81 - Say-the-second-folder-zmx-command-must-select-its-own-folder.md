---
id: TASK-81
title: Say the second-folder zmx command must select its own folder
status: Done
assignee: []
created_date: '2026-12-11T14:58:21Z'
updated_date: '2026-12-18T08:44:04Z'
labels: []
dependencies: []
priority: medium
ordinal: 81000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

TASK-80 added a second zmx folder (`ZPC_ZMX_EXTRA` for zmx-peer-chat, `AGENT_CHAT_ZMX_EXTRA` for watch-codex) and the adopt mode. Its docs and code comments describe the extra value as the second folder's own zmx binary, agterm-server's bundled zmx, which "serves its own folder only". That is wrong. A live check on the box by the box's configuration repo (its TASK-157) measured:

- agterm-server's bundled zmx (1.0.1), run without `ZMX_DIR`, lists `$XDG_RUNTIME_DIR/zmx`, the default folder, with the same sessions as the box's own zmx 0.8.1. It does not list agterm-server's folder, `$XDG_RUNTIME_DIR/agterm-zmx-<hex>`. With `ZMX_DIR` set to that folder it lists the server's panes.
- So the bare bundled binary as the extra value makes both plugins list the default folder twice and never see a pane. The code is right: it runs the extra command with the inherited environment. Only the documented contract is wrong.
- A command that selects the folder itself works: a wrapper at a stable path that runs the bundled zmx with `ZMX_DIR` set to the server's folder and passes its arguments through. With such a wrapper, zmx-peer-chat listed both folders.
- Adopt runs inside a pane, whose environment carries `ZMX_DIR` pointing at the server's folder. The registration's plain `zmx` (or `ZPC_ZMX`) then works in that folder, so it must be that folder's own zmx. The box's older zmx 0.8.1 there listed the panes' 1.0.1 daemons but could not label them or read their screens: `zmx set failed (zmx): session … not found or unresponsive`, then `never showed zpc-… in its footer`.

The example wrapper the docs should show (placeholders, no real paths):

```sh
#!/bin/sh
ZMX_DIR=<agterm-server's zmx folder> exec <agterm-server's bundled zmx> "$@"
```

## Scope

In scope: the docs and code comments listed below, and patch version bumps.

Out of scope:

- Any code behaviour change. A separate folder variable (the plugin setting `ZMX_DIR` for the extra binary) was considered and not chosen: the wrapper works with the current code, and the box's configuration repo already ships one.
- The wrapper itself and the box launcher's `PATH` order; the box's configuration repo owns both.
- The four SKILL.md files, unless one states the bare-binary claim; today none does (check only).

## The wrong sentences (verbatim at master 4f5f504)

- `plugins/zmx-peer-chat/README.md`: "Sessions may live in a second zmx folder with its own zmx binary, such as agterm-server's `$XDG_RUNTIME_DIR/agterm-zmx-<hex>` and its bundled zmx: `ZPC_ZMX_EXTRA` names that binary, …" and "Each folder is talked to with its own binary — the bundled one serves its own folder only — and a name present in both folders is the default folder's."
- `design/zmx-peer-chat.md`: "Sessions may live in a second zmx folder with its own binary, such as agterm-server's `$XDG_RUNTIME_DIR/agterm-zmx-<hex>` and its bundled zmx, which serves its own folder only: `ZPC_ZMX_EXTRA` names that binary, …", and in "For the launcher", step 3: "export `ZPC_ZMX_EXTRA` (the second folder's own zmx binary) wherever …".
- `plugins/agent-chat/README.md`: "`AGENT_CHAT_ZMX_EXTRA` names a second zmx folder's own binary, such as agterm-server's bundled one: …".
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/zmx.py`: the module docstring ("agterm-server runs its sessions in a folder of its own with a bundled zmx that only talks to that folder, so one binary per folder") and the `Zmx` class docstring ("``ZPC_ZMX_EXTRA`` names a second folder's own binary").
- `plugins/agent-chat/skills/agent-chat/scripts/agent_chat/watch.py`: the comment above `ZMX_EXTRA_ENV` ("A second zmx folder's own binary (agterm-server's bundled zmx)") and the `zmx_sessions` docstring.

## Files

- `plugins/zmx-peer-chat/README.md` (exists): the second-folder paragraph and the adopt paragraph.
- `design/zmx-peer-chat.md` (exists): the second-folder and adopt paragraphs of the register contract, step 3 of "For the launcher", and the manifest version cell in "What the plugin ships".
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/zmx.py` (exists): docstrings only.
- `plugins/agent-chat/README.md` (exists): the `AGENT_CHAT_ZMX_EXTRA` sentence.
- `plugins/agent-chat/skills/agent-chat/scripts/agent_chat/watch.py` (exists): comment and docstring only.
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json` and `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exist): 0.2.0 to 0.2.1.
- `plugins/agent-chat/.claude-plugin/plugin.json` and `plugins/agent-chat/.codex-plugin/plugin.json` (exist): 0.6.0 to 0.6.1.
- `plugins/agent-chat/skills/agent-chat/tests/test_agent_chat_codex.py` (exists): the manifest version pin.
- Check only: `plugins/zmx-peer-chat/skills/zmx-peer-chat/SKILL.md`, `plugins/zmx-peer-chat/codex-skills/zmx-peer-chat/SKILL.md`, `plugins/agent-chat/skills/agent-chat/SKILL.md`, `plugins/agent-chat/codex-skills/agent-chat/SKILL.md` (exist).

This repo is public: no host name, user name, home path, uid or token in docs or tests. Use placeholders as above.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 grep -rnE 'own (zmx )?binary|serves its own folder|only talks to that folder' plugins/zmx-peer-chat plugins/agent-chat design/zmx-peer-chat.md, excluding tests and __pycache__, finds no match
- [x] #2 plugins/zmx-peer-chat/README.md and design/zmx-peer-chat.md say ZPC_ZMX_EXTRA names a command that selects the second folder itself, show the wrapper example (ZMX_DIR set, exec the folder's zmx with "$@"), and say a bare bundled zmx run without ZMX_DIR lists the default folder, so that folder would be listed twice
- [x] #3 plugins/agent-chat/README.md says the same for AGENT_CHAT_ZMX_EXTRA, with the same wrapper example
- [x] #4 The adopt text in plugins/zmx-peer-chat/README.md and design/zmx-peer-chat.md says the pane's ZMX_DIR selects the server's folder for plain zmx too, so zmx or ZPC_ZMX there must be that folder's own zmx, and an older zmx lists those daemons but cannot label them or read their screens
- [x] #5 The docstrings in zpc/zmx.py and the comment and docstring in agent_chat/watch.py describe the extra value as a command that selects its own folder; no code statement changes (git diff of both files touches comments and docstrings only)
- [x] #6 zmx-peer-chat reads 0.2.1 in both plugin.json files and in the design doc's manifest version cell; agent-chat reads 0.6.1 in both plugin.json files and in the version pin of test_agent_chat_codex.py
- [x] #7 uv run ruff check . and uv run pytest plugins/zmx-peer-chat plugins/agent-chat pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: rewrite the second-folder paragraphs (zmx-peer-chat README, design, agent-chat README) to say the extra value is a command that selects its folder, with the ZMX_DIR wrapper example; add the pane ZMX_DIR / older-zmx caveat to the adopt paragraphs; reword zmx.py/watch.py docstrings and comment; bump zmx-peer-chat 0.2.1, agent-chat 0.6.1. SKILL.md files checked: none states the bare-binary claim, unchanged.

Commit: `03d0c14` - task-81: say the second-folder zmx command must select its own folder

Commit: `bf79e12` - task-81: review fixes: say command in the Session.src docstring and test comments

Review: task-reviewer APPROVED (score 8, 0 blocking). Both minor findings fixed: Session.src docstring says command, and the two test comments no longer repeat the own-binary claim. Final: ruff clean; pytest plugins/zmx-peer-chat plugins/agent-chat 455 passed, 7 skipped.

Review: APPROVED bf79e12 (task-reviewer, re-review of the final tip during TASK-82; 0 blocking, 1 minor: some zmx.py/watch.py comments still call the session source a binary)
<!-- SECTION:NOTES:END -->
