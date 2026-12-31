---
id: TASK-93
title: >-
  arch-drawio: render step with the draw.io CLI and a page option for the PNG
  check
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T14:18:00Z'
updated_date: '2026-12-31T15:44:00Z'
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
- [ ] #1 check_layout.py --png <png> --page N runs text-padding against page N (1-based, default 1) and prints its findings under page N's name; a test with a synthetic two-page .drawio and a Pillow PNG of page 2 shows it
- [ ] #2 --page below 1 or past the last page exits 2 with a message naming the page count, and --page without --png exits 2; tests cover both
- [ ] #3 SKILL.md Validation has a Render subsection with the command 'timeout 180 drawio -x -f png -p N -o <file.png> <file.drawio>', the 1-based page number matching --page, and the pitfall that a page past the last exits 0 and writes the last page
- [ ] #4 The Render subsection covers headless Linux (xvfb-run -a with --no-sandbox), installing the fonts from assets/fonts/ with an fc-match check for IBM Plex Sans and IBM Plex Mono, and running under timeout with the network-off fallback when the export hangs
- [ ] #5 The Render subsection lists what to look at in each PNG that the checker does not check, and the line 'Look at the rendered diagram as well when you can' is replaced by a pointer to Render
- [ ] #6 The module docstring, the --png help, the text-padding row of the Validation table and the Layout check section of references/style-studio.md no longer say the PNG must be of the first page
- [ ] #7 plugins/architect/.claude-plugin/plugin.json gets a minor bump; uv run ruff check . and uv run pytest pass apart from the known test_decision_tree_helper failure, with no test needing the draw.io CLI
<!-- AC:END -->
