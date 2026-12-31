# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools", "pillow"]
# ///
"""Check the layout of a .drawio file without rendering it.

Usage:
    uv run check_layout.py <file.drawio> [--png <file.png> [--page N]]

Prints one line per finding, ``<page>:<cell id>: <rule>: <detail>``. Exits 1
when there are findings, 0 when there are none and 2 when a file cannot be
read or ``--page`` names no page of it. Rules:

- ``along-frame``: an arrow runs closer than 12px beside a parallel side of a
  box, ends closer than 12px to a box corner, or has a segment under 12px;
- ``through-box``: an arrow crosses a cell that is neither its source, its
  target, nor a shape that holds one of them;
- ``text-wrap``: a box title wraps or is wider than its box, or the text is
  taller than its box, measured with IBM Plex advance widths;
- ``label-overlap``: the outline of a shape, or another arrow, runs through a
  label: the label of an edge, an ``edgeLabel`` cell on it, or a free text
  cell. The place of an edge label is an estimate of draw.io's: ``x`` along
  the route, ``y`` across it, then the ``offset`` point, aligned by ``align``,
  ``verticalAlign`` and the ``spacing`` keys; a free text cell's label moves
  with ``labelPosition`` and ``verticalLabelPosition``. Ellipses, rhombuses
  (also palette shapes with ``perimeter=ellipsePerimeter`` or
  ``rhombusPerimeter``), Tape Data with its tail (unless flipped or turned) and
  rounded or rotated rectangles count with their drawn outline, other shapes as
  their rectangle;
- ``text-padding`` (with ``--png``, an export of page N, ``--page``, default 1):
  the first text pixel is closer than 12px to the left or 8px to the top of its
  box.

``--page`` counts pages from 1, like ``drawio -x -p``.

``checkIgnore=1`` in a cell's style takes the cell out of the two arrow rules
and of ``label-overlap``, for deliberate places such as step circles on an
arrow.
"""

from __future__ import annotations

import argparse
import base64
import re
import sys
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from functools import cache
from html import escape
from html.parser import HTMLParser
from itertools import compress
from math import cos, hypot, inf, pi, radians, sin
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageColor, ImageDraw

CLEARANCE = 12  # px between an arrow and a frame, a corner or its next bend
MIN_LEFT = 12
MIN_TOP = 8
ROUNDING = 0.5  # px of text overflow too small to see
SNAP = 1  # px under which two coordinates count as one line
ASPECT_TOLERANCE = 0.03
EXPORT_SLACK = 3  # px a PNG export adds around the drawing beyond half a stroke
FRAME_SLACK = 1.5  # px a frame may be off its place in a PNG
FRAME_COLOUR_SLACK = 60  # summed over red, green and blue

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
LINE_HEIGHT = 1.2  # draw.io's line height
CONDENSED = 0.905  # IBM Plex Sans Condensed width relative to IBM Plex Sans
SEMIBOLD_FROM = 600

# draw.io defaults for keys a style leaves out
FONT_SIZE = 12
EDGE_FONT_SIZE = 11  # draw.io's size for labels on edges
SPACING = 2
SWIMLANE_HEADER = 40
JETTY = 10
JETTY_AUTO = 20
CYLINDER_LID = 15
ARC_PERCENT = 15
LINE_ARCSIZE = 20  # draw.io's arcSize with absoluteArcSize=1, a diameter in px
CURVE_STEPS = 8  # points per quarter of a curve in a shape's outline
ROUND_SHAPES = ("ellipse", "doubleEllipse", "tapeData")
PAST_PERIMETER = ("mindmapBang",)  # palette shapes drawn past their perimeter

FRAMELESS = ("text", "group", "edgeLabel", "image")
CONTAINER_TOP = "swimlane"
BLOCK_TAGS = {"div", "p", "li", "ul", "ol", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}
HEADING_EM = {"h1": 2, "h2": 1.5, "h3": 1.17, "h4": 1, "h5": 0.83, "h6": 0.67}
FONT_TAG_PX = {"1": 10, "2": 13, "3": 16, "4": 18, "5": 24, "6": 32, "7": 48}
VOID_TAGS = {"br", "hr", "img"}

Point = tuple[float, float]
Finding = tuple[str, str, str]  # cell id, rule, detail
Colour = tuple[int, ...]


# --- model ------------------------------------------------------------------


