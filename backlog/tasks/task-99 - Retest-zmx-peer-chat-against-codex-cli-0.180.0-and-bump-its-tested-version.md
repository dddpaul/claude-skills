---
id: TASK-99
title: Retest zmx-peer-chat against codex-cli 0.180.0 and bump its tested version
status: Done
assignee:
  - '@mac'
created_date: '2027-01-01T09:40:28Z'
updated_date: '2027-01-01T10:05:49Z'
labels:
  - zmx-peer-chat
dependencies: []
priority: high
ordinal: 99000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The provisioning repo pins codex-cli 0.180.0 on the box, following the Mac's Homebrew cask, which is already at 0.180.0. After installing Codex, its box role runs `zmx-peer-chat daemon check`. That check exits 1 while `TESTED_CODEX_CLI` is 0.179.0 and a Codex daemon is up, so the bump cannot land until this plugin is tested with 0.180.0. The user wants the box on 0.180.0 with a Claude-Codex peer chat known to work soon: urgent. Same work as TASK-85 (the 0.179.0 retest) and TASK-61/TASK-79 before it.

## Scope

In scope:
- Retest the daemon client against codex-cli 0.180.0 on the box, the way TASK-85 did for 0.179.0 (a scratch codex prefix first on PATH, throwaway `zpc-retest-codex*` Codex sessions with the user's OK), and record it in the design doc.
- Compare `latest_params` with `latest_session_lookup_params` at `rust-v0.180.0` and follow it if it changed.
- Set `TESTED_CODEX_CLI = "0.180.0"`, update the test pin, bump the plugin a patch and release.

Out of scope:
- The provisioning repo's codex pin and its box run.
- The global codex install on the box and the user's own Codex sessions: not touched.
- Any other plugin.

## Files

- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py` (exists) — `TESTED_CODEX_CLI`, now "0.179.0"
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/tests/test_zpc_daemon.py` (exists) — `test_latest_params_are_the_tuis_resume_last_query`
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json` (exists) — version, now 0.3.0
- `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exists) — version, now 0.3.0
- `design/zmx-peer-chat.md` (exists) — the retest record, as "Retest with codex-cli 0.179.0" did

## How to run it

Interactively on the Mac over ssh to the box, as TASK-85 did: Ralph's devcontainer cannot reach the box. Test Codex sessions on the box need the user's OK before they start.

## Source

Source: <provisioning repo>@d478b10abdf4-dirty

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
- [x] #1 grep -n 'TESTED_CODEX_CLI = "0.180.0"' plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py matches
- [x] #2 zmx-peer-chat daemon check on the box with codex-cli 0.180.0 first on PATH exits 0 and prints 'codex-cli 0.180.0 (tested with codex-cli 0.180.0); daemon ok, ...', recorded in the task notes
- [x] #3 The retest's probe commands and outputs (thread/loaded/list, thread/read, thread/name/set with the footer showing zpc-<inc>, codex queue to an idle and a busy test TUI, codex resume <id>, the codex plugin listing) are recorded in design/zmx-peer-chat.md
- [x] #4 Every live probe used test Codex sessions started with the user's OK, recorded with their names and zmx ls before and after, and the scratch codex prefix is removed afterwards
- [x] #5 latest_params matches latest_session_lookup_params at rust-v0.180.0 (or follows it), pinned by test_latest_params_are_the_tuis_resume_last_query, recorded in design/zmx-peer-chat.md
- [x] #6 The version in plugins/zmx-peer-chat/.claude-plugin/plugin.json and .codex-plugin/plugin.json is one patch above the version current at merge
- [x] #7 uv run pytest plugins/zmx-peer-chat and uv run ruff check . pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: interactive on the host over ssh <box> (Ralph's devcontainer cannot reach the box); the user chose Interactive and gave OK for up to four throwaway zpc-retest-codex* Codex sessions plus the plain shell zpc-retest-claude. 1) TESTED_CODEX_CLI = 0.180.0; test_zpc_cli's 0.179.0 row moves to False with a 0.180.0 row; version 0.3.1 in both plugin.json files; README.md and design/zmx-peer-chat.md lines that name the current pin and bind time (doc parity; not in the handoff's Files list). 2) Compare latest_session_lookup_params, resume_source_kinds, session_target_from_app_server_thread (codex-rs/tui/src/lib.rs), discover_threads (tui/src/app_server_session/thread_list.rs) and ThreadListParams with its enums (app-server-protocol v2/thread.rs) at rust-v0.180.0 with rust-v0.179.0; ask the user before following a change. 3) On the box, as TASK-85: scratch prefix ~/zpc-retest/codex with @openai/codex@0.180.0 first on PATH for the probes only; the branch's plugin copied to ~/zpc-retest/copy; zmx ls before and after; daemon check (installed and scratch CLI), probe.py, register + thread/name/set + footer, codex queue to an idle and a busy TUI, resume --last and resume <id> of a loaded thread, resume --last of an unloaded thread, codex plugin list (binary, no proxy), daemon skills. 4) Record as 'Retest with codex-cli 0.180.0' in design/zmx-peer-chat.md with placeholders. 5) Kill the test sessions, remove ~/zpc-retest and the test pair's mail-root entries.

