# Build plan contract (FigCraft)

A build plan is one JSON object that describes one frame. `figcraft_build.py`
turns it into FigCraft commands and runs them. The plan is the whole
interface: the builder reads no project settings, and any producer (a PSD
parser, a code exporter, a Figma reader, a hand-written file) that writes this
shape gets the same frame. It is the `figma-build` contract with FigCraft ids.

## Top level

| Field | Type | Meaning |
|---|---|---|
| `key` | string | Producer's id for this frame; echoed in the result. |
| `pageName` | string | Page to build on. Must exist in the file; the build stops otherwise. A file that does not exist yet is created with its first page named this. |
| `frameName` | string | Name of the new top-level frame. |
| `frame` | `{x, y, w, h}` | Size is required. `x`/`y` may be `null`: a rebuild keeps the replaced frame's position, and a new frame goes 100 px right of the last row's rightmost node (`figcraft-hygiene` S-10). |
| `replace` | bool | `true` deletes an existing top-level frame of the same name first. Otherwise a name clash stops the build. |
| `gridStyleId` | string or null | FigCraft grid style id (`S:<n>`, from `style.list {type: "grid"}`) applied to the frame. |
| `font` | `{family, style}` or absent | Default font for `text` ops without `recipe.font`. |
| `ops` | array | Ordered op list, parents before children. |
| `warnings` | array | Producer warnings `{code, ...}`. `NO_STYLE` and `NO_HASH` block the build unless listed in `allowWarnings`. |
| `allowWarnings` | array of codes | Blocking codes to let through. |

The frame is created with `clip: true` and no fill.

## Ops

Every op has `op`, `id` (unique in the plan), `name`, `parent` (an earlier op
id, or `null` for the frame), `x`, `y` relative to the parent, `w`, `h`.
Optional on every op: `opacity` (0–1, applied when ≠ 1) and `layerKey`, an
opaque producer string returned in `result.layerIds`.

| `op` | Extra fields | Builds |
|---|---|---|
| `container` | `clip` (bool) | Empty FRAME, no fill. `clip` sets clipping (default off). |
| `rect` | `path` or `hash`, `scaleMode` (`FILL` default, `FIT`, `CROP`) | RECTANGLE with one image paint. `CROP` uses the identity crop: the whole image stretched to the box (P-6). |
| `nineSlice` | `path` or `hash`, `border` `[l,t,r,b]` or `{left,top,right,bottom}`, `srcW`, `srcH` | Clipping FRAME of `slice_<row>_<col>` cells. Stops when a border pair ≥ its axis (P-8). |
| `instance` | `componentId` | Instance of that COMPONENT (a variant id, never a COMPONENT_SET), resized to `w×h` unless the component description contains `natural-size-only`. |
| `text` | `chars`, `styleId`, `recipe`, `ink` `{x, y, w, h}`, `align` | TEXT node, auto width and height, moved so its glyph ink top-left lands on `ink` (absolute frame coordinates). Empty `chars` skips the op with an `EMPTY_TEXT` warning. |

Images: `path` is a PNG or other image file; the build places it into the file
and uses its hash (FigCraft image hashes are the SHA-256 of the file bytes).
`hash` must name an image already stored in the file. `srcW`/`srcH` default to
the PNG's own size (`path`) or the op's `w×h` (`hash`).

`recipe` is `{fontSize, fill, strokeWeight, strokeAlign, strokes[{color}],
effects[], font}`; colours are hex strings, every field optional. Effects use
the Figma shape `{type: DROP_SHADOW|INNER_SHADOW|LAYER_BLUR|BACKGROUND_BLUR,
color, opacity, offset{x,y}, radius, spread, visible}`; the runner converts
them. `styleId` is a FigCraft text style id (`S:<n>`) or `null` when a recipe
carries the whole look.

## Result

```json
{
  "key": "...",
  "file": "/abs/doc.figcraft",
  "frameId": 34,
  "replacedId": null,
  "ops": { "<op id>": 35 },
  "layerIds": { "<layerKey>": 35 },
  "textDeltas": { "<op id>": { "dx": 0.0, "dy": 0.0 } },
  "warnings": ["EMPTY_TEXT Name", "NO_INK Name", "MISSING_FONT ..."]
}
```

Node ids are integers, per file. A failure in the main build rolls back every
write of it; fix the plan and run again. The ink pass runs after it as two more
saved steps (move, then strokes and effects).

## Minimal example

```json
{
  "key": "demo",
  "pageName": "Screens",
  "frameName": "Demo",
  "frame": { "x": 0, "y": 0, "w": 1080, "h": 2400 },
  "replace": true,
  "gridStyleId": null,
  "font": { "family": "Inter", "style": "Bold" },
  "ops": [
    { "op": "container", "id": "o1", "name": "Container-Header", "parent": null,
      "x": 0, "y": 0, "w": 1080, "h": 200 },
    { "op": "nineSlice", "id": "o2", "name": "Plate-Header", "parent": "o1",
      "x": 0, "y": 0, "w": 1080, "h": 200, "path": "/abs/plate.png",
      "border": [24, 24, 24, 24] },
    { "op": "text", "id": "o3", "name": "Text-Title", "parent": "o1",
      "x": 40, "y": 60, "w": 400, "h": 80, "chars": "Hello",
      "styleId": null, "recipe": { "fontSize": 64, "fill": "#FFFFFF" },
      "ink": { "x": 40, "y": 60, "w": 400, "h": 80 } }
  ],
  "warnings": []
}
```
