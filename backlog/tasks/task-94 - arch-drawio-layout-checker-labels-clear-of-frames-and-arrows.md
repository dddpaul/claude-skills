---
id: TASK-94
title: 'arch-drawio layout checker: labels clear of frames and arrows'
status: Done
assignee:
  - '@wsl'
created_date: '2026-12-31T14:19:00Z'
updated_date: '2026-12-31T16:36:00Z'
labels: []
dependencies:
  - TASK-93
priority: medium
ordinal: 94000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

In a review of seven studio pages (another project) the fault the reviewer flagged most often after the scripted checks was a label lying on a line: an edge label on a zone or box frame, an edge label across another arrow, or a free text cell used as a label that straddles a frame. Two review rounds asked to "drop edge labels that cross frames" and to "keep the label off the cluster and container frames". `check_layout.py` counts edge labels as frameless and checks no label position, so these faults reach the PNG.

## Scope

A new rule `label-overlap` in `plugins/architect/skills/arch-drawio/scripts/check_layout.py`:

- **Labels it reads.** The value of an edge, each `edgeLabel` child of an edge, and each free text cell (style `text`) that is not inside an edge.
- **Where an edge label sits.** Follow draw.io's relative edge geometry: `x` from -1 (source end) through 0 (middle of the path) to 1 (target end) along the edge's route, `y` px across the route, then the `offset` point. The label's size comes from the text measuring the checker already has (font, size, html lines); its alignment from `align`, `verticalAlign`, `labelPosition`, `verticalLabelPosition` and the `spacing*` keys, with draw.io's defaults (centred on the anchor). Say in the docstring that the place is an estimate.
- **What it reports.**
  - A label box that a frame side of a framed vertex (box, zone, group) runs through, by more than 1 px.
  - A label box that a segment of another edge runs through. The label's own edge does not count.
  - A free text cell straddling a frame: part inside the vertex, part outside.
- **Exceptions.** `checkIgnore=1` on the edge or the text cell skips it.
- **Docs.** The module docstring, the Validation table in SKILL.md (usual fix: move the label with an `offset` point or a free text cell on the grid, or shorten it) and the "Layout check" section of `references/style-studio.md` name the rule.
- **Examples.** The three example assets pass: fix what the rule reports in them.
- **Version.** `plugins/architect/.claude-plugin/plugin.json` gets a minor bump.

The draw.io CLI is not in the devcontainer, so no test may need it. This repo is public: generic rules only, no project or company names.

## Files

