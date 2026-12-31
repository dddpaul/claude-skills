---
id: TASK-93
title: >-
  arch-drawio: render step with the draw.io CLI and a page option for the PNG
  check
status: Done
assignee:
  - '@wsl'
created_date: '2026-12-31T14:18:00Z'
updated_date: '2026-12-31T15:58:00Z'
labels: []
dependencies: []
priority: medium
ordinal: 93000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

SKILL.md says "Look at the rendered diagram as well when you can" but not how to render one, and `check_layout.py --png` accepts only an export of the first page. In a review of seven studio pages spread over two multi-page `.drawio` files (another project), every page was exported with the draw.io CLI and looked at, and the reviewer's findings came from those PNGs. The export has pitfalls the skill should name. Checked on a Linux host with the draw.io desktop CLI on 2026-12-31:

- `drawio -x -f png -p N -o out.png file.drawio` exports page N, and N is 1-based: `-p 1`, `-p 2` and `-p 3` gave three different images of a three-page file.
- A page number past the last page is not an error: `-p 9` on that three-page file exited 0 and wrote the last page, byte for byte the same as `-p 3`. A wrong number silently gives the wrong page.
- The PNG is cropped to the drawing, not to the page: a 1720x968 page gave a 1665x946 PNG.
- On Linux without a display the app runs under xvfb; the host's `drawio` is a wrapper: `exec xvfb-run -a /opt/drawio/drawio --no-sandbox "$@"`.
- draw.io renders with the fonts installed on the machine. On that host `fc-match "IBM Plex Mono"` gave Noto Sans, so Mono labels render in a substitute font whose widths differ from what `text-wrap` measures. The skill already vendors the TTFs in `assets/fonts/`.
- On another host, where TLS connections to fonts.googleapis.com failed, the export of a file with `fontSource` cells hung (UnknownVizError, the process never exited); removing `fontSource` did not help, the same export with the network off worked. `timeout 180` turns the hang into an error.

## Scope