Retest on the box 2027-01-01, 12:45-12:51 (recorded in design/zmx-peer-chat.md, "Retest with codex-cli 0.180.0"). AC #2, with codex-cli 0.180.0 from the scratch prefix ~/zpc-retest/codex first on PATH and the branch copy as Z: `Z daemon check` -> `codex-cli 0.180.0 (tested with codex-cli 0.180.0); daemon ok, 1 loaded thread(s); protocol 1`, exit 0. The installed 0.179.0 CLI against the new pin: `codex-cli 0.179.0 (tested with codex-cli 0.180.0); daemon ok, 1 loaded thread(s); protocol 1`, exit 1; the installed plugin 0.3.0 with that CLI: exit 0. The box daemon was already 0.180.0 (releases 0.179.0 and 0.180.0; two 0.180.0 processes, no codex-code-mode-host). Probes: fresh start labelled 13.22 s after the register call, because the new binary's first start created its rollout file 12 s in (the label followed within a second); footer zpc-<inc> second from the bottom as with 0.179.0; codex queue to an idle TUI (PONG-IDLE) and a busy one (R2b sent while the footer showed Working, ran after the 26 s R2a turn); resume --last and resume <id> of a loaded thread bound in 3.15 s and 2.66 s; resume --last of the unloaded thread (unloaded within about a minute) bound in 2.65 s; codex plugin list (binary, no proxy) byte-identical to 0.179.0, same 403 warning; daemon skills lists both plugins. Source rust-v0.179.0 -> rust-v0.180.0: latest_session_lookup_params, resume_source_kinds, session_target_from_app_server_thread and the lookup caller unchanged, thread_list.rs identical, ThreadListParams/ThreadSourceKind/ThreadSortKey/ThreadListCwdFilter unchanged (thread.rs changes only a ThreadStartParams doc comment and two String->Arc<str> fields); latest_params unchanged, docstring and test comment name 0.180.0. Sessions, with the user's OK: zpc-retest-claude (plain shell), zpc-retest-codex, -codex2, -codex3, -codex4; zmx ls of the default folder: 0 user sessions before and after, identical; ~/zpc-retest (scratch prefix included) and the test pair's two mail-root entries removed; the global codex stays 0.179.0. Doc parity beyond the Files list: test_zpc_cli.py rows (0.180.0 True, 0.179.0 False), README.md label time and design/zmx-peer-chat.md pin paragraph and bind-time item. uv run pytest plugins/zmx-peer-chat: 205 passed; uv run ruff check .: clean.

Commit: `e8210df` - task-99: test zmx-peer-chat against codex-cli 0.180.0 and release 0.3.1

Commit: `38f3382` - task-99: name 0.3.1 and the 0.180.0 --last check in the design doc

Review: APPROVED 38f3382fd9a1e52fa2bc98563f05559be4bc3a73

Done: zmx-peer-chat 0.3.1 with TESTED_CODEX_CLI 0.180.0; retest recorded in design/zmx-peer-chat.md. Final checks: uv run pytest plugins/zmx-peer-chat 205 passed, uv run ruff check . clean. On the user's choice, the description was scrubbed after review of the user's name, home path, source project name and away dates (the Source line reads <provisioning repo>@<sha>); earlier commits on origin still hold the original text.
<!-- SECTION:NOTES:END -->