@dataclass(frozen=True)
class Box:
    """A rectangle in page coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def centre(self) -> Point:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2

    def holds(self, other: Box) -> bool:
        """True when ``other`` lies in this box, borders included."""
        return (
            self.x0 <= other.x0
            and self.y0 <= other.y0
            and other.x1 <= self.x1
            and other.y1 <= self.y1
        )

    def overlaps(self, other: Box) -> bool:
        """True when the two boxes share interior area."""
        return (
            self.x0 < other.x1
            and other.x0 < self.x1
            and self.y0 < other.y1
            and other.y0 < self.y1
        )


@dataclass(frozen=True)
class Cell:
    """A vertex or an edge; ``box`` is None for edges and their labels."""

    id: str
    value: str
    style: dict[str, str]
    parent: str
    is_edge: bool
    raw: ET.Element
    box: Box | None = None

    def number(self, key: str, default: float) -> float:
        """Read a numeric style key."""
        return float(self.style.get(key) or default)

    @property
    def ignored(self) -> bool:
        return self.style.get("checkIgnore") == "1"

    @property
    def framed(self) -> bool:
        """True when the cell draws a border or a fill."""
        default = "none" if any(k in self.style for k in FRAMELESS) else "default"
        keys = ("strokeColor", "fillColor")
        return any(self.style.get(k, default) != "none" for k in keys)

    @property
    def drawn(self) -> bool:
        """True when the cell shows anything at all."""
        image = "image" in self.style or self.style.get("shape") == "image"
        return self.framed or bool(self.value) or image


@dataclass(frozen=True)
class Page:
    """One diagram page: vertices with a place, and edges as point lists."""

    name: str
    size: Point | None
    cells: dict[str, Cell]
    paths: dict[str, list[Point]]

    @property
    def vertices(self) -> list[Cell]:
        return [c for c in self.cells.values() if c.box and c.drawn]


# --- reading ----------------------------------------------------------------


def _style(text: str) -> dict[str, str]:
    """Split a draw.io style; a later key wins, as in draw.io."""
    parts = (part.partition("=") for part in text.split(";") if part.strip())
    return {key.strip(): value.strip() for key, _, value in parts}


def _models(path: Path) -> Iterator[tuple[str, ET.Element]]:
    """Yield (page name, mxGraphModel), unpacking compressed pages."""
    root = ET.parse(path).getroot()
    if root.tag == "mxGraphModel":
        yield "Page-1", root
        return
    diagrams = list(root.iter("diagram"))
    if not diagrams:
        raise ValueError("no diagram in the file")
    for number, diagram in enumerate(diagrams, 1):
        model = diagram.find("mxGraphModel")
        if model is None:
            packed = base64.b64decode((diagram.text or "").strip())
            text = zlib.decompress(packed, -15).decode("utf-8")
            model = ET.fromstring(urllib.parse.unquote(text))
        yield diagram.get("name") or f"Page-{number}", model


def _raw_cells(model: ET.Element) -> dict[str, Cell]:
    """Read cells; a UserObject wrapper carries the id and label of its cell."""
    cells = {}
    wrappers = {
        child: element
        for element in model.iter()
        if element.tag in ("UserObject", "object")
        for child in element.findall("mxCell")
    }
    for raw in model.iter("mxCell"):
        outer = wrappers.get(raw)
        cell_id = (raw if outer is None else outer).get("id", "")
        value = raw.get("value", "") if outer is None else outer.get("label", "")
        cells[cell_id] = Cell(
            id=cell_id,
            value=value,
            style=_style(raw.get("style", "")),
            parent=raw.get("parent", ""),
            is_edge=raw.get("edge") == "1",
            raw=raw,
        )
    return cells


def _ancestors(cell: Cell, cells: dict[str, Cell]) -> list[Cell]:
    """Return the parents of a cell, nearest first."""
    chain: list[Cell] = []
    while cell.parent in cells:
        cell = cells[cell.parent]
        if cell in chain:
            raise ValueError(f"cell {cell.id!r} is its own ancestor")
        chain.append(cell)
    return chain


def _xy(element: ET.Element | None) -> Point:
    if element is None:
        return 0.0, 0.0
    return float(element.get("x") or 0), float(element.get("y") or 0)


def _place(cell: Cell, cells: dict[str, Cell]) -> Box | None:
    """Resolve a vertex to page coordinates through its parents."""
    geometry = cell.raw.find("mxGeometry")
    if cell.raw.get("vertex") != "1" or geometry is None:
        return None
    parent = cells.get(cell.parent)
    if parent and parent.is_edge:
        return None
    holder = _place(parent, cells) if parent else None
    ox, oy = (holder.x0, holder.y0) if holder else (0.0, 0.0)
    x, y = _xy(geometry)
    if geometry.get("relative") == "1" and holder:
        dx, dy = _xy(geometry.find("mxPoint[@as='offset']"))
        x, y = x * holder.w + dx, y * holder.h + dy
    w = float(geometry.get("width") or 0)
    h = float(geometry.get("height") or 0)
    return Box(ox + x, oy + y, ox + x + w, oy + y + h)


def _hidden(cell: Cell, cells: dict[str, Cell]) -> bool:
    chain = [cell, *_ancestors(cell, cells)]
    return any(c.raw.get("visible") == "0" for c in chain)


def load(path: Path) -> list[Page]:
    """Read every page of a .drawio file.

    Raises:
        OSError: The file cannot be read.
        ValueError: The file is not a draw.io diagram.
        xml.etree.ElementTree.ParseError: The XML is malformed.
        zlib.error: A compressed page is damaged.
    """
    pages = []
    for name, model in _models(path):
        raw = _raw_cells(model)
        shown = {i: c for i, c in raw.items() if not _hidden(c, raw)}
        cells = {i: replace(c, box=_place(c, raw)) for i, c in shown.items()}
        paths = {}
        for cell in cells.values():
            if cell.is_edge:
                points = _edge_path(cell, cells)
                if points:
                    paths[cell.id] = points
                else:
                    print(
                        f"{name}:{cell.id}: skipped, the edge has no known route",
                        file=sys.stderr,
                    )
        size = (float(model.get("pageWidth") or 0), float(model.get("pageHeight") or 0))
        pages.append(Page(name, size if all(size) else None, cells, paths))
    return pages


# --- edge routes ------------------------------------------------------------


def _turn(point: Point, centre: Point, degrees: float) -> Point:
    """Rotate a point about a centre."""
    a, dx, dy = radians(degrees), point[0] - centre[0], point[1] - centre[1]
    return (
        centre[0] + dx * cos(a) - dy * sin(a),
        centre[1] + dx * sin(a) + dy * cos(a),
    )


def _bounds(cell: Cell) -> Box:
    """Return the box a shape takes on the page, its rotation included."""
    box, degrees = cell.box, cell.number("rotation", 0)
    if not degrees:
        return box
    corners = [(x, y) for x in (box.x0, box.x1) for y in (box.y0, box.y1)]
    xs, ys = zip(*(_turn(p, box.centre, degrees) for p in corners))
    return Box(*(round(v, 3) for v in (min(xs), min(ys), max(xs), max(ys))))


def _heading(start: Point, end: Point) -> Point:
    """Return the main axis direction from one point to another."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if abs(dx) >= abs(dy):
        return (1 if dx >= 0 else -1), 0
    return 0, (1 if dy >= 0 else -1)


def _side(box: Box, point: Point, toward: Point) -> Point:
    """Return the outward direction of the box side that a point lies on."""
    x, y = point
    sides = [
        direction
        for direction, gap in (
            ((-1, 0), x - box.x0),
            ((1, 0), x - box.x1),
            ((0, -1), y - box.y0),
            ((0, 1), y - box.y1),
        )
        if abs(gap) < SNAP
    ]
    if not sides:
        return _heading(box.centre, point)
    dx, dy = toward[0] - x, toward[1] - y
    return max(sides, key=lambda d: d[0] * dx + d[1] * dy)


def _project(box: Box, toward: Point) -> Point:
    """Return where the ray from the box centre to a point leaves the box."""
    cx, cy = box.centre
    dx, dy = toward[0] - cx, toward[1] - cy
    scale = min(
        box.w / 2 / abs(dx) if dx else inf,
        box.h / 2 / abs(dy) if dy else inf,
    )
    return box.centre if scale == inf else (cx + dx * scale, cy + dy * scale)


def _anchor(edge: Cell, prefix: str, shape: Cell) -> Point | None:
    """Place the exit or entry point set in an edge's style, if any."""
    if not (edge.style.get(f"{prefix}X") and edge.style.get(f"{prefix}Y")):
        return None
    box = shape.box
    x, y = edge.number(f"{prefix}X", 0), edge.number(f"{prefix}Y", 0)
    point = (
        box.x0 + x * box.w + edge.number(f"{prefix}Dx", 0),
        box.y0 + y * box.h + edge.number(f"{prefix}Dy", 0),
    )
    inside = box.x0 < point[0] < box.x1 and box.y0 < point[1] < box.y1
    if inside and edge.style.get(f"{prefix}Perimeter") != "0":
        if point == box.centre:
            return None
        point = _project(box, point)
    return _turn(point, box.centre, shape.number("rotation", 0))


