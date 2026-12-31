---
id: TASK-95
title: Allow for the draw.io export margin when matching a PNG to the drawing
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T17:52:00Z'
labels: []
dependencies: []
priority: medium
ordinal: 95000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
`check_layout.py --png` decides whether a PNG shows the whole page or the drawing alone by comparing aspect ratios within 3% (`ASPECT_TOLERANCE` in `_png_area`). A draw.io export of the drawing is not the drawing's bounds exactly: draw.io adds a few pixels around it for the outer stroke and antialiasing. On a thin, wide drawing that shifts the ratio past 3%, so the check exits 2 with "the PNG ... fits neither the page nor the drawing", although the PNG is a plain default export.

Measured with the draw.io CLI (`drawio -x -f png -s <scale>`), one rectangle on the page:

| Drawing | strokeWidth | 1x PNG | 2x PNG |
|---|---|---|---|
| 460x60 | 1 | 464x64 | 925x125 |
| 300x200 | 4 | 306x206 | 610x410 |

The 460x60 case at 1x is 7.67 vs 7.25, a 5.7% difference. The margin grows with the stroke width and the scale, by a few pixels.

Fix the match so that it allows for this margin: for example compare the PNG with the drawing grown by the outer shapes' half stroke width plus a small fixed pixel slack, at the scale the PNG implies. Keep the page/drawing disambiguation (`_frame_hits`, the "export it at 2x" error) working as it does now.

This repo is public: generic rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test matches PNGs of 464x64 and 925x125 px to the drawing of a 460x60 rectangle with strokeWidth=1
- [ ] #2 A test matches PNGs of 306x206 and 610x410 px to the drawing of a 300x200 rectangle with strokeWidth=4
- [ ] #3 A PNG whose proportions fit neither the page nor the drawing still fails with the fits-neither error
- [ ] #4 The existing check_layout tests pass unchanged, including the page or drawing choice and the export-at-2x error
- [ ] #5 The architect plugin version in plugins/architect/.claude-plugin/plugin.json gets a patch bump
- [ ] #6 uv run ruff check . and uv run pytest pass
<!-- AC:END -->
