---
name: figcraft-use
description: "Mandatory before writing to a FigCraft file (`.figcraft`) with the FigCraft MCP tools (`batch`, `run_command`, `create_node`, `set_properties` on the `figcraft` or `figcraft-app` servers). The command rules, the command reference grouped by area, tested examples and gotchas: create, edit or delete layers, auto layout, fills, text, variables and tokens, styles, components, variants and instances, and inspecting a FigCraft file. Use when the user says \"FigCraft\" or \"figcraft\" and wants something built, changed or read in a FigCraft file. FigCraft counterpart of figma-use; for Figma files use figma-use."
---

# figcraft-use

FigCraft runs **commands**, not code: every action is a command id with JSON params, run through the MCP tools `run_command` (one command), `batch` (several, one undo step), `create_node` and `set_properties`. There is no JavaScript and no Plugin API. Load `ezg-figcraft-bridge` first for installing FigCraft/`figcraft-cli`, connecting, files, servers, verifying and the rules about MCP access.

> **Missing `FigCraft` app or `figcraft-cli`?** Never ask the user where to download it — install the latest stable release directly from `https://github.com/storytold/figcraft/releases/latest` (website: `https://getartcraft.com/apps/figcraft`). Full macOS/Windows/Linux install & MCP setup: `.claude/skills/ezg-figcraft-bridge/references/install.md`.

**Companion skills.** Route by target platform — never mix the two library flows:
- **Unity / single-theme game UI** (one `Semantic` collection, literal values, `Screens`/`Components`/`Icons` pages, no `codeSyntax`): load `figcraft-tokens` + `figcraft-components` (never `figcraft-generate-library`).
- **Web / mobile-app multi-theme code-driven libraries** (Primitives + Aliases, Light/Dark modes, `codeSyntax`, Code Connect): load `figcraft-generate-library` standalone.
- **Visible screens / composed views**: load `figcraft-generate-design` (and `figcraft-hygiene`).
- **Boards (whiteboards)**: `figcraft-use-figjam`. FigCraft has no 3D transform commands (`figcraft-3d-transforms`).

**Find any command** with `list_commands {filter}` (live) or [references/commands-by-area.md](references/commands-by-area.md). The shapes most commands share (coordinates, paints, `node.set` keys, read fields, variables, styles, components, text) are in [references/core.md](references/core.md). Read [references/gotchas.md](references/gotchas.md) before the first write.

## 1. Critical rules

1. **One `batch` per retry-safe unit.** A batch is atomic by default: if a step fails, nothing stays. Build a whole card, section or screen in one batch when it stays safe to retry. Split only across files, after a real failure, or when a later step needs your judgment on an earlier result.
2. **Link steps with `as` and `{"$ref": name}`**, not with ids you guess. Use `{"$ref": name, "field": "ids/0"}` for results that are not `{id}`.
3. **Keep the ids that come back.** Creation commands return `{id}`; the batch returns one result per step. Ids do not change between calls in the same document, so reuse them in later calls.
4. **Colours are `"#RRGGBB"` or `"#RRGGBBAA"`.** Opacity of the whole layer is `opacity` (0-1).
5. **x / y are relative to the parent frame**, y down. Put new top-level frames away from other content: read the page's top frames first and place to the right of the rightmost.
6. **Use auto layout for containers with related children**: `layout`, `gap`, `padding`, `mainAlign`, `crossAlign` on the frame; `sizingH` / `sizingV` (fixed, hug, fill) on children and on the frame itself. A frame with `layout` stays fixed size until you set `sizingV: "hug"` / `sizingH: "hug"`.
7. **Wrapping text**: a text child with `sizingH: "fill"` inside an auto layout frame wraps (FigCraft sets `textAutoResize: "height"`). Outside auto layout, give a fixed `width` and `textAutoResize: "height"`.
8. **Check fonts before you use them.** `text.fonts {family}` lists the faces. An unknown family is accepted silently and falls back; `text.missingFonts` lists it. Use the face name FigCraft lists.
9. **Set `scopes` on every variable you create** (`variable.update {variable, scopes}`). A new variable has every scope and shows in every picker. Use Figma's scope ids (`FRAME_FILL`, `SHAPE_FILL`, `TEXT_FILL`, `GAP`, `CORNER_RADIUS`, …; list in `core.md`).
10. **Read back what a command cannot report.** `variable.bind` with an unknown field returns `ok: true` and binds nothing; font face warnings show only in `set_properties`. Read `boundVariables`, `fontStyle` and `sizing` with `get_node`.
11. **Variants come from `component.addVariant` or `component.combineVariants`.** `edit.duplicate` of a main component makes an instance, not a variant.
12. **Pass ids, not names, where the params say id** (`instance.create {component}`). Style, variable, collection and mode params take names.
13. **Narrow reads.** `inspect_document` and `get_node` with `fields` and a small `depth`. Broad reads return names, types and ids only; read details for chosen ids in a later call. A big read comes back shallower with `truncated`; follow its `offset`.
14. **Commands never open dialogs** when run programmatically, and act on the selection when `ids` is missing. Always pass `ids` so a stray selection is never touched.

