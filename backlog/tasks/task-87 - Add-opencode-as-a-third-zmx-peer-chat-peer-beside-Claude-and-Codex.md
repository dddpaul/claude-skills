---
id: TASK-87
title: Add opencode as a third zmx-peer-chat peer beside Claude and Codex
status: In Progress
assignee: []
created_date: '2026-12-22T10:40:40Z'
updated_date: '2026-12-22T14:02:01Z'
labels: []
dependencies:
  - TASK-86
priority: medium
ordinal: 87000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

On the agentbox, a Claude and a Codex in the same project talk through zmx-peer-chat. opencode has no part in it. Since agterm 0.48, cmd+shift+O on a box row opens opencode in a box companion session (`agent --exec DIR opencode`, an agterm-server pane in the same project directory). A box Claude there cannot message that opencode, and the opencode cannot message it. The user decided on 2026-12-22 that zmx-peer-chat becomes the box's single agent-to-agent channel for all three agents, rather than also deploying the Mac's agterm peer chat on the box. The aim is one channel per host: agterm peer chat on the Mac, zmx-peer-chat on the box.

## Current design (for orientation)

- A pair is two zmx sessions labelled by `zmx-peer-chat register --role claude|codex --session NAME --dir DIR`, run by the box's launcher, with `zpc.pair` taken from the directory's full path and `zpc.role`.
- `zmx-peer-chat send` finds the one peer with the same pair id and the other role. It refuses when there is none or more than one.
- Codex receives through its thread on the local Codex app-server, after a footer check. Claude receives through its hooks' wait.
- Adding opencode turns "the other role" into a named recipient (`--to claude|codex|opencode`), and the pair into a group of up to three. How that stays backward compatible with existing two-agent pairs, and with `zpc.proto`, is the design question.

## A model for the opencode side

The Mac's agterm peer chat already has an opencode side. It is read-only context, outside this repo (the Profile repo has no remote; read it on the Mac):

- `<profile>/.config/agterm/scripts/opencode/agterm-peer-chat.js`: an opencode 2.x server plugin. Its `peer_chat` tool replies to whoever wrote last.
- `<profile>/.config/agterm/scripts/opencode/agterm-peer-chat-tui.js`: the TUI half. It reads the pane's mailbox and queues each message into the session the pane shows, never touching the user's draft.
- `<profile>/.config/agterm/scripts/opencode/peer-chat/SKILL.md`: opencode's skill.
- `<profile>/.config/agterm/scripts/README.md`: its "Peer chat on an agterm-server host" section records the box facts measured on 2026-12-22.

## Facts about the box (2026-12-22)

- opencode on the box is 1.18.35, from npm's `opencode-ai`. npm has no 2.x release (its latest is 1.19.6).
- The Mac runs opencode 2.5.1, Homebrew's build of github.com/anomalyco/opencode, whose releases carry `opencode-linux-x64*.tar.gz` assets.
- The plugin API differs between 1.x and 2.x. Which version the opencode side targets is part of the design: the box runs 1.18.35 now, and mycloud can move it to a 2.x release if the design needs it.
- The box's launcher (mycloud's `/usr/local/bin/agent`) registers only claude and codex with zmx-peer-chat. opencode is started as `opencode`, or `opencode -c` when the directory has history, with no registration. mycloud will add opencode's registration once this plugin defines it.

## Scope

