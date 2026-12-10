---
id: TASK-80
title: Pair zmx-peer-chat and watch-codex sessions inside agterm-server panes
status: Done
assignee: []
created_date: '2026-12-09T18:01:04Z'
updated_date: '2026-12-10T15:13:50Z'
labels: []
dependencies: []
priority: medium
ordinal: 80000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

On a Linux box, Claude+Codex pairs are moving into agterm-server sessions: agterm's headless server, which the Mac app shows as remote rows. Each pane of such a session already is a zmx session. agterm-server runs its own bundled zmx (1.0.1) in its own folder, `$XDG_RUNTIME_DIR/agterm-zmx-<16 hex>`, and ignores ZMX_DIR. A pane's environment carries ZMX_SESSION=agterm-<pane hex> and ZMX_DIR pointing at that folder.

The launcher in such a pane sets up the environment and then execs `happy claude` or `codex` directly. Neither zmx-peer-chat nor agent-chat's watch-codex can pair or reach those panes today:

- `register` only labels a session it is about to create. `prepare` returns nothing for an existing session ("its labels are left as they are"), and the Codex bind picks the thread from the session's `cmd=`. In a server pane the session exists before the launcher runs, and its command is the server's, not `codex` or `codex resume --last`.
- Codex runs its shell commands through one shared app-server daemon, started outside any server pane. So Codex-side zmx-peer-chat commands, and watch-codex, run `zmx ls` in the default folder (`$XDG_RUNTIME_DIR/zmx`, with the box's zmx 0.8.1) and never see server sessions.
- Bumping the box's zmx alone doesn't help, because the folders still differ. Older sessions in the default folder keep running and must keep working.

Measured on the box (zmx 0.8.1 in the default folder, the server's bundled zmx 1.0.1 in its own):
- 0.8.1 lists a 1.0.1 daemon as unreachable, at about 1 s per daemon. Its `get` on a 1.0.1 daemon fails with "does not support labels (daemon too old?)".
- 1.0.1's `ls` and `get` work on 0.8.1 daemons. Its `screen` on a 0.8.1 daemon times out.
- 1.0.1 ignores `--json` on `list`. It prints the same tab-separated text listing as `ls` (name=, pid=, clients=, created=, cwd=, cmd=, then the labels). With no sessions it prints nothing on stdout, "no sessions found in <dir>" on stderr, and exits 0.
- The server's own catalog, `agtermctl zmx list --json`, lists its daemons with `daemon` and `leaderPID`.

## Scope

In scope:
- zmx-peer-chat: a register mode that adopts the current, existing session from inside it (ZMX_SESSION), for both roles, before the launcher execs the agent. For Codex, it binds the thread without relying on the session's `cmd=`.
- zmx-peer-chat: session lookups (status, send, finding the Codex side by its thread label) that also cover a second zmx folder with its own zmx binary when configured.
- agent-chat watch-codex: finding a Codex registration in either folder.
- How the second folder and binary are configured (environment variables, discovery, or both) is this repo's design call. The launcher can export whatever is needed. The server's folder and zmx path are fixed per box.

Out of scope:
- Changing zmx or agterm-server.
- The box launcher and its deployment, done by the box's configuration repo after this lands.
- Mac-side behaviour.
- Bumping the box's default zmx.

## Files

- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/register.py` (exists): prepare/bind and the new adopt mode.
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/cli.py` (exists): the register flag or subcommand.
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/zmx.py` (exists): `Zmx` (ZPC_ZMX), and lookups across two folders.
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/router.py` (exists): find_me, the peer lookup and send.
- `plugins/agent-chat/skills/agent-chat/scripts/agent_chat/watch.py` (exists): watch-codex's registration lookup (AGENT_CHAT_ZMX).
- Both plugins' `plugin.json` (exists): minor version bumps.
- The READMEs and SKILL docs of both plugins (exist).

## Source

Source: mycloud (the box's configuration repo) TASK-157, requested 2026-12-09. No source files are needed here. The facts above are the measured inputs.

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
- [x] #1 A register mode run inside an existing zmx session (ZMX_SESSION) labels that session for its role and pairs it with the other role's session in the same directory; tests with a fake zmx (ZPC_ZMX) cover claude and codex
- [x] #2 The codex adopt path binds the Codex thread without reading the session's cmd=; tests cover it
- [x] #3 zmx-peer-chat's session lookups (status, send, finding the Codex side by its thread label) cover a configured second zmx folder with its own zmx binary; tests with two fake folders cover a cross-folder send both ways
- [x] #4 agent-chat watch-codex resolves a Codex registration in either folder; tests cover it
- [x] #5 Both plugins' READMEs and SKILL docs describe the adopt mode and the second-folder configuration, and both plugin.json versions get a minor bump
- [x] #6 uv run ruff check . passes
- [x] #7 Without a second folder configured, behaviour is unchanged: uv run pytest plugins/zmx-peer-chat plugins/agent-chat passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: interactive run (user OK). AC #5 rescoped to both plugins' suites, like TASK-79. 1) Read zmx.py/register.py/router.py/cli.py and agent-chat watch.py. 2) Design: adopt mode via ZMX_SESSION for both roles (codex binds the thread from the daemon, not cmd=); second-folder config via env (ZPC_ZMX_* / AGENT_CHAT_ZMX) — exact names after reading the code; lookups fall back to the default folder, old sessions keep working. 3) Tests with a fake zmx binary and two fake folders; version bumps minor in both plugins; READMEs + all four SKILL docs. 4) ruff + both suites; task-reviewer; Done; merge.

Design (the repo's call, per the task): the second folder is configured by env — ZPC_ZMX_EXTRA for zmx-peer-chat, AGENT_CHAT_ZMX_EXTRA for watch-codex — naming the second folder's own zmx binary (one path, no args); each folder is talked to with its own binary, lookups merge with the default folder winning a name collision, and each session's screen/labels go through the binary that listed it. Adopt: register --adopt (role, --session or ZMX_SESSION) labels the pane's existing session under the same per-directory lock; for Codex, bind ignores cmd= (it is the server's) and binds from the times alone, the fresh thread being a started candidate; register.log marks (adopted). Ground truth probed read-only on the box: the bundled zmx at /usr/local/lib/agterm-server/0.45.0/zmx is 1.0.1 and has both history and screen (subcommand probe), so the footer check keeps zmx history for both binaries; agtermctl zmx list --json names the same binary and socket directory. Versions: zmx-peer-chat 0.1.10 -> 0.2.0, agent-chat 0.5.4 -> 0.6.0 (minor, new feature); design doc version cell and register contract updated for parity. AC walk: #1 claude adopt (test_adopt_labels_a_running_claude_session) and codex adopt (test_adopt_binds_the_fresh_thread_without_reading_the_command, cmd=agterm-server...); #2 the same codex test binds with cmd never read; #3 merge+src+collision (test_sessions_merge_the_second_folder_and_the_default_wins, zmx fake exes), routed set/history (test_set_labels_and_history_route_to_the_session_folder), cross-folder send to codex (test_send_checks_a_second_folder_peers_screen) and from codex (test_send_from_a_second_folder_session_reaches_the_peer); #4 watch-codex extra folder e2e (test_mail_is_queued_to_a_session_in_the_extra_folder) plus merge/collision/broken-binary unit tests; #5 uv run pytest plugins/zmx-peer-chat plugins/agent-chat = 462 passed; #6 both READMEs and all four SKILL docs describe adopt and the second folder, both manifests 0.2.0/0.6.0, agent-chat manifest pin updated; #7 uv run ruff check . clean. One bug found and fixed during the e2e: zmx_history unpacked src as characters ([*src]); now [src].

Commit: `6cba5f9` - task-80: pair zmx-peer-chat and watch-codex sessions inside agterm-server panes

Review: APPROVED 6cba5f9 (task-reviewer, 0 blocking, 2 minor; its suite run 462 passed, ruff clean). Both minors fixed in the follow-up commit: ZPC_ZMX_EXTRA is stripped like AGENT_CHAT_ZMX_EXTRA, and zmx error messages name the binary that failed (zmx ls failed (<exe>): ...); the one test asserting the old message shape was updated. Suite re-run after the fixes: 462 passed, ruff clean, formatted.

Commit: `13f32f7` - task-80: review fixes: strip the extra env and name the failing zmx binary
<!-- SECTION:NOTES:END -->