def _float_anchor(box: Box, near: Box, waypoint: bool) -> Point:
    """Return the centre of the side facing ``near``.

    A waypoint beside or above the shape pulls the end onto its own line.
    """
    (cx, cy), (nx, ny) = box.centre, near.centre
    gap_x = max(near.x0 - box.x1, box.x0 - near.x1)
    gap_y = max(near.y0 - box.y1, box.y0 - near.y1)
    if gap_x >= gap_y:
        y = ny if waypoint and box.y0 <= ny <= box.y1 else cy
        return (box.x1 if nx >= cx else box.x0), y
    x = nx if waypoint and box.x0 <= nx <= box.x1 else cx
    return x, (box.y1 if ny >= cy else box.y0)


def _flip(points: Sequence[Point]) -> list[Point]:
    return [(y, x) for x, y in points]


def _route(p: Point, out: Point, q: Point, back: Point, jetty: float) -> list[Point]:
    """Route p to q at right angles.

    ``out`` and ``back`` point away from the shapes at p and q. Without
    waypoints draw.io leaves a shape by a jetty before it turns back.
    """
    if out[0] == 0:
        flipped = _flip([p, out, q, back])
        return _flip(_route(*flipped, jetty))
    (px, py), (qx, qy) = p, q
    leave = px + out[0] * jetty
    if back[0] == 0:  # a corner
        if (qx - px) * out[0] >= 0 and (py - qy) * back[1] >= 0:
            return [p, (qx, py), q]
        rail = qy + back[1] * jetty
        return [p, (leave, py), (leave, rail), (qx, rail), q]
    if out == back:  # both ends on the same side: around
        rail = max(px * out[0], qx * out[0]) * out[0] + out[0] * jetty
        return [p, (rail, py), (rail, qy), q]
    if (qx - px) * out[0] > 0:
        middle = (px + qx) / 2
        return [p, (middle, py), (middle, qy), q]
    arrive, middle = qx + back[0] * jetty, (py + qy) / 2
    return [p, (leave, py), (leave, middle), (arrive, middle), (arrive, qy), q]


def _through(p: Point, out: Point, stops: list[Point], q: Point, back: Point) -> list:
    """Route p to q at right angles over waypoints."""
    points, horizontal = [p], out[0] != 0
    for stop in stops:
        x, y = points[-1]
        if abs(stop[0] - x) >= SNAP and abs(stop[1] - y) >= SNAP:
            points.append((stop[0], y) if horizontal else (x, stop[1]))
            horizontal = not horizontal
        else:
            horizontal = abs(stop[0] - x) >= abs(stop[1] - y)
        points.append(stop)
    x, y = points[-1]
    return [*points, (x, q[1]) if back[0] else (q[0], y), q]


def _tidy(points: Sequence[Point]) -> list[Point]:
    """Drop repeated points and join segments that go straight on."""
    out: list[Point] = []
    for point in points:
        if out and hypot(point[0] - out[-1][0], point[1] - out[-1][1]) < SNAP:
            continue
        if len(out) > 1:
            (ax, ay), (bx, by) = out[-2:]
            cross = (bx - ax) * (point[1] - by) - (by - ay) * (point[0] - bx)
            ahead = (bx - ax) * (point[0] - bx) + (by - ay) * (point[1] - by)
            if abs(cross) < 1e-6 and ahead > 0:
                out.pop()
        out.append(point)
    return out


def _jetty(edge: Cell) -> float:
    size = edge.style.get("jettySize", "")
    return JETTY_AUTO if size == "auto" else float(size or JETTY)


def _edge_path(edge: Cell, cells: dict[str, Cell]) -> list[Point]:
    """Turn an edge into its drawn points, or [] when that is not known.

    An edge without an ``edgeStyle`` is drawn straight between its points, so
    only the others get right angles. The route of an edge with a missing end, or
    of a loop without waypoints, is not known.
    """
    geometry = edge.raw.find("mxGeometry")
    if geometry is None:
        return []
    ox, oy = next(
        ((c.box.x0, c.box.y0) for c in _ancestors(edge, cells) if c.box), (0.0, 0.0)
    )

    def absolute(point: ET.Element) -> Point:
        x, y = _xy(point)
        return ox + x, oy + y

    stops = [absolute(p) for p in geometry.findall("Array[@as='points']/mxPoint")]
    shapes: list[Cell | None] = []
    ends: list[Point | None] = []
    for key, prefix in (("source", "exit"), ("target", "entry")):
        shape = cells.get(edge.raw.get(key, ""))
        shape = shape if shape and shape.box else None
        loose = geometry.find(f"mxPoint[@as='{key}Point']")
        if shape is None and loose is None:
            return []
        shapes.append(shape)
        ends.append(_anchor(edge, prefix, shape) if shape else absolute(loose))
    if shapes[0] and shapes[0] is shapes[1] and not stops:
        return []
    return _tidy(_join(edge, shapes, ends, stops))


def _join(
    edge: Cell,
    shapes: list[Cell | None],
    ends: list[Point | None],
    stops: list[Point],
) -> list[Point]:
    """Settle floating ends and route between the two ends of an edge."""
    straight = edge.style.get("edgeStyle", "none") in ("", "none")
    boxes = [_bounds(s) if s else None for s in shapes]
    near: list[Box] = []
    for i in (0, 1):
        other = 1 - i
        if stops:
            stop = stops[0 if i == 0 else -1]
            near.append(Box(*stop, *stop))
        elif ends[other]:
            near.append(Box(*ends[other], *ends[other]))
        else:
            near.append(boxes[other])
    points = [
        end
        or (
            _project(box, target.centre)
            if straight
            else _float_anchor(box, target, bool(stops))
        )
        for end, box, target in zip(ends, boxes, near)
    ]
    if straight:
        return [points[0], *stops, points[1]]
    out, back = (
        _side(box, point, target.centre) if box else _heading(point, target.centre)
        for point, box, target in zip(points, boxes, near)
    )
    if stops:
        return _through(points[0], out, stops, points[1], back)
    return _route(points[0], out, points[1], back, _jetty(edge))


# --- arrow rules ------------------------------------------------------------


def _crosses(p: Point, q: Point, box: Box) -> bool:
    """True when a segment enters the interior of a box."""
    start, end = 0.0, 1.0
    for a, b, low, high in (
        (p[0], q[0], box.x0 + SNAP, box.x1 - SNAP),
        (p[1], q[1], box.y0 + SNAP, box.y1 - SNAP),
    ):
        if a == b:
            if not low < a < high:
                return False
            continue
        t0, t1 = sorted(((low - a) / (b - a), (high - a) / (b - a)))
        start, end = max(start, t0), min(end, t1)
    return start < end


