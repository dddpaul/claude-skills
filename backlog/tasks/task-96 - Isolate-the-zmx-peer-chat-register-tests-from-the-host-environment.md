---
id: TASK-96
title: Isolate the zmx-peer-chat register tests from the host environment
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T18:32:00Z'
labels: []
dependencies: []
priority: low
ordinal: 96000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`plugins/zmx-peer-chat/skills/zmx-peer-chat/tests/test_zpc_register.py::test_without_the_extra_env_only_the_default_folder_is_listed` fails on any host that sets `ZPC_ZMX_EXTRA` (a host whose launcher configures a second zmx folder): `Zmx(...)` reads the variable from the real environment, so the test lists the host's extra folder too. The test should not depend on the host. The opencode tests already clear such variables in a fixture (`test_zpc_opencode.py`, the loop over `CODEX_THREAD_ID`, `ZMX_SESSION`, `ZPC_ZMX_EXTRA`, `ZMX_DIR`).

Fix: clear the host's zmx variables in the register tests, e.g.

```python
monkeypatch.delenv("ZPC_ZMX_EXTRA", raising=False)
```

in that test, or an autouse fixture in the module that removes `ZPC_ZMX_EXTRA` (and any other zmx variable `Zmx` reads) unless a test sets it. Tests that set the variable on purpose keep doing so with `monkeypatch.setenv`.

This is a test-only change: the plugin's behaviour does not change, so its version stays.

This repo is public: generic rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ZPC_ZMX_EXTRA=/nonexistent uv run pytest plugins/zmx-peer-chat passes
- [ ] #2 uv run pytest plugins/zmx-peer-chat passes with ZPC_ZMX_EXTRA unset
- [ ] #3 Only test files change; the zmx-peer-chat plugin version stays
- [ ] #4 uv run ruff check . passes
<!-- AC:END -->
