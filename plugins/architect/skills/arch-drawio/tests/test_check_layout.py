"""Test the .drawio layout checker on synthetic diagrams and the examples."""

from __future__ import annotations

import base64
import importlib.util
import subprocess
import sys
import urllib.parse
import zlib
from pathlib import Path
from types import ModuleType
from xml.sax.saxutils import quoteattr

import pytest
from PIL import Image, ImageDraw

SKILL = Path(__file__).parent.parent
SCRIPT = SKILL / "scripts" / "check_layout.py"
EXAMPLES = sorted((SKILL / "assets").glob("*.drawio"))

PLAIN = "whiteSpace=wrap;html=1;strokeColor=#c3ccd7;fillColor=#ffffff;"
BOX = PLAIN + "align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;"
ORTHOGONAL = "edgeStyle=orthogonalEdgeStyle;html=1;"
RIGHT_TO_LEFT = "exitX=1;exitY=0.5;entryX=0;entryY=0.5;"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_layout", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


check_layout = _load()


def box(
    cell_id: str,
    x: float,
    y: float,
    w: float = 120,
    h: float = 60,
    value: str = "",
    style: str = PLAIN,
    parent: str = "1",
) -> str:
    """Return the XML of a vertex."""
    return (
        f'<mxCell id="{cell_id}" value={quoteattr(value)} style="{style}" '
        f'parent="{parent}" vertex="1"><mxGeometry x="{x}" y="{y}" width="{w}" '
        f'height="{h}" as="geometry"/></mxCell>'
    )


def edge(
    *points: tuple[float, float],
    style: str = RIGHT_TO_LEFT,
    source: str = "a",
    target: str = "b",
    base: str = ORTHOGONAL,
) -> str:
    """Return the XML of an edge from ``source`` to ``target`` over waypoints."""
    stops = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in points)
    return (
        f'<mxCell id="e" style="{base}{style}" parent="1" source="{source}" '
        f'target="{target}" edge="1"><mxGeometry relative="1" as="geometry">'
        f'<Array as="points">{stops}</Array></mxGeometry></mxCell>'
    )


def model(*cells: str) -> str:
    """Return an mxGraphModel with an 800x400 page."""
    return (
        '<mxGraphModel pageWidth="800" pageHeight="400"><root><mxCell id="0"/>'
        f'<mxCell id="1" parent="0"/>{"".join(cells)}</root></mxGraphModel>'
    )


@pytest.fixture
def drawio(tmp_path: Path):
    """Write cells to a one-page .drawio file."""

    def write(*cells: str) -> Path:
        path = tmp_path / "test.drawio"
        body = f'<diagram name="Page">{model(*cells)}</diagram>'
        path.write_text(f"<mxfile>{body}</mxfile>", encoding="utf-8")
        return path

    return write


@pytest.fixture
def findings(drawio):
    """Return the (cell id, rule, detail) findings for some cells."""

    def run(*cells: str) -> list[tuple[str, str, str]]:
        (page,) = check_layout.load(drawio(*cells))
        return check_layout.check_page(page)

    return run


# --- command line -----------------------------------------------------------


