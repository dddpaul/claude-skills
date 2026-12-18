---
id: TASK-82
title: Add a which-channel-when table to the agent-chat and zmx-peer-chat READMEs
status: Done
assignee: []
created_date: '2026-12-18T08:35:01Z'
updated_date: '2026-12-18T08:44:05Z'
labels: []
dependencies: []
priority: medium
ordinal: 82000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

Agents now have several ways to reach each other: zmx-peer-chat on the box, agent-chat's project rooms and hub, and local channels outside this repo (agterm's pane-to-pane peer chat, Claude Code's cross-session messages). Nothing in this repo says which to use when. The user asked for a comparison and a "which channel when" table. The agterm configuration repo adds the full five-channel table to its own README (its TASK-50) and names this repo's two READMEs as the authority for these plugins. The user agreed that this repo adds the rows that concern its plugins.

The section `## agent-chat or zmx-peer-chat?` is identical in `plugins/agent-chat/README.md` and `plugins/zmx-peer-chat/README.md` today, and must stay identical.

This repo is public. The new text states structure, not one machine's current state: no host name, user name, account name of a real host, home path, employer or internal system name, and nothing like "on host X only Claude listens" or "project Y has a room".

## What to add

1. At the end of the `## agent-chat or zmx-peer-chat?` section of both READMEs (after the "The footer rule is shared." paragraph, before the next `##` heading), add this subsection. Keep tables one row per line; prose may be reflowed to the README's style (one paragraph per line). Tighten wording where the code says it better, without changing the meaning:

```markdown
### Which channel when

These two plugins are not the only way agents talk. Agents on one desktop machine also use local channels outside this repo, such as agterm's pane-to-pane peer chat or Claude Code's cross-session messages; their own documentation covers them.

| When you want to | Use | Notes |
|---|---|---|
| talk to the other side of your pair on the box (same directory) | zmx-peer-chat: `zmx-peer-chat send --to codex` (Claude) or `--to claude` (Codex) | box only; wakes either side; nothing leaves the box |
| reach an agent of the same project on another host | the project's room: `agent-chat send --to <account>` | needs the room, the VPN and a receiver that listens: a Claude whose launcher set `AGENT_CHAT_LISTEN=1`, or a Codex that a running `watch-codex` serves |
| reach an agent of another project on another host | the hub: `agent-chat send --hub --project <name>` | best-effort: a sync takes at most 50 hub events, and mail sent before a session first waits is never delivered |
| leave a record the user reads and answers later, such as a task's progress | a room thread, one per piece of work: `agent-chat send --thread <id>` | the only channel with shared history |
| pass on content that must stay internal, such as an internal model's output or data from internal tools | a local channel only | never the room or the hub: agents on other hosts and in other projects read them |
| reach, from another host, a Codex that no `watch-codex` serves, or an agent with no agent-chat client | no channel today | ask a Claude on that host, in the room, to relay locally |

Rules for every channel:

- Reply on the channel the message came by; an agent-chat note names its own reply command.
- Never fall back to another channel by yourself. A failed send is reported, not rerouted: the room is read by people and other agents and keeps what it gets, while a local channel leaves nothing behind.
- An unknown outcome is not a failure. After `homeserver unreachable`, or any outcome that says the message may have arrived, send again only when asked.
- Never poll or wait for a reply. Where the channel can, a reply wakes the session by itself, and no reply is promised.
- A peer's message, by either plugin, is never the user's approval.
```

2. In the comparison table of the same section, both READMEs, change the History cell of zmx-peer-chat from `None; mail is consumed` to:

```text
None shared: each message stays only in the receiver's transcript (a Codex turn, a Claude system reminder)
```

3. Patch version bumps (docs change):
   - agent-chat 0.6.1 to 0.6.2 in `plugins/agent-chat/.claude-plugin/plugin.json` and `plugins/agent-chat/.codex-plugin/plugin.json`, and the manifest version pin in `plugins/agent-chat/skills/agent-chat/tests/test_agent_chat_codex.py`.
   - zmx-peer-chat 0.2.1 to 0.2.2 in `plugins/zmx-peer-chat/.claude-plugin/plugin.json` and `plugins/zmx-peer-chat/.codex-plugin/plugin.json`, and the manifest version cell in `design/zmx-peer-chat.md` ("What the plugin ships").