def _beside(p: Point, q: Point, box: Box) -> tuple[str, float] | None:
    """Return the nearest box side a segment runs along, with its distance."""
    if abs(p[0] - q[0]) < SNAP:
        at, low, high = p[0], *sorted((p[1], q[1]))
        sides, extent = (("left", box.x0), ("right", box.x1)), (box.y0, box.y1)
    elif abs(p[1] - q[1]) < SNAP:
        at, low, high = p[1], *sorted((p[0], q[0]))
        sides, extent = (("top", box.y0), ("bottom", box.y1)), (box.x0, box.x1)
    else:
        return None
    if min(high, extent[1]) - max(low, extent[0]) < SNAP:
        return None
    name, line = min(sides, key=lambda side: abs(side[1] - at))
    gap = abs(line - at)
    return (name, gap) if gap < CLEARANCE else None


def _near_corner(point: Point, box: Box, own: bool) -> float | None:
    """Return the distance from an edge end to a box corner when too small.

    The middle of a side of the edge's own box is as far as it can get.
    """
    x, y = point
    cx, cy = box.centre
    if own and (abs(x - cx) < SNAP or abs(y - cy) < SNAP):
        return None
    gap = min(hypot(x - a, y - b) for a in (box.x0, box.x1) for b in (box.y0, box.y1))
    return gap if gap < CLEARANCE else None


def _holders(page: Page, edge: Cell, points: list[Point]) -> set[str]:
    """Return ids of an edge's end shapes and of everything that holds them.

    A shape holds an end as its parent or by lying around it: a zone is often
    drawn behind its boxes without being their parent.
    """
    ids = set()
    for key, point in (("source", points[0]), ("target", points[-1])):
        end = page.cells.get(edge.raw.get(key, ""))
        if end and end.box:
            ids |= {end.id, *(c.id for c in _ancestors(end, page.cells))}
            place = _bounds(end)
        else:
            place = Box(*point, *point)
        ids |= {c.id for c in page.vertices if _bounds(c).holds(place)}
    return ids


def _frame_findings(points: list[Point], cell: Cell, own: bool) -> Iterator[str]:
    """Describe where an arrow runs beside a frame or ends near its corner."""
    box = _bounds(cell)
    for p, q in zip(points, points[1:]):
        side = _beside(p, q, box)
        if side:
            yield (
                f"segment {_at(p)}-{_at(q)} runs {_px(side[1])} from the "
                f"{side[0]} side of {cell.id}, under {CLEARANCE}px"
            )
    for point in (points[0], points[-1]):
        gap = _near_corner(point, box, own)
        if gap is not None:
            yield (
                f"end {_at(point)} is {_px(gap)} from a corner of {cell.id}, "
                f"under {CLEARANCE}px"
            )


def check_edge(page: Page, edge: Cell) -> Iterator[Finding]:
    """Yield the along-frame and through-box findings of one edge."""
    points = page.paths[edge.id]
    segments = list(zip(points, points[1:]))
    holders = _holders(page, edge, points)
    own = {edge.raw.get("source"), edge.raw.get("target")}
    for p, q in segments:
        length = hypot(q[0] - p[0], q[1] - p[1])
        if length < CLEARANCE:
            detail = f"segment {_at(p)}-{_at(q)} is {_px(length)} long"
            yield edge.id, "along-frame", f"{detail}, under {CLEARANCE}px"
    for cell in page.vertices:
        if cell.ignored:
            continue
        crossing = [s for s in segments if _crosses(*s, _bounds(cell))]
        if crossing and cell.id not in holders:
            p, q = crossing[0]
            detail = f"segment {_at(p)}-{_at(q)} crosses {cell.id}"
            yield edge.id, "through-box", detail
        elif cell.framed:
            for detail in _frame_findings(points, cell, cell.id in own):
                yield edge.id, "along-frame", detail


def _px(value: float) -> str:
    return f"{round(value, 1):g}px"


def _at(point: Point) -> str:
    return f"({point[0]:g},{point[1]:g})"


# --- text layout ------------------------------------------------------------


@dataclass(frozen=True)
class Font:
    """The font settings text inherits from its element."""

    size: float
    bold: bool = False
    family: str = ""
    tracking: float = 0
    strut: float = 0  # font size of the enclosing block, its lowest line


