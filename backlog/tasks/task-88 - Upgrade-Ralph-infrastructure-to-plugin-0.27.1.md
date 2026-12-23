---
id: TASK-88
title: Upgrade Ralph infrastructure to plugin 0.27.1
status: Done
assignee: []
created_date: '2026-12-23T06:58:56Z'
updated_date: '2026-12-23T08:27:10Z'
labels: []
dependencies: []
priority: medium
ordinal: 88000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The ralph-run preflight and managed-file-drift.sh report .devcontainer/devcontainer.json behind the installed ralph plugin 0.27.1, and unpinned-backlog.sh flags .devcontainer/Dockerfile: its npm step installs a bare backlog.md, so the next rebuild of that step takes whatever npm has (a 2.x major changes the task view, task edit and init behaviour Ralph relies on). The upgrade adds BACKLOG_MD_VERSION 1.57.4 to devcontainer.json build args (the version this Mac already runs) and pins backlog.md in the Dockerfile npm step with the template's ARG, LABEL, X.Y.Z guard and backlog --version check. Run through /ralph:ralph-init upgrade on a task branch. At the upgrade's summary step the user also chose to retire the legacy .claude/hooks/filename-length-guard.sh copy (migrate-plugin-hooks.sh tracked --retire-legacy) and to opt this repo into the shared-backlog protocol (holder @mac, integrate checks running ruff and pytest minus the known red test).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 bash <plugin>/skills/ralph-init/scripts/managed-file-drift.sh check . exits 0 with no output
- [x] #2 unpinned-backlog.sh check .devcontainer/Dockerfile exits 0, and stale-runtime-copy, floating-uv-copy, early-claude-arg, broad-sudoers-chown and outdated-node-base still exit 0
- [x] #3 grep '"BACKLOG_MD_VERSION"' .devcontainer/devcontainer.json shows 1.57.4, and the Dockerfile npm step installs backlog.md@${BACKLOG_MD_VERSION} and checks backlog --version against it
- [x] #4 The devcontainer builds with the pin: devcontainer up --workspace-folder . --remove-existing-container exits 0, and devcontainer exec --workspace-folder . backlog --version prints 1.57.4; the commands and output are recorded in the task notes
- [x] #5 uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper baseline failure
- [x] #6 .claude/hooks/filename-length-guard.sh is deleted (migrate-plugin-hooks.sh tracked --retire-legacy) and the ralph-run preflight prints no legacy-copy or plugin-hooks warning other than 'plugin guards are best effort' and the shared-backlog notice
- [x] #7 .claude/ralph.json sets sharedBacklog true with a checks command that runs ruff and pytest minus the known red test; scripts/shared-backlog.sh equals the plugin's shim; git config ralph.sharedBacklog is true and ralph.holder is @mac; bash scripts/shared-backlog.sh check-dupes exits 0
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: run /ralph:ralph-init upgrade on task-88-ralph-upgrade. Expected changes: devcontainer.json gains BACKLOG_MD_VERSION 1.57.4 (template rewrite, project runArgs kept); Dockerfile npm step pinned per the unpinned-backlog offer. Then the drift and Dockerfile checks, a devcontainer rebuild with backlog --version, ruff and pytest, task-reviewer, merge, push.

Upgrade (ralph-init 0.27.1 Upgrade Mode) outcomes: .devcontainer/devcontainer.json updated (template merge; BACKLOG_MD_VERSION 1.57.4 added, the version this Mac runs; no project runArgs extras). .devcontainer/Dockerfile skipped (assembled; backlog pinned) via unpinned-backlog.sh patch. Everything else current; .mcp.json absent so U4.5 silent. Optional items the user chose: retired .claude/hooks/filename-length-guard.sh with migrate-plugin-hooks.sh tracked --retire-legacy (run outside the sandbox, which denies writes under .claude/hooks); opted into the shared-backlog protocol: scripts/shared-backlog.sh shim, marker sharedBacklog true with checks 'uv run ruff check . && uv run pytest -q --deselect plugins/presentation/skills/ak-style/scripts/tests/test_decision_tree_helper.py', shared-backlog.sh enable --holder @mac (pre-push shim installed, ralph.sharedBacklog true; run outside the sandbox, which denies .git/config writes).

Checks: managed-file-drift.sh check . exits 0 with no output; all six Dockerfile checks exit 0; scripts/shared-backlog.sh is byte-identical to the plugin shim; shared-backlog.sh check-dupes exits 0. Preflight (ralph.sh true --tasks 88, with TASK-88 set to To Do for the run and back) prints only the 'plugin guards are best effort' and 'autonomous task creation is refused' notices, then OK. uv run ruff check . passes; uv run pytest -q: 796 passed, 1 failed (the known test_decision_tree_helper baseline).

Devcontainer check: devcontainer up --workspace-folder . --remove-existing-container exited 0 (outcome success, firewall verification passed; the npm step re-ran with the pin). devcontainer exec --workspace-folder . sh -c 'backlog --version; claude --version; uv --version; node --version' printed 1.57.4, 2.1.283 (Claude Code), uv 0.12.19, v24.24.0. docker image inspect label dev.ralph.backlog-md-version = 1.57.4.

Commit: `cf04520` - task-88: upgrade Ralph infrastructure to plugin 0.27.1, pin backlog.md, opt into the shared backlog

Review: APPROVED cf04520651ab6bd97f485dcafc4ed7a51dff90f8 (task-reviewer: 7/7 AC met, 0 blocking, 0 minor). Final checks: ruff passes; the marker's checks command gives 796 passed, 1 deselected; managed-file-drift.sh check exits 0.
<!-- SECTION:NOTES:END -->
