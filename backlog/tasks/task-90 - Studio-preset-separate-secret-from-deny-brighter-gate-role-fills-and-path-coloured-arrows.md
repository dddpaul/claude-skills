---
id: TASK-90
title: >-
  Studio preset: separate secret from deny, brighter gate, role fills and
  path-coloured arrows
status: To Do
assignee:
  - '@mac'
created_date: '2026-12-31T11:59:15Z'
updated_date: '2026-12-31T12:33:05Z'
labels: []
dependencies:
  - TASK-89
priority: medium
ordinal: 90000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

In seven studio diagrams a user reviewed in another project, the frames of "checks access" (gate, `#a8681a`) and "holds a secret" (deny, `#b3362b`) were hard to tell apart, and so were the coloured arrows. The preset also uses one red for two meanings: a refused path and a box that holds a secret. The fix that worked there: a brighter gate, a colour of its own for secrets, a light fill on role frames, and arrows coloured by their place in the path rather than by the role of the boxes they join.

## Scope

Palette and kinds in `plugins/architect/skills/arch-drawio/references/style-studio.md`:

| Token | Stroke | Fill | Use |
|---|---|---|---|
| gate | `#d08700` (was `#a8681a`) | `#fff6e0` | boxes that check or transform what passes; masked edges; fence |
| secret (new) | `#6f4bb0` | `#f4effb` | boxes and stores that hold a secret (password, key) |
| deny | `#b3362b` | `#fbebe9` | refused paths and losses only; deny boxes |
| path (new) | `#1d63b8` | — | the main request path's arrows |
| side (new) | `#8a94a3` | — | secondary arrows (not fg, not a role colour) |

- Box kinds: secret boxes and secret stores move from deny to secret; gate, secret and deny boxes get their fill.
- Edge kinds: the main path is `path`, secondary arrows `side`, a refused path stays `deny`; `ok` and `gate` edges stay for trusted and masked paths.
- The step-number circle and the alternative-path dash (added by the previous studio task) use the edge's colour, so they follow.
- The intro and the SKILL.md summary sentence ("red for refused paths and secret holders, amber for gates ...") say the new meanings.

Mirror in arch-pptx, which renders the same preset as PPTX shapes and keeps its own copy of the palette:
- `plugins/architect/skills/arch-pptx/references/style-studio-pptx.md`: palette table, widths table, kinds.
- `plugins/architect/skills/arch-pptx/scripts/studio_pptx.py`: palette tokens, a secret box kind, fills.
- `plugins/architect/skills/arch-pptx/tests/test_studio_pptx.py`: updated for the new tokens.
- Regenerate `plugins/architect/skills/arch-pptx/assets/studio-pptx-example.pptx` and `.png` with the skill's sample script.

The three example drawings `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio` and `studio-bpmn-example.drawio` use the new values.

Add a test that keeps the colours apart: parse the palette table of both style references, assert they hold the same role values, and assert that every pair of role stroke colours (gate, secret, deny, ok, path, side) has a CIE76 ΔE (sRGB to CIELAB, D65) of at least 20. Compute it in plain Python; no new dependency.

Out of scope: padding grid and text alignment (a separate task); a checker script (a separate task).

## Files

- `plugins/architect/skills/arch-drawio/references/style-studio.md` (exists)
- `plugins/architect/skills/arch-drawio/SKILL.md` (exists)
- `plugins/architect/skills/arch-drawio/assets/studio-example.drawio`, `studio-kafka-example.drawio`, `studio-bpmn-example.drawio` (exist)
- `plugins/architect/skills/arch-pptx/references/style-studio-pptx.md`, `scripts/studio_pptx.py`, `tests/test_studio_pptx.py`, `assets/studio-pptx-example.pptx`, `assets/studio-pptx-example.png` (exist)
- `plugins/architect/skills/arch-pptx/SKILL.md` (exists): its description says "colour only for deny/gate/ok meaning"; make it "colour only for meaning"
- the ΔE test (to-create), next to the arch-pptx tests or in a new `plugins/architect/skills/arch-drawio/tests/`
- `plugins/architect/.claude-plugin/plugin.json` (exists): minor version bump

This repo is public: generic style rules only, no project or company names.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The palette in references/style-studio.md has gate #d08700 with fill #fff6e0, a new secret #6f4bb0 with fill #f4effb, deny #b3362b with fill #fbebe9 for refused paths only, path #1d63b8 and side #8a94a3, and no #a8681a remains under plugins/architect
- [ ] #2 Secret boxes and stores use the secret colour in style-studio.md and arch-pptx; gate, secret and deny boxes carry their fill
- [ ] #3 Edge kinds in style-studio.md: main path in path, secondary arrows in side, refused in deny; the SKILL.md summary sentence and arch-pptx SKILL.md description match the new meanings
- [ ] #4 arch-pptx style-studio-pptx.md and studio_pptx.py carry the same palette and a secret box kind; uv run pytest plugins/architect/skills/arch-pptx passes; the example PPTX and PNG are regenerated
- [ ] #5 The three example .drawio assets use the new colours and parse as XML
- [ ] #6 A test asserts both style references hold the same role colours and that every pair of gate, secret, deny, ok, path and side strokes has CIE76 Delta E >= 20
- [ ] #7 plugins/architect/.claude-plugin/plugin.json version gets a minor bump; uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper failure
<!-- AC:END -->
