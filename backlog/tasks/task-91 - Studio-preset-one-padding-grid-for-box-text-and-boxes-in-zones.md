---
id: TASK-91
title: 'Studio preset: one padding grid for box text and boxes in zones'
status: To Do
assignee:
  - '@mac'
created_date: '2026-12-31T11:59:22Z'
updated_date: '2026-12-31T12:59:47Z'
labels: []
dependencies:
  - TASK-90
priority: medium
ordinal: 91000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

A user reviewing seven studio diagrams in another project said: "inside the boxes there is often no alignment, the paddings differ." The preset middle-aligns box text, so in a row of boxes with different amounts of text the titles sit at different heights. Offsets of boxes inside zones were picked per diagram. One padding grid fixed it. Keeping every coordinate on the 10 px grid got in the way: a 15 px inset and an arrow corridor exactly midway between two columns are off it.

## Scope

In `plugins/architect/skills/arch-drawio/references/style-studio.md`:

1. **Box text** starts 16 px from the left and 12 px from the top of every box and zone, and is top-aligned: box styles use `verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12` instead of `verticalAlign=middle`. Titles in a row then sit on one line.
2. **Boxes in zones**: a box sits 15 px inside its zone's left and right sides and 35 px below the zone's top, under the zone label.
3. **Technology line** (e.g. "Java 21 · Spring") is set apart from the title and body text by a 6 px gap: wrap it as `<div style="margin-top:6px">...</div>` in the value.
4. **Grid exception for studio**: the 10 px grid still holds for box sizes, zone positions and waypoints, but the 15 px and 35 px offsets above and the centre line of an arrow corridor between two columns may be off it. Say so where the preset says "All grid, spacing and routing rules from SKILL.md still apply", and add the exception to rule 1 in `plugins/architect/skills/arch-drawio/SKILL.md` ("Always use 10px grid alignment").

Mirror in arch-pptx, which renders the same preset:
- `plugins/architect/skills/arch-pptx/references/style-studio-pptx.md` (box text, the grid row, zone insets) and `plugins/architect/skills/arch-pptx/scripts/studio_pptx.py` (box text frames anchored top with a 12 px top inset; 15/35 px box offsets in zones); update `tests/test_studio_pptx.py` and regenerate `assets/studio-pptx-example.pptx` and `.png`.

Re-lay the three example drawings `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio` and `studio-bpmn-example.drawio` on the grid.

Add a pytest that parses the three example drawings and asserts: every box (a vertex with a value that is neither a zone, a text cell, an edge label nor a step circle) has `verticalAlign=top`, `spacingLeft=16` and `spacingTop=12`; every box whose parent is a zone is at least 15 px from the zone's left and right sides and at least 35 px below its top.

Out of scope: a general checker script for arrows and text (a separate task); colour values.

## Files

- `plugins/architect/skills/arch-drawio/references/style-studio.md`, `plugins/architect/skills/arch-drawio/SKILL.md` (exist)
- `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio`, `studio-bpmn-example.drawio` (exist)
- `plugins/architect/skills/arch-pptx/references/style-studio-pptx.md`, `scripts/studio_pptx.py`, `tests/test_studio_pptx.py`, `assets/studio-pptx-example.pptx`, `assets/studio-pptx-example.png` (exist)
- the example-grid test (to-create), in `plugins/architect/skills/arch-drawio/tests/`
- `plugins/architect/.claude-plugin/plugin.json` (exists): minor version bump

This repo is public: generic style rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 references/style-studio.md box styles use verticalAlign=top;spacingLeft=16;spacingTop=12 and no studio box style keeps verticalAlign=middle
- [ ] #2 references/style-studio.md states the 15 px side and 35 px top offsets for boxes in zones and the 6 px gap before a technology line
- [ ] #3 SKILL.md rule 1 and style-studio.md state the studio grid exception (15/35 px offsets and arrow corridor centres may be off the 10 px grid)
- [ ] #4 arch-pptx style-studio-pptx.md and studio_pptx.py anchor box text at the top with a 12 px top inset and use the 15/35 px offsets; uv run pytest plugins/architect/skills/arch-pptx passes; the example PPTX and PNG are regenerated
- [ ] #5 A pytest parses the three example .drawio assets and passes: every box is top-aligned with spacingLeft=16 and spacingTop=12, and every box in a zone is at least 15 px from its sides and 35 px below its top
- [ ] #6 plugins/architect/.claude-plugin/plugin.json version gets a minor bump; uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper failure
<!-- AC:END -->