## 2. Pages

Pages switch per document, not per call: `page.select {id}` changes the current page until you change it again. `node.create` puts a layer without `parent` on the current page. Before a build on another page, `page.select` it (in the same batch is fine), or create inside a frame on that page with `parent`. `inspect_document {allPages: true}` reads every page; keep `depth` small.

## 3. Output

`run_command` and `batch` return the commands' results as JSON. For an edit, return evidence by reading: `get_node {id, depth, fields}` for structure, `screenshot {ids}` for the look. Do not add a separate read when the batch result already gives what you need.

## 4. File kinds

`file.new` makes a design file (`kind: "design"`); `file.newBoard` a board (`kind: "board"`: stickies, shapes with text, connectors; see `figcraft-use-figjam`). There is no slide file kind: the `slides` template builds slides as frames (`figcraft-use-slides`). `inspect_document` gives `kind`.

## 5. Efficient commands

| Need | Command |
| --- | --- |
| Find layers | `node.find {root?, name?, type?, text?, component?}` → `{ids, total}` |
| Set many properties on many layers | `set_properties {ids, props}` (one undo step) |
| Repeat a frame with data | `data.fill {id, rows, formats?, dir?}` (copies, optional export) |
| Rename many | `object.batchRename {ids, find, replace, regex?}` |
| Find and replace text | `edit.findReplace {find, replace}` |
| Auto layout from loose layers | `layout.suggest {ids}` (warns about uneven gaps) |
| Copy style of one layer | `edit.copyProperties {id}` + `edit.pasteProperties {ids}` |
| Swap instances | `instance.swap {ids, component}` |
| Code for a layer | `inspect.code {id, language}` |

## 6. Incremental workflow

1. **Inspect first** (section 9): pages, components, styles, variables, naming.
2. **Tokens and styles** (if needed): one batch; read back with `variable.list` / `style.list`.
3. **Components**: one batch per component set; read back `component.properties {id}` and a screenshot of the set.
4. **Compose** the screen from instances: one batch; read back ids and bounds, take one screenshot.
5. **Fix** only what the screenshot shows wrong, with a targeted batch; one screenshot after. That one is final.
6. Stop when the requirements pass. `save_file`.

| After | Read with `get_node` / lists | Look with `screenshot` |
| --- | --- | --- |
| Variables | collections, modes, scopes (`variable.list`) | — |
| Components | variant names, property definitions (`component.properties`) | variants readable, not collapsed |
| Bindings | `boundVariables` on the nodes | colours resolve in each mode |
| Layout | `mainComponent` on instances, hierarchy, `sizing` | no cut text, no overlap, spacing right |

## 7. Error recovery

A failed `run_command` and an aborted `batch` leave the document unchanged: fix and retry with no extra read. The error names the step and the problem.

