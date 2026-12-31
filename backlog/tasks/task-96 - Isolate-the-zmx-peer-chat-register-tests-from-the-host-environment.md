---
id: TASK-96
title: Isolate the zmx-peer-chat register tests from the host environment
status: Done
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T21:05:00Z'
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
- [x] #1 ZPC_ZMX_EXTRA=/nonexistent uv run pytest plugins/zmx-peer-chat passes
- [x] #2 uv run pytest plugins/zmx-peer-chat passes with ZPC_ZMX_EXTRA unset
- [x] #3 Only test files change; the zmx-peer-chat plugin version stays
- [x] #4 uv run ruff check . passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: the host variable ZPC_ZMX_EXTRA breaks 6 tests, not 1: with ZPC_ZMX_EXTRA=/nonexistent, test_zpc_cli.py (test_adopt_labels_the_session_of_zmx_session, test_adopt_of_a_session_that_is_not_running_refuses) and test_zpc_register.py (test_existing_session_keeps_its_labels, test_new_session_is_listed_then_labelled_with_zmx_set_only, test_detached_register_lets_go_of_the_callers_output, test_without_the_extra_env_only_the_default_folder_is_listed) fail; ZMX_DIR, ZPC_ZMX, ZMX_SESSION, CODEX_THREAD_ID and ZPC_MAIL_DIR set to a bogus value break nothing. Add an autouse fixture that deletes ZPC_ZMX_EXTRA to both modules, as test_zpc_opencode.py's _clean_env does; tests that set it keep monkeypatch.setenv.

Checks: an autouse fixture _no_extra_folder deletes EXTRA_ENV (ZPC_ZMX_EXTRA, the constant from zpc.zmx) in test_zpc_cli.py and test_zpc_register.py. uv run pytest plugins/zmx-peer-chat: 204 passed with the host's value (/usr/local/bin/agterm-server-zmx), with ZPC_ZMX_EXTRA=/nonexistent and with it unset; the old tests give 6 failed with /nonexistent. Full suite with the host environment (no env -u, known deselect): 948 passed. ruff check and format clean. Only the two test files change; zmx-peer-chat stays 0.3.0.

Commit: `a5a1761` - task-96: keep the host's second zmx folder out of the cli and register tests

Review: APPROVED 38f15566898bd5953b1bfface23f1c3744158b21

Done: test_zpc_cli.py and test_zpc_register.py delete ZPC_ZMX_EXTRA (zpc.zmx.EXTRA_ENV) in an autouse fixture, so the six tests that listed the host's second zmx folder pass on any host; integrate no longer needs env -u ZPC_ZMX_EXTRA. Test-only, zmx-peer-chat stays 0.3.0.

Follow-up: plugins/agent-chat/skills/agent-chat/tests/test_agent_chat_hook.py::test_a_wait_takes_over_the_lock_of_an_orphaned_wait[proc] is timing-flaky in the full suite: the first integrate of TASK-96 failed on it ('assert (0, "") == (2, "")' at test_agent_chat_hook.py:219, the hook returned 0 instead of 2), and so did one rerun of the checks; it passed 8/8 alone, 5/5 with its module and in 2 other full runs. It waits 0.1 s on a background thread; under the full suite's load the takeover can miss that window.
<!-- SECTION:NOTES:END -->
