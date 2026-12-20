---
id: TASK-85
title: Retest zmx-peer-chat against codex-cli 0.179.0 and bump its tested version
status: Done
assignee: []
created_date: '2026-12-20T11:40:55Z'
updated_date: '2026-12-20T12:09:03Z'
labels:
  - zmx-peer-chat
dependencies: []
priority: medium
ordinal: 85000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

zmx-peer-chat drives an undocumented codex-cli API: the app-server daemon's JSON-RPC, reached through `codex app-server proxy`. So it fails closed. `zmx-peer-chat daemon check` exits 1 when `codex --version` is not `TESTED_CODEX_CLI`, which is `"0.172.0"` in `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py`, set by TASK-79. The source repo's box role runs that check on every real run of its codex concern, and a non-zero exit fails the run.

On 2026-12-20 the user asked to move the box's codex-cli from 0.172.0 to 0.179.0, the version on the user's Mac and npm's latest. The source repo holds that bump until zmx-peer-chat is retested against codex-cli 0.179.0 and released. Codex runs a daemon on the box whenever a Codex session is open, so the check would exit 1 and fail the run after the install.

The box's app-server daemon has already updated itself, as TASK-79 also found for 0.172.0. On 2026-12-20, `~/.codex/packages/app-server-daemon/releases/` on the box holds 0.178.0 and 0.179.0, and the three running daemon processes run the 0.179.0 release. The CLI on PATH is still 0.172.0. So the box already runs zmx-peer-chat against a 0.179.0 daemon from a 0.172.0 CLI.

## Scope

In scope:
- Retest the daemon client against codex-cli 0.179.0, as TASK-79 did for 0.172.0.
  - To get a 0.179.0 CLI on the box without touching its global install, which the source repo's role owns, use a scratch npm prefix, for example `npm install --prefix ~/zpc-retest/codex @openai/codex@0.179.0`. Put it first on PATH for the probes only.
  - Re-run the probes that design/zmx-peer-chat-spike.md and design/zmx-peer-chat.md rely on:
    - thread/loaded/list;
    - thread/read (cwd, status, createdAt, updatedAt, name);
    - thread/name/set, with the footer showing `zpc-<inc>`;
    - `codex queue` to an idle and to a busy TUI;
    - the resume path (`codex resume <id>`, and `codex resume --last`);
    - the `codex plugin list` output the source role parses.
  - Record each command and its output.
- Compare `latest_session_lookup_params` at rust-v0.179.0 with `latest_params`. Follow it if it changed, as TASK-79 did for rust-v0.172.0.
- Set `TESTED_CODEX_CLI = "0.179.0"`, update the tests and the README that name the tested version, and record the retest in the design doc.
- Bump the zmx-peer-chat version by one patch in both `plugin.json` files, above the version current at merge (0.2.3 today).

Out of scope:
- The source repo's box role and its codex pin. The source repo bumps the pin to 0.179.0 after this release, and its next codex run upgrades the box's zmx-peer-chat plugin.
- The global codex install on the box, and restarting the user's codex daemon.
- agent-chat, and any zmx-peer-chat behaviour change the retest does not require.
- Starting Codex sessions on the box without the user's explicit OK, because that spends quota.
- The user's own zmx sessions: never type into, queue to, register or kill them. Use test sessions only, and remove the scratch prefix afterwards.

## Files

- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py` (exists): `TESTED_CODEX_CLI`
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/daemon.py` (exists): the RPC calls the retest exercises, and `latest_params`
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/tests/` (exists): the tests that pin the tested version (test_zpc_daemon.py, test_zpc_cli.py)
- `plugins/zmx-peer-chat/README.md` (exists): names the tested codex-cli
- `design/zmx-peer-chat.md`, `design/zmx-peer-chat-spike.md` (exist): where the retest is recorded
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json`, `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exist): version

## Source

Source: <projects>/mycloud@99ca7f4198a4
Source context (read-only, do NOT modify):
- <projects>/mycloud/ansible/roles/<box>/README.md, section "The daemon check, and a codex bump";
- <projects>/mycloud/ansible/roles/<box>/tasks/zpc_check.yml;
- the source task that waits for this release, TASK-169.

## Before starting (destination Claude validation checklist)

Before running this task, verify:
1. All `(exists)` file paths in the Files section still exist in this repo.
2. Each AC is objectively pass/fail (a grep, test invocation, build command, or visible behavior - not "works correctly").
3. All dependencies in the task's frontmatter are status=Done.
4. Out-of-scope items are not accidentally pulled in by ambiguous AC.
5. The box's running app-server daemon is 0.179.0 (check `ls ~/.codex/packages/app-server-daemon/releases/` there, and the daemon process path), and codex-cli 0.179.0 is on npm (`npm view @openai/codex@0.179.0 version`).

If anything is unclear or any check fails: STOP and ask the user. Do NOT start work blindly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 grep -n 'TESTED_CODEX_CLI = "0.179.0"' plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py matches
- [x] #2 zmx-peer-chat daemon check on the box with codex-cli 0.179.0 first on PATH exits 0 and prints 'codex-cli 0.179.0 (tested with codex-cli 0.179.0); daemon ok, ...', recorded in the task notes
- [x] #3 The retest's probe commands and outputs (thread/loaded/list, thread/read, thread/name/set with the footer showing zpc-<inc>, codex queue to an idle and a busy test TUI, codex resume <id>, the codex plugin listing) are recorded in design/zmx-peer-chat.md or design/zmx-peer-chat-spike.md
- [x] #4 Every live probe used test Codex sessions started with the user's OK, recorded with their names and zmx ls before and after, and the scratch codex prefix is removed afterwards
- [x] #5 latest_params matches latest_session_lookup_params at rust-v0.179.0 (or follows it), pinned by test_latest_params_are_the_tuis_resume_last_query, and a codex resume --last of a thread the daemon had unloaded binds on the box through the exact pick, recorded in design/zmx-peer-chat.md
- [x] #6 The version in plugins/zmx-peer-chat/.claude-plugin/plugin.json and .codex-plugin/plugin.json is one patch above the version current at merge
- [x] #7 uv run pytest plugins/zmx-peer-chat and uv run ruff check . pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: interactive on the host over ssh <box> (Ralph's devcontainer cannot reach the box); the user chose Interactive and gave OK for up to four throwaway zpc-retest-codex* Codex sessions. 1) TESTED_CODEX_CLI = 0.179.0, the test_zpc_cli pin, version 0.2.4. 2) Compare latest_session_lookup_params (codex-rs/tui/src/lib.rs) and ThreadListParams at rust-v0.179.0 with rust-v0.172.0; ask the user before following a change. 3) On the box, as TASK-79: scratch prefix ~/zpc-retest/codex with @openai/codex@0.179.0 first on PATH for the probes only; the branch's plugin copied to ~/zpc-retest/copy with tar; zmx ls before and after; daemon check (installed CLI and scratch CLI), probe.py (thread/loaded/list, thread/read of scratch threads only), register + thread/name/set + footer, codex queue to an idle and a busy TUI, resume --last and resume <id> of a loaded thread, resume --last of an unloaded thread, codex plugin list (binary, no proxy), daemon skills. 4) Record in design/zmx-peer-chat.md as 'Retest with codex-cli 0.179.0' with placeholders. 5) Kill the test sessions, remove ~/zpc-retest and the test pair's mail-root entries.

Retest on the box 2026-12-20 (recorded in design/zmx-peer-chat.md, "Retest with codex-cli 0.179.0"). AC #2, with codex-cli 0.179.0 from the scratch prefix ~/zpc-retest/codex first on PATH and the branch copy as Z: `Z daemon check` -> `codex-cli 0.179.0 (tested with codex-cli 0.179.0); daemon ok, 9 loaded thread(s); protocol 1`, exit 0. The installed 0.172.0 CLI against the new pin: `codex-cli 0.172.0 (tested with codex-cli 0.179.0); daemon ok, 9 loaded thread(s); protocol 1`, exit 1. The box daemon was already 0.179.0 (releases 0.178.0 and 0.179.0; three 0.179.0 processes, a codex-code-mode-host among them). Probes: fresh start bound in 2.64 s (thread/started), footer zpc-<inc> (the 0.179.0 composer has two rule lines; the name is second from the bottom, inside the six-line footer rule); codex queue to an idle and a busy TUI worked (R2b queued during the 23 s R2a turn ran as the next turn); resume --last and resume <id> of a loaded thread bound in 2.64 s; codex plugin list (binary, no proxy) byte-identical to 0.172.0, same 403 warning on stderr; daemon skills lists both plugins. Source: latest_session_lookup_params, resume_source_kinds, session_target_from_app_server_thread, ThreadListParams and its enums are unchanged from rust-v0.172.0 to rust-v0.179.0; the TUI now calls it through discover_threads, which sets originators only for a hosted cloud backend, None for the local daemon, so latest_params is unchanged (docstring and test comment updated). The daemon unloaded the test thread within 2 minutes; Daemon.latest_thread answered it and an unloaded resume --last bound through the exact pick in 2.64 s. Sessions, with the user's OK: zpc-retest-claude (plain shell), zpc-retest-codex, -codex2, -codex3, -codex4; the user's 6 sessions identical by name before and after; ~/zpc-retest (the scratch prefix included) and the test pair's two mail-root entries removed; the global codex stays 0.172.0. Box-only ACs (#2, #3, #4, the live half of #5) ran over ssh from the host; a review checks the records. uv run pytest plugins/zmx-peer-chat: 172 passed; uv run ruff check .: clean.

Commit: `6b5b5a2` - task-85: test zmx-peer-chat against codex-cli 0.179.0

Review fixes (first pass APPROVED on 6b5b5a2 with 3 minor findings): the unload is "within about two minutes" (seen 2 min 3 s after the kill, so the earlier note's "within 2 minutes" is approximate); the busy-TUI record says the six-second capture shows only the footer and that the busy state rests on the timing (R2a sent 14:56:10, a 23 s turn, R2b sent six seconds in); "For the launcher" item 4 names the 0.179.0 bind time (about 2.6 s), as the README does.

Commit: `1964a64` - task-85: fix the review findings: unload time, busy-TUI evidence, launcher bind time

Review: APPROVED 1964a649ad375cdd877708571ebcdbd902bc0061 (task-reviewer, second pass, score 10; the first pass on 6b5b5a2 approved with 3 minor findings, fixed in 1964a64)

Final checks: uv run pytest plugins/zmx-peer-chat 172 passed, uv run ruff check . clean. Released as zmx-peer-chat 0.2.4 with TESTED_CODEX_CLI 0.179.0.
<!-- SECTION:NOTES:END -->
