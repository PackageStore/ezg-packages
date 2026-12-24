---
name: figcraft-generate-design
description: "Build or update a full screen, page, modal, dialog, drawer, sidebar, panel, form, dashboard, list, card or other composed UI in FigCraft (a `.figcraft` file) from code or a description, by reusing the file's and its libraries' components, variables and styles. Use with figcraft-use when the user says 'build this screen in FigCraft', 'push this page to FigCraft', 'create in FigCraft from code', 'update the FigCraft screen to match code', or 'convert this modal to FigCraft'. FigCraft counterpart of figma-generate-design; for Figma files use figma-generate-design."
---

# Build or update screens in FigCraft from the design system

**Hard deliverable gate.** The output recreates the UI as editable text, component instances, icons and hierarchy. A screenshot or flattened render of the whole UI is only a visual reference. Never place it in the file: not as a wrapper fill, not as a child, not beside the frame. Keep reference images on disk and compare there. Before you finish, inspect the result. If the UI is not mainly editable layers, rebuild it or report failure.

Use this skill to create or update screens and multi-section views by **reusing the design system** (components, variables, styles) instead of drawing boxes with hex colors. The file, or a library it has enabled, likely holds components and tokens that match the codebase. Find and use them.

**Load first:** `ezg-figcraft-bridge` (server choice, connect, save, the missing-MCP rule), `figcraft-use` (command rules and gotchas), and `figcraft-hygiene` (run inline pre/post via `audit.mjs` + `tidyCanvas.mjs`: `clip: false`, hyphenated PascalCase names, gaps ≤ 100 px, masters on `Components`). Follow `.claude/rules/ui-safe-area.md` (`y 0` = safe-area top; never reserve space for a notch or status bar). Every step below runs through FigCraft MCP tools (`mcp__figcraft-app__*` in Claude Code; `claude-ssot_figcraft-app` via `call_mcp_tool` in `agy`). Run each build phase as one `batch`: it is atomic and one undo step.

## Skill boundaries

- Use this skill when the deliverable is a **composed view** (new or updated) built from component instances, even when the user calls it a component.
- A **reusable library primitive** (variants, tokens, publishing): use `figcraft-generate-library` with `figcraft-use`.
- **Code Connect links**: use `figcraft-code-connect`.
- An **existing Figma screen** to bring over: open it in FigCraft first (`ezg-figcraft-bridge` § Move Figma work into FigCraft), then update it with Step 6.

## Prerequisites

- A FigCraft MCP server is connected (`ezg-figcraft-bridge` § Connect).
- A target `.figcraft` file. Open it with `open_file {path}`. No file yet: `figcraft-create-new-file`.
- Source code or a description of the view.
- Headless server: nothing reaches disk until `save_file`. Save when the view is done.

## What FigCraft lacks here (facts, 0.20.0)

