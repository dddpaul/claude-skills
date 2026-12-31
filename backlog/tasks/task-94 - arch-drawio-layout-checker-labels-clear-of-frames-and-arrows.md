---
id: TASK-94
title: 'arch-drawio layout checker: labels clear of frames and arrows'
status: To Do
assignee:
  - '@wsl'
created_date: '2026-12-31T14:19:00Z'
updated_date: '2026-12-31T16:01:00Z'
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
- [ ] #1 label-overlap reports an edge label (the edge's value or an edgeLabel child) whose estimated box a frame side of a box, zone or group runs through; tests show it firing on a label over a zone border and silent when the label sits inside the zone
- [ ] #2 label-overlap reports an edge label that a segment of another edge runs through, and a free text cell that straddles a frame; tests show each firing on a bad case and silent on a good one
- [ ] #3 The label position follows the edge geometry (relative x along the route, y across it, the offset point); a test moves a label off a frame with an offset point and the finding disappears
- [ ] #4 checkIgnore=1 on the edge or on the text cell skips it; a test shows it
- [ ] #5 uv run check_layout.py exits 0 on studio-example.drawio, studio-kafka-example.drawio and studio-bpmn-example.drawio
- [ ] #6 The module docstring, the Validation table in SKILL.md (with the usual fix) and the Layout check section of references/style-studio.md name label-overlap
- [ ] #7 plugins/architect/.claude-plugin/plugin.json gets a minor bump; uv run ruff check . and uv run pytest pass apart from the known test_decision_tree_helper failure, with no test needing the draw.io CLI
<!-- AC:END -->
