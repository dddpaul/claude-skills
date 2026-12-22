---
id: TASK-87
title: Add opencode as a third zmx-peer-chat peer beside Claude and Codex
status: Done
assignee: []
created_date: '2026-12-22T10:40:40Z'
updated_date: '2026-12-22T15:18:21Z'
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
- [x] #2 A test using the zmx fakes in tests/zpc_fakes.py shows zmx-peer-chat register --role opencode labelling an opencode session, and zmx-peer-chat status in it showing the Claude and the Codex registered for the same directory
- [x] #3 A test shows zmx-peer-chat send --to opencode from Claude's session delivering the message to opencode
- [x] #4 Tests show opencode's send path delivering to Claude and to Codex, each message labelled 'Chat from opencode: '
- [x] #5 A Claude and Codex pair with no opencode keeps working: the existing tests pass, and any change to them is justified in the task notes
- [x] #6 opencode's skill requires a reply to every Claude message, as TASK-86 requires of Codex, and Claude's skill still does not answer closing acknowledgements
- [x] #7 plugins/zmx-peer-chat/README.md lists what a host installs for opencode's side (plugin and skill paths, opencode version) and the register command a launcher runs for opencode
- [x] #8 Both plugin.json files carry the new minor version, uv run ruff check . passes, and uv run pytest passes except the known always-red ak-style test_decision_tree_helper (its Node modules are not vendored)
- [x] #9 On the box, in throwaway zmx sessions with a recognisable prefix in a scratch directory, a real opencode of the version the design note targets, with this branch's opencode plugin and skill installed for the test only, receives a zmx-peer-chat send --to opencode from Claude's session and answers back through its send path, labelled 'Chat from opencode: '; the opencode version and the observed result are recorded in the task notes, and the throwaway sessions are killed afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Handoff gate: yellow, clarified by the user (2026-12-22): AC #9 added (a live check with a real opencode on the box), AC #2 made a test with the zmx fakes, AC #8 excludes the known always-red test_decision_tree_helper. Ask the user before starting any Claude or opencode session on the box: it spends their quota. Keep the Profile plugins as read-only models: adapt the mechanism, copy no text that names the bank or its internal setup.

Plan: design note design/zmx-peer-chat-opencode.md first (target opencode 1.18.35, the box's version: TUI plugin listed in tui.json, sends through the shell tool with the pane's ZMX_SESSION, opencode mailbox under <root>/<pair>/opencode/, PROTO stays 1). Stop for the user's approval; then code, tests (Python fakes + node:test), README and design doc, 0.3.0, live check on the box (AC #9) after asking the user about sessions, review, merge, push, tell mycloud.

Design approved by the user on 2026-12-22: design/zmx-peer-chat-opencode.md, revised for opencode 2.x at the user's request (first draft targeted 1.18.35; the user wants the box upgraded). Target version chosen by the user: opencode 2.5.1, the Mac's version. Receiving: TUI half in the pane, wait on opencode's mailbox, prompt with delivery queue. Sending: server half's zmx_peer_chat tool through per-session records. PROTO stays 1. Reply rules: Claude always owed a reply by Codex and opencode; Codex and opencode do not owe each other every reply.

Commit: `96ddc69` - task-87: design note for opencode as a third zmx-peer-chat peer