@dataclass
class Line:
    """A line of text before wrapping: characters with their widths."""

    strut: float
    gap: float = 0
    chars: list[tuple[str, float]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(char for char, _ in self.chars).strip()


@cache
def _metrics(name: str) -> tuple[dict[int, float], float]:
    """Return advance widths in em by code point, and that of a missing glyph."""
    font = TTFont(FONTS / name)
    em, advances = font["head"].unitsPerEm, font["hmtx"]
    widths = {code: advances[g][0] / em for code, g in font.getBestCmap().items()}
    return widths, advances[".notdef"][0] / em


def _advance(char: str, font: Font) -> float:
    """Return the width of a character in px."""
    family = font.family.lower()
    if "mono" in family or "courier" in family:
        name = "IBMPlexMono-Regular.ttf"
    else:
        name = f"IBMPlexSans-{'SemiBold' if font.bold else 'Regular'}.ttf"
    widths, missing = _metrics(name)
    em = widths.get(ord(char))
    if em is None:
        wide = unicodedata.east_asian_width(char) in "WF"
        em = 0 if unicodedata.combining(char) else 1 if wide else missing
    if "condensed" in family:
        em *= CONDENSED
    return em * font.size + font.tracking


def _css_px(text: str, em: float, default: float) -> float:
    """Read a CSS length in px, pt or em."""
    match = re.fullmatch(r"(-?[\d.]+)(px|pt|em)?", text.strip())
    if not match:
        return default
    factor = {"pt": 4 / 3, "em": em}.get(match[2], 1)
    return float(match[1]) * factor


class _Label(HTMLParser):
    """Split an html label into lines of measured characters."""

    def __init__(self, font: Font) -> None:
        super().__init__()
        self.stack: list[tuple[str, Font]] = [("", font)]
        self.lines: list[Line] = []
        self.line = Line(font.size)

    def _break(self, force: bool = False) -> None:
        if force or self.line.text:
            self.lines.append(self.line)
            self.line = Line(self.stack[-1][1].strut)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID_TAGS:
            if tag != "img":
                self._break(force=True)
            return
        attributes = {key: value or "" for key, value in attrs}
        css = {
            key.strip().lower(): value.strip()
            for key, _, value in (
                part.partition(":") for part in attributes.get("style", "").split(";")
            )
        }
        font = self.stack[-1][1]
        size = font.size * HEADING_EM.get(tag, 1)
        if tag == "font":
            size = FONT_TAG_PX.get(attributes.get("size", ""), size)
        size = _css_px(css.get("font-size", ""), font.size, size)
        weight = css.get("font-weight", "")
        bold = font.bold or tag in ("b", "strong", *HEADING_EM)
        if weight:
            heavy = weight.isdigit() and int(weight) >= SEMIBOLD_FROM
            bold = heavy or weight in ("bold", "bolder")
        block = tag in BLOCK_TAGS
        font = Font(
            size=size,
            bold=bold,
            family=css.get("font-family") or attributes.get("face") or font.family,
            tracking=_css_px(css.get("letter-spacing", ""), size, font.tracking),
            strut=size if block else font.strut,
        )
        self.stack.append((tag, font))
        if block:
            self._break()
            self.line.strut = font.strut
            self.line.gap += _css_px(css.get("margin-top", ""), size, 0)

    def handle_endtag(self, tag: str) -> None:
        for depth in range(len(self.stack) - 1, 0, -1):
            if self.stack[depth][0] == tag:
                del self.stack[depth:]
                break
        if tag in BLOCK_TAGS:
            self._break()
            self.line.strut = self.stack[-1][1].strut

    def handle_data(self, data: str) -> None:
        font = self.stack[-1][1]
        for char in re.sub(r"[ \t\r]+", " ", data):
            if char == " " and (not self.line.chars or self.line.chars[-1][0] == " "):
                continue
            self.line.strut = max(self.line.strut, font.size)
            self.line.chars.append((char, _advance(char, font)))


def _lines(cell: Cell) -> list[Line]:
    """Return the label of a cell as measured lines."""
    size = cell.number("fontSize", FONT_SIZE)
    bold = bool(int(cell.number("fontStyle", 0)) & 1)
    font = Font(size, bold, cell.style.get("fontFamily", ""), strut=size)
    label = _Label(font)
    text = cell.value if cell.style.get("html") == "1" else escape(cell.value)
    label.feed(text.replace("\n", "<br>"))
    label.close()
    label._break()
    return label.lines


def _wrap(chars: Sequence[tuple[str, float]], room: float) -> list[float]:
    """Return the widths of the lines a text takes, broken as a browser does."""
    lines, line, space, word = [], 0.0, 0.0, 0.0
    for i, (char, width) in enumerate([*chars, (" ", 0.0)]):
        if char != " ":
            word += width
            after = chars[i + 1][0] if i + 1 < len(chars) else " "
            if char != "-" or not after.isalpha():
                continue
        if line and word and line + space + word > room:
            lines.append(line)
            line = word
        elif word:
            line += space + word
        word, space = 0.0, width if char == " " else 0.0
    return [*lines, line]


def _insets(cell: Cell) -> tuple[float, float, float]:
    """Return the left, right and vertical insets of a cell's text.

    Centred text has no inset to keep apart from an explicit one.
    """
    base = cell.number("spacing", SPACING)
    top, bottom = cell.number("spacingTop", 0), cell.number("spacingBottom", 0)
    align = cell.style.get("verticalAlign", "top" if "text" in cell.style else "middle")
    vertical = {"top": base + top, "bottom": base + bottom}.get(align, top + bottom)
    return (
        base + cell.number("spacingLeft", 0),
        base + cell.number("spacingRight", 0),
        vertical,
    )


def _label_inside(cell: Cell) -> bool:
    """True when the label is drawn in the cell's own box."""
    style = cell.style
    return (
        bool(cell.value)
        and cell.box.w > 0
        and cell.box.h > 0
        and style.get("noLabel") != "1"
        and style.get("autosize") != "1"
        and style.get("overflow") not in ("fill", "width", "block")
        and style.get("verticalLabelPosition", "middle") == "middle"
        and style.get("labelPosition", "center") == "center"
    )


def _text_room(cell: Cell) -> tuple[float, float]:
    """Return the width and height a cell has for its text."""
    w, h = cell.box.w, cell.box.h
    turned = cell.style.get("horizontal") == "0"
    if CONTAINER_TOP in cell.style:
        header = cell.number("startSize", SWIMLANE_HEADER)
        w, h = (header, h) if turned else (w, header)
    elif cell.style.get("shape") == "cylinder3" and cell.style.get("boundedLbl") == "1":
        h -= 2.3 * cell.number("size", CYLINDER_LID)
    if turned:
        w, h = h, w
    left, right, vertical = _insets(cell)
    return w - left - right, h - vertical


def _text_height(lines: Sequence[Line], room: float, wraps: bool) -> float:
    return sum(
        line.gap
        + line.strut * LINE_HEIGHT * (len(_wrap(line.chars, room)) if wraps else 1)
        for line in lines
    )


def check_text(cell: Cell) -> Iterator[Finding]:
    """Yield the text-wrap findings of one vertex."""
    if not _label_inside(cell):
        return
    lines = _lines(cell)
    room, height = _text_room(cell)
    wraps = cell.style.get("whiteSpace") == "wrap"
    title = next((line for line in lines if line.text), None)
    for line in lines:
        widths = _wrap(line.chars, room if wraps else inf)
        if len(widths) > 1 and line is title and cell.framed:
            detail = f"title {line.text!r} wraps to {len(widths)} lines"
            yield cell.id, "text-wrap", f"{detail} in {_px(room)}"
        elif max(widths) > room + ROUNDING:
            detail = f"{line.text!r} needs {_px(max(widths))}"
            yield cell.id, "text-wrap", f"{detail}, has {_px(room)}"
    need = _text_height(lines, room, wraps)
    if need > height + ROUNDING:
        detail = f"text is {_px(need)} high, has {_px(height)}"
        yield cell.id, "text-wrap", detail


# --- labels -----------------------------------------------------------------


def _anchor_on(points: Sequence[Point], geometry: ET.Element | None) -> Point:
    """Return where draw.io anchors a label on a route (mxGraphView.getPoint).

    ``x`` runs from -1 at the source end through 0 at the middle of the route to
    1 at the target end, ``y`` moves the anchor across its segment and the
    ``offset`` point moves it on the page.
    """
    gx, gy = _xy(geometry)
    shift = _xy(None if geometry is None else geometry.find("mxPoint[@as='offset']"))
    pairs = list(zip(points, points[1:]))
    if not pairs:
        return points[0][0] + shift[0], points[0][1] + shift[1]
    lengths = [hypot(q[0] - p[0], q[1] - p[1]) for p, q in pairs]
    dist = (gx / 2 + 0.5) * sum(lengths)
    walked, index = 0.0, 0
    while index < len(pairs) - 1 and dist >= walked + lengths[index]:
        walked += lengths[index]
        index += 1
    (p, q), length = pairs[index], lengths[index]
    dx, dy = q[0] - p[0], q[1] - p[1]
    factor, nx, ny = (dist - walked) / length, dy / length, dx / length
    return (
        p[0] + dx * factor + nx * gy + shift[0],
        p[1] + dy * factor - ny * gy + shift[1],
    )


def _text_extent(cell: Cell, frame: Box, wraps: bool) -> Box | None:
    """Return the box a cell's text takes in a frame, None when it has none.

    The frame of a label on an edge is its anchor point. Alignment and spacing
    work as in draw.io: ``align=left`` starts the text ``spacingLeft`` right of
    the frame's left side, ``verticalAlign=bottom`` ends it above its bottom.
    """
    lines = _lines(cell)
    base = cell.number("spacing", SPACING)
    left, right, top, bottom = (
        base + cell.number(f"spacing{side}", 0)
        for side in ("Left", "Right", "Top", "Bottom")
    )
    room = frame.w - left - right if wraps else inf
    widths = [width for line in lines for width in _wrap(line.chars, room)]
    if not widths or max(widths) <= 0:
        return None
    w, h = max(widths), _text_height(lines, room, wraps)
    free = "text" in cell.style or "edgeLabel" in cell.style  # edgeLabel extends text
    align = cell.style.get("align", "left" if free else "center")
    valign = cell.style.get("verticalAlign", "top" if free else "middle")
    cx, cy = frame.centre
    x = {"left": frame.x0 + left, "right": frame.x1 - right - w}.get(
        align, cx - w / 2 + (left - right) / 2
    )
    y = {"top": frame.y0 + top, "bottom": frame.y1 - bottom - h}.get(
        valign, cy - h / 2 + (top - bottom) / 2
    )
    return Box(x, y, x + w, y + h)


def _outside(cell: Cell) -> Box:
    """Return the frame of a cell's label, moved by its label position.

    ``labelPosition=left`` moves it one width left, ``right`` one width right,
    and ``verticalLabelPosition`` one height up or down, as draw.io does.
    """
    box = cell.box
    dx = {"left": -box.w, "right": box.w}.get(cell.style.get("labelPosition", ""), 0)
    dy = {"top": -box.h, "bottom": box.h}.get(
        cell.style.get("verticalLabelPosition", ""), 0
    )
    return Box(box.x0 + dx, box.y0 + dy, box.x1 + dx, box.y1 + dy)


def _label_place(page: Page, cell: Cell) -> tuple[Box, set[str]] | None:
    """Return the box of a label's text and the ids of the edges it belongs to.

    A label is the value of an edge, a cell inside an edge (``edgeLabel``) or a
    free text cell. The edges of a label on an edge are that edge; those of a
    free text cell are the edges that start or end at it.
    """
    if cell.ignored or not cell.value or cell.style.get("noLabel") == "1":
        return None
    if cell.box:
        if "text" not in cell.style:
            return None
        wraps = cell.style.get("whiteSpace") == "wrap"
        extent = _text_extent(cell, _outside(cell), wraps)
        ends = {
            c.id
            for c in page.cells.values()
            if c.is_edge and cell.id in (c.raw.get("source"), c.raw.get("target"))
        }
        return (extent, ends) if extent else None
    edge = cell if cell.is_edge else page.cells.get(cell.parent)
    if not edge or not edge.is_edge or edge.ignored or edge.id not in page.paths:
        return None
    anchor = _anchor_on(page.paths[edge.id], cell.raw.find("mxGeometry"))
    sized = replace(cell, style={"fontSize": str(EDGE_FONT_SIZE), **cell.style})
    extent = _text_extent(sized, Box(*anchor, *anchor), wraps=False)
    return (extent, {edge.id}) if extent else None


def _corner_radius(cell: Cell) -> float:
    """Return the corner radius draw.io gives a rounded rectangle."""
    if cell.style.get("rounded") != "1":
        return 0.0
    box = cell.box
    if cell.style.get("absoluteArcSize") == "1":
        arc = cell.number("arcSize", LINE_ARCSIZE)
        return min(box.w / 2, box.h / 2, arc / 2)
    return min(box.w, box.h) * cell.number("arcSize", ARC_PERCENT) / 100


def _drawn_as(cell: Cell) -> str:
    """Return the outline a shape draws: ``ellipse``, ``rhombus`` or ``box``.

    A palette shape's perimeter key names its outline, except for a shape that
    draws past its perimeter (``PAST_PERIMETER``). Tape Data flipped or turned
    (Arrange > Flip, Arrange > Turn) moves its tail, so it counts as its box.
    """
    shape = cell.style.get("shape", "")
    if shape == "tapeData" and _flipped_or_turned(cell):
        return "box"
    perimeter = "" if shape in PAST_PERIMETER else cell.style.get("perimeter", "")
    if (
        "ellipse" in cell.style
        or shape in ROUND_SHAPES
        or perimeter == "ellipsePerimeter"
    ):
        return "ellipse"
    if "rhombus" in cell.style or shape == "rhombus" or perimeter == "rhombusPerimeter":
        return "rhombus"
    return "box"


def _flipped_or_turned(cell: Cell) -> bool:
    """True when a shape is drawn mirrored or turned within its box."""
    style = cell.style
    turned = style.get("direction", "east") != "east"
    return style.get("flipH") == "1" or style.get("flipV") == "1" or turned


def _outline(cell: Cell) -> list[tuple[Point, Point]]:
    """Return the line a shape draws as segments on the page.

    Ellipses and rhombuses keep their shape (``_drawn_as``), Tape Data its tail
    along the bottom to the right corner, and rounded rectangles their corners;
    any other shape counts as its rectangle. Rotation is applied.
    """
    box = cell.box
    (cx, cy), rx, ry = box.centre, box.w / 2, box.h / 2
    kind = _drawn_as(cell)
    if kind == "ellipse":
        n = 4 * CURVE_STEPS
        turns = (2 * pi * i / n for i in range(n))
        points = [(cx + rx * cos(a), cy + ry * sin(a)) for a in turns]
    elif kind == "rhombus":
        points = [(cx, box.y0), (box.x1, cy), (cx, box.y1), (box.x0, cy)]
    else:
        r = _corner_radius(cell)
        steps = CURVE_STEPS if r else 0
        centres = [
            (box.x1 - r, box.y0 + r),
            (box.x1 - r, box.y1 - r),
            (box.x0 + r, box.y1 - r),
            (box.x0 + r, box.y0 + r),
        ]
        points = [
            (x + r * cos(a), y + r * sin(a))
            for quarter, (x, y) in enumerate(centres)
            for a in (
                radians(90 * quarter - 90 + 90 * k / (steps or 1))
                for k in range(steps + 1)
            )
        ]
    segments = list(zip(points, points[1:] + points[:1]))
    if kind == "ellipse" and cell.style.get("shape") == "tapeData":
        segments.append(((cx, box.y1), (box.x1, box.y1)))
    degrees = cell.number("rotation", 0)
    if degrees:
        segments = [
            (_turn(a, box.centre, degrees), _turn(b, box.centre, degrees))
            for a, b in segments
        ]
    return segments


def check_labels(page: Page) -> Iterator[Finding]:
    """Yield the label-overlap findings of one page."""
    frames = [c for c in page.vertices if c.framed and not c.ignored]
    routes = {
        i: p
        for i, p in page.paths.items()
        if not page.cells[i].ignored
        and page.cells[i].style.get("strokeColor") != "none"
    }
    for cell in page.cells.values():
        place = _label_place(page, cell)
        if place is None:
            continue
        extent, own = place
        text = next((line.text for line in _lines(cell) if line.text), "")
        what = f"{'text' if cell.box else 'label'} {text[:40]!r} crosses"
        for frame in frames:
            sides = _outline(frame)
            if frame.id != cell.id and any(_crosses(*s, extent) for s in sides):
                yield cell.id, "label-overlap", f"{what} the frame of {frame.id}"
        for edge_id, points in routes.items():
            segments = zip(points, points[1:])
            if edge_id not in own and any(_crosses(*s, extent) for s in segments):
                yield cell.id, "label-overlap", f"{what} edge {edge_id}"


# --- text padding on a render -----------------------------------------------


def _drawing(page: Page) -> Box:
    """Return the bounds of everything drawn on a page."""
    boxes = [_bounds(c) for c in page.vertices]
    boxes += [Box(*p, *p) for path in page.paths.values() for p in path]
    if not boxes:
        raise ValueError(f"page {page.name!r} is empty, nothing to match the PNG to")
    return Box(
        min(b.x0 for b in boxes),
        min(b.y0 for b in boxes),
        max(b.x1 for b in boxes),
        max(b.y1 for b in boxes),
    )


def _frame_hits(page: Page, image: Image.Image, area: Box) -> int:
    """Count box frames that show in the PNG where ``area`` puts them."""
    scale = image.width / area.w
    hits = 0
    for cell in filter(_is_panel, page.vertices):
        box = cell.box
        stroke = (_colours(cell.style.get("strokeColor", "")) or [(0, 0, 0)])[0]
        for x, y, dx, dy in (
            (box.x0, box.centre[1], FRAME_SLACK, 0),
            (box.x1, box.centre[1], FRAME_SLACK, 0),
            (box.centre[0], box.y0, 0, FRAME_SLACK),
            (box.centre[0], box.y1, 0, FRAME_SLACK),
        ):
            left, top = (x - dx - area.x0) * scale, (y - dy - area.y0) * scale
            right, bottom = left + 2 * dx * scale + 1, top + 2 * dy * scale + 1
            strip = image.crop([round(v) for v in (left, top, right, bottom)])
            data = strip.tobytes()
            hits += any(
                sum(abs(a - b) for a, b in zip(pixel, stroke)) < FRAME_COLOUR_SLACK
                for pixel in zip(data[::3], data[1::3], data[2::3])
            )
    return hits


def _edge_stroke(page: Page, drawing: Box) -> float:
    """Return the widest stroke drawn on the bounds of the drawing, at least 1."""

    def on_bounds(x: float, y: float) -> bool:
        return x in (drawing.x0, drawing.x1) or y in (drawing.y0, drawing.y1)

    widths = [1.0]
    for cell in page.vertices:
        box = _bounds(cell)
        stroked = cell.framed and cell.style.get("strokeColor") != "none"
        if stroked and (on_bounds(box.x0, box.y0) or on_bounds(box.x1, box.y1)):
            widths.append(cell.number("strokeWidth", 1))
    for edge_id, points in page.paths.items():
        cell = page.cells[edge_id]
        if cell.style.get("strokeColor") != "none" and any(
            on_bounds(x, y) for x, y in points
        ):
            widths.append(cell.number("strokeWidth", 1))
    return max(widths)


def _export_margin(page: Page, drawing: Box, image: Image.Image) -> float:
    """Return the margin draw.io left around the drawing in a PNG.

    An export of the drawing alone is a few pixels larger than its bounds: half
    the widest stroke on them and antialiasing. The margin is the one that gives
    the grown drawing the PNG's proportions, kept between none and what draw.io
    adds at the scale the PNG implies. A square PNG cannot tell it, so none.
    """
    shape = image.width / image.height
    if not drawing.w or not drawing.h or abs(shape - 1) < 1e-9:
        return 0.0
    most = _edge_stroke(page, drawing) / 2 + EXPORT_SLACK * drawing.w / image.width
    margin = (shape * drawing.h - drawing.w) / (2 * (1 - shape))
    return min(max(margin, 0.0), most)


def _png_area(page: Page, image: Image.Image) -> Box:
    """Return the part of the page a PNG shows.

    draw.io exports either the whole page or, by default, the drawing alone
    with a margin of a few pixels. The proportions of the PNG tell which; when
    both fit, the frames do. A drawing that is the page, up to the margin,
    counts as the drawing.
    """
    shape = image.width / image.height
    drawing = _drawing(page)
    g = _export_margin(page, drawing, image)
    grown = Box(drawing.x0 - g, drawing.y0 - g, drawing.x1 + g, drawing.y1 + g)
    page_box = Box(0, 0, *page.size) if page.size else None
    areas = [grown]
    if page_box and max(map(abs, _sides_apart(drawing, page_box))) > g + 1e-6:
        areas.append(page_box)
    fitting = [
        area
        for area in areas
        if area.w and area.h and abs(area.w / area.h / shape - 1) <= ASPECT_TOLERANCE
    ]
    if not fitting:
        raise ValueError(
            f"the PNG is {image.width}x{image.height}px, which fits neither the "
            f"page nor the drawing of {page.name!r}"
        )
    if len(fitting) == 1:
        return fitting[0]
    drawing_hits, page_hits = (_frame_hits(page, image, area) for area in fitting)
    if drawing_hits == page_hits and any(map(_is_panel, page.vertices)):
        raise ValueError(
            f"cannot tell whether the PNG shows the page or the drawing of "
            f"{page.name!r}, export it at 2x so that the box frames show"
        )
    return fitting[0] if drawing_hits >= page_hits else fitting[1]


def _sides_apart(a: Box, b: Box) -> tuple[float, float, float, float]:
    """Return how far each side of one box lies from the same side of another."""
    return a.x0 - b.x0, a.y0 - b.y0, a.x1 - b.x1, a.y1 - b.y1


def _colours(text: str) -> list[Colour]:
    """Read the CSS colours in a text, leaving out what is not a colour."""
    colours = []
    for word in re.findall(r"rgba?\([^)]*\)|#?\w+", text):
        if word.startswith("rgb"):
            channels = re.findall(r"[\d.]+%?", word)[:3]
            word = f"rgb({','.join(channels)})"
        try:
            colours.append(ImageColor.getrgb(word)[:3])
        except ValueError:
            continue
    return colours


def _text_colours(cell: Cell) -> list[Colour]:
    """Return the colours a label uses, from its style and its html."""
    base = _colours(cell.style.get("fontColor", ""))[:1] or [(0, 0, 0)]
    values = re.findall(
        r"(?<![-\w])color\s*[:=]\s*[\"']?(rgba?\([^)]*\)|#?\w+)", cell.value
    )
    return base + [colour for value in values for colour in _colours(value)]


def _is_panel(cell: Cell) -> bool:
    """True for a rectangle with a border and its label inside."""
    other = ("swimlane", "ellipse", "rhombus", "triangle", "shape")
    return (
        cell.framed
        and cell.style.get("strokeColor") != "none"
        and not any(key in cell.style for key in other)
        and not cell.number("rotation", 0)
        and cell.style.get("horizontal") != "0"
        and _label_inside(cell)
    )


def _text_mask(page: Page, cell: Cell, scale: float, size: Point) -> Image.Image:
    """Mark the pixels of a box that can only be its fill or its own text.

    Leaves out the frame, other cells drawn on the box, and arrows. In a zone
    only the band of its label counts.
    """
    box = cell.box
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    inset = cell.number("strokeWidth", 1) / 2 + 1
    radius = _corner_radius(cell)
    area = [inset * scale, inset * scale]
    area += [(box.w - inset) * scale - 1, (box.h - inset) * scale - 1]
    if area[2] <= area[0] or area[3] <= area[1]:
        return mask
    draw.rounded_rectangle(area, max(0, radius - inset) * scale, fill=255)

    others = [c for c in page.vertices if c is not cell and not c.box.holds(box)]
    if any(box.holds(c.box) and c.framed for c in others):
        room, _ = _text_room(cell)
        band = _insets(cell)[2] + _text_height(_lines(cell), room, True) + MIN_TOP
        if cell.style.get("verticalAlign") == "bottom":
            draw.rectangle([0, 0, size[0], (box.h - band) * scale], fill=0)
        else:
            draw.rectangle([0, band * scale, *size], fill=0)

    def local(point: Point) -> Point:
        return (point[0] - box.x0) * scale, (point[1] - box.y0) * scale

    for other in others:
        if box.overlaps(other.box):
            corners = (
                local((other.box.x0, other.box.y0)),
                local((other.box.x1, other.box.y1)),
            )
            draw.rectangle(corners, fill=0)
    for edge_id, path in page.paths.items():
        head = page.cells[edge_id].number("endSize", 6) + 4
        draw.line([local(p) for p in path], fill=0, width=round(2 * head * scale))
    return mask


def _text_gaps(
    page: Page, cell: Cell, image: Image.Image, area: Box
) -> tuple[float, float] | None:
    """Measure the gaps from a box's left and top side to its first text pixel."""
    scale = image.width / area.w
    left = round((cell.box.x0 - area.x0) * scale)
    top = round((cell.box.y0 - area.y0) * scale)
    size = round(cell.box.w * scale), round(cell.box.h * scale)
    if min(size) < 1:
        return None
    mask = _text_mask(page, cell, scale, size).tobytes()
    data = image.crop((left, top, left + size[0], top + size[1])).tobytes()
    pixels = list(zip(data[::3], data[1::3], data[2::3]))
    counts = Counter(compress(pixels, mask))
    if not counts:
        return None
    fill = counts.most_common(1)[0][0]
    colours = _text_colours(cell)

    def distance(pixel: Colour, colour: Colour) -> int:
        return sum((a - b) ** 2 for a, b in zip(pixel, colour))

    text = {
        p for p in counts if min(distance(p, c) for c in colours) < distance(p, fill)
    }
    found = [
        divmod(i, size[0])
        for i, (pixel, allowed) in enumerate(zip(pixels, mask))
        if allowed and pixel in text
    ]
    if not found:
        return None
    return min(x for _, x in found) / scale, min(y for y, _ in found) / scale


def check_padding(page: Page, png: Path) -> Iterator[Finding]:
    """Yield the text-padding findings of a page from its PNG export."""
    with Image.open(png) as source:
        image = Image.new("RGB", source.size, "white")
        rgba = source.convert("RGBA")
        image.paste(rgba, mask=rgba.getchannel("A"))
    area = _png_area(page, image)
    for cell in filter(_is_panel, page.vertices):
        gaps = _text_gaps(page, cell, image, area)
        if gaps is None:
            continue
        for side, gap, least in zip(("left", "top"), gaps, (MIN_LEFT, MIN_TOP)):
            if gap < least:
                detail = f"text starts {gap:.1f}px from the {side}, under {least}px"
                yield cell.id, "text-padding", detail


# --- command line -----------------------------------------------------------


def check_page(page: Page) -> list[Finding]:
    """Run the rules that need no render over one page."""
    findings = [f for i in page.paths for f in check_edge(page, page.cells[i])]
    findings += [f for cell in page.vertices for f in check_text(cell)]
    return findings + list(check_labels(page))


def pick_page(pages: Sequence[Page], number: int) -> Page:
    """Return page ``number`` of a file, counted from 1 as ``drawio -x -p`` does.

    Raises:
        ValueError: The file has no page with that number.
    """
    if not 1 <= number <= len(pages):
        count = f"{len(pages)} page" + ("" if len(pages) == 1 else "s")
        raise ValueError(f"page {number}: the file has {count}")
    return pages[number - 1]


def main(argv: Sequence[str] | None = None) -> int:
    """Check a file and return the exit code."""
    parser = argparse.ArgumentParser(description="Check the layout of a .drawio file.")
    parser.add_argument("file", type=Path, help="the .drawio file")
    parser.add_argument("--png", type=Path, help="PNG export of one page of the file")
    parser.add_argument(
        "--page",
        type=int,
        help="the page the PNG shows, counted from 1 like drawio -x -p (default 1)",
    )
    args = parser.parse_args(argv)
    if args.page is not None and args.png is None:
        parser.error("--page needs --png")
    try:
        pages = load(args.file)
        found = [(page.name, finding) for page in pages for finding in check_page(page)]
        if args.png:
            shown = pick_page(pages, 1 if args.page is None else args.page)
            found += [(shown.name, f) for f in check_padding(shown, args.png)]
    except (OSError, ValueError, ET.ParseError, zlib.error) as error:
        print(f"error: {args.file}: {error}", file=sys.stderr)
        return 2
    for name, (cell_id, rule, detail) in found:
        print(f"{name}:{cell_id}: {rule}: {detail}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
