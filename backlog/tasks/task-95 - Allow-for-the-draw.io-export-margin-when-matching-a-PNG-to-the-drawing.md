---
id: TASK-95
title: Allow for the draw.io export margin when matching a PNG to the drawing
status: In Progress
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T17:58:00Z'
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
- [x] #1 A test matches PNGs of 464x64 and 925x125 px to the drawing of a 460x60 rectangle with strokeWidth=1
- [x] #2 A test matches PNGs of 306x206 and 610x410 px to the drawing of a 300x200 rectangle with strokeWidth=4
- [x] #3 A PNG whose proportions fit neither the page nor the drawing still fails with the fits-neither error
- [x] #4 The existing check_layout tests pass unchanged, including the page or drawing choice and the export-at-2x error
- [x] #5 The architect plugin version in plugins/architect/.claude-plugin/plugin.json gets a patch bump
- [x] #6 uv run ruff check . and uv run pytest pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: in _png_area, grow the drawing candidate by the export margin before the ratio check: solve (w+2g)/(h+2g) = PNG ratio for g, clamp it to [0, widest strokeWidth/2 + EXPORT_SLACK (2)], then compare ratios as before. The grown box is also the area the PNG maps to, so text-padding and _frame_hits place pixels without the margin's offset. Measured fits: 460x60 s1 -> g=2, s2 -> 1.25 (2.5px); 300x200 strokeWidth=4 s1 -> 3, s2 -> 2.5. Tests: _png_area on the four measured sizes, a margin beyond the cap still fails, text-padding through a 1x PNG with a 2px margin reports the right gap. Docstring of _png_area; architect patch bump.

Checks: 7 new tests (test_png_with_the_export_margin x4 on the measured draw.io sizes, test_png_beyond_the_export_margin x2, test_text_padding_through_the_export_margin); 5 of them fail on the old code. Real draw.io exports (WSL CLI) of a 460x60 strokeWidth=1 box and a 300x200 strokeWidth=4 box at -s 1 and -s 2 all exit 0 (the 1x thin one exited 2 before). text-padding findings on three real 1x exports of a large three-page diagram are identical before and after. Examples exit 0. ruff check and format clean; architect tests 206 passed; full suite (env -u ZPC_ZMX_EXTRA, known deselect) 944 passed. SKILL.md Render 'Cropping' bullet mentions the margin; architect 1.6.0 -> 1.6.1.

Commit: `132b87a` - task-95: allow for draw.io's export margin when matching a PNG to the drawing
<!-- SECTION:NOTES:END -->
