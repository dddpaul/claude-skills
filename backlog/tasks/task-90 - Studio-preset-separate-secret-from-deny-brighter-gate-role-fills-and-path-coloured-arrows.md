---
id: TASK-90
title: >-
  Studio preset: separate secret from deny, brighter gate, role fills and
  path-coloured arrows
status: Done
assignee:
  - '@mac'
created_date: '2026-12-31T11:59:15Z'
updated_date: '2026-12-31T12:56:41Z'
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
- [x] #1 The palette in references/style-studio.md has gate #d08700 with fill #fff6e0, a new secret #6f4bb0 with fill #f4effb, deny #b3362b with fill #fbebe9 for refused paths only, path #1d63b8 and side #8a94a3, and no #a8681a remains under plugins/architect
- [x] #2 Secret boxes and stores use the secret colour in style-studio.md and arch-pptx; gate, secret and deny boxes carry their fill
- [x] #3 Edge kinds in style-studio.md: main path in path, secondary arrows in side, refused in deny; the SKILL.md summary sentence and arch-pptx SKILL.md description match the new meanings
- [x] #4 arch-pptx style-studio-pptx.md and studio_pptx.py carry the same palette and a secret box kind; uv run pytest plugins/architect/skills/arch-pptx passes; the example PPTX and PNG are regenerated
- [x] #5 The three example .drawio assets use the new colours and parse as XML
- [x] #6 A test asserts both style references hold the same role colours and that every pair of gate, secret, deny, ok, path and side strokes has CIE76 Delta E >= 20
- [x] #7 plugins/architect/.claude-plugin/plugin.json version gets a minor bump; uv run ruff check . passes and uv run pytest passes apart from the known test_decision_tree_helper failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: palette table gains gate-fill/secret/secret-fill/deny-fill/path/side rows (one hex per row); the default edge kind is replaced by path and side; mirror in arch-pptx; recolour the 3 drawio examples; Delta E test; render with LibreOffice and draw.io.

Implemented: one hex per palette row (role fills are gate-fill, secret-fill, deny-fill). The default edge kind is gone: path (1.6) or side (1.5, the helper's default). Chips and the BPMN error end keep the white fill; only boxes and secret stores are filled. The studio-example legend splits refuses / holds a secret and gains a secondary-path row. Smallest role Delta E is 27.2 (secret/path). Example PPTX and PNG regenerated (LibreOffice, IBM Plex); the three drawio examples checked in a draw.io render. ruff clean; pytest 823 passed, only the known test_decision_tree_helper failure.
Follow-up: side (#8a94a3) and gate (#d08700) edge labels at 11.5px have about 3:1 contrast on white; consider muted label text for side edges.
Follow-up: studio-kafka-example.drawio uses role colours without the legend the preset asks for.

Commit: `282195b` - task-90: separate secret from deny, brighten gate, fill role boxes and colour arrows by path in the studio preset; architect plugin 1.2.0

Commit: `b676203` - task-90: align gate edge wording and the sample render size with the preset

Review: APPROVED b676203bc907ecc06348c6e2ed47ffc0a222a26d
<!-- SECTION:NOTES:END -->
