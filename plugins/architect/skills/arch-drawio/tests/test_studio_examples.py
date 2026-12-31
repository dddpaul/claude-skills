"""Verify the studio examples and style blocks follow the padding grid.

Box text starts 16px from the left and 12px from the top of its box; a box
in a zone keeps 15px to the zone's sides and 35px to its top.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import pytest

SKILL = Path(__file__).parent.parent
EXAMPLES = sorted((SKILL / "assets").glob("studio-*example.drawio"))
STYLE_REF = SKILL / "references" / "style-studio.md"

SIDE = 15
TOP = 35
# Corner arcs of the preset's rounded rectangles (absolute arcSize).
BOX_ARC = "12"
ZONE_ARCS = ("20", "16")  # zones and fences, groups

each_example = pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)


def _style(text: str) -> dict[str, str]:
    """Split a draw.io style; a later key wins, as in draw.io."""
    return dict(part.partition("=")[::2] for part in text.split(";") if part)


@dataclass(frozen=True)
class Cell:
    """A vertex with its geometry in page coordinates."""

    id: str
    value: str
    style: dict[str, str]
    parent: str
    x: float
    y: float
    w: float
    h: float

    @property
    def is_box(self) -> bool:
        """A component box or BPMN task; empty legend samples do not count."""
        return self.style.get("arcSize") == BOX_ARC and bool(self.value)

    @property
    def is_zone(self) -> bool:
        """A zone, fence or group; the legend panel holds no boxes."""
        return self.style.get("arcSize") in ZONE_ARCS and self.id != "legend"

    @property
    def is_shape(self) -> bool:
        """Anything drawn, as opposed to a free text cell."""
        return "text" not in self.style

    def holds(self, other: Cell) -> bool:
        """True when ``other`` lies in this cell, borders included."""
        return (
            self.x <= other.x
            and self.y <= other.y
            and other.x + other.w <= self.x + self.w
            and other.y + other.h <= self.y + self.h
        )


def _cells(path: Path) -> list[Cell]:
    raw = {c.get("id", ""): c for c in ET.parse(path).iter("mxCell")}

    def size(cell_id: str, key: str) -> float:
        geometry = raw[cell_id].find("mxGeometry")
        return 0 if geometry is None else float(geometry.get(key, 0))

    def absolute(cell_id: str, key: str) -> float:
        total, current = 0.0, cell_id
        while current:
            total += size(current, key)
            current = raw[current].get("parent", "")
        return total

    return [
        Cell(
            id=cell_id,
            value=cell.get("value", ""),
            style=_style(cell.get("style", "")),
            parent=cell.get("parent", ""),
            x=absolute(cell_id, "x"),
            y=absolute(cell_id, "y"),
            w=size(cell_id, "width"),
            h=size(cell_id, "height"),
        )
        for cell_id, cell in raw.items()
        if cell.get("vertex") == "1"
    ]


def _is_padded(style: dict[str, str]) -> bool:
    return (
        style.get("verticalAlign") == "top"
        and style.get("spacing") == "0"
        and style.get("spacingLeft") == "16"
        and style.get("spacingTop") == "12"
    )


def test_all_three_examples_are_found() -> None:
    assert [p.stem for p in EXAMPLES] == [
        "studio-bpmn-example",
        "studio-example",
        "studio-kafka-example",
    ]


@each_example
def test_box_text_starts_16px_in_and_12px_down(path: Path) -> None:
    boxes = [c for c in _cells(path) if c.is_box]
    assert boxes
    assert [c.id for c in boxes if not _is_padded(c.style)] == []


@each_example
def test_shapes_keep_the_zone_offsets(path: Path) -> None:
    cells = _cells(path)
    bad = []
    for zone in (c for c in cells if c.is_zone):
        for cell in (c for c in cells if c.is_shape and c is not zone):
            inside = zone.holds(cell) or cell.parent == zone.id
            if not inside or (cell.is_zone and cell.holds(zone)):
                continue
            left = cell.x - zone.x
            right = zone.x + zone.w - cell.x - cell.w
            if min(left, right) < SIDE or cell.y - zone.y < TOP:
                bad.append(f"{cell.id} in {zone.id}")
    assert bad == []


@pytest.mark.parametrize("name", ["studio-example", "studio-kafka-example"])
def test_first_box_sits_on_the_offsets(name: str) -> None:
    """Guard the offsets test: these examples do have boxes in zones."""
    cells = _cells(SKILL / "assets" / f"{name}.drawio")
    zones = {c.id: c for c in cells if c.is_zone}
    offsets = {
        (c.x - zones[c.parent].x, c.y - zones[c.parent].y)
        for c in cells
        if c.is_box and c.parent in zones
    }
    assert (SIDE, TOP) in offsets


def test_reference_box_styles_are_top_aligned() -> None:
    lines = re.findall(r"^rounded=1;.*$", STYLE_REF.read_text(encoding="utf-8"), re.M)
    boxes = [s for s in map(_style, lines) if s.get("arcSize") == BOX_ARC]
    assert len(boxes) == 5  # plain, secret, deny, gate and the BPMN task
    assert all(_is_padded(s) for s in boxes)
