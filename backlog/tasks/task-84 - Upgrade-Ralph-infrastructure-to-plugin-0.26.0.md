---
id: TASK-84
title: Upgrade Ralph infrastructure to plugin 0.26.0
status: Done
assignee: []
created_date: '2026-12-19T17:02:35Z'
updated_date: '2026-12-19T17:23:12Z'
labels: []
dependencies: []
priority: medium
ordinal: 84000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Preflight of /ralph-run reports eleven ralph-init managed files behind the installed ralph plugin 0.26.0 (ralph.sh, refine.sh, CLAUDE.md generic section, the commit-msg and pre-commit git hooks, four .claude/hooks guard copies, .claude/settings.local.json, .devcontainer/devcontainer.json) and plugin hooks not migrated. Run /ralph-init upgrade on this branch: refresh the managed files from the plugin templates, keep the CLAUDE.md project block and the project's own runArgs and permissions, and migrate to plugin hooks (migrate-plugin-hooks.sh tracked, then clone on the host). Run interactively, not in Ralph: the upgrade asks the owner before merging the user settings and before keeping or dropping local guards, and the clone part refuses inside the devcontainer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 bash <plugin>/skills/ralph-init/scripts/managed-file-drift.sh check . exits 0 with no output, or every line it prints is a difference the owner chose to keep and is named in the task notes
- [x] #2 .claude/ralph.json sets pluginHooks true and git config --bool ralph.pluginHooks prints true
- [x] #3 CLAUDE.md keeps its ## Project-Specific block byte for byte: git diff master..HEAD -- CLAUDE.md touches no line at or below that heading
- [x] #4 uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper baseline failure
- [x] #5 A commit on the task branch passes the new plugin-shim git hooks (pre-commit and commit-msg run without error)
- [x] #6 The devcontainer builds and starts on node:24-bookworm: devcontainer up --workspace-folder . --remove-existing-container exits 0, and devcontainer exec there prints Node v24.x, the pinned Claude Code and uv versions, LANG=C.UTF-8 and that CLAUDE_CODE_OAUTH_TOKEN is set (never its value); command, exit status and output recorded in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: run /ralph-init upgrade on task-84-ralph-upgrade: refresh ralph.sh, refine.sh, CLAUDE.md generic block, devcontainer.json (runArgs merged), settings.local.json (template + pptx rules, dead rules stripped), Dockerfile node base patch, .gitignore Obsidian lines; then migrate-plugin-hooks.sh tracked (no local guards, owner chose the plugin versions) and clone on the host.

Commit: `143c6c6` - task-84: upgrade Ralph infrastructure to plugin 0.26.0 and migrate to plugin hooks

Checks: managed-file-drift.sh check exits 0; all five Dockerfile checks exit 0; ralph.pluginHooks true; preflight prints no drift or plugin-hooks warnings; uv run ruff check . passes; uv run pytest: 763 passed, 1 failed (the known test_decision_tree_helper baseline). Commit 143c6c6 passed the plugin-shim pre-commit and commit-msg hooks. migrate clone removed 51 common rules from the gitignored .claude/settings.local.json that the user settings already hold.

Devcontainer check (review R-CORE-6), on the host: devcontainer up --workspace-folder . --remove-existing-container exited 0 (outcome success, firewall verification passed). devcontainer exec --workspace-folder . sh -c 'node --version; claude --version; uv --version; echo LANG/LC_ALL; test -n CLAUDE_CODE_OAUTH_TOKEN; python3 -c ...' exited 0 and printed: v24.24.0; 2.1.283 (Claude Code); uv 0.12.19; LANG=C.UTF-8 LC_ALL=C.UTF-8; token-set; python ok. The build log has no EBADENGINE. npm on Node 24 warns that @anthropic-ai/claude-code's postinstall is not covered by allowScripts; claude --version still works. Review finding 2: moved !.claude/ralph.json into the Claude Code block of .gitignore.

Commit: `4ce5352` - task-84: group the ralph.json gitignore exception with the other .claude entries and record the devcontainer check

Exact devcontainer check command (replaces the paraphrase above): devcontainer exec --workspace-folder . sh -c 'node --version; claude --version; uv --version; echo "LANG=$LANG LC_ALL=$LC_ALL"; test -n "$CLAUDE_CODE_OAUTH_TOKEN" && echo token-set || echo token-missing; python3 -c "print(\"python ok\")"'

Review: APPROVED 4ce5352 (task-reviewer re-review; earlier R-CORE-6 and .gitignore findings resolved). Final checks: ruff passes; pytest 763 passed with the known test_decision_tree_helper baseline failure; managed-file-drift.sh check exits 0.
<!-- SECTION:NOTES:END -->