def test_output_format_and_exit_codes(
    drawio, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clean = drawio(box("a", 40, 40), box("b", 300, 40), edge())
    assert check_layout.main([str(clean)]) == 0
    assert capsys.readouterr().out == ""

    bad = drawio(box("a", 40, 40), box("mid", 200, 40), box("b", 400, 40), edge())
    assert check_layout.main([str(bad)]) == 1
    assert capsys.readouterr().out == (
        "Page:e: through-box: segment (160,70)-(400,70) crosses mid\n"
    )

    broken = tmp_path / "broken.drawio"
    for text in ("<mxfile><diagram>", "<html/>", "<mxfile><diagram>??</diagram>"):
        broken.write_text(text)
        assert check_layout.main([str(broken)]) == 2
    broken.write_text("<mxfile><diagram>!!!!</diagram></mxfile>")
    assert check_layout.main([str(broken)]) == 2
    assert check_layout.main([str(tmp_path / "missing.drawio")]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("error: ") == 5


def test_runs_as_a_script(drawio) -> None:
    path = drawio(box("a", 0, 0, 120, 60, "A title far too long for it", BOX))
    run = subprocess.run(
        [sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True
    )
    assert run.returncode == 1
    assert run.stdout.startswith("Page:a: text-wrap: title ")


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_examples_are_clean(path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert check_layout.main([str(path)]) == 0, capsys.readouterr().out


# --- reading ----------------------------------------------------------------


def test_compressed_page_and_object_wrapper(tmp_path: Path) -> None:
    wrapped = (
        '<UserObject id="mid" label="Middle"><mxCell style="html=1;" parent="1" '
        'vertex="1"><mxGeometry x="200" y="40" width="80" height="60" '
        'as="geometry"/></mxCell></UserObject>'
    )
    text = model(box("a", 40, 40), wrapped, box("b", 400, 40), edge())
    packer = zlib.compressobj(wbits=-15)
    packed = packer.compress(urllib.parse.quote(text).encode()) + packer.flush()
    path = tmp_path / "packed.drawio"
    path.write_text(
        f"<mxfile><diagram>{base64.b64encode(packed).decode()}</diagram></mxfile>"
    )
    (page,) = check_layout.load(path)
    assert page.name == "Page-1"
    assert page.cells["mid"].value == "Middle"
    assert [f[:2] for f in check_layout.check_page(page)] == [("e", "through-box")]


def test_coordinates_go_through_every_parent(drawio) -> None:
    path = drawio(
        box("outer", 100, 50, 400, 300),
        box("inner", 20, 40, 300, 200, parent="outer"),
        box("a", 15, 35, parent="inner"),
    )
    (page,) = check_layout.load(path)
    assert page.cells["a"].box == check_layout.Box(135, 125, 255, 185)


# --- edge routes ------------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "cell", "expected"),
    [
        ((300, 40), edge(), [(160, 70), (300, 70)]),
        ((300, 140), edge(), [(160, 70), (230, 70), (230, 170), (300, 170)]),
        (
            (300, 200),
            edge(style="exitX=1;exitY=0.5;entryX=0.5;entryY=0;"),
            [(160, 70), (360, 70), (360, 200)],
        ),
        (  # both ends on the right side: out by the default jetty and back
            (40, 200),
            edge(style="exitX=1;exitY=0.5;entryX=1;entryY=0.5;"),
            [(160, 70), (170, 70), (170, 230), (160, 230)],
        ),
        (  # an offset from a corner leaves by the side it lands on
            (300, 40),
            edge(style="exitX=1;exitY=0;exitDy=30;entryX=0;entryY=0.5;"),
            [(160, 70), (300, 70)],
        ),
        (  # no connection points: the centres of the facing sides
            (40, 200),
            edge(style=""),
            [(100, 100), (100, 200)],
        ),
        (
            (300, 140),
            edge((200, 170)),
            [(160, 70), (200, 70), (200, 170), (300, 170)],
        ),
        (  # an edge without an edge style is a straight line
            (300, 140),
            edge(base="html=1;"),
            [(160, 70), (300, 170)],
        ),
    ],
)
def test_edge_routes(drawio, target, cell: str, expected) -> None:
    path = drawio(box("a", 40, 40), box("b", *target), cell)
    (page,) = check_layout.load(path)
    assert page.paths["e"] == expected


def test_loop_without_waypoints_is_skipped(
    drawio, capsys: pytest.CaptureFixture[str]
) -> None:
    path = drawio(box("a", 40, 40), edge(style="", target="a"))
    assert check_layout.main([str(path)]) == 0
    assert "Page:e: skipped" in capsys.readouterr().err


def test_connection_point_in_the_centre_floats(drawio) -> None:
    centre = "exitX=0.5;exitY=0.5;entryX=0.5;entryY=0.5;"
    path = drawio(box("a", 40, 40), box("b", 300, 40), edge(style=centre))
    (page,) = check_layout.load(path)
    assert page.paths["e"] == [(160, 70), (300, 70)]


# --- along-frame ------------------------------------------------------------


@pytest.mark.parametrize(("x", "fires"), [(269, True), (268, False)])
def test_segment_beside_a_parallel_side(findings, x: int, fires: bool) -> None:
    """The arrow goes down at x=280 past the right side of ``near``."""
    found = findings(
        box("a", 40, 40),
        box("near", x - 60, 150, 60, 60),
        box("b", 400, 300),
        edge((280, 70), (280, 330)),
    )
    assert [f[:2] for f in found] == ([("e", "along-frame")] if fires else [])
    if fires:
        assert "runs 11px from the right side of near" in found[0][2]


@pytest.mark.parametrize(("dy", "fires"), [(10, True), (15, False)])
def test_edge_end_near_a_corner(findings, dy: int, fires: bool) -> None:
    style = f"exitX=1;exitY=0;exitDy={dy};entryX=0;entryY=0;entryDy=30;"
    found = findings(box("a", 40, 40), box("b", 300, 10 + dy), edge(style=style))
    assert [f[:2] for f in found] == ([("e", "along-frame")] if fires else [])
    if fires:
        assert "10px from a corner of a" in found[0][2]


def test_middle_of_a_small_box_is_not_near_its_corner(findings) -> None:
    assert not findings(box("a", 40, 40, 60, 20), box("b", 300, 40, 60, 20), edge())


@pytest.mark.parametrize(("offset", "fires"), [(11, True), (12, False)])
def test_short_segment(findings, offset: int, fires: bool) -> None:
    found = findings(box("a", 40, 40), box("b", 300, 40 + offset), edge())
    assert [f[:2] for f in found] == ([("e", "along-frame")] if fires else [])
    if fires:
        assert "is 11px long" in found[0][2]


# --- through-box ------------------------------------------------------------


@pytest.mark.parametrize(
    ("style", "y", "fires"),
    [(PLAIN, 40, True), (PLAIN + "checkIgnore=1;", 40, False), (PLAIN, 120, False)],
)
def test_arrow_through_a_box(findings, style: str, y: int, fires: bool) -> None:
    found = findings(
        box("a", 40, 40), box("mid", 200, y, style=style), box("b", 400, 40), edge()
    )
    assert [f[:2] for f in found] == ([("e", "through-box")] if fires else [])


def test_diagonal_arrow_through_a_box(findings) -> None:
    cells = box("a", 40, 40), box("mid", 220, 100), box("b", 400, 200)
    found = findings(*cells, edge(base="html=1;"))
    assert [f[:2] for f in found] == [("e", "through-box")]


@pytest.mark.parametrize("nested", [True, False])
def test_zones_around_the_ends_are_not_crossed(findings, nested: bool) -> None:
    """Both as parents of their boxes and as shapes drawn behind them."""
    parent, dx, dy = ("zone", 300, 20) if nested else ("1", 0, 0)
    found = findings(
        box("zone", 300, 20, 200, 120),
        box("a", 40, 60),
        box("b", 340 - dx, 60 - dy, parent=parent),
        edge(),
    )
    assert not found


def test_a_zone_that_holds_neither_end_is_crossed(findings) -> None:
    found = findings(
        box("a", 40, 60), box("zone", 200, 20, 200, 140), box("b", 440, 60), edge()
    )
    assert [f[:2] for f in found] == [("e", "through-box")]


# --- text-wrap --------------------------------------------------------------

TITLE = '<span style="font-weight:600">{}</span>'


def test_title_wrap(findings) -> None:
    style = BOX + "fontSize=13;"
    title = TITLE.format("Payment reconciliation service")
    ((cell_id, rule, detail),) = findings(box("a", 0, 0, 140, 60, title, style))
    assert (cell_id, rule) == ("a", "text-wrap")
    assert "wraps to 3 lines in 124px" in detail
    assert not findings(box("a", 0, 0, 240, 60, title, style))


def test_text_taller_than_its_box(findings) -> None:
    text = TITLE.format("Orders API") + "<br>one<br>two<br>three"
    ((_, rule, detail),) = findings(box("a", 0, 0, 140, 60, text, BOX))
    assert (rule, detail) == ("text-wrap", "text is 57.6px high, has 48px")
    assert not findings(box("a", 0, 0, 140, 80, text, BOX))


def test_subtitle_may_wrap_when_it_fits(findings) -> None:
    text = TITLE.format("Orders API") + "<br>accepts and stores the orders"
    assert not findings(box("a", 0, 0, 140, 70, text, BOX))


def test_text_without_wrapping_is_wider_than_its_cell(findings) -> None:
    style = "text;html=1;strokeColor=none;fillColor=none;spacing=0;"
    note = "blocked: a long note about commands"
    ((_, rule, detail),) = findings(box("a", 0, 0, 100, 20, note, style))
    assert rule == "text-wrap"
    assert detail.endswith("has 100px")
    assert not findings(box("a", 0, 0, 300, 20, note, style))


def test_heading_and_font_tags_change_the_size(findings) -> None:
    for text in ("<h1>Orders API</h1>", '<font size="6">Orders API</font>'):
        assert findings(box("a", 0, 0, 100, 60, text, BOX))
    assert not findings(box("a", 0, 0, 100, 60, "<h4>Orders API</h4>", BOX))


def test_text_that_fits_exactly(findings) -> None:
    style = PLAIN + "spacing=0;fontSize=14;"
    assert not findings(box("a", 0, 0, 120, 50.4, "one<br>two<br>three", style))


def test_label_outside_its_shape_is_not_measured(findings) -> None:
    style = "ellipse;html=1;verticalLabelPosition=bottom;verticalAlign=top;"
    assert not findings(box("a", 0, 0, 40, 40, "Order received by the shop", style))


def test_widths_come_from_the_vendored_fonts() -> None:
    fonts = {p.name for p in check_layout.FONTS.iterdir()}
    assert fonts == {
        "IBMPlexMono-Regular.ttf",
        "IBMPlexSans-Regular.ttf",
        "IBMPlexSans-SemiBold.ttf",
        "OFL.txt",
    }
    font = check_layout.Font
    assert check_layout._advance("i", font(10, family="IBM Plex Mono")) == 6
    regular, bold = (check_layout._advance("m", font(10, bold=b)) for b in (0, 1))
    assert regular < bold


# --- text-padding -----------------------------------------------------------


def _render(path: Path, left: float, top: float, scale: int = 2) -> Path:
    """Draw the 800x400 page: a zone with an arrow, and a box with text in it.

    The text is a bar that starts at the given gaps from the box's frame.
    """
    image = Image.new("RGB", (800 * scale, 400 * scale), "white")
    draw = ImageDraw.Draw(image)

    def rectangle(x: float, y: float, w: float, h: float, **colours: object) -> None:
        corners = [x * scale, y * scale, (x + w) * scale - 1, (y + h) * scale - 1]
        draw.rectangle(corners, **colours)

    rectangle(20, 20, 300, 200, fill="#eaf0f8", outline="#18202b", width=scale)
    rectangle(35, 55, 200, 60, fill="#ffffff", outline="#18202b", width=scale)
    rectangle(35 + left, 55 + top, 80, 10, fill="#18202b")
    rectangle(235, 84, 265, 2, fill="#18202b")
    png = path.with_suffix(".png")
    image.save(png)
    return png


@pytest.mark.parametrize(
    ("left", "top", "expected"),
    [
        (16, 12, []),
        (12, 8, []),
        (11, 12, ["text starts 11.0px from the left, under 12px"]),
        (16, 7, ["text starts 7.0px from the top, under 8px"]),
        (
            5,
            5,
            [
                "text starts 5.0px from the left, under 12px",
                "text starts 5.0px from the top, under 8px",
            ],
        ),
    ],
)
def test_text_padding(
    drawio,
    capsys: pytest.CaptureFixture[str],
    left: int,
    top: int,
    expected: list[str],
) -> None:
    colour = "fontColor=#18202b;strokeColor=#18202b;"
    path = drawio(
        box("zone", 20, 20, 300, 200, "", BOX + colour),
        box("a", 15, 35, 200, 60, "Orders API", BOX + colour, parent="zone"),
        box("b", 500, 55, 100, 60),
        edge(style="exitX=1;exitY=0.5;entryX=0;entryY=0.5;strokeColor=#18202b;"),
    )
    png = _render(path, left, top)
    code = check_layout.main([str(path), "--png", str(png)])
    lines = capsys.readouterr().out.splitlines()
    assert lines == [f"Page:a: text-padding: {detail}" for detail in expected]
    assert code == bool(expected)


def test_png_cropped_to_the_drawing(
    drawio, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = drawio(box("a", 100, 100, 200, 60, "Orders API", BOX))
    image = Image.new("RGB", (400, 120), "white")
    ImageDraw.Draw(image).rectangle([12, 24, 160, 44], fill="black")
    png = tmp_path / "crop.png"
    image.save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 1
    assert "6.0px from the left" in capsys.readouterr().out


@pytest.mark.parametrize("cropped", [True, False])
def test_png_of_a_drawing_shaped_like_its_page(
    drawio, tmp_path: Path, capsys: pytest.CaptureFixture[str], cropped: bool
) -> None:
    """The frames tell a 600x300 drawing from its 800x400 page."""
    path = drawio(
        box("a", 100, 50, 200, 60, "Orders API", BOX),
        box("b", 500, 290, 200, 60, "Billing API", BOX),
    )
    x0, y0, size = (100, 50, (600, 300)) if cropped else (0, 0, (800, 400))
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    for x, y in ((100 - x0, 50 - y0), (500 - x0, 290 - y0)):
        draw.rectangle([x, y, x + 199, y + 59], outline="#c3ccd7")
        draw.rectangle([x + 4, y + 12, x + 80, y + 22], fill="black")
    png = tmp_path / "same.png"
    image.save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 1
    detail = "text-padding: text starts 4.0px from the left, under 12px"
    assert capsys.readouterr().out.splitlines() == [
        f"Page:a: {detail}",
        f"Page:b: {detail}",
    ]

    Image.new("RGB", size, "white").save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 2


@pytest.mark.parametrize(
    ("font_colour", "label"),
    [
        ("#ffffff", "Orders API"),
        ("#fff", "Orders API"),
        ("white", "Orders API"),
        ("#000000", '<span style="color: rgb(255, 255, 255);">Orders API</span>'),
        ("#000000", '<font color="#ffffff">Orders API</font>'),
        ("#ffffff", '<span style="color:#12345">Orders API</span>'),
    ],
)
def test_light_text_on_a_dark_fill(
    drawio, tmp_path: Path, font_colour: str, label: str
) -> None:
    style = BOX + f"fillColor=#1d63b8;fontColor={font_colour};"
    path = drawio(box("a", 100, 100, 200, 60, label, style))
    image = Image.new("RGB", (200, 60), "#1d63b8")
    ImageDraw.Draw(image).rectangle([4, 12, 80, 22], fill="white")
    png = tmp_path / "dark.png"
    image.save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 1


def test_unreadable_or_foreign_png(drawio, tmp_path: Path) -> None:
    path = drawio(box("a", 100, 100, 200, 60, "Orders API", BOX))
    png = tmp_path / "other.png"
    assert check_layout.main([str(path), "--png", str(png)]) == 2
    Image.new("RGB", (100, 300), "white").save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 2


@pytest.mark.parametrize(
    ("stroke", "size", "margin"),
    [
        (1, (464, 64), 2),
        (1, (925, 125), 1.25),
        (1, (234, 34), 4),
        (4, (306, 206), 3),
        (4, (610, 410), 2.5),
    ],
)
def test_png_with_the_export_margin(
    drawio, stroke: int, size: tuple[int, int], margin: float
) -> None:
    """draw.io's PNGs of a 460x60 box at 1x, 2x and 0.5x and of a 300x200 box at
    1x and 2x, as measured: the drawing grows by a margin of a few pixels."""
    w, h = (460, 60) if stroke == 1 else (300, 200)
    style = BOX + f"strokeWidth={stroke};"
    (page,) = check_layout.load(drawio(box("a", 100, 100, w, h, "", style)))
    area = check_layout._png_area(page, Image.new("RGB", size, "white"))
    grown = (100 - margin, 100 - margin, 100 + w + margin, 100 + h + margin)
    assert (area.x0, area.y0, area.x1, area.y1) == pytest.approx(grown)


@pytest.mark.parametrize(
    ("size", "inner"), [((470, 70), False), ((400, 64), False), ((470, 70), True)]
)
def test_png_beyond_the_export_margin(
    drawio,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    size: tuple[int, int],
    inner: bool,
) -> None:
    """A margin wider than half the stroke on the drawing's bounds and 3px is no
    export of the drawing; a thick stroke inside the drawing does not widen it."""
    thick = box("b", 200, 110, 40, 40, "", BOX + "strokeWidth=10;")
    path = drawio(box("a", 100, 100, 460, 60, "", BOX), *([thick] if inner else []))
    png = tmp_path / "wide.png"
    Image.new("RGB", size, "white").save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 2
    assert "fits neither the page nor the drawing" in capsys.readouterr().err


@pytest.mark.parametrize(("size", "margin"), [((804, 404), 2), ((1605, 805), 1.25)])
def test_png_of_a_drawing_that_fills_its_page(
    drawio, size: tuple[int, int], margin: float
) -> None:
    """A drawing as large as its page is the drawing, margin included, without
    weighing the frames: the page differs from it only by the margin."""
    a = box("a", 0, 0, 200, 60, "Orders API", BOX)
    b = box("b", 600, 340, 200, 60, "Billing API", BOX)
    (page,) = check_layout.load(drawio(a, b))
    image = Image.new("RGB", size, "white")
    area = check_layout._png_area(page, image)
    grown = (-margin, -margin, 800 + margin, 400 + margin)
    assert (area.x0, area.y0, area.x1, area.y1) == pytest.approx(grown)


def test_text_padding_through_the_export_margin(
    drawio, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A 1x PNG of a 200x60 box is 204x64: text 13px from the PNG's left edge
    is 11px from the frame."""
    path = drawio(box("a", 100, 100, 200, 60, "Orders API", BOX))
    image = Image.new("RGB", (204, 64), "white")
    ImageDraw.Draw(image).rectangle([13, 14, 80, 24], fill="black")
    png = tmp_path / "margin.png"
    image.save(png)
    assert check_layout.main([str(path), "--png", str(png)]) == 1
    detail = "text-padding: text starts 11.0px from the left, under 12px"
    assert capsys.readouterr().out.splitlines() == [f"Page:a: {detail}"]


# --- --page -----------------------------------------------------------------


def _two_pages(tmp_path: Path) -> tuple[Path, Path]:
    """Write a two-page file and a cropped PNG of either page's one box.

    Both pages hold one 200x60 box, so the PNG fits either; its text starts
    6px from the left of the frame.
    """
    first = model(box("x", 400, 300, 200, 60, "Billing API", BOX))
    second = model(box("a", 100, 100, 200, 60, "Orders API", BOX))
    path = tmp_path / "two.drawio"
    path.write_text(
        f'<mxfile><diagram name="First">{first}</diagram>'
        f'<diagram name="Second">{second}</diagram></mxfile>',
        encoding="utf-8",
    )
    image = Image.new("RGB", (400, 120), "white")
    ImageDraw.Draw(image).rectangle([12, 24, 160, 44], fill="black")
    png = tmp_path / "two.png"
    image.save(png)
    return path, png


@pytest.mark.parametrize(
    ("page", "expected"),
    [(None, "First:x"), ("1", "First:x"), ("2", "Second:a")],
)
def test_page_picks_the_page_the_png_shows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], page: str | None, expected: str
) -> None:
    path, png = _two_pages(tmp_path)
    argv = [str(path), "--png", str(png)] + (["--page", page] if page else [])
    assert check_layout.main(argv) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"{expected}: text-padding: text starts 6.0px from the left, under 12px"
    ]


@pytest.mark.parametrize("page", ["0", "3", "-1"])
def test_page_outside_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], page: str
) -> None:
    path, png = _two_pages(tmp_path)
    assert check_layout.main([str(path), "--png", str(png), "--page", page]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"error: {path}: page {page}: the file has 2 pages\n"


def test_page_of_a_one_page_file(drawio, capsys: pytest.CaptureFixture[str]) -> None:
    path = drawio(box("a", 100, 100, 200, 60, "Orders API", BOX))
    png = path.with_suffix(".png")
    Image.new("RGB", (200, 60), "white").save(png)
    assert check_layout.main([str(path), "--png", str(png), "--page", "2"]) == 2
    assert capsys.readouterr().err.endswith("page 2: the file has 1 page\n")


def test_page_needs_a_png(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path, _ = _two_pages(tmp_path)
    with pytest.raises(SystemExit) as stop:
        check_layout.main([str(path), "--page", "2"])
    assert stop.value.code == 2
    assert "--page needs --png" in capsys.readouterr().err


# --- label-overlap ----------------------------------------------------------

ABOVE = "verticalAlign=bottom;spacingBottom=2;"  # a label just above its line
ZONE = "whiteSpace=wrap;html=1;strokeColor=#c3ccd7;fillColor=#eaf0f8;"
NOTE = "text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=top;"


def labelled(
    cell_id: str,
    value: str,
    source: str,
    target: str,
    style: str = RIGHT_TO_LEFT + ABOVE,
    x: float = 0,
    offset: tuple[float, float] | None = None,
) -> str:
    """Return the XML of an edge with a label at ``x`` and an ``offset`` point."""
    shift = f'<mxPoint x="{offset[0]}" y="{offset[1]}" as="offset"/>' if offset else ""
    return (
        f'<mxCell id="{cell_id}" value={quoteattr(value)} style="{ORTHOGONAL}{style}" '
        f'parent="1" source="{source}" target="{target}" edge="1">'
        f'<mxGeometry x="{x}" relative="1" as="geometry">{shift}</mxGeometry></mxCell>'
    )


def _flow() -> list[str]:
    """Two boxes 280px apart, joined at y=270; a zone's left side at x=300."""
    return [
        box("zone", 300, 100, 300, 300, style=ZONE),
        box("a", 40, 240),
        box("b", 440, 240),
    ]


def _overlaps(found: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    return [(cell, detail) for cell, rule, detail in found if rule == "label-overlap"]


@pytest.mark.parametrize(
    ("x", "offset", "fires"),
    [(0, None, True), (0.6, None, False), (0, (80, 0), False), (0, (0, -40), True)],
)
def test_edge_label_over_a_frame(findings, x: float, offset, fires: bool) -> None:
    """In the middle of the route the label sits on the zone's side."""
    cells = _flow() + [labelled("e", "publishes", "a", "b", x=x, offset=offset)]
    expected = [("e", "label 'publishes' crosses the frame of zone")]
    assert _overlaps(findings(*cells)) == (expected if fires else [])


def test_label_follows_the_route(findings) -> None:
    """x=-1 puts the label at the source end, on the frame of box a."""
    cells = _flow() + [labelled("e", "publishes", "a", "b", x=-1)]
    assert _overlaps(findings(*cells)) == [
        ("e", "label 'publishes' crosses the frame of a")
    ]


def test_anchor_on_a_route() -> None:
    route = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0)]
    geometry = check_layout.ET.fromstring(
        '<mxGeometry x="-0.5" y="10" relative="1">'
        '<mxPoint x="3" y="4" as="offset"/></mxGeometry>'
    )
    assert check_layout._anchor_on(route, geometry) == (53.0, -6.0)
    for x, point in ((-1, (0.0, 0.0)), (0, (100.0, 0.0)), (1, (100.0, 100.0))):
        at = check_layout.ET.fromstring(f'<mxGeometry x="{x}" relative="1"/>')
        assert check_layout._anchor_on(route, at) == point


@pytest.mark.parametrize("offset", [None, (100, 0)])
def test_edge_label_across_another_edge(findings, offset) -> None:
    """A vertical edge at x=300 runs through a label left in the middle."""
    cells = [
        box("a", 40, 240),
        box("b", 440, 240),
        box("c", 270, 40, 60, 40),
        box("d", 270, 420, 60, 40),
        labelled("e", "publishes", "a", "b", offset=offset),
        labelled("v", "", "c", "d", "exitX=0.5;exitY=1;entryX=0.5;entryY=0;"),
    ]
    expected = [("e", "label 'publishes' crosses edge v")]
    assert _overlaps(findings(*cells)) == (expected if offset is None else [])


CENTRED = "align=center;verticalAlign=middle;"


@pytest.mark.parametrize(
    ("style", "offset", "fires"),
    [
        (CENTRED, None, True),
        (CENTRED, (0, 60), True),
        ("", None, False),
        ("", (-30, 0), True),
    ],
)
def test_edge_label_cell(findings, style: str, offset, fires: bool) -> None:
    """An edgeLabel child sits on its edge's route; without align keys draw.io
    starts it right of and below its anchor, as for text."""
    shift = f'<mxPoint x="{offset[0]}" y="{offset[1]}" as="offset"/>' if offset else ""
    child = (
        f'<mxCell id="lbl" value="retries" style="edgeLabel;html=1;{style}" '
        'parent="e" vertex="1" connectable="0"><mxGeometry relative="1" '
        f'as="geometry">{shift}</mxGeometry></mxCell>'
    )
    cells = _flow() + [labelled("e", "", "a", "b"), child]
    expected = [("lbl", "label 'retries' crosses the frame of zone")]
    assert _overlaps(findings(*cells)) == (expected if fires else [])


EVENT = "shape=mxgraph.bpmn.event;perimeter=ellipsePerimeter;outline=standard;"
GATEWAY = "shape=mxgraph.bpmn.gateway2;perimeter=rhombusPerimeter;gwType=exclusive;"


@pytest.mark.parametrize(
    ("shape", "at", "fires"),
    [
        ("rhombus;", (270, 195), False),
        ("rhombus;", (250, 205), True),
        ("ellipse;", (270, 195), False),
        ("rounded=1;arcSize=50;", (352, 190), False),
        ("rounded=1;arcSize=50;", (275, 192), True),
        ("rotation=45;", (282, 185), False),
        ("", (270, 195), True),
        (EVENT, (270, 195), False),
        (EVENT, (250, 205), True),
        (GATEWAY, (270, 195), False),
        (GATEWAY, (250, 205), True),
        ("shape=tapeData;perimeter=ellipsePerimeter;", (270, 195), False),
        ("shape=tapeData;perimeter=ellipsePerimeter;", (272, 266), True),
        ("shape=mindmapBang;perimeter=ellipsePerimeter;", (270, 195), True),
        ("shape=tapeData;perimeter=ellipsePerimeter;flipH=1;", (184, 266), True),
        (
            "shape=tapeData;perimeter=ellipsePerimeter;direction=south;",
            (180, 264),
            True,
        ),
    ],
)
def test_label_against_the_drawn_outline(
    findings, shape: str, at: tuple[int, int], fires: bool
) -> None:
    """A label in a corner of a shape's bounding box clears a diamond, a circle,
    a pill's round end, a turned square and BPMN palette shapes drawn round or
    as a diamond; it crosses a plain rectangle, the tail of Tape Data, also
    flipped or turned (then its rectangle), and a shape drawn past its
    perimeter, which counts as its rectangle."""
    size = (160, 60) if "arcSize" in shape else (80, 80)
    cells = [
        box("s", 200, 200, *size, style=PLAIN + shape),
        box("note", *at, 40, 16, "Yes", NOTE),
    ]
    expected = [("note", "text 'Yes' crosses the frame of s")]
    assert _overlaps(findings(*cells)) == (expected if fires else [])


@pytest.mark.parametrize(
    ("style", "radius"),
    [
        ("rounded=1;absoluteArcSize=1;", 10),
        ("rounded=1;absoluteArcSize=1;arcSize=30;", 15),
        ("rounded=1;absoluteArcSize=1;arcSize=400;", 50),
        ("rounded=1;", 15),
        ("rounded=1;arcSize=30;", 30),
        ("", 0),
    ],
)
def test_corner_radius(drawio, style: str, radius: float) -> None:
    """draw.io's corner radius of a 200x100 box: half of arcSize, 20 by default,
    with absoluteArcSize=1, else arcSize percent of the shorter side, 15 by
    default."""
    (page,) = check_layout.load(drawio(box("a", 0, 0, 200, 100, style=PLAIN + style)))
    assert check_layout._corner_radius(page.cells["a"]) == pytest.approx(radius)


@pytest.mark.parametrize(
    ("position", "at", "fires"),
    [
        ("", (180, 120), False),
        ("labelPosition=right;", (180, 120), True),
        ("", (320, 110), False),
        ("verticalLabelPosition=top;", (320, 110), True),
    ],
)
def test_free_text_label_position(
    findings, position: str, at: tuple[int, int], fires: bool
) -> None:
    """labelPosition=right moves the text one width right, onto the zone's left
    side; verticalLabelPosition=top one height up, onto its top side."""
    cells = _flow() + [box("note", *at, 100, 20, "A note", NOTE + position)]
    expected = [("note", "text 'A note' crosses the frame of zone")]
    assert _overlaps(findings(*cells)) == (expected if fires else [])


def test_edges_at_the_text_and_hidden_edges_do_not_count(findings) -> None:
    cells = [
        box("a", 40, 240),
        box("note", 200, 262, 160, 20, "A note on the line", NOTE),
        box("b", 440, 240),
        labelled("in", "", "a", "note"),
        labelled("e", "", "a", "b", RIGHT_TO_LEFT + "strokeColor=none;"),
    ]
    assert _overlaps(findings(*cells)) == []


@pytest.mark.parametrize(("x", "fires"), [(250, True), (320, False)])
def test_free_text_straddling_a_frame(findings, x: int, fires: bool) -> None:
    cells = _flow() + [box("note", x, 120, 160, 20, "A note on the zone", NOTE)]
    expected = [("note", "text 'A note on the zone' crosses the frame of zone")]
    assert _overlaps(findings(*cells)) == (expected if fires else [])


def test_free_text_across_an_edge(findings) -> None:
    cells = [
        box("a", 40, 240),
        box("b", 440, 240),
        box("note", 200, 262, 160, 20, "A note on the line", NOTE),
        labelled("e", "", "a", "b"),
    ]
    assert _overlaps(findings(*cells)) == [
        ("note", "text 'A note on the line' crosses edge e")
    ]


def test_check_ignore_skips_the_label(findings) -> None:
    ignored = RIGHT_TO_LEFT + ABOVE + "checkIgnore=1;"
    cells = _flow() + [
        labelled("e", "publishes", "a", "b", style=ignored),
        box("note", 250, 120, 160, 20, "A note on the zone", NOTE + "checkIgnore=1;"),
    ]
    assert _overlaps(findings(*cells)) == []
