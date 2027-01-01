---
id: TASK-99
title: Retest zmx-peer-chat against codex-cli 0.180.0 and bump its tested version
status: To Do
assignee:
  - '@mac'
created_date: '2027-01-01T09:40:28Z'
updated_date: '2027-01-01T09:43:55Z'
labels:
  - zmx-peer-chat
dependencies: []
priority: high
ordinal: 99000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

mycloud pins codex-cli 0.180.0 on the agentbox (mycloud TASK-192, following the Mac's Homebrew cask, which is already at 0.180.0). After installing Codex, mycloud's agentbox role runs `zmx-peer-chat daemon check`. That check exits 1 while `TESTED_CODEX_CLI` is 0.179.0 and a Codex daemon is up, and three Codex daemon processes run on the box now, so the bump cannot land. Paul leaves on 2027-01-02 or 01-03 for a week with only a phone and an iPad, and wants the box on 0.180.0 with a Claude-Codex peer chat known to work before then: urgent, today. Same work as TASK-85 (the 0.179.0 retest) and TASK-61/TASK-79 before it.

## Scope

In scope:
- Retest the daemon client against codex-cli 0.180.0 on the box, the way TASK-85 did for 0.179.0 (a scratch codex prefix first on PATH, throwaway `zpc-retest-codex*` Codex sessions with Paul's OK), and record it in the design doc.
- Compare `latest_params` with `latest_session_lookup_params` at `rust-v0.180.0` and follow it if it changed.
- Set `TESTED_CODEX_CLI = "0.180.0"`, update the test pin, bump the plugin a patch and release.

Out of scope:
- mycloud's codex pin and its box run (mycloud TASK-192).
- The global codex install on the box and Paul's own Codex sessions: not touched.
- Any other plugin.

## Files

- `plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py` (exists) — `TESTED_CODEX_CLI`, now "0.179.0"
- `plugins/zmx-peer-chat/skills/zmx-peer-chat/tests/test_zpc_daemon.py` (exists) — `test_latest_params_are_the_tuis_resume_last_query`
- `plugins/zmx-peer-chat/.claude-plugin/plugin.json` (exists) — version, now 0.3.0
- `plugins/zmx-peer-chat/.codex-plugin/plugin.json` (exists) — version, now 0.3.0
- `design/zmx-peer-chat.md` (exists) — the retest record, as "Retest with codex-cli 0.179.0" did

## How to run it

Interactively on the Mac over ssh to the box, as TASK-85 did: Ralph's devcontainer cannot reach the box. Test Codex sessions on the box need Paul's OK before they start.

## Source

Source: /Users/paul/Private/Projects/mycloud@d478b10abdf4-dirty
Source design doc (read-only context, do NOT modify): /Users/paul/Private/Projects/mycloud/design/away-week-brainstorm.md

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
- [ ] #1 grep -n 'TESTED_CODEX_CLI = "0.180.0"' plugins/zmx-peer-chat/skills/zmx-peer-chat/scripts/zpc/common.py matches
- [ ] #2 zmx-peer-chat daemon check on the box with codex-cli 0.180.0 first on PATH exits 0 and prints 'codex-cli 0.180.0 (tested with codex-cli 0.180.0); daemon ok, ...', recorded in the task notes
- [ ] #3 The retest's probe commands and outputs (thread/loaded/list, thread/read, thread/name/set with the footer showing zpc-<inc>, codex queue to an idle and a busy test TUI, codex resume <id>, the codex plugin listing) are recorded in design/zmx-peer-chat.md
- [ ] #4 Every live probe used test Codex sessions started with Paul's OK, recorded with their names and zmx ls before and after, and the scratch codex prefix is removed afterwards
- [ ] #5 latest_params matches latest_session_lookup_params at rust-v0.180.0 (or follows it), pinned by test_latest_params_are_the_tuis_resume_last_query, recorded in design/zmx-peer-chat.md
- [ ] #6 The version in plugins/zmx-peer-chat/.claude-plugin/plugin.json and .codex-plugin/plugin.json is one patch above the version current at merge
- [ ] #7 uv run pytest plugins/zmx-peer-chat and uv run ruff check . pass
<!-- AC:END -->
