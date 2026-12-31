---
id: TASK-89
title: 'Studio preset: legend meanings, arrow step numbers and small layout rules'
status: Done
assignee:
  - '@mac'
created_date: '2026-12-31T11:59:08Z'
updated_date: '2026-12-31T12:30:00Z'
labels: []
dependencies: []
priority: medium
ordinal: 89000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

A user reviewed seven diagrams drawn in the arch-drawio studio preset in another project, over several rounds. Several rules they needed are missing from the preset. Readers asked what the role colours mean ("what do 'checks access' and 'holds a secret' mean, why are they marked?"). A role frame was put on some boxes of a role but not on others that did the same job, so the legend was wrong. Step order on arrows had no notation, and the first step numbers covered arrowheads ("numbers on arrows must not cover the arrows").

## Scope

In `plugins/architect/skills/arch-drawio/references/style-studio.md`:

1. **Legend.** A diagram that uses role colours carries a legend. Each colour in it has a phrase saying what it means for the reader, not just its name, e.g. "checks access: lets in or refuses", "holds a secret: password or key, not for the browser". Rule: when a role has a frame colour, every box with that role gets the frame; otherwise the legend is wrong.
2. **Step numbers on arrows.** A circle in the arrow's colour with a white digit, about 20x20:
   ```text
   ellipse;aspect=fixed;html=1;fillColor=<edge colour>;strokeColor=none;fontColor=#ffffff;fontSize=11;fontStyle=1;fontFamily=IBM Plex Sans;align=center;verticalAlign=middle;
   ```
   It sits on a straight segment of the arrow, never on its end. The segment must be long enough that the circle keeps at least 12 px clear of the arrowhead. The same circle marks the step in a text legend inside a box.
3. **16:9 page.** For a diagram meant for a slide: `pageWidth="1720" pageHeight="968"`; the exported PNG's aspect ratio is between 1.7 and 1.8.
4. **Two-line label below a horizontal run.** The preset describes only a label above the line. Below: the label cell's offset is (0, 36).
5. **Alternative path.** A dashed line in the main path's colour with `dashPattern=8 4` marks an alternative path (e.g. a direct entry that bypasses a gateway). The async dash `4 3` keeps meaning "asynchronous" only; the dashes table lists both.
6. **Uniform elements.** Elements of one kind look alike: one naming pattern (all pods named like `portal-ui`) and the same set of facts on each (e.g. a replica count on every pod, the gateway's included).

In `plugins/architect/skills/arch-drawio/SKILL.md`, "Checklist Before Output" gains the studio checks: the legend matches the frames; step circles sit on segments clear of arrowheads; elements of one kind share naming and facts.

`plugins/architect/skills/arch-drawio/assets/studio-example.drawio` shows a legend with meaning phrases and at least one step circle in the new style.

Out of scope:
- Role colour values (secret vs deny, gate brightness, fills, arrow colours by path): a separate task.
- Padding grid and text alignment inside boxes: a separate task.
- A checker script: a separate task.

## Files

- `plugins/architect/skills/arch-drawio/references/style-studio.md` (exists)
- `plugins/architect/skills/arch-drawio/SKILL.md` (exists)
- `plugins/architect/skills/arch-drawio/assets/studio-example.drawio` (exists)
- `plugins/architect/.claude-plugin/plugin.json` (exists): patch version bump

This repo is public: generic style rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 references/style-studio.md has a Legend section: each role colour gets a phrase saying what it means, and a role frame goes on every box with that role
- [x] #2 references/style-studio.md has a Step numbers section with the circle style (fillColor = edge colour, strokeColor=none, fontColor=#ffffff, fontSize=11) and the rule that the circle sits on a segment at least 12 px clear of the arrowhead
- [x] #3 references/style-studio.md states the 16:9 slide page (pageWidth 1720, pageHeight 968, PNG aspect 1.7-1.8) and the two-line label below a horizontal run at offset (0, 36)
- [x] #4 The dashes table in references/style-studio.md lists the alternative path (main path colour, dashPattern=8 4) next to async (4 3), which stays asynchronous only
- [x] #5 SKILL.md Checklist Before Output gains three studio checks: the legend matches the frames, step circles sit clear of arrowheads, and elements of one kind share naming and facts
- [x] #6 assets/studio-example.drawio contains a legend with meaning phrases and at least one step circle with strokeColor=none and fontColor=#ffffff, and still opens as valid XML (python -c 'import xml.etree.ElementTree as E; E.parse(...)')
- [x] #7 plugins/architect/.claude-plugin/plugin.json version is bumped by a patch; uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: (1) style-studio.md: add Legend, Step numbers, Slide page and Uniform elements rules, two-line label below a run, alternative-path dash next to async; (2) SKILL.md: three studio checks in Checklist Before Output; (3) studio-example.drawio: legend box with meaning phrases and step circles on the arrows; (4) architect plugin patch bump; (5) check geometry by script and, if a renderer is available, by a render.

Verified: studio-example.drawio rendered to PNG with draw.io 32.7.4 (legend, circles and labels clear of borders and arrowheads); the (0, 36) two-line label and both dashes checked in a separate probe render. The arrowhead measures about 13px, hence the 60px minimum segment.
Follow-up: studio-kafka-example.drawio and studio-bpmn-example.drawio use role colours but carry no legend yet; TASK-89 lists only studio-example.drawio.
Follow-up: arch-pptx's style-studio-pptx.md does not have the alternative-path dash, step circles or legend rules.

Commit: `b7a0d85` - task-89: add legend, step number, slide page, uniform element and alternative path rules to the studio preset; architect plugin 1.1.1

Review: APPROVED b7a0d85f61c7084c01c60615957fc2a45842503b
Final gates: ruff passes; pytest 789 passed, 1 failed (known test_decision_tree_helper).
Follow-up: test_zpc_register.py::test_the_log_says_why_the_footer_check_set_no_label failed once in four full runs; it waits for the log file to exist and then reads it at once, so it can read before the line is written.
Follow-up: the Legend section could say that zone strokes are not role frames (green also frames the INTERNAL MODEL zone in studio-example.drawio, where the legend shows green only as an arrow).
<!-- SECTION:NOTES:END -->
