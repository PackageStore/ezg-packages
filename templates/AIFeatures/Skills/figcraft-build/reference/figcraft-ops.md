# Plan ops as FigCraft commands

What `figcraft_build.py` sends for each op, and the trap each step guards. All
of it was run on FigCraft 0.18.1 (`--selftest` exercises every row). Trap ids
(**P-n**) are the ones `figma-build/reference/plugin-helpers.md` names; the
FigCraft column says whether the trap exists here.

Every create step carries `"as": "o:<op id>"`, and children point at their
parent with `{"$ref": "o:<parent id>"}`. `x`/`y` on `node.create` are relative
to the parent, so no reparent fix-up is needed (P-1 does not exist here).

## Frame

`page.select {id}` (page id from `figcraft-cli info --json`), then
`node.create {type: frame, name, x, y, width, height, props: {fills: [], clip: true}}`.
`style.apply {ids, style: gridStyleId}` binds a grid style. The page's top-level
nodes and their boxes come from `node.get {id: <page id>, fields: [name, type, x, y, width, height]}`.

## container

`node.create {type: frame, parent, x, y, width, height, props: {fills: [], clip}}`.
A new frame has a white fill by default; `fills: []` removes it.

## rect

`node.create {type: rectangle, ..., props: {fills: [{type: image, image: <hash>, scale_mode: fill|fit|crop, crop?}]}}`.

- An image paint reads back as `{type: image, image, scale_mode, crop, scale, rotation, filters, ...}`.
- `crop` is an affine `[a, b, c, d, e, f]` in the unit square: the Figma
  `imageTransform` `[[a, c, e], [b, d, f]]`. `[1,0,0,1,0,0]` (identity) shows the
  whole image stretched to the box (P-6).
- `fills` on `node.create` must be paint objects or colours; a `crop` given as
  an object (`{x, y, width, height}`) is refused.
- **Unknown hash:** FigCraft accepts any `image` string and draws a missing
  image. The runner checks the hash against the file's `images/<sha256>` zip
  entries first (a `.figcraft` file is a zip of `document.json` plus
  `images/`).
- **Loading bytes:** `image.place {path, parent, name}` stores the file and
  returns `{id, image (the hash), width, height}`. The runner places each new
  path once as `_tmp_image`, uses the hash in the paints, and deletes the temp
  layers at the end of the same step; the bytes stay because the paints use
  them.

## nineSlice

A clipping frame (`fills: []`, `clip: true`) and one rectangle per band cell,
named `slice_<row>_<col>`:

- Bands tile each axis `0..near / near..dim-far / dim-far..dim`; both sides 0
  collapse to one full band; one side 0 drops that corner cell.
- Each cell: an image paint with `scale_mode: crop` and
  `crop: [sw, 0, 0, sh, sx, sy]` (source cell / source size).
- Constraints per band: MIN `left`/`top`, STRETCH `leftRight`/`topBottom`,
  MAX `right`/`bottom`. Resizing the frame (`transform.resize`) keeps the
  corners and stretches the middle; the self-test checks it.
- A border pair ≥ its axis stops the build (P-8, collapsed middle band).
- A scan for slice frames matches any frame of `slice_*` cells, not exactly
  nine (one, two, three, four, six or nine cells occur). A request about
  component backgrounds covers every slice frame in the file, screens included.

## instance

`instance.create {component, parent, x, y}`, then
`node.set {ids, name, width, height}` (size skipped for `natural-size-only`).

- `instance.create` accepts a COMPONENT_SET too (it uses the default variant).
  The runner refuses a set before the build, as figma-build does: a plan names
  the exact variant.
- A child of an instance cannot be moved or resized (P-2 holds): per-instance
  art that differs in size is a variant.
- STRETCH-margin instances (P-13) are the producer's job: size to
  `target + 2×margin` and offset by `−margin`.

## text

`text.create {text, parent, x, y, name, props: {fontFamily, fontStyle, fontSize, fill, textAutoResize: widthAndHeight, textAlign?}}`,
then `style.apply {ids, style: styleId}` when given.

- FigCraft has **no render-bounds or ink read**: `absoluteBounds` is the
  layout box (line box), which differs from the glyph ink by the font's
  ascent and side bearings.
- **Ink pass** (file route only): `export.add {ids, setting: {size: "4x", format: png}}`
  plus `file.exportLayers {ids, dir}` in a run that is not saved, so the
  export settings never reach the file. The PNG is exactly the layout box at 4x
  and holds the glyphs; the alpha bounds, with sub-pixel edges from the first
  and last covered rows and columns, give the ink offset. The runner moves the
  node by the difference, measures again (`textDeltas`), then adds strokes and
  effects with `node.set` (P-12: they would widen the measured ink).
- Strokes: `strokeWeight`, `strokeAlign` (`inside|center|outside`), `strokes`
  as hex colours. Effects: `{type: dropShadow|innerShadow|layerBlur|backgroundBlur, color: "#RRGGBBAA", offset: [x, y], radius, spread}`.
- A `fontStyle` the family does not have draws in its nearest face; `set_properties`
  reports that in `warnings`, a `run` step does not. Check fonts with
  `text.fonts {family}` or `text.missingFonts` before building; the runner adds
  `MISSING_FONT` from `figcraft-cli info`.

## Read back

`get_node {id, depth, fields: [name, type, x, y, width, height, fills, constraints]}`
(MCP) or a `node.get {id, fields}` step in `figcraft-cli run --in <file>` (no
`--out`: nothing is saved). `screenshot {ids}` or
`figcraft-cli export <file> --node <id> --format webp --out <out.webp>` to look (owner proofs must be `.webp`).
