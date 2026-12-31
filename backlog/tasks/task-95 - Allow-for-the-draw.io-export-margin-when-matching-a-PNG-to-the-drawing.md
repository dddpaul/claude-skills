---
id: TASK-95
title: Allow for the draw.io export margin when matching a PNG to the drawing
status: Done
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T18:29:00Z'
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

Review 1: CHANGES REQUESTED at d1602d3b8d828b84ef883d02e815a47875eeddfb (B1 blocking, M1-M3 minor). Fixes:
B1 — a drawing whose bounds are the page up to the margin no longer competes with the page box: the page candidate is added only when some side of the drawing lies more than the margin away from the page's (_sides_apart). The equality short-cut it replaces could not hold once the drawing grows. New test test_png_of_a_drawing_that_fills_its_page (804x404 and 1605x805 of an 800x400 page-filling drawing) fails on d1602d3 with 'cannot tell ... export it at 2x' and passes now; the reviewer's real exports full-2 and full10-2 exit 0 (were 2).
M1 — the margin cap counts only stroked cells and edges on the drawing's bounds (_edge_stroke); an inner strokeWidth=10 box no longer widens it (new case in test_png_beyond_the_export_margin).
M2 — the slack is in pixels and converted at the scale the PNG implies (EXPORT_SLACK = 3 px, cap = edge stroke/2 + 3 * drawing width / PNG width): the 0.5x export 234x34 of the 460x60 box now matches with its true margin of 4 (new case). A square PNG still gets no margin (documented in _export_margin).
M3 — hit counts renamed drawing_hits/page_hits.
Checks: architect 210 passed; full suite (env -u ZPC_ZMX_EXTRA, known deselect) 948 passed; ruff check/format clean, no line over 88; examples exit 0; text-padding findings on three real 1x exports of a large diagram identical to master; WSL CLI exports thin/fat at 1x and 2x exit 0. Real exports in the reviewer's set compared master/d1602d3/new: no case got worse than d1602d3; same-1 and same-0.5 (a 600x300 drawing on an 800x400 page at 1x/0.5x) stay 'cannot tell, export it at 2x' as in d1602d3 (master gave false 1.0px findings there).
Follow-up: SKILL.md's Render example exports at 1x (no -s), but at 1x text-padding reads the antialiased frame as text (false '1.0px from the left' findings on plain boxes in 1x exports, also on master) and the checker's own error asks for 2x; the example should export with -s 2 for the checker.

Commit: `c21639d` - task-95: count only edge strokes, scale the slack and treat a page-filling drawing as the drawing

Review: APPROVED 475c7d622da1e16354482bcef599a1da7d7a31ba

Done: _png_area grows the drawing by draw.io's export margin, solved from the PNG's proportions and capped at half the widest stroke on the drawing's bounds plus 3 px at the PNG's scale; the grown box is also the area pixels map through. A drawing that is its page up to the margin counts as the drawing. Thin, wide drawings now match their default exports at 0.5x-6x (reviewer measured); page-filling drawings at 2x no longer stop with 'cannot tell'. architect 1.6.1. Two review rounds.
Follow-up (from review): margins are solved as one symmetric g; a thick stroke on one side only (strokeWidth=6 on the left bound) gives true margins of about 3 on x and 2 on y, solved as 1.85, so the mapping is off by about a pixel there.
<!-- SECTION:NOTES:END -->