- `plugins/architect/skills/arch-drawio/scripts/check_layout.py` (exists)
- `plugins/architect/skills/arch-drawio/tests/test_check_layout.py` (exists)
- `plugins/architect/skills/arch-drawio/SKILL.md` (exists)
- `plugins/architect/skills/arch-drawio/references/style-studio.md` (exists)
- `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio`, `studio-bpmn-example.drawio` (exist)
- `plugins/architect/.claude-plugin/plugin.json` (exists)
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 label-overlap reports an edge label (the edge's value or an edgeLabel child) whose estimated box a frame side of a box, zone or group runs through; tests show it firing on a label over a zone border and silent when the label sits inside the zone
- [x] #2 label-overlap reports an edge label that a segment of another edge runs through, and a free text cell that straddles a frame; tests show each firing on a bad case and silent on a good one
- [x] #3 The label position follows the edge geometry (relative x along the route, y across it, the offset point); a test moves a label off a frame with an offset point and the finding disappears
- [x] #4 checkIgnore=1 on the edge or on the text cell skips it; a test shows it
- [x] #5 uv run check_layout.py exits 0 on studio-example.drawio, studio-kafka-example.drawio and studio-bpmn-example.drawio
- [x] #6 The module docstring, the Validation table in SKILL.md (with the usual fix) and the Layout check section of references/style-studio.md name label-overlap
- [x] #7 plugins/architect/.claude-plugin/plugin.json gets a minor bump; uv run ruff check . and uv run pytest pass apart from the known test_decision_tree_helper failure, with no test needing the draw.io CLI
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: interactive on WSL, like TASK-93. New section 'labels' in check_layout.py: _anchor_on follows mxGraphView.getPoint (x along the route from -1 to 1, y across the segment, then the offset point); _text_extent sizes the label with the existing text measuring and places it by align/verticalAlign and spacing as mxText does (edge labels default to centre/middle and fontSize 11, draw.io's edge default; free text cells to left/top); _label_place covers an edge's value, an edgeLabel child and a free text cell; check_labels reports a frame side of a framed vertex or a segment of another edge crossing the label box by more than 1px (the existing _crosses). Ignored cells are skipped as labels and as obstacles. labelPosition/verticalLabelPosition were left out: draw.io applies them to vertex labels, not to labels on edges.

Checks: uv run ruff check . passes, ruff format clean, no line over 88; arch-drawio + architect tests 184 passed (14 new); full suite with the known deselect and env -u ZPC_ZMX_EXTRA: 922 passed. The three example assets exit 0 without changes.
Real-world check (local, not committed): on seven reviewed studio pages from another project the rule reported two labels; rendered with the draw.io CLI, both showed a cluster frame line running through the label text, and the estimated label boxes matched the rendered labels. No other label on those pages was reported.

Commit: `16b6e61` - task-94: report labels that a frame or another arrow runs through

Review 1: CHANGES REQUESTED at 3ec8e113bb7b11e8ed12ba4cba8f134b9fd5c120 (4 blocking). Fixes:
B1 — an edgeLabel cell without align keys now defaults to left/top: draw.io's stylesheet has <add as="edgeLabel" extend="text"> and text sets align=left, verticalAlign=top (checked in /opt/drawio/resources/app.asar). Correction to the plan note: only an edge's own value defaults to centre/middle. test_edge_label_cell now covers draw.io's centred edgeLabel style and the bare default (silent at the anchor, firing when moved onto the frame).
B2 — frames are the drawn outline (_outline): ellipse (32-point polygon), rhombus, rounded rectangle with draw.io's corner radius (_corner_radius, now shared with the text-padding mask), rotation applied; other shapes stay their rectangle. Tests: a label in a bounding-box corner clears a diamond, a circle, a pill's round end and a turned square, and crosses a plain rectangle, a diamond side and a pill's straight side.
B3 — a free text cell's frame moves one width/height with labelPosition/verticalLabelPosition (mxGraphView.updateVertexLabelOffset); tested.
B4 — style-studio.md Layout check names label-overlap.
From the review notes: edges that start or end at a free text cell and edges with strokeColor=none no longer count as obstacles; a label on a trunk shared with another edge still reports that edge (left as is: the label is ambiguous there).
Checks after the fixes: ruff clean, format clean, no line over 88; architect tests 198 passed; full suite with the known deselect and env -u ZPC_ZMX_EXTRA: 936 passed; examples exit 0; the reviewer's ellipse and gateway fixtures are now clean, and the remaining 'done' finding in its fixtures is real (the render shows the circle outline broken under the label's background).

Commit: `31529d9` - task-94: check labels against drawn outlines, edgeLabel defaults and label positions

Review 2: APPROVED 9bc0883ddf2a1ecb8449cfdb7226a73ee9474fbf (0 blocking, 1 minor: the verticalLabelPosition=top case of test_free_text_label_position was silent with or without the shift). Fixed after the review: the test now has a note just under the zone's top side that fires only with verticalLabelPosition=top; architect tests 199 passed. Re-review follows.
Follow-up (from review): shapes drawn round or diamond only through perimeter=ellipsePerimeter or rhombusPerimeter (draw.io's BPMN palette events and gateways, mxgraph.flowchart.decision) still count as rectangles in label-overlap; reading the perimeter key in _outline would cover them.
Follow-up (from review, pre-existing): with absoluteArcSize=1 and no arcSize draw.io uses LINE_ARCSIZE=20, _corner_radius uses ARC_PERCENT=15 (under 1px).

Commit: `4ab07ba` - task-94: test the vertical label position shift

Review: APPROVED 0c8fb7eb204aa8e9bb7db3e7866cd8222dc3751d

Done: check_layout.py rule label-overlap reports the outline of a shape (ellipse, rhombus, rounded or rotated rectangle drawn as such, other shapes as their rectangle) or another arrow running through a label: an edge's value, an edgeLabel cell (left/top by default, as draw.io's stylesheet has it) or a free text cell (moved by labelPosition/verticalLabelPosition). Edge labels are placed as mxGraphView.getPoint does; checkIgnore=1 skips a label and an obstacle; edges at a text cell and invisible edges are not obstacles. Docs (docstring, SKILL.md Validation table and note, style-studio.md Layout check, README) updated; architect 1.6.0. Implemented interactively on WSL; three review rounds.
<!-- SECTION:NOTES:END -->