| Error | Cause | Fix |
| --- | --- | --- |
| `unknown properties: X (known: …)` | a key that `node.set` does not take | use a key from the list (`core.md` § node.set keys) |
| `unknown field X; valid keys: …` | a read field name | use the read name (`sizing`, not `sizingH`) |
| `component must be a node id` | a name passed where an id is needed | look the id up (`component.list`) |
| `X doesn't take a color variable` | variable type does not fit the field | bind a variable of the right type |
| `X isn't a scope for number variables` | scope does not fit the type | use a scope for that type |
| `null` from `get_node` | the id does not exist in this document | check `document` and the id |

If the same error comes twice, read the command's params once (`list_commands {filter: "<id>"}`) and fix the cause; do not split the batch around it. When the result looks wrong but no error came, read structure with `get_node` and look with `screenshot`, then fix only the broken part.

## 8. Pre-flight checklist

- [ ] `ezg-figcraft-bridge` loaded; the right server (live collab / attached / headless) and `document` id from `doc.list`
- [ ] **Live Collab (parallel UI default):** joined via `collab.join {link|code}`, polled `collab.peers {}` until `status === "live"`, editing only assigned disjoint pages/frames, never calling `save_file` onto a worktree `.figcraft` copy, never calling cross-peer `undo`, re-reading `get_node` before edits
- [ ] steps linked with `as` / `$ref`; every `ids` param given
- [ ] colours `#hex`; auto layout on containers; `sizingH` / `sizingV` set; top-level frames placed clear of others
- [ ] fonts checked with `text.fonts`; face names as listed
- [ ] variables get `scopes`; bindings read back
- [ ] variants through `addVariant` / `combineVariants`; instance ids, not names
- [ ] no `file.saveVersion` (git tracks versions); coordinator alone runs `save_file` + `figcraft-prune.py` in live collab (standalone single-file sessions run `save_file` at the end)

## 9. Discover conventions before creating

Read the file before you add to it and match what is there:

```json
{"command": "page.list"}
{"command": "component.list"}
{"command": "style.list"}
{"command": "variable.list"}
```

Each through `run_command`. Then `inspect_document {depth: 1, fields: ["name", "type", "width", "height"]}` for the top frames of the current page, and `get_node {id, depth: 3, fields: [...]}` on one existing screen to copy its structure and naming. When the file has no convention, use the repo's design docs, then common practice.

## 10. References

| File | Load when | Holds |
| --- | --- | --- |
| [references/core.md](references/core.md) | before the first write | coordinates, ids, paints, effects, `node.set` keys, read fields, variables and scopes, styles, components, text, images, pages |
| [references/gotchas.md](references/gotchas.md) | before the first write | every pitfall found while testing, with the right form |
| [references/commands-by-area.md](references/commands-by-area.md) | looking for a command | commands grouped by area (prefer live `list_commands {filter}` for `0.20.0` additions) |
| [references/examples/](references/examples) | need a working start | tested command arrays (below) |
| `.claude/skills/ezg-figcraft-bridge/references/commands.txt` | exact params of one command | search-only full `0.20.0` command dump (716 commands) |
| `.claude/skills/ezg-figcraft-bridge/references/mcp-tools.json` | exact MCP tool schemas | the 25 MCP tools (`0.20.0`) |

## 11. Examples

Each file in `references/examples/` is a JSON array of steps. Pass it as `commands` to `batch`, or run it offline with `figcraft-cli run <file> --out <out.figcraft>`. All four pass on `0.20.0`.

| File | Builds |
| --- | --- |
| `card-autolayout.json` | a vertical auto layout card that hugs its content: title, wrapping body, bar, drop shadow |
| `button-variants.json` | a button component with a `Label` text property, a `State` variant set (Default, Pressed, Disabled) renamed `Button`, and an instance switched to Pressed with its label changed |
| `tokens.json` | `Color` collection with Light and Dark modes, a `Space` collection, scoped variables bound to fill, gap and text, and a copy of the panel set to Dark |
| `styles.json` | a text style, a paint style and an effect style taken from layers, and the text style applied to another layer |