1. `check_layout.py` gets `--page N` (1-based, default 1, the same number as draw.io's `-p`): `text-padding` runs against page N of the file, and its findings carry page N's name. N below 1 or past the last page exits 2 with `error: <file>: page N: the file has M pages`. `--page` without `--png` exits 2 (argparse error). The rules that need no render still run over every page, as now.
2. SKILL.md, section Validation, gets a Render subsection:
   - the export command per page: `timeout 180 drawio -x -f png -p N -o <file.png> <file.drawio>`, with N 1-based and the same N passed to `--page`;
   - the out-of-range pitfall: draw.io writes the last page and exits 0;
   - headless Linux: draw.io under `xvfb-run -a` with `--no-sandbox`;
   - fonts: install the TTFs from `assets/fonts/` (Linux: copy them to `~/.local/share/fonts/` and run `fc-cache -f`; macOS: `~/Library/Fonts/`), check with `fc-match "IBM Plex Sans"` and `fc-match "IBM Plex Mono"`;
   - the hang: run under `timeout`; when it times out without a PNG, export with the network off;
   - what to look at in each PNG that the checker does not check: labels lying on frames or arrows, step circles over arrowheads, frame colours against the legend, a slide page that fills the 16:9 frame.
   The line "Look at the rendered diagram as well when you can" becomes a pointer to Render.
3. The module docstring, the `--png` help, the `text-padding` row of the Validation table and the "Layout check" section of `references/style-studio.md` say "an export of page N (`--page`, default 1)" instead of "the first page".
4. Tests with no draw.io CLI (it is not in the devcontainer): a synthetic two-page `.drawio` and a PNG of page 2 drawn with Pillow, with a text-padding fault.
5. `plugins/architect/.claude-plugin/plugin.json`: minor version bump (a new checker option).

This repo is public: generic rules only, no project or company names.

## Files

- `plugins/architect/skills/arch-drawio/scripts/check_layout.py` (exists)
- `plugins/architect/skills/arch-drawio/tests/test_check_layout.py` (exists)
- `plugins/architect/skills/arch-drawio/SKILL.md` (exists)
- `plugins/architect/skills/arch-drawio/references/style-studio.md` (exists)
- `plugins/architect/.claude-plugin/plugin.json` (exists)
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 check_layout.py --png <png> --page N runs text-padding against page N (1-based, default 1) and prints its findings under page N's name; a test with a synthetic two-page .drawio and a Pillow PNG of page 2 shows it
- [x] #2 --page below 1 or past the last page exits 2 with a message naming the page count, and --page without --png exits 2; tests cover both
- [x] #3 SKILL.md Validation has a Render subsection with the command 'timeout 180 drawio -x -f png -p N -o <file.png> <file.drawio>', the 1-based page number matching --page, and the pitfall that a page past the last exits 0 and writes the last page
- [x] #4 The Render subsection covers headless Linux (xvfb-run -a with --no-sandbox), installing the fonts from assets/fonts/ with an fc-match check for IBM Plex Sans and IBM Plex Mono, and running under timeout with the network-off fallback when the export hangs
- [x] #5 The Render subsection lists what to look at in each PNG that the checker does not check, and the line 'Look at the rendered diagram as well when you can' is replaced by a pointer to Render
- [x] #6 The module docstring, the --png help, the text-padding row of the Validation table and the Layout check section of references/style-studio.md no longer say the PNG must be of the first page
- [x] #7 plugins/architect/.claude-plugin/plugin.json gets a minor bump; uv run ruff check . and uv run pytest pass apart from the known test_decision_tree_helper failure, with no test needing the draw.io CLI
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: interactive on WSL (Ralph devcontainer build failed twice on the CPython download). check_layout.py: add --page N (1-based, default 1), validate range (exit 2 with page count), --page without --png is an argparse error, text-padding runs on pages[N-1]; docstring and --png help. Tests: synthetic two-page file + Pillow PNG of page 2. SKILL.md Validation: Render subsection (command, 1-based page, out-of-range pitfall, xvfb, fonts with fc-match, timeout and network-off fallback, what to look at); replace 'Look at the rendered diagram' line; table row. style-studio.md Layout check wording. plugin.json minor bump.

Checks: uv run ruff check . passes; arch-drawio tests 72 passed (8 new for --page). Full pytest with the known deselect: 908 passed, 1 failed — test_zpc_register.py::test_without_the_extra_env_only_the_default_folder_is_listed fails only because this host sets ZPC_ZMX_EXTRA (the test does not clear it); with env -u ZPC_ZMX_EXTRA the file passes 71/71. Unrelated to this task.
Verified on a Linux host with draw.io: --page 2 and --page 3 with real exports of a three-page file report text-padding under the named page only; a PNG of page 2 checked as page 3 gives 32 false text-padding findings (why the docs say to pass the same N to -p and --page); --page 9 exits 2 where drawio -p 9 exits 0 and writes the last page. fc-scan confirms the vendored TTFs carry the family names IBM Plex Sans and IBM Plex Mono used in the fc-match check.
Follow-up: test_zpc_register.py::test_without_the_extra_env_only_the_default_folder_is_listed should monkeypatch.delenv("ZPC_ZMX_EXTRA", raising=False), so it does not fail on a host that sets it.

Commit: `67202d3` - task-93: add a --page option to the layout checker and a render step to arch-drawio

Review 1: APPROVED 5dd5bf799374866ae4624cf7306ef762234ff52a (0 blocking, 1 minor: the Render step named no macOS location of the draw.io binary and of timeout). Fixed after the review with a macOS bullet in SKILL.md Render; re-review follows.
Follow-up (from review, pre-existing on master): _png_area matches a PNG to the drawing by aspect ratio within 3% (ASPECT_TOLERANCE), but draw.io adds about 2px on each side of an export (a 460x60 drawing became 464x64), so a thin, wide drawing is rejected as fitting neither the page nor the drawing and the run exits 2; allow for the export margin in the ratio check.

Commit: `cd93849` - task-93: say where the draw.io CLI and timeout live on macOS

Review: APPROVED 53e818f72655195e0c8b02fd7816c6b6dc0e375d

Done: check_layout.py --page N (1-based, default 1, range-checked, needs --png) picks the page the PNG shows for text-padding; SKILL.md Validation has a Render subsection (export command under timeout, 1-based page and the silent last-page pitfall, cropping, xvfb on Linux, the macOS binary and gtimeout, fonts from assets/fonts with an fc-match check, the TLS hang and network-off fallback, what to look at in each PNG); style-studio.md Layout check and README updated; architect 1.5.0. Implemented interactively on WSL because the devcontainer build failed twice downloading CPython.
<!-- SECTION:NOTES:END -->