- No capture of a running web app into the file (Figma's `generate_figma_design`). There is no HTML importer either. Build every view from components with commands.
- No AI image or vector generation (Figma's `generate_image`, `generate_vector_illustration`).
- No fuzzy design-system search (Figma's `search_design_system`, `get_libraries` paging). `library.list {assets: true}` returns every enabled library's components, styles, collections and variables; filter that list by name yourself.
- Images do not need a capture to get into the file: `image.place {path}` reads a local file. Download remote images to disk first.

## Required workflow

Follow the steps in order.

> **Invariants**
> - Finish Code Connect discovery and pick the target library before you change the deliverable. Temporary discovery instances are fine; delete them at once (`edit.delete {ids}`).
> - Apply each selected asset where it belongs. If one fails, try the next exact match before you build a manual fallback.

### Step 1: Understand the deliverable

1. Building from code: read the source files for structure, sections and the components used.
2. List the major sections (page: Header, Hero, Content, Footer; modal: Title bar, Form sections, Action bar; sidebar: Navigation, Content, Footer actions).
3. For each section, list its UI components (buttons, inputs, cards, pills, accordions…).
4. **Find the product's font family in the source. Do not default to Inter** (FigCraft's default text font). See [references/discover-product-font.md](references/discover-product-font.md).
5. **List the content images** (photos, avatars, logos, icons). Get each as a local file: from the repo, or downloaded with `curl -L`. Step 4 places them.

### Step 2: Collect components, variables and styles

#### 2a: Components

**2a-i. Code Connect (required).** FigCraft keeps code links in the design file, and the code repo keeps them in `figcraft.connect.json` (written by `codeConnect.export`, read by `figcraft-cli connect publish`). If that file exists, read it: each link names a design component and its code component per language. Then find those components:
- in this file: `run_command {command: "component.list"}` → `{id, name, type, page, instances, library?}`;
- in libraries: `run_command {command: "library.list", params: {assets: true}}`.
Mark them resolved.

**2a-ii. Library scope (required).** From `library.list {assets: true}`, use the libraries the user names; otherwise every enabled library. A published `.figcraft` library that is not enabled yet: `library.add {path}`. Look first for one component that covers the whole view or flow (named by purpose, for example `Settings drawer`). If it covers two or more sections, use it as the foundation.

**2a-iii. Inspect existing screens.** If the file has screens built with the same design system, inventory one in a single pass and reuse the result for 2b and 2c:
- `node.find {root: <frameId>, type: "INSTANCE"}` → instance ids;
- `get_node {id: <frameId>, depth: 6, fields: ["name","type","mainComponent","mainComponentName","componentProperties","boundVariables","styles"]}`: an instance reports its main and property values, any layer its bound variable ids and its `styles` (`{text, effect, fill, stroke, grid}` style ids);
- `inspect.properties {id}` on a sample layer returns style and variable names (`token`) per row.
Match the components found against your unresolved list. Code Connect stays authoritative.

**2a-iv. Search only the gaps.** For components still missing, filter the `library.list` and `component.list` output by role and synonyms (one name per filter: "pill", "nav", "tab", "chip"). Stop once you find a fit. Do not delay the build to search every role.

**Component properties.** `run_command {command: "component.properties", params: {id}}` on a component or set returns each property's name, type (`variant`, `text`, `boolean`, `instanceSwap`, `slot`), options and default. No temporary instance is needed. Property names are plain (`Label`), without Figma's `#id` suffix. Write a component map:

```
Button → set 7: Variant (variant: Primary|Secondary), Label (text), Has Icon (boolean), Icon (instanceSwap)
Card   → 18: Content (slot)
```

#### 2b: Variables (colors, spacing, radii)

Reuse the variables from 2a-iii. Then:
- local: `run_command {command: "variable.list"}`;
- library: the `variables` and `collections` in `library.list {assets: true}`.

> **Warning.** An empty local `variable.list` does not mean no variables exist. Library variables only show in `library.list {assets: true}`. Check both before you create any.

Library names vary ("grey" vs "gray", "space" vs "spacing", "color/bg" vs "background"); try short fragments.

#### 2c: Styles (text, effect, paint, grid)

Reuse the styles from 2a-iii. Local: `style.list {type?}`. Library: `styles` in `library.list {assets: true}`. Before you hardcode a fill, type or shadow, check for a style with that role ("surface", "heading", "body", "shadow").

### Step 3: Create the wrapper frame

Build every section inside one wrapper from the start (`parent` on each create). Do not build sections at page level and move them later.

Find clear space right of existing content with `inspect_document {depth: 1, fields: ["name","absoluteBounds"]}`, then:

```json
{"command": "frame.create", "as": "wrap", "params": {
  "name": "Settings-Modal", "x": MAX_X_PLUS_100, "y": 0, "width": 640, "height": 100,
  "props": {"layout": "vertical", "mainAlign": "center", "crossAlign": "center", "sizingV": "hug", "clip": false}}}
```

Widths: full page 1440, modal 640, drawer or sidebar 360, panel 400. Match the source's real size. A selected whole-view composite goes inside the wrapper as an instance. Customize its descendants and add missing sections next to it in the wrapper. Never add children to an instance (a slot is the exception: `instance.slotInsert`).

### Step 4: Customize covered sections, build missing ones

This is the main step. Each phase is one `batch` that starts from the wrapper id. Split phases only at a page change, a hard-to-undo change, or a retry after a failure.

```json
[
 {"command": "node.create", "as": "header", "params": {"type": "frame", "name": "Header", "parent": WRAP_ID,
   "props": {"layout": "horizontal", "padding": [16, 24, 16, 24], "crossAlign": "center", "clip": false}}},
 {"command": "variable.bind", "params": {"ids": [{"$ref": "header"}], "field": "fill", "variable": "surface/primary"}},
 {"command": "style.apply", "params": {"ids": [{"$ref": "header"}], "style": "Shadow/Small"}},
 {"command": "instance.create", "as": "cta", "params": {"component": BUTTON_SET_ID, "parent": {"$ref": "header"}}},
 {"command": "instance.setProperties", "params": {"ids": [{"$ref": "cta"}], "properties": {"Variant": "Primary", "Label": "Save"}}},
 {"command": "node.set", "params": {"ids": [{"$ref": "header"}], "sizingH": "fill"}}
]
```

- A library component: `library.import {library, component}` → `{component}` (a local read-only main), then `instance.create`. Or `library.place {library, component, x, y}`.
- Library tokens: `library.bindVariable {library, variable, field, ids}` and `library.applyStyle {library, style, ids}` copy them in linked and apply them in one step.
- `variable.bind` fields include `fill`, `stroke`, `gap`, `paddingHorizontal`, `cornerRadius`, `width`, `height`, `opacity`, `fontSize`, `characters`, `visible` and `componentProperties/<name>` (full list: `list_commands {filter: "variable.bind"}`).
- `sizingH: "fill"` works only on a child of an auto layout frame. Set it after the node is inside the parent.
- Return evidence from every batch: the created ids plus names, counts and bounds. That is the default structure check. Save the visual check for Step 5.

#### Override instance text with instance properties

Instances keep placeholder text ("Title", "Button") until you set it. Use the component's text properties: `instance.setProperties {ids, properties: {Label: "Save"}}`. Variant properties switch the variant the same way. A nested instance: set properties on the nested instance id (from `get_node`), or expose it on the main with `component.exposeInstance`. Set `characters` directly only on text no property controls.

#### Read source defaults

Check the code component's default props, not only the ones passed. `<Button size="small">Register</Button>` with `variant = "primary"` as its default needs the Primary variant. A wrong variant is easy to miss.

#### Build by hand vs import

| Build by hand | Import from the design system |
|---|---|
| Wrapper frame | **Components**: buttons, cards, inputs, nav |
| Section frames | **Variables**: colors, spacing, radii |
| Layout grids (rows, columns) | **Text styles**: heading, body, caption |
| | **Effect styles**: shadows, blurs |

Never hardcode a hex color or pixel spacing when a variable exists.

#### Componentize repeated elements (required)

Do it on the first pass. Design-system instances are already components. For anything the design system lacks that repeats or maps to a source component, build it once and place instances. See [references/componentization.md](references/componentization.md).

#### Icons: import the SVG, never redraw

If the design system has the icon as a component, instance it (one `instanceSwap` property, not a variant per icon). Otherwise import the codebase's own SVG:

1. Read the icon's SVG from the code (inline `<svg>`, the `.svg` file, or the icon library entry).
2. Set `width` and `height` on the `<svg>` root to the slot size (16, 20, 24…), next to the `viewBox`. Replace `currentColor` with the real color: FigCraft imports `currentColor` as `#000000`.
3. `file.import {path}` (or `{data: <base64>, name: "icon.svg"}`) → an editable frame of vectors. Then `node.reparent {ids: [icon], parent: slot}`.
4. To size it after import use `transform.scale {ids, factor}`: it scales the vectors and strokes. `transform.resize` and `node.set {width, height}` change only the frame; the vectors stay their old size.
5. Bind the vector's fill or stroke to a color variable (`variable.bind {field: "stroke"}`) when the icon follows a token.
6. Never build an icon from rotated lines, rectangles or ellipses.

To make an imported icon a reusable icon component for an `instanceSwap` property, see `figcraft-generate-library`.

#### Images

Place content images from disk: `image.place {path, parent, x, y, width, height, name, mode: "fill"}`, or fill an existing placeholder layer: `image.place {path, target: <layerId>}` / `image.replace {ids, path}`. No usable image: say so and ask before you use another image tool.

### Step 5: Validate the whole view

1. **Structure.** `get_node {id: wrapper, depth: <n>, fields: ["name","type"]}`: count descendants and each node type. `inspect.assets {ids: [wrapper]}` lists every image and icon layer. Counts are evidence, not a pass mark. If a render of the whole UI is anywhere inside the wrapper, remove it and rebuild, or report failure.
2. **Asset check.** Compare the wrapper's instances, styles and bound variables with the Step 2 map. Every selected asset should be used; replace manual copies and raw values.
3. **Look.** One `screenshot {ids: [wrapper]}` of the whole view, compared with the source. Fix defects with targeted commands, not a rebuild, then take **one** post-fix screenshot. The last passing one is final.

Check the screenshot for:
- clipped text (line height or frame size cuts glyphs or lines);
- overlapping content (wrong sizing or missing auto layout);
- placeholder text left ("Title", "Button");
- truncated content;
- wrong variants (Neutral instead of Primary);
- **wrong font family**: assert it (below);
- empty image frames.

**Assert the font.** Run `file.fontReport`. Every family the view uses must be the product family from Step 1 and `available: true`. A missing family renders in a fallback face. For each text layer outside the expected families, fix free text you built (`node.set {fontFamily, fontStyle}`). Text inside an instance or with a text style is governed by the library: report it as a design-system gap, do not override it. With a source reference (running app, mock), also compare screenshots: a near style in the right family can pass the family check and still look wrong.

### Step 6: Update an existing view

1. Read the structure: `get_node {id, depth, fields: ["name","type","mainComponentName","componentProperties"]}`.
2. Decide which sections change and which stay.
3. For each change: find nodes by id or name (`node.find {root, name}`); swap a component with `instance.swap {ids, component}`; switch a variant or text with `instance.setProperties`; change layout with `node.set`; remove sections with `edit.delete`; add sections inside the wrapper.
4. Same evidence and screenshot rhythm as Steps 4 and 5.

## Error recovery

- `batch` with the default `onError: "abort"` rolls the whole step back and names the failing step. Fix it and rerun the batch.
- With `onError: "continue"`, read each step's `ok`; a failed step was rolled back alone.
- `undo` steps back one batch or command. Earlier successful batches stay.

## Best practices

- **Search before you build.** The design system likely has it. Manual builds and raw values are the exception.
- **Fill gaps one name at a time.** Try synonyms as separate filters; stop at the first fit.
- **Tokens over raw values**: variables for color, spacing, radii; text styles for type; effect styles for shadows.
- **Instances over manual builds**: they stay linked and update with the library (`library.updates`, `library.acceptUpdates`).
- **Componentize by default.**
- **One batch per safe phase**; split only at a page change, a hard-to-undo change or a retry.
- **Return ids and evidence from every batch.**
- **One composition screenshot**, one more only after a fix.
- **Assert the font family**, not only a clean run.
- **Match the file's conventions** for names, sizes and layout.