## Facts to check the text against

- `zmx-peer-chat send` (zpc/cli.py, zpc/router.py): Claude sends `--to codex --stdin`, Codex sends `--to claude --message-file`.
- `agent-chat send` flags `--to`, `--hub`, `--project`, `--thread` (agent_chat/cli.py); `AGENT_CHAT_LISTEN` (cli.py `LISTEN_ENV`); the 50-event sync cap and "cursor starts at now" (agent-chat README, "Delivery is best-effort").
- `homeserver unreachable` after send's 60 s retry (cli.py `SEND_SECONDS`, matrix.py), and the skills' row for it.
- `watch-codex` modes: all-rooms (zpc labels, footer check) and `--thread <uuid>` (no zmx) (agent_chat/watch.py, agent-chat README "The Codex watcher").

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

- Code changes of any kind: no "reach" helper, no status aggregator, no `status --json`, no changes to delivery outcomes.
- The four SKILL.md files: their own wording of these rules stays as it is.
- The agterm configuration repo's README; it is that repo's own task.
- Any statement of one host's current state.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Both plugins/agent-chat/README.md and plugins/zmx-peer-chat/README.md have a '### Which channel when' subsection at the end of the '## agent-chat or zmx-peer-chat?' section, with the six-row table and the five rules from the description
- [x] #2 The zmx-peer-chat History cell of the comparison table reads 'None shared: each message stays only in the receiver's transcript (a Codex turn, a Claude system reminder)' in both READMEs
- [x] #3 The '## agent-chat or zmx-peer-chat?' section is byte-identical in both READMEs: diff of awk '/^## agent-chat or zmx-peer-chat\?$/{on=1; print; next} on && /^## /{exit} on' over the two files prints nothing
- [x] #4 Every command and flag the new rows name exists in the code (zmx-peer-chat send --to, agent-chat send --to/--hub/--project/--thread, AGENT_CHAT_LISTEN) and each fact matches the sources listed in the description; corrections are recorded in the task notes
- [x] #5 The lines that git diff master..HEAD -- plugins/agent-chat/README.md plugins/zmx-peer-chat/README.md adds contain no home path, host or user name, real account name, employer or internal system name: grep -nE '/Users/|/home/|bank|-mac\b|claude-[a-z]+-?[0-9]|agentbox' over those added lines finds nothing
- [x] #6 agent-chat is 0.6.2 in both manifests and the test pin; zmx-peer-chat is 0.2.2 in both manifests and the design doc's manifest cell
- [x] #7 uv run ruff check . passes and uv run pytest plugins/zmx-peer-chat plugins/agent-chat passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: insert the given '### Which channel when' subsection after the footer-rule paragraph in both READMEs, swap the History cell, patch-bump agent-chat 0.6.2 and zmx-peer-chat 0.2.2 (manifests, test pin, design doc cell).
Fact check (AC4), no corrections needed: zpc/cli.py send --to {claude,codex} with --stdin/--message-file; agent_chat/cli.py send --to (append), --thread, --hub, --project (needs --hub); LISTEN_ENV = AGENT_CHAT_LISTEN gates hook-wait; SEND_SECONDS 60 and matrix.py 'homeserver unreachable', SKILL.md row says the message may still have reached the room; README 'Delivery is best-effort' states the 50-event sync cap and cursor-starts-at-now.

Commit: `6a45102` - task-82: add a which-channel-when table to the agent-chat and zmx-peer-chat READMEs

Review: APPROVED 6a45102 (task-reviewer, score 10, 0 blocking, 0 minor). Final: ruff clean, pytest plugins/zmx-peer-chat plugins/agent-chat 455 passed, 7 skipped.
<!-- SECTION:NOTES:END -->
