# Move Figma work into FigCraft

Figma is a read source here: read and take files out of it with `figma-bridge` (and the official Figma MCP), never write to it for this route. Owner, verbatim: "mày được phép đọc và lấy file từ figma thoải mái".

1. In Figma, through `figma-bridge`: `doc_snapshot {outPath, pageIds?}` writes REST-shaped file JSON. `images_get {hashes, outDir}` writes the image fill bytes. Put them in `images/<imageRef>.png` next to the JSON (the `imageRef` in each IMAGE fill; rename the files if the bridge wrote another name).
2. Variables are not in the file JSON. FigCraft reads them from the `GET /v1/files/:key/variables/local` JSON: pass it as `open_file {variables}` or put `<name>.variables.json` / `variables.json` next to the file. No tool here writes that JSON from a Figma file yet: build it with a `figma-bridge` `eval` that reads the local variables into that shape, or skip variables and recreate them (`figcraft-tokens`).
3. In FigCraft: `open_file {path: "<abs>/file.json"}`. Read `opened.warnings` and `opened.summary` (pages, layers, images).
4. Check parity: `screenshot` each top frame in FigCraft and compare with a Figma `export` of the same frame, on disk.
5. `save_file {path: "<abs>/<name>.figcraft"}`.

Also readable: a `.fig` local copy (best effort, warnings list what was dropped; saving one from Figma is an owner action in the Figma app), `.sketch`, `.penpot`, `.svg` and images. `file.import` appends any of these to the open file instead of opening a new tab.

## Figma bridge to FigCraft map (0.20.0)

| `figma-bridge` | FigCraft |
| --- | --- |
| `files`, `open_file`, `new_file` | `doc.list`, `open_file {path}`, `file.new` (local files only; no links, teams or projects) |
| `inventory` | `page.list`, `component.list`, `style.list`, `variable.list`, `inspect_document` |
| `build` | `batch` of `node.create` (supports nested `children`) with `as` / `$ref` |
| `eval` + `kit` | none: no code runs in the file; use commands (`figcraft-use`) |
| `describe` | `get_node {id, depth, fields}`, `design_context`, `inspect.properties` |
| `lint` | `design.audit`, `design.fix`, `design.assert`, `design.rules`, plus `figcraft-hygiene` |
| `fonts_check` | `text.missingFonts`, `text.usedFonts`, `file.fontReport`, `text.fonts {family}`; `font.download {family}` when the owner allowed downloads |
| `upload` | `image.place {path}` (a layer, or `target` to fill an existing one), `file.import {path}` |
| `copy` between files | `edit.copy` + `edit.paste` with `document`, or `file.import` |
| `export`, `screenshot` | `export {path}`, `export_assets`, `file.exportAssets`, `file.exportLayers {dir}`, `screenshot` |
| `doc_snapshot` | `save_file`, `export {format: "fig"}`, `variable.export` |
| `checkpoint`, `undo` | `undo`, `branch.*` (git tracks versions; never `file.saveVersion`) |
| `view_get`, `view_set` | `inspect_document` (selection), `select`, `page.select`, `view.*` commands, `inspect_ui` |
| `events`, `wait`, `watch` | `wait_for_changes` (comments only) |
| `ui_screenshot` | `screenshot {window: true}` (attached only) |
| `codegen_set` | `codeConnect.set`, `component_mappings`, `sync_mappings`, `devResource.add`, `inspect.code` |
| `run`, `async`, `job_wait`, `journal`, `status` | none: `batch` is the multi-step call; calls are synchronous |
| `lanes`, `claim` | none (see `SKILL.md` § Many sessions) |
| `icons_search`, `icons_place` | `icons.libraries`, `icons.download`, `icons.search`, `icons.insert`, or `file.import` / `image.place` |
| `glossary_get`, `glossary_set` | none |
