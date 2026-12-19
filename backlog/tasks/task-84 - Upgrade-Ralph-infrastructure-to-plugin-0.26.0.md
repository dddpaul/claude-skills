---
id: TASK-84
title: Upgrade Ralph infrastructure to plugin 0.26.0
status: In Progress
assignee: []
created_date: '2026-12-19T17:02:35Z'
updated_date: '2026-12-19T17:07:17Z'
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
- [ ] #5 A commit on the task branch passes the new plugin-shim git hooks (pre-commit and commit-msg run without error)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: run /ralph-init upgrade on task-84-ralph-upgrade: refresh ralph.sh, refine.sh, CLAUDE.md generic block, devcontainer.json (runArgs merged), settings.local.json (template + pptx rules, dead rules stripped), Dockerfile node base patch, .gitignore Obsidian lines; then migrate-plugin-hooks.sh tracked (no local guards, owner chose the plugin versions) and clone on the host.
<!-- SECTION:NOTES:END -->
