# FigCraft core reference

The shapes that most commands share. Checked on FigCraft `0.20.0` (including nested `node.create {children}`, `icons.*`, `design.{audit,fix}`, `component.createSet`, `library.relink`). The full list of commands is `list_commands {filter}` (live) or `commands-by-area.md`; the raw search-only dump is `.claude/skills/ezg-figcraft-bridge/references/commands.txt`.

## Coordinates and ids

- Page units, 1 unit = 1 px at 100% zoom, x right, y **down**.
- `x` / `y` in `node.create` and `node.set` are relative to the parent frame (the page when there is no parent). Groups do not count as parents for coordinates.
- `absoluteBounds` in reads is in page coordinates.
- Children of an auto layout frame are placed by the layout; set `layout`, `gap`, `padding`, `mainAlign`, `crossAlign`, `sizingH` / `sizingV` instead of x / y. `absolute: true` takes one child out of the flow.
- Layer ids are integers per document. The first page is `1`; layers start at `2`. A string id (`"0:12"` style) is also accepted where the schema says `integer | string`.
- Style ids: `S:<n>`. Variables: `VariableID:<n>`. Collections: `VariableCollectionId:<n>`; modes `VariableCollectionId:<n>/mode<k>`. Most commands also take a style, variable, collection or mode by **name**.
- Commands act on `ids` when given, else on the selection. New layers become the selection (`select: false` in `node.create` stops that).

## Colours and paints

