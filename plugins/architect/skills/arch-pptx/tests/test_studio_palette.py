"""Keep the studio preset's role colours identical and easy to tell apart.

Reads the palette tables of both style references (arch-drawio, the source of
truth, and arch-pptx) and measures CIE76 Delta E between the role strokes.
"""

from __future__ import annotations

import re
from itertools import combinations
from pathlib import Path

import pytest

SKILLS = Path(__file__).parents[2]
DRAWIO_REF = SKILLS / "arch-drawio" / "references" / "style-studio.md"
PPTX_REF = SKILLS / "arch-pptx" / "references" / "style-studio-pptx.md"

STROKES = ("gate", "secret", "deny", "ok", "path", "side")
FILLS = ("gate-fill", "secret-fill", "deny-fill")
MIN_DELTA_E = 20

D65 = (0.95047, 1.0, 1.08883)
SRGB_TO_XYZ = (
    (0.4124564, 0.3575761, 0.1804375),
    (0.2126729, 0.7151522, 0.0721750),
    (0.0193339, 0.1191920, 0.9503041),
)


def _palette(path: Path) -> dict[str, str]:
    """Return token -> hex from the table under the ``## Palette`` heading."""
    section = path.read_text(encoding="utf-8").split("\n## Palette\n")[1]
    section = section.split("\n## ")[0]
    return dict(re.findall(r"^\| ([\w-]+) \| (#[0-9a-f]{6}) \|", section, re.M))


def _linear(channel: float) -> float:
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def _lab_f(t: float) -> float:
    if t > (6 / 29) ** 3:
        return t ** (1 / 3)
    return t / (3 * (6 / 29) ** 2) + 4 / 29


def _lab(hex_color: str) -> tuple[float, float, float]:
    """Convert an ``#rrggbb`` sRGB colour to CIELAB under D65."""
    rgb = [_linear(int(hex_color[i : i + 2], 16) / 255) for i in (1, 3, 5)]
    xyz = [sum(m * c for m, c in zip(row, rgb)) for row in SRGB_TO_XYZ]
    fx, fy, fz = (_lab_f(v / white) for v, white in zip(xyz, D65))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _delta_e(a: str, b: str) -> float:
    """CIE76 colour difference: Euclidean distance in CIELAB."""
    return sum((x - y) ** 2 for x, y in zip(_lab(a), _lab(b))) ** 0.5


def test_delta_e_matches_known_values() -> None:
    assert _delta_e("#ffffff", "#000000") == pytest.approx(100, abs=0.01)
    assert _lab("#ff0000") == pytest.approx((53.24, 80.09, 67.20), abs=0.02)


def test_both_references_hold_the_same_role_colours() -> None:
    drawio, pptx = _palette(DRAWIO_REF), _palette(PPTX_REF)
    for token in (*STROKES, *FILLS):
        assert drawio[token] == pptx[token], token


@pytest.mark.parametrize("path", [DRAWIO_REF, PPTX_REF], ids=["drawio", "pptx"])
@pytest.mark.parametrize(("a", "b"), list(combinations(STROKES, 2)))
def test_role_strokes_are_easy_to_tell_apart(path: Path, a: str, b: str) -> None:
    palette = _palette(path)
    assert _delta_e(palette[a], palette[b]) >= MIN_DELTA_E
