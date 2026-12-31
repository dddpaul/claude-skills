---
id: TASK-98
title: Upgrade Ralph infrastructure to plugin 0.30.2
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T17:09:00Z'
updated_date: '2026-12-31T21:40:00Z'
labels: []
dependencies: []
priority: medium
ordinal: 98000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Ralph's `managed-file-drift.sh check .` (plugin 0.30.2) reports `.devcontainer/devcontainer.json: outdated` in this repo; the Ralph launch preflight warns about it on every run. The difference from the 0.30.2 template:

- `CLAUDE_CODE_VERSION` is `2.1.283`; the template pins `2.1.358`.
- `runArgs` lacks `--shm-size=1g`. Docker's default 64 MB `/dev/shm` can be exhausted by Electron, so a headless draw.io export inside the container ends with "Empty export data"; arch-drawio's render step runs exactly such exports.

Run the ralph-init upgrade from the installed plugin (skill `ralph:ralph-init`, "upgrade ralph"), as task-88 did for 0.27.1, and keep this repo's own customisations. The image build downloads CPython and npm packages, so it needs a working network; a build that fails on a download timeout is an environment failure to record, not a reason to change the pins.

This repo is public: generic rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 managed-file-drift.sh check . from the installed Ralph 0.30.2 plugin prints no outdated or missing file
- [ ] #2 .devcontainer/devcontainer.json pins CLAUDE_CODE_VERSION 2.1.358 and its runArgs include --shm-size=1g
- [ ] #3 devcontainer build --workspace-folder . completes and claude --version in the built image prints 2.1.358; the output is recorded in the task notes
- [ ] #4 uv run ruff check . and uv run pytest pass
<!-- AC:END -->
