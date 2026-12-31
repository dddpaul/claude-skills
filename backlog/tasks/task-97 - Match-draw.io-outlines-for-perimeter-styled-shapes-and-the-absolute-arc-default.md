---
id: TASK-97
title: >-
  Match draw.io outlines for perimeter-styled shapes and the absolute arc
  default
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T17:08:00Z'
updated_date: '2026-12-31T21:08:00Z'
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
- [ ] #1 A test: a label in a bounding-box corner of an 80x80 shape=mxgraph.bpmn.event;perimeter=ellipsePerimeter cell gets no label-overlap finding, and a label across its outline gets one
- [ ] #2 A test: the same two cases for an 80x80 shape=mxgraph.bpmn.gateway2;perimeter=rhombusPerimeter cell
- [ ] #3 A test: _corner_radius of rounded=1;absoluteArcSize=1 without arcSize is 10 on a 200x100 box, 15 with arcSize=30, and the relative default stays 15 percent of the shorter side
- [ ] #4 The check_layout.py docstring and the label-overlap note in SKILL.md name the perimeter keys
- [ ] #5 The three example assets in plugins/architect/skills/arch-drawio/assets still exit 0 under check_layout.py
- [ ] #6 The architect plugin version gets a patch bump
- [ ] #7 uv run ruff check . and uv run pytest pass
<!-- AC:END -->