- Colour: `"#RRGGBB"` or `"#RRGGBBAA"`.
- `fill` / `stroke`: one colour, `{"$var": "<variable name or id>"}` (binds it), or `"none"` / `null`.
- `fills` / `strokes`: an array of `"#hex"`, `{"type": "solid", "color": "#hex"}`, or a gradient `{"type": "linearGradient" | "radialGradient" | "angularGradient" | "diamondGradient", "stops": ["#hex", "#hex"] | [{"position": 0..1, "color": "#hex"}], "from"?, "to"?}`.
- Image paints come from `image.place` (a new layer, or `target: <id>` to add the image on top of that layer's fills; `mode: fill | fit | crop | tile`) and `image.replace`.
- Effects: `[{"type": "dropShadow", "color": "#00000040", "offset": [0, 4], "radius": 8, "spread"?}]`; also `innerShadow`, `layerBlur`, `backgroundBlur`, `noise`, `texture`, `glass` (`effect.add {ids, type, effect}`).

## node.set keys

`set_properties {ids, props}` and `node.create {props}` take the same keys. An unknown key is an error that lists every known key.

| Group | Keys |
| --- | --- |
| Basic | `name`, `visible`, `locked`, `opacity` (0-1 or `"50%"`), `blend`, `x`, `y`, `width`, `height`, `rotation` (degrees), `constrainProportions`, `description` (components) |
| Paint | `fill`, `fills`, `stroke`, `strokes`, `strokeWeight`, `strokeAlign` (inside, center, outside), `strokeSides` [t,r,b,l], `strokeTopWeight`… , `strokeCap`, `strokeJoin`, `dashes` |
| Shape | `cornerRadius` (n or [tl,tr,br,bl]), `cornerSmoothing` (0-1), `pointCount`, `innerRadius`, `arcStart`, `arcSweep`, `arcInner`, `path` (vector SVG path) |
| Effects | `effects`, `clip`, `isMask` |
| Auto layout (frames, components, instances) | `layout` (null, horizontal, vertical, grid), `gap`, `crossGap`, `padding` (n or [t,r,b,l]), `paddingTop`… , `mainAlign` (min, center, max, spaceBetween, spaceAround, spaceEvenly), `crossAlign` (min, center, max, baseline), `wrap`, `contentAlign`, `strokesIncluded`, `reverseZ` |
| Grid layout | `gridColumns`, `gridRows`, `columnTracks`, `rowTracks` (`120`, `"1fr"`, `"auto"`), `gridColumn`, `gridRow`, `gridColumnSpan`, `gridRowSpan`, `gridAlignH`, `gridAlignV` |
| Child sizing | `sizingH`, `sizingV` (fixed, hug, fill), `absolute`, `minWidth`, `maxWidth`, `minHeight`, `maxHeight`, `constraints` `{horizontal, vertical}` |
| Text | `characters`, `fontFamily`, `fontStyle`, `fontSize`, `lineHeight` (auto, px, `"150%"`), `letterSpacing` (px, `"2%"`), `textAlign` (left, center, right, justified), `textAlignVertical`, `textAutoResize` (widthAndHeight, height, none, truncate), `textCase`, `textDecoration`, `paragraphSpacing`, `paragraphIndent`, `listStyle`, `maxLines`, `leadingTrim`, `features`, `fontVariations` |
| Other | `grids`, `exports`, `interactions`, `overflow`, `pluginData` `{k: v}`, `booleanOperation` |

Write keys and read keys differ. Reads (`get_node`, `inspect_document`) report `sizing: {horizontal, vertical}`, `layout: {mode, gap, padding, …}` and `boundVariables`; `fields` must use the read names (`sizing`, not `sizingH`).

## Read fields

`fields` in `get_node` / `inspect_document` takes exact, case-sensitive keys; `[]` keeps ids and structure only. The common ones: `name`, `type`, `x`, `y`, `width`, `height`, `absoluteBounds`, `visible`, `fills`, `strokes`, `effects`, `cornerRadius`, `layout`, `sizing`, `constraints`, `characters`, `fontFamily`, `fontStyle`, `fontSize`, `textAutoResize`, `styles`, `boundVariables`, `mainComponent`, `mainComponentName`, `componentProperties`, `componentPropertyDefinitions`, `overrides`, `description`, `pluginData`, `exports`, `interactions`, `childCount`. An unknown key is an error that lists all of them.

## Variables

- `variable.createCollection {name, modes?}`, `variable.addMode {collection, name}`.
- `variable.create {collection, name, type: color | number | string | boolean, value | values: {modeName: value}}`. A value may be `{alias: <variable>}`, `{alpha: {variable, opacity}}` or `{mix: {from, to, t}}`.
- `variable.update {variable, name?, description?, scopes?, hiddenFromPublishing?, codeSyntax?}`. A new variable has every scope (`variable.list` shows no `scopes` for it); set `scopes` on each one.
- Scope ids are Figma's. Accepted on `0.20.0`: number `TEXT_CONTENT`, `CORNER_RADIUS`, `WIDTH_HEIGHT`, `GAP`, `OPACITY`, `STROKE_FLOAT`, `EFFECT_FLOAT`, `FONT_WEIGHT`, `FONT_SIZE`, `LINE_HEIGHT`, `LETTER_SPACING`, `PARAGRAPH_SPACING`, `PARAGRAPH_INDENT`; colour `ALL_FILLS`, `FRAME_FILL`, `SHAPE_FILL`, `TEXT_FILL`, `STROKE_COLOR`, `EFFECT_COLOR`; string `FONT_FAMILY`, `FONT_STYLE`, `TEXT_CONTENT`; any type `ALL_SCOPES`. `[]` hides it from pickers.
- Bind: `node.create` / `node.set` with `fill: {"$var": name}`, or `variable.bind {ids, field, variable}`. Fields: `fill`, `stroke`, `fills/<i>/color`, `strokes/<i>/color`, `fills/<i>/stops/<j>/color`, `effects/<i>/<offsetX | offsetY | radius | spread | color>`, `layoutGrids/<i>/<size | count | gutter | offset>`, `componentProperties/<name>`, `width`, `height`, `opacity`, `cornerRadius`, `gap`, `paddingHorizontal`, `characters`, `visible`, `fontSize`, … (`commands.txt` has the full list). `variable: null` unbinds.
- Mode on a frame or page: `variable.setMode {ids, collection, mode}` (`mode: null` = Auto).
- Read: `variable.list` (collections with modes, variables with scopes and values per mode as 0-1 RGBA). Export / import: `variable.export {format: json | css | tailwind…}`, `variable.import {variables}` (the Figma `variables/local` JSON shape).

## Styles

- `style.create {type: paint | text | effect | grid, name, from?: <node id>, value?, description?}`. `from` takes the values from that layer.
- `style.apply {ids, style, target?: fill | stroke}`, `style.update`, `style.detach`, `style.list {type?}`, `style.bind {style, field, variable}` binds a variable inside a style.
- Slash names make folders: `Heading/L`, `Brand/Coral`.

## Components and instances

- `component.create {ids}`: one frame or group becomes a component (it keeps its id); several layers are wrapped in one. `component.createMultiple` makes one per layer.
- Variants: `component.addVariant {id, property, value}` duplicates the variant into a set (the first call wraps the main into a set). Or build mains named `Prop=Value` and `component.combineVariants {ids}`.
- Properties: `component.addProperty {id, name, type: boolean | text | instanceSwap | variant | slot, layer?, default?}` binds `layer` at once; `component.bindProperty`, `component.editProperty`, `component.deleteProperty`, `component.properties {id}`.
- `instance.create {component: <id>, x?, y?, parent?}`: a set gives its default variant. `instance.setProperties {ids, properties: {name: value}}` sets text, boolean and variant values (a variant value switches the variant).
- `instance.swap {ids, component}`, `component.detach`, `component.resetOverride {id, group?}`, `component.resetInstance`, `component.pushChanges {id}`, `component.goToMain`.
- Nested: `component.exposeInstance`, slots `component.makeSlot`, `instance.slotInsert`.
- `component.list` lists mains and sets with instance counts and the Assets folder path.

## Text

- `node.create {type: "text", text, props: {fontFamily, fontStyle, fontSize, …}}` or `text.create {text, x, y, width?}` (a fixed `width` wraps).
- Fonts load by themselves: there is no load step. Check the face first: `text.fonts {family}` lists its styles. `fontStyle` takes the face name as FigCraft lists it.
- Ranges: `text.style {id, start, end, …}`. Fit: `text.fit {ids, maxLines?, minSize?}`. Missing fonts: `text.missingFonts`, `file.fontReport`.

## Images and files

- `image.place {path | data (base64), x?, y?, width?, height?, parent?, name?, target?, mode?}` returns `{id, image (hash), width, height}`.
- `file.import {path, x?, y?}`: SVG becomes an editable frame; images become image layers; `.figcraft`, `.fig`, `.sketch`, `.penpot` and REST JSON pages are appended.
- `file.exportLayers {ids, dir}` writes one file per layer per export setting; `export.add {ids, setting}` adds a setting.

## Pages and files

- `page.list`, `page.add {name}`, `page.select {id | index}`, `page.rename {id, name}`, `page.setBackground {id, color}`.
- `version.list`, `version.restore {id}` (read/restore only). **`file.saveVersion` and `version.autosave` are blocked user-wide** (`hooks/block-figcraft-version.py`); git tracks `.figcraft` history.
- `data.fill {id, rows: [{<layer name>: text | {text, fill, visible}}], formats?, dir?}` repeats a frame once per row and can export each copy: the batch route for many variants of one card or ad frame.