Existing test changed (AC #5): test_zpc_register.py::test_bad_arguments_exit_2 used 'opencode' as its example of an unknown role; opencode is now a valid role, so the example is 'gemini'. The test still checks that an unknown role exits 2.

Implementation (2026-12-22):
- Python: ROLES/MAILBOX_ROLES/SENDER_NAMES/TESTED_OPENCODE in common.py; per-role Mailbox (opencode at <root>/<pair>/opencode/); opencode_ancestor; opencode.py session records; router delivers to opencode's mailbox and refuses a record whose session is not the opencode side; cli: --role/--to take opencode, send --opencode-session, opencode-record, wait --json, role-aware wait/waiting/collect, hook note 'zmx-peer-chat: peer mail.', status 'opencode waiting'.
- opencode/: TUI half, server half (zmx_peer_chat tool), skill, Node tests (11) run from pytest via test_zpc_opencode_js.py.
- Skills: Claude's names opencode as a second peer (still no reply to closing lines); Codex's takes Chat from opencode and replies --to opencode, no forced replies between Codex and opencode; rules gain send --to opencode --message-file.
- Docs: plugin README (group, opencode install table, tested 2.5.1), root README, marketplace description, design/zmx-peer-chat.md contract. The shared 'agent-chat or zmx-peer-chat?' section changed ('Who talks' row and the box row), so agent-chat's README mirrors it and agent-chat goes to 0.6.4 (its version test too).
- Design note refined to match the code: the TUI half retries a failed wait with a growing pause (the helper labels in the background, so opencode can start first) instead of stopping; records hold PATH and not ZPC_MAIL_DIR (records live under the mail root, so service and panes must share it); the tool passes --opencode-session ids and the CLI reads the record; the pane re-records a session whenever it shows it again.
- Checks: uv run ruff check . clean; uv run pytest 793 passed, 1 failed (test_decision_tree_helper, the known un-vendored one), then 202 zmx-peer-chat tests after one more test.

Commit: `88cffb7` - task-87: opencode as a third zmx-peer-chat peer, 0.3.0

Live check (AC #9), 2026-12-22, with the user's OK: opencode 2.5.1 (GitHub release, opencode-linux-x64.tar.gz) run as opencode --standalone --auto with scratch XDG config/data/state/cache dirs and a scratch mail root, this branch's plugin halves and skill linked into the scratch config; the scratch config held only the model and provider entries of the box's own (default model: a local one). Throwaway sessions zpc-oc-test-claude (a shell labelled as Claude's side) and zpc-oc-test-oc (opencode) in ~/zpc-oc-test/work.
- register --role opencode while the Claude side's bind held the directory lock exited 4, as documented; register --adopt labelled it. The TUI half's wait then ran (~25 s, its retry pause), child of the opencode client; status in the opencode session listed the Claude side and 'opencode waiting: yes'.
- send --to opencode from the Claude side: delivered; the TUI half created a session (none in the directory), posted into it and recorded it; Claude's mailbox then held 'Chat from opencode: PONG-OC-1' (~75 s, local model).
- A message sent while opencode's turn ran sleep 20 was delivered and queued: DONE-A (the running turn) arrived at 17:41:46, then PONG-OC-2 at 17:41:51; the turn was not interrupted. opencode-post.log stayed empty.
- Observed: the pane stays on the home screen; the posted session is not shown. README now says so.
- Both sessions killed with zmx kill; no test session or process left; the scratch config copy and the download removed; transcripts left in ~/zpc-oc-test/xdg/data. Recorded in design/zmx-peer-chat.md, 'opencode on the box (TASK-87)'.

Commit: `f8afcd8` - task-87: record the opencode live check on the box

Review 1 (task-reviewer at f8afcd8): CHANGES REQUESTED, 7 blocking, 5 minor. Fixed:
- B1: a send through a record now drops the service's own ZMX_DIR/ZPC_ZMX/ZPC_ZMX_EXTRA when the record has none (opencode.apply_record_env), with tests.
- B2: the TUI half writes again, before each wait, a session record that failed (pane not registered yet); Node test.
- B3: mail the wait took but the client closed before posting goes to opencode-post.log; Node test.
- B4: design/zmx-peer-chat.md counts four Codex rules, names opencode for the launcher, adds the opencode install risk.
- B5: design/zmx-peer-chat-opencode.md has a 'Changed after approval' section listing the refinements made after the user approved the note, with reasons; reported to the user with the result.
- B6: the design note and opencode's SKILL.md reflowed to one line per paragraph (words unchanged, checked by script).
- B7: AC #9 is box-only. The reviewer cannot re-run it: ssh credentials are hidden from its sandbox, and a box run needs the user's OK. The run was done in this session with the user's explicit OK, on f8afcd8's parent code (88cffb7); its record is in design/zmx-peer-chat.md, 'opencode on the box (TASK-87)'. The review fixes B1-B3 came after it and are covered by unit and Node tests, not by a second box run.
- Minor: m1 note says top-level session; m2 Files table lists zpc/opencode.py and register.py as unchanged; m3 a test for a new (not adopted) opencode registration; m4 the AC #2 test derives the group from the shared directory; m5 the shared README section says 'agents' and names opencode's transcript, mirrored in agent-chat's README.

Commit: `cdf6b0b` - task-87: address review: record env, record retry, unposted mail, docs

Review 2 (task-reviewer at cdf6b0b): CHANGES REQUESTED, 2 blocking, rest confirmed fixed. Fixed:
- R1: a failed session record is now tried again on its own timer (from the 500 ms look timer, pause doubling from 1 s up to a minute), so it no longer waits for a running wait to end; the before-wait retry is gone. Node test 'a failed record is tried again while a wait runs'; the reviewer's repro (label lands between a failed record and the next wait) now ends with 1 successful record instead of 0.
- R2: design/zmx-peer-chat.md: the Architecture text points to the group and the opencode side; the diagram's rules count is 4 and its launcher line names opencode (diagram width unchanged); 'Four things marked [prov]'.

Commit: `a73ec7f` - task-87: retry a failed opencode record during a wait; contract architecture names the group

Review: APPROVED a73ec7fe2fabb000734119435da94f57662604d3

Done (2026-12-22): review 3 APPROVED at a73ec7f (0 blocking). Two minor findings left as they are, to avoid a change after the reviewed commit: the header comment at opencode/zmx-peer-chat-tui.js:16 is 150 characters (not reflowed), and design/zmx-peer-chat.md known risk 3 still says 'the register call, which both sides need' while its first bullet says 'All sides'. Final checks at a73ec7f: uv run ruff check . clean; uv run pytest 796 passed, 1 failed (test_decision_tree_helper, the known one); Node 14/14. Follow-up: settle the conflict between this repo's CLAUDE.md 'wrap lines at 120 characters' and the reviewer's R-DOCS-3 (one line per paragraph), which every other doc here follows.
<!-- SECTION:NOTES:END -->
