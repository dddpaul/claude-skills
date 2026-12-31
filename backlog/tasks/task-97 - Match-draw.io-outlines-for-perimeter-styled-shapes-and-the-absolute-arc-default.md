---
id: TASK-97
title: >-
  Match draw.io outlines for perimeter-styled shapes and the absolute arc
  default
status: Done
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T21:37:00Z'
labels: []
dependencies: []
priority: low
ordinal: 97000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The `label-overlap` rule of `plugins/architect/skills/arch-drawio/scripts/check_layout.py` checks a label against the outline a shape draws (`_outline`): ellipses (`ellipse` in the style, `shape=ellipse`, `shape=doubleEllipse`) and rhombuses (`rhombus`, `shape=rhombus`) keep their shape, rounded rectangles their corners, every other shape counts as its rectangle. Two gaps:

1. Shapes that draw a circle or a diamond under another shape name are still rectangles, so a label in a corner of their bounding box is reported though no drawn line touches it. draw.io's palettes mark such shapes with a perimeter key, e.g. BPMN events (`shape=mxgraph.bpmn.event;perimeter=ellipsePerimeter;...`) and gateways (`shape=mxgraph.bpmn.gateway2;perimeter=rhombusPerimeter;...`). Read `perimeter=ellipsePerimeter` as an ellipse outline and `perimeter=rhombusPerimeter` as a diamond outline.

2. `_corner_radius` takes `arcSize` with a default of `ARC_PERCENT` (15). For `absoluteArcSize=1` draw.io's default is `LINE_ARCSIZE` = 20 (radius `min(w/2, h/2, arcSize/2)`, so 10px, not 7.5px); the relative case keeps 15%. `_corner_radius` is shared with the text-padding mask, so both rules get the right corner.

This repo is public: generic rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test: a label in a bounding-box corner of an 80x80 shape=mxgraph.bpmn.event;perimeter=ellipsePerimeter cell gets no label-overlap finding, and a label across its outline gets one
- [x] #2 A test: the same two cases for an 80x80 shape=mxgraph.bpmn.gateway2;perimeter=rhombusPerimeter cell
- [x] #3 A test: _corner_radius of rounded=1;absoluteArcSize=1 without arcSize is 10 on a 200x100 box, 15 with arcSize=30, and the relative default stays 15 percent of the shorter side
- [x] #4 The check_layout.py docstring and the label-overlap note in SKILL.md name the perimeter keys
- [x] #5 The three example assets in plugins/architect/skills/arch-drawio/assets still exit 0 under check_layout.py
- [x] #6 The architect plugin version gets a patch bump
- [x] #7 uv run ruff check . and uv run pytest pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: in _outline, read perimeter=ellipsePerimeter as an ellipse and perimeter=rhombusPerimeter as a diamond, next to the existing ellipse/rhombus keys and shape names. In _corner_radius, default arcSize to LINE_ARCSIZE (20) when absoluteArcSize=1 and keep ARC_PERCENT (15) for the relative case; the text-padding mask shares it. Tests: test_label_against_the_drawn_outline gets corner and crossing cases for an 80x80 BPMN event and gateway; a direct _corner_radius test for 200x100 boxes. Docstring and SKILL.md label-overlap note name the perimeter keys; architect patch bump.

Checks: test_label_against_the_drawn_outline gains corner and crossing cases for an 80x80 shape=mxgraph.bpmn.event;perimeter=ellipsePerimeter and shape=mxgraph.bpmn.gateway2;perimeter=rhombusPerimeter cell; test_corner_radius covers 200x100 boxes (absolute: 10 by default, 15 with arcSize=30, 50 clamped with arcSize=400; relative: 15 by default, 30 with arcSize=30; none without rounded). All 5 perimeter/absolute-default cases fail on the old code. draw.io render (-s 2) of the four BPMN cases: the corner labels clear the circle and the diamond, the crossing labels sit on their line, as the checker reports; a rounded=1;absoluteArcSize=1 box renders a corner radius of 20.5 px at 2x (10.2 units, so arcSize 20). Examples exit 0; label-overlap findings on the earlier real diagrams unchanged (3). ruff check/format clean; architect 220 passed; full suite (host env, known deselect) 958 passed. architect 1.6.1 -> 1.6.2.

Commit: `ffed51f` - task-97: draw perimeter-styled palette shapes and the absolute arc default as draw.io does

Review 1: CHANGES REQUESTED at 597fdef6a56351abcb43c853c09988ff5ebc2444 (1 blocking): perimeter=ellipsePerimeter alone turned draw.io's stock Tape Data (shape=tapeData;...;perimeter=ellipsePerimeter) into a bare ellipse, dropping its tail along the bottom to the right corner, so a label on the tail that master reports went unreported; mindmapBang's scallops also reach past its ellipse. Fix: _drawn_as picks the outline kind; ROUND_SHAPES adds tapeData, whose outline gets the tail segment (rotated with the rest); PAST_PERIMETER = (mindmapBang,) ignores the perimeter key, so it counts as its rectangle as on master. Tests: Tape Data corner label clears it, a label on the tail fires, a mindmapBang corner label fires; the last two fail on 597fdef. The reviewer's fixture: new code reports the gateway crossing and the tail, master reported the tail and a false BPMN event corner. Docs name Tape Data's tail. Checks: architect 223 passed, full suite 961 passed (host env, known deselect), ruff check/format clean, examples exit 0.

Commit: `c672551` - task-97: keep Tape Data's tail and skip shapes drawn past their perimeter

Review 2: CHANGES REQUESTED at 4b3d027affcef2134e167614315261039f03a06c (1 blocking): the tail was always placed at the bottom right, but Arrange > Flip (flipH/flipV) and Arrange > Turn (direction south/west/north, which also swaps w and h) move it in draw.io, so labels on those tails that master reports went unreported. Fix (the reviewer's conservative option): _drawn_as returns box for Tape Data with flipH=1, flipV=1 or a direction other than east (_flipped_or_turned), as master did; the tail is added only to the unflipped, unturned ellipse. Tests: a flipH Tape Data and a direction=south Tape Data, each with a label on draw.io's real tail (render checked, labels clear of the circle), fire; both fail on 4b3d027. The reviewer's flip3 fixture reports all five tail labels, as master. Docs say Tape Data counts as its rectangle when flipped or turned. Checks: architect 225 passed, full suite 963 passed, ruff check/format clean, examples exit 0.

Commit: `3c7dd5f` - task-97: count flipped or turned Tape Data as its rectangle

Review: APPROVED 9a7ac7fdbf473b6c64ec22490788f1bafcc60ba7

Done: label-overlap checks palette shapes by their perimeter key (perimeter=ellipsePerimeter as an ellipse, rhombusPerimeter as a diamond: BPMN events and gateways), Tape Data as an ellipse with its tail (its rectangle when flipped or turned), mindmapBang as its rectangle; _corner_radius defaults arcSize to 20 with absoluteArcSize=1 (draw.io's LINE_ARCSIZE), shared with the text-padding mask. architect 1.6.2. Three review rounds.
<!-- SECTION:NOTES:END -->
