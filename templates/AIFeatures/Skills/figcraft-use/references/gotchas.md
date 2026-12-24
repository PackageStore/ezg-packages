# FigCraft gotchas

Each one was hit while testing FigCraft (`0.18.1`–`0.20.0`). WRONG, then RIGHT.

## Ids and documents

- `document` is the document **id** from `doc.list`, not the tab `index`. They match only until a template, board or second file opens (seen: index 2 had id 4).
- `instance.create {component}` takes a node id. A name fails with `component must be a node id`. Find the id with `component.list` or `node.find {component: "<name>"}`.
- `node.get` / `get_node` on a missing id returns `null`, not an error. Check for `null` before you use the result.
- Headless documents live only in the server process. A new Claude session starts with one empty `Untitled`: reopen from disk and `save_file` before the session ends.

## Reads

- `fields` uses read names. WRONG `fields: ["sizingH"]` (error, lists valid keys). RIGHT `fields: ["sizing"]` → `{horizontal, vertical}`. Write keys stay `sizingH` / `sizingV`.
- `variable.list` gives colour values as 0-1 RGBA objects; `get_node` gives fills as `"#RRGGBB"`.
- Scope lookups to the container you edit (`node.find {root}`), never the whole page: a popup whose backdrop is a copy of its parent screen holds instances with the same names, and the wrong one gets edited. Match by name prefix or role, and stop when an expected layer is missing instead of skipping it.

## Components and variants

- `edit.duplicate` of a main component makes an **instance**, not a second main. To add a variant, use `component.addVariant {id, property, value}`, or build separate frames named `Prop=Value`, `component.create` each, then `component.combineVariants`.
- The first `component.addVariant` wraps the main in a `COMPONENT_SET` named `Component 1`, moved by -20, -20 to make room for the set's padding. Rename the set (`select.parent` after the add selects it; then `object.rename {name}`, or `node.set {ids: [<set id>], props: {name}}`) and place it.
- `component.create` keeps the frame's id: the main has the same id as the frame you passed.
- `component.addProperty {type: "text", layer}` binds the layer at once; the default comes from the layer's text.

## Text and fonts

- An unknown `fontFamily` is accepted with no error. The text falls back and the family is listed by `text.missingFonts`. Check `text.fonts {family}` before you use a family, and `text.missingFonts` after a build.
- A missing face (`fontStyle: "Black"` on Inter) draws in the nearest face. Only `set_properties` returns the warning (`Inter has no Black style: it draws in Bold`); `batch` and `run_command` results do not show it.
- A text child with `sizingH: "fill"` in an auto layout frame gets `textAutoResize: "height"` and wraps. No resize call is needed.
- A text layer with no fill draws black (`#000000`).
- Kerning is on by default for every text and text style. When the target engine does not kern (TextMeshPro font assets usually store no kerning pairs), FigCraft text is 5–14 % narrower than the game's: set `features: {kern: false}` on the text styles and on every text layer, also layers with no style. Reads do not return `features`; check them in the archive's `document.json`.
- A font installed while the headless MCP server runs is not picked up: renders keep the fallback until the server restarts (a new session). `figcraft-cli render` / `export` start a fresh process and see it.
- A condensed (or other width) face is its own family (`Noto Sans Condensed`); naming the base family draws the wide face.

- A number glyph the engine font gets from a fallback font (digits in a display face) can draw wrong in FigCraft ("×1" as "×I"): a glyph gap of the design tool, not a label error. Judge digits on the game capture.

## Variables

- `variable.bind` with an unknown `field` returns `{ok: true}` and binds nothing. Read `boundVariables` with `get_node` after binding.
- A wrong type is caught: binding a colour to `gap` fails with `gap doesn't take a color variable`.
- A scope that does not fit the type fails (`FONT_VARIATIONS isn't a scope for number variables`).
- `selection.bindColorVariable` on a text range binds the variable to the whole layer; a range takes only a pasted colour.

## Layout

- A frame created with `layout` keeps fixed height unless you set `sizingV: "hug"` (and `sizingH` for width). Set them in `props` at creation.
- Inside an auto layout frame, x / y of children are ignored. Use `absolute: true` on a child that must sit on top (a badge).
- Lock full-screen overlay layers (glow, vignette, dim) with `locked: true`, so clicks on the canvas reach the UI below.

## Images

- Seamless repeats (backgrounds, awnings, chains): an image in `mode: "tile"` (`image.place`) or a `fill.pattern`, on a layer pinned left-right and top-bottom, so a larger frame adds repeats. Change the motif size with the tile scale; never stretch one axis.

- Swap an image fill (a row icon that is not an instance) with `node.set` `fills: [{type: "image", image: <sha256>, scale_mode: "fit"}]`; the hash is the sha256 of the image file.

## Export and files on disk

- `figcraft-cli export` writes RGBA: composite it over the game's backdrop colour before comparing, or a low-opacity gradient reads as an opaque disc. A round glow (alpha in its stops or layer opacity) can export as a solid disc: judge glow softness on the game capture.
- `figcraft-cli export --node` matches short names loosely: export a master by its full name, or by id.
- A library publish that rewrites the library file on disk makes an open FigCraft tab of that file refuse its next save: revert the tab to disk (`file.revert`) before editing again.

## batch

- A step result is the command's own result: `{id}` for creations, `{ids: [...]}` for `edit.duplicate`, `{ok: true}` for edits. Use `{"$ref": "name", "field": "ids/0"}` for the first id of a duplicate.
- Default `onError: "abort"` rolls back the whole batch; nothing to clean up. With `"continue"`, check every step's `ok`.

## Attached app

- `figcraft-cli mcp --attach 7980` exits at start when the app is not listening, so its tools never load. Start `/Applications/FigCraft.app/Contents/MacOS/FigCraft --control 7980 [file]` yourself and reconnect MCP (`/mcp` reconnect `figcraft-app`); tag the owner only if the MCP server itself is missing or broken (skill `ezg-figcraft-bridge` § Rules).
- `screenshot {window: true}` works only attached; headless renders the page.
