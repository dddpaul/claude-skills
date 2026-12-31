---
id: TASK-92
title: 'arch-drawio: layout checker script for .drawio files'
status: Done
assignee:
  - '@mac'
created_date: '2026-12-31T11:59:31Z'
updated_date: '2026-12-31T13:55:50Z'
labels: []
dependencies:
  - TASK-91
priority: medium
ordinal: 92000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The arch-drawio checklist says "No arrow crosses through shapes", but nothing checks it. In seven studio diagrams a user reviewed in another project, an arrow running through a box was missed when the PNG was looked at and caught only by a reviewer. Four scripted checks, written there for one generator, caught such faults before rendering. The skill needs them as a general tool that reads any `.drawio` file.

## Scope

A script `plugins/architect/skills/arch-drawio/scripts/check_layout.py` with PEP 723 metadata (dependencies `fonttools`, `pillow`), run as `uv run plugins/architect/skills/arch-drawio/scripts/check_layout.py <file.drawio> [--png <file.png>]`. It prints one line per finding, `<page name>:<cell id>: <rule>: <detail>`, and exits 1 when there are findings, 0 when there are none, 2 on a read or parse error. It resolves absolute coordinates through parent cells and turns each edge into orthogonal segments from its source and target anchor points (`exitX/exitY/entryX/entryY`, else the shape centre side) and its waypoints.

Rules:
1. `along-frame`: an edge segment closer than 12 px to a parallel side of a box it runs beside (overlapping in extent); an edge end closer than 12 px to a box corner; a segment shorter than 12 px.
2. `through-box`: a segment crosses the interior of a vertex that is not the edge's source, its target, or an ancestor of both. A cell whose style has `checkIgnore=1` is skipped (for deliberate places such as step circles on an arrow).
3. `text-wrap`: for each box with a value, the lines its text takes at the cell's font size and width (minus `spacingLeft`/`spacingRight`), from IBM Plex advance widths read with fontTools. Report a title that wraps, and text taller than the box minus its top inset.
4. `text-padding` (only with `--png`): map each box to the PNG by the page bounds and the PNG size, and measure the gap from the box's frame to the first text pixel. Report a left gap under 12 px or a top gap under 8 px.

Fonts: vendor IBM Plex Sans (Regular, SemiBold) and IBM Plex Mono (Regular) TTF files with the SIL Open Font License text as `OFL.txt` under `plugins/architect/skills/arch-drawio/assets/fonts/` (the OFL allows redistribution with the license). Take them from IBM's official IBM/plex releases.

`plugins/architect/skills/arch-pptx/scripts/studio_pptx.py` has a `qa()` that checks PPTX geometry; reuse its rules and thresholds where they fit.

In `plugins/architect/skills/arch-drawio/SKILL.md`, the checklist item "No arrow crosses through shapes" and the Validation step name the script and say to run it before output; `references/style-studio.md` points to it as well.

The draw.io CLI is not in the devcontainer, so no test may need it.

## Files

- `plugins/architect/skills/arch-drawio/scripts/check_layout.py` (to-create)
- `plugins/architect/skills/arch-drawio/assets/fonts/` with the TTFs and `OFL.txt` (to-create)
- `plugins/architect/skills/arch-drawio/tests/test_check_layout.py` (to-create)
- `plugins/architect/skills/arch-drawio/SKILL.md`, `references/style-studio.md` (exist)
- `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio`, `studio-bpmn-example.drawio` (exist): fix whatever the script reports in them
- `plugins/architect/skills/arch-pptx/scripts/studio_pptx.py` (exists): read-only reference for `qa()`
- `plugins/architect/.claude-plugin/plugin.json` (exists): minor version bump
- `README.md` (exists): mention the checker in the architect plugin's line

This repo is public: generic style rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 uv run plugins/architect/skills/arch-drawio/scripts/check_layout.py <file> prints '<page>:<cell id>: <rule>: <detail>' lines and exits 1 on findings, 0 when clean, 2 on a parse error
- [x] #2 Tests with synthetic .drawio fixtures show each of along-frame (near a parallel side, near a corner, short segment), through-box (with checkIgnore=1 honoured) and text-wrap firing on a bad case and silent on a good one
- [x] #3 A test with a synthetic PNG made by Pillow shows text-padding firing for a left gap under 12 px or a top gap under 8 px and silent otherwise
- [x] #4 IBM Plex Sans Regular and SemiBold and IBM Plex Mono Regular TTFs and OFL.txt are under assets/fonts/, and text-wrap reads them with fontTools
- [x] #5 The script exits 0 on the three example .drawio assets
- [x] #6 SKILL.md (checklist and Validation) and references/style-studio.md name the script and say to run it before output; README.md mentions it
- [x] #7 plugins/architect/.claude-plugin/plugin.json version gets a minor bump; uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper failure, with no test needing the draw.io CLI
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: (1) vendor Plex TTFs + OFL.txt from the IBM/plex releases; (2) scripts/check_layout.py: parse pages (plain, compressed, UserObject), absolute geometry, orthogonal edge routes, rules along-frame / through-box / text-wrap / text-padding; (3) tests with synthetic fixtures; (4) fix the three examples; (5) SKILL.md, style-studio.md, README, plugin.json 1.4.0.

Implemented scripts/check_layout.py with four rules. Decisions: an edge without edgeStyle keeps its straight segments, as draw.io draws it; through-box also spares any shape that lies around an end (zones often are not the parent), and an ancestor of either end, because a literal 'ancestor of both' would flag every cross-zone arrow; checkIgnore=1 skips both arrow rules; text-padding takes the page or the cropped drawing by the PNG's proportions, and measures the first page. Studio example: trusted arrow moved from 10px to 20px beside the repository zone, page 1000px wide, step circles carry checkIgnore=1. fonttools and pillow are explicit dev dependencies for the tests. Not verified: a real draw.io PNG export, the CLI is not in the devcontainer.
Follow-up: the 'Complete Example: Microservice Architecture' in arch-drawio SKILL.md fails the checker (gw-a and gw-c leave the gateway at its corners, b-db runs through the bus).

Commit: `05459fb` - task-92: add a layout checker for .drawio files

Commit: `e09d394` - task-92: read any text colour and place a PNG by its frames

Review: APPROVED e09d3948a0a6387fb6499fae47a8c1d9c9b076b0

After the first review: text colours in any CSS form, a PNG that fits both page and drawing is placed by its box frames, loops without waypoints are skipped with a stderr note. Final gates: ruff clean, 894 passed, 1 known failure (test_decision_tree_helper).
Follow-up: when the drawing fills the page to within a few px, --png exits 2 with 'cannot tell'; return the drawing there.
<!-- SECTION:NOTES:END -->
