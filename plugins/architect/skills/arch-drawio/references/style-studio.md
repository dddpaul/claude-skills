# Studio Style Preset

A restrained draw.io look: white boxes on lightly tinted zones, IBM Plex type, and colour kept for meaning only. Red marks refused paths and losses, violet marks boxes that hold a secret, amber marks gates and masking, green marks the trusted path; blue arrows are the main path, grey ones are secondary. Use it when the user asks for "studio style" or the "studio preset". Worked examples:

| Example | File |
|---------|------|
| Zones, boxes, fence, coloured edges, legend, step circles ("Who reads what") | [assets/studio-example.drawio](../assets/studio-example.drawio) |
| Kafka platform: group, chips, data stores, person, async and two-way edges | [assets/studio-kafka-example.drawio](../assets/studio-kafka-example.drawio) |
| BPMN order process | [assets/studio-bpmn-example.drawio](../assets/studio-bpmn-example.drawio) |

All grid, spacing and routing rules from SKILL.md still apply: 10px grid for geometry, waypoints and label offsets, 40px horizontal and 30px vertical gaps, explicit entry and exit points, no edge through a box.

**Grid exception.** Box sizes, zone positions and waypoints stay on the 10px grid. Three things may be off it:

- a box in a zone, because of its 15px and 35px offsets (see [Padding grid](#padding-grid));
- the centre line of an arrow corridor between two columns, which runs exactly midway between them;
- the run of an arrow into or out of a box placed by those offsets, which keeps the line of the box's connection point so that it stays straight.

## Palette

Light only. Use these seventeen values and nothing else.

| Token | Hex | Use |
|-------|-----|-----|
| panel | #ffffff | canvas background, box fill |
| fg | #18202b | box titles, BPMN event and gateway strokes |
| muted | #5a6575 | subtitles, zone labels, code labels |
| line | #c3ccd7 | plain box strokes, external and repo zone strokes |
| ext | #eaf0f8 | external zone fill |
| int | #e9f4ec | internal zone fill |
| repo | #f1efe9 | repository / data zone fill |
| gate | #d08700 | boxes that check or transform what passes, masked edges, fence zone, fence notes |
| gate-fill | #fff6e0 | gate box fill |
| secret | #6f4bb0 | boxes and stores that hold a secret (password, key) |
| secret-fill | #f4effb | secret box and store fill |
| deny | #b3362b | refused paths and losses only: their edges, chips, error ends and deny boxes |
| deny-fill | #fbebe9 | deny box fill |
| ok | #2c7a4b | trusted edges, internal zone stroke |
| path | #1d63b8 | the main request path's edges |
| side | #8a94a3 | secondary edges |
| bg | #f4f6f8 | optional page background around the diagram |

Set `background="#ffffff"` on `mxGraphModel` (or `#f4f6f8` when the diagram sits on a page of its own).

## Fonts

| Role | Font | Style fragment |
|------|------|----------------|
| All diagram text | IBM Plex Sans 400 and 600 | `fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;` |
| Code labels: globs, commands, file names, topics | IBM Plex Mono 400 | `fontFamily=IBM Plex Mono;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BMono%3A400;` |
| Diagram title, if any | IBM Plex Sans Condensed 600 | `fontFamily=IBM Plex Sans Condensed;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%2BCondensed%3A600;` |

`fontSource` is the URL-encoded Google Fonts CSS URL, so the diagram renders where the font is not installed. Every style string below already carries the right fragment.

## Translation choices

The style was first drawn as SVG. These are the decisions made when moving it to mxGraph:

| Topic | Choice |
|-------|--------|
| Semibold | Titles and labels are html labels with `<span style="font-weight:600">…</span>`. The Sans `fontSource` loads the 400 and 600 faces, so the 600 face is used, not a synthetic bold. `fontStyle=1` is used only for the digit in a step circle, whose label is plain text. |
| Letter-spacing, two-line text | Need `html=1`. Zone labels are `<span style="font-weight:600;letter-spacing:.08em">LABEL</span>`; box text is title, `<br>`, then a subtitle span. |
| Mono text | `fontSource` is per cell and a font named only inside an html label is not loaded. So every Mono text (a code line, a chip, a code note, a code edge label) is its own cell whose style sets `fontFamily=IBM Plex Mono` and the Mono `fontSource`. |
| Corner radius | `absoluteArcSize=1` with `arcSize` read as a diameter: 20, 16, 12 and 8 give the 10, 8, 6 and 4px radii. The person pill is the exception: `arcSize=50` without `absoluteArcSize`. |
| Text inset | The 16px and 12px insets come from `spacing=0;spacingLeft=16;spacingTop=12`, not from the geometry. A code line inside a box is a text cell with the box's x and width, so its 16px inset matches the title. |
| Zone label position | `verticalAlign=top;spacingTop=12` for the top-left label of a zone or group. The fence uses `verticalAlign=bottom;spacingBottom=12` for its bottom-left label. Zone labels stay muted, the fence one included. |
| Arrowheads | `endArrow=block;endFill=1;endSize=9`; the head takes the edge's `strokeColor`. Check the size against a render. |
| Edge labels | `labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2` puts the label just above a horizontal run. On a vertical run add `verticalAlign=middle;align=left;spacingBottom=0;spacingLeft=6` to put it just to the right. A label stays at relative `x=0`; move it with an on-grid `offset` point, or use a free text cell on the grid. The one off-grid offset is (0, 36), for a two-line label below a run (see Edge labels). |
| Dashes | `dashPattern` counts in stroke widths, so values are given as in the spec. |
| Stroke widths | Fractional widths (1.2, 1.5, 1.6) go straight into `strokeWidth`. |

## Layout check

Before output, run the checker from the skill folder and fix what it reports:

```bash
uv run scripts/check_layout.py diagram.drawio
uv run scripts/check_layout.py diagram.drawio --png diagram-2.png --page 2
```

It finds arrows through boxes or closer than 12px to a frame, titles that wrap, text taller than its box, and labels with a frame or another arrow running through them (`label-overlap`). With a PNG export of one page (`--page`, counted from 1, default 1) it also measures the gap from each frame to its text: at least 12px on the left and 8px at the top. SKILL.md explains the rules under Validation and how to export each page under Render.

## Slide page

For a diagram meant for a slide, set `pageWidth="1720" pageHeight="968"` on `mxGraphModel` (16:9). A PNG export is cropped to the drawing by default, so spread the content over the whole page and check the exported file: its width divided by its height is between 1.7 and 1.8.

## Uniform elements

Elements of one kind look alike:

- One naming pattern: if one pod is `portal-ui`, every pod is named that way (`orders-api`, `api-gateway`), not "Orders service" next to it.
- The same set of facts on each: if one pod shows a replica count, every pod shows it, the gateway's included.

## Padding grid

One set of offsets for every diagram, so that titles in a row sit on one line and columns share their edges:

| What | Offset |
|------|--------|
| Text in a box, a zone or a group | 16px from the left, 12px from the top, top-aligned (a fence label: 12px from the bottom) |
| Box in a zone, left and right | 15px inside the zone's sides |
| Box in a zone, top | 35px below the zone's top, under the zone label |
| Technology line in a box | 6px below the title or body text |

- A column of boxes in a zone is 30px narrower than the zone. In a row, the first box is 15px from the left side and the last one 15px from the right side.
- 15px and 35px are also the minimum: a box may sit deeper to line up with a neighbour outside the zone, never closer to the border.
- A group, a data store, a chip or a nested zone in a zone follows the same offsets, and so does whatever sits in a group or a fence. A fence has its label at the bottom, so it also keeps 35px free above its bottom side.
- Make the zone the `parent` of its boxes: their geometry is then relative, and the offsets read as `x="15" y="35"`.

## Zones

Rounded rectangles, 10px radius. The label sits top-left, 16px in and 12px down: 10.5px, semibold, uppercase, muted, letter-spacing .08em. Value: `<span style="font-weight:600;letter-spacing:.08em">EXTERNAL MODELS</span>`.

| Zone | Fill | Stroke | Dash |
|------|------|--------|------|
| external | ext | line, 1 | 5 4 |
| internal | int | ok, 1 | solid |
| repo | repo | line, 1 | solid |
| fence | none | gate, 1 | 3 4; label bottom-left |

```text
external:
rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=#eaf0f8;strokeColor=#c3ccd7;strokeWidth=1;dashed=1;dashPattern=5 4;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

internal:
rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=#e9f4ec;strokeColor=#2c7a4b;strokeWidth=1;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

repo:
rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=#f1efe9;strokeColor=#c3ccd7;strokeWidth=1;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

fence:
rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#d08700;strokeWidth=1;dashed=1;dashPattern=3 4;align=left;verticalAlign=bottom;spacing=0;spacingLeft=16;spacingBottom=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Zone label text style alone (for a free label cell, or appended to a group):

```text
align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Draw a fence after the zones it overlaps; it has no fill, so it never hides them.

## Boxes

Rounded rectangles, 6px radius, text left-aligned 16px in and top-aligned 12px down, whatever the amount of text. Title 13px semibold fg; under it a subtitle at 11.5px muted, or a code line at 11px IBM Plex Mono muted.

| Box | Fill | Stroke | Width |
|-----|------|--------|-------|
| plain | panel | line | 1.2 |
| secret | secret-fill | secret | 1.6 |
| deny | deny-fill | deny | 1.6 |
| gate | gate-fill | gate | 2 |

```text
plain:
rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1.2;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;spacingRight=8;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

secret:
rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=#f4effb;strokeColor=#6f4bb0;strokeWidth=1.6;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;spacingRight=8;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

deny:
rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=#fbebe9;strokeColor=#b3362b;strokeWidth=1.6;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;spacingRight=8;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

gate:
rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=#fff6e0;strokeColor=#d08700;strokeWidth=2;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;spacingRight=8;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Box title and subtitle (the box's `value`, html-escaped in the XML attribute):

```html
<span style="font-weight:600">Claude Code</span><br><span style="font-size:11.5px;color:#5a6575">left pane · Anthropic</span>
```

A technology line names what the box is built with (language, framework, product). Set it 6px apart from the title and body text by a wrapper `div`, without a `<br>` before it; a box with a title and a technology line is 60px high:

```html
<span style="font-weight:600">Orders API</span><div style="margin-top:6px"><span style="font-size:11.5px;color:#5a6575">Java 21 · Spring</span></div>
```

A box with a code line instead of a subtitle: the box holds only the title, and the code line is a separate cell 30px below the box top, same x and width, 20px high:

```text
code label:
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacing=0;spacingLeft=16;fontSize=11;fontColor=#5a6575;fontFamily=IBM Plex Mono;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BMono%3A400;
```

A free code note (centred, e.g. a cluster setting) uses the same style with `align=center` and no `spacingLeft`.

## Edges

Straight or orthogonal, filled triangle arrowhead in the edge colour.

| Edge | Colour | Width | Meaning |
|------|--------|-------|---------|
| path | path | 1.6 | the main request path |
| side | side | 1.5 | a secondary flow |
| deny | deny | 1.6 | a path that is refused |
| ok | ok | 1.6 | trusted, allowed path |
| gate | gate | 1.6 | passes a control; the output is masked |

An arrow is coloured by its place in the path, not by the role of the boxes it joins: an arrow into a gate or a secret box is still `path` or `side`.

```text
path:
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;strokeColor=#1d63b8;strokeWidth=1.6;fontSize=11.5;fontColor=#1d63b8;labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

side:
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;strokeColor=#8a94a3;strokeWidth=1.5;fontSize=11.5;fontColor=#8a94a3;labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

deny:
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;strokeColor=#b3362b;strokeWidth=1.6;fontSize=11.5;fontColor=#b3362b;labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

ok:
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;strokeColor=#2c7a4b;strokeWidth=1.6;fontSize=11.5;fontColor=#2c7a4b;labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

gate:
edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;strokeColor=#d08700;strokeWidth=1.6;fontSize=11.5;fontColor=#d08700;labelBackgroundColor=none;verticalAlign=bottom;spacingBottom=2;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Add the exit and entry points (`exitX=1;exitY=0.5;entryX=0;entryY=0.5;`) after the base string. To leave a zone at a point that is not a fraction of its size, use `exitDx` / `exitDy` from a corner, e.g. `exitX=1;exitY=0;exitDy=70`.

### Edge labels

The edge's `value` is its label: 11.5px IBM Plex Sans in the edge colour, just above the line, no background. The edge styles above already carry it. Variants appended to the edge style:

```text
edge label on a vertical run (just to the right of the line):
verticalAlign=middle;align=left;spacingBottom=0;spacingLeft=6;

code-like edge label (a flag, a tool name):
fontSize=11;fontColor=#5a6575;fontFamily=IBM Plex Mono;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BMono%3A400;
```

A two-line label can also go below a horizontal run: keep the edge style and set the label's offset to (0, 36). The label is anchored by its bottom edge, so 36px puts both lines just under the line:

```xml
<mxGeometry relative="1" as="geometry"><mxPoint x="0" y="36" as="offset"/></mxGeometry>
```

A code-like label replaces the Sans font, so append its fragment after the edge style (later keys win). A label that does not land where it should is a free text cell on the grid instead, in the edge colour.

### Step numbers

When the order of steps matters, number the arrows. A step number is a 20x20 circle in the arrow's colour with a white digit; `fillColor` is the `strokeColor` of its edge (here a path edge):

```text
step circle (value: 1):
ellipse;aspect=fixed;html=1;checkIgnore=1;fillColor=#1d63b8;strokeColor=none;fontColor=#ffffff;fontSize=11;fontStyle=1;align=center;verticalAlign=middle;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

- The circle is its own cell, drawn after the edges and centred on a straight segment of the arrow, never on its end or on a bend.
- It keeps at least 12px clear of the arrowhead. The head is about 13px long, so the circle ends at least 25px before the arrow's tip, and a segment that carries a circle is at least 60px long.
- `checkIgnore=1` tells the layout checker (see [Layout check](#layout-check)) that the circle sits on the arrow on purpose. draw.io ignores the key.
- An edge label above the same segment moves up with offset (0, -10), so that it clears the circle.
- The same circle, same colour and digit, marks the step in a text legend inside a box.

### Free notes and title

```text
free note (e.g. inside a fence, in gate colour; use the edge colour for a label cell):
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacing=0;fontSize=11.5;fontColor=#d08700;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

diagram title (value: <span style="font-weight:600">Title</span>):
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacing=0;fontSize=18;fontColor=#18202b;fontFamily=IBM Plex Sans Condensed;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%2BCondensed%3A600;
```

The 18px title size is this preset's choice; the original figure had no title.

## Architecture kinds

For Kafka, Camunda 8 and C4 container diagrams. Same palette, same fonts.

| Kind | Shape | Fill | Stroke | Text |
|------|-------|------|--------|------|
| group | rounded rectangle, 8px radius | panel | line, 1 | zone-label style, top-left |
| data store | `shape=cylinder3`, `size=10` | panel (secret: secret-fill) | line, 1.2 (secret: secret, 1.6) | box title and subtitle, centred |
| chip | rounded rectangle, 4px radius, 30px high | panel | line, 1 | 11px IBM Plex Mono muted, centred |
| chip, deny | same as chip | panel | deny, 1 | 11px IBM Plex Mono in deny |
| person | pill | panel | line, 1.2 | box title and subtitle, centred |

- A **group** sits inside a zone and holds boxes, chips and data stores: a Kafka or Zeebe cluster, a Kubernetes namespace.
- A **chip** is a topic, queue, partition or other named channel. A coloured chip colours its text and border together. Chip text is plain (no html spans): the cell's own Mono font renders it.
- A **person** is a user or role (C4 person). It sits outside the zones.

```text
group:
rounded=1;absoluteArcSize=1;arcSize=16;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=10.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

data store:
shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1.2;align=center;verticalAlign=middle;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

data store, secret:
shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;whiteSpace=wrap;html=1;fillColor=#f4effb;strokeColor=#6f4bb0;strokeWidth=1.6;align=center;verticalAlign=middle;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

chip:
rounded=1;absoluteArcSize=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1;align=center;verticalAlign=middle;fontSize=11;fontColor=#5a6575;fontFamily=IBM Plex Mono;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BMono%3A400;

chip, deny:
rounded=1;absoluteArcSize=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#b3362b;strokeWidth=1;align=center;verticalAlign=middle;fontSize=11;fontColor=#b3362b;fontFamily=IBM Plex Mono;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BMono%3A400;

person:
rounded=1;arcSize=50;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1.2;align=center;verticalAlign=middle;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Put a chip and the box it is joined to on one centre line, so that the edge between them runs straight. A 60px box placed 35px below the top of its zone and a 30px chip on the 10px grid both have centres that end in 5; when both start on the grid, make the box 50px high.

### Edge modifiers

Append to any edge kind. The two dashes are not interchangeable: `4 3` means asynchronous and nothing else.

| Modifier | Style | Meaning |
|----------|-------|---------|
| async | `dashed=1;dashPattern=4 3;` | asynchronous message or event (publishes, consumes) |
| alternative path | `dashed=1;dashPattern=8 4;` | another way to the same place, in the main path's colour (e.g. a direct entry that bypasses a gateway) |
| two-way | `startArrow=block;startFill=1;startSize=9;` | replication, Raft, sync both ways |

## BPMN kinds

| Element | Shape | Fill | Stroke | Label |
|---------|-------|------|--------|-------|
| start event | circle 40x40 | panel | fg, 1.5 | below, 11.5px muted, centred |
| end event | circle 40x40 | panel | fg, 3 | below, 11.5px muted, centred |
| error end event | circle 40x40 | panel | deny, 3 | below, 11.5px in deny, centred |
| task | rounded rectangle, 6px radius, 120x60 | panel | line, 1.2 | box title, 16px in and 12px down, as in a box |
| exclusive gateway | rhombus 40x40 | panel | fg, 1.5 | above, 11.5px muted, centred |

```text
start event:
ellipse;aspect=fixed;html=1;fillColor=#ffffff;strokeColor=#18202b;strokeWidth=1.5;labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;spacingTop=2;fontSize=11.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

end event:
ellipse;aspect=fixed;html=1;fillColor=#ffffff;strokeColor=#18202b;strokeWidth=3;labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;spacingTop=2;fontSize=11.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

error end event:
ellipse;aspect=fixed;html=1;fillColor=#ffffff;strokeColor=#b3362b;strokeWidth=3;labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;spacingTop=2;fontSize=11.5;fontColor=#b3362b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

task (value: <span style="font-weight:600">Validate order</span>):
rounded=1;absoluteArcSize=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c3ccd7;strokeWidth=1.2;align=left;verticalAlign=top;spacing=0;spacingLeft=16;spacingTop=12;fontSize=13;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;

exclusive gateway:
rhombus;html=1;fillColor=#ffffff;strokeColor=#18202b;strokeWidth=1.5;labelPosition=center;verticalLabelPosition=top;align=center;verticalAlign=bottom;spacingBottom=2;fontSize=11.5;fontColor=#5a6575;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```

Sequence flows are path edges; message flows are side edges with the async modifier. Branch labels ("yes", "no") are edge labels; a branch that leads to an error end is a deny edge. Events and the gateway are 40px so their centres line up with a 60px task's centre on the 10px grid (task at y, event at y+10). Pools, lanes, intermediate and boundary events, and other gateway types are not part of the preset.

## Usage: colour meaning in general diagrams

| Colour | Use it for |
|--------|------------|
| deny | refused or failing paths and losses only (rejections, dead letters, errors), and the boxes that refuse |
| secret | components and stores that hold a secret (a password, a key) |
| gate | components whose job in the diagram is to check or transform what passes (auth, policy, schema validation, redaction, rate limiting), and the edges that carry their checked or masked output |
| ok | trusted or explicitly allowed paths, when the diagram contrasts them with others |
| path | the main request path: the arrows the reader follows first |
| side | every other arrow: lookups, replication, background flows |

- Everything else stays neutral: plain boxes, side edges.
- A name is not a kind. An API gateway or a Zeebe gateway is a gate box only when the diagram is about what it checks.
- Kafka: a group for the cluster, plain boxes for brokers with two-way edges between them, chips for topics (a deny chip for a dead-letter topic), async edges for publish and consume, a gate box for a schema registry.
- Camunda 8: a group for the Zeebe cluster, boxes for brokers and gateways, two-way edges for Raft, data stores for Elasticsearch or OpenSearch.
- C4 container level: zones as system boundaries, boxes with a "[Container: tech]" subtitle, person for users.

## Legend

A diagram that uses role colours (deny, secret, gate, ok) carries a legend. Its path and side arrows are explained there too: by a row, or by the step circles when the steps follow that path.

- Each role colour in the diagram has a phrase that says what it means for the reader, not just its name: "checks access: lets in or refuses", "holds a secret: password or key, not for the browser".
- When a role has a frame colour, every box with that role gets the frame. If one box that checks access is framed and another is not, the legend is wrong.
- The legend lists only colours the diagram uses, and describes them as this diagram uses them.

Draw it as a group labelled LEGEND, outside the zones. Each row is a 20px high sample and a text cell beside it, with 10px between rows; the first row starts 40px below the top of the group. The sample is an empty 30x20 box in the role's box style, a short edge for a colour used only on edges, or a step circle.

```text
legend text (value: <span style="font-weight:600">checks access:</span> lets in or refuses):
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacing=0;fontSize=11.5;fontColor=#18202b;fontFamily=IBM Plex Sans;fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DIBM%2BPlex%2BSans%3A400%2C600;
```