In scope:
- A short design note in this repo (in the plugin's README or a `design/` doc), agreed with the user before the code. It covers: group addressing, compatibility with existing pairs and `zpc.proto`, how opencode registers, how it receives and sends, and which opencode version it targets.
- The opencode side of zmx-peer-chat: its plugin, a send path, and an opencode skill.
- `zmx-peer-chat send --to <role>` across all three roles.
- Tests, README and a version bump.

Out of scope:
- The agentbox itself: mycloud's launcher registration, the opencode install or upgrade, and the deploy. mycloud does those after the release.
- The Mac's agterm peer chat (Profile).
- The "Codex always replies" change, which is claude-skills TASK-86. Keep the two consistent: opencode's replies to Claude are owed in the same way, and Claude still does not answer closing acknowledgements.

## Files

- `plugins/zmx-peer-chat/README.md` (exists): design and install.
- `plugins/zmx-peer-chat/bin/zmx-peer-chat` (exists): register and send.
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/SKILL.md` (exists): Claude's side.
- `plugins/zmx-peer-chat/codex-skills/zmx-peer-chat/SKILL.md` (exists): Codex's side.
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json`, `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exist): version.
- opencode plugin and skill (to-create): where they live and how they are installed is part of the design.

## Source

Source: <projects>/mycloud@ad72d29868df

## Before starting (destination Claude validation checklist)

Before running this task, verify:
1. All `(exists)` file paths in the Files section still exist in this repo.
2. Each AC is objectively pass/fail (a grep, test invocation, build command, or visible behavior — not "works correctly").
3. All dependencies in the task's frontmatter are status=Done.
4. Out-of-scope items are not accidentally pulled in by ambiguous AC.

If anything is unclear or any check fails: STOP and ask the user. Do NOT start work blindly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A design note in this repo covers group addressing, compatibility with existing two-agent pairs and zpc.proto, how opencode registers, receives and sends, and which opencode version it targets; the user's approval of it is recorded in the task notes before any code change
- [ ] #2 A test using the zmx fakes in tests/zpc_fakes.py shows zmx-peer-chat register --role opencode labelling an opencode session, and zmx-peer-chat status in it showing the Claude and the Codex registered for the same directory
- [ ] #3 A test shows zmx-peer-chat send --to opencode from Claude's session delivering the message to opencode
- [ ] #4 Tests show opencode's send path delivering to Claude and to Codex, each message labelled 'Chat from opencode: '
- [ ] #5 A Claude and Codex pair with no opencode keeps working: the existing tests pass, and any change to them is justified in the task notes
- [ ] #6 opencode's skill requires a reply to every Claude message, as TASK-86 requires of Codex, and Claude's skill still does not answer closing acknowledgements
- [ ] #7 plugins/zmx-peer-chat/README.md lists what a host installs for opencode's side (plugin and skill paths, opencode version) and the register command a launcher runs for opencode
- [ ] #8 Both plugin.json files carry the new minor version, uv run ruff check . passes, and uv run pytest passes except the known always-red ak-style test_decision_tree_helper (its Node modules are not vendored)
- [ ] #9 On the box, in throwaway zmx sessions with a recognisable prefix in a scratch directory, a real opencode of the version the design note targets, with this branch's opencode plugin and skill installed for the test only, receives a zmx-peer-chat send --to opencode from Claude's session and answers back through its send path, labelled 'Chat from opencode: '; the opencode version and the observed result are recorded in the task notes, and the throwaway sessions are killed afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Handoff gate: yellow, clarified by the user (2026-12-22): AC #9 added (a live check with a real opencode on the box), AC #2 made a test with the zmx fakes, AC #8 excludes the known always-red test_decision_tree_helper. Ask the user before starting any Claude or opencode session on the box: it spends their quota. Keep the Profile plugins as read-only models: adapt the mechanism, copy no text that names the bank or its internal setup.

Plan: design note design/zmx-peer-chat-opencode.md first (target opencode 1.18.35, the box's version: TUI plugin listed in tui.json, sends through the shell tool with the pane's ZMX_SESSION, opencode mailbox under <root>/<pair>/opencode/, PROTO stays 1). Stop for the user's approval; then code, tests (Python fakes + node:test), README and design doc, 0.3.0, live check on the box (AC #9) after asking the user about sessions, review, merge, push, tell mycloud.

Design approved by the user on 2026-12-22: design/zmx-peer-chat-opencode.md, revised for opencode 2.x at the user's request (first draft targeted 1.18.35; the user wants the box upgraded). Target version chosen by the user: opencode 2.5.1, the Mac's version. Receiving: TUI half in the pane, wait on opencode's mailbox, prompt with delivery queue. Sending: server half's zmx_peer_chat tool through per-session records. PROTO stays 1. Reply rules: Claude always owed a reply by Codex and opencode; Codex and opencode do not owe each other every reply.
<!-- SECTION:NOTES:END -->
