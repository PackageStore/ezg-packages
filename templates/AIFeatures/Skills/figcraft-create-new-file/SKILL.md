---
name: figcraft-create-new-file
description: "Use when the user wants a new FigCraft file: a design file, a board (whiteboard), or a file from one of FigCraft's starter templates, saved as `.figcraft`. Load it before `file.new`, `file.newBoard` or `file.newFromTemplate` on the FigCraft MCP servers. Triggers: \"new FigCraft file\", \"create a figcraft file\", \"start a FigCraft board\", \"FigCraft from template\". FigCraft counterpart of figma-create-new-file; for Figma files use figma-create-new-file."
---

# Create a new FigCraft file

FigCraft files are local `.figcraft` files. There are no plans, teams or projects: a new file is an unsaved tab until you save it to a path. Load `ezg-figcraft-bridge` first (servers, `document` ids, saving).

## Step 1: Pick the kind and the path

- **Kind** from the request:
  - design file (screens, components, tokens): `file.new`
  - board (stickies, shapes with text, connectors, mind maps): `file.newBoard`
  - a starter template: `file.newFromTemplate {template}`. Ids on 0.18.1: `mobile-app`, `landing-page`, `dashboard`, `design-system`, `wireframe-kit`, `social-posts`, `slides`, `icon-set`. `template.list` lists them live with a description and size.
  - If the kind is unclear, ask the user.
- **Name**: the user's, else a short one.
- **Path**: where the repo keeps its design files (its docs name the folder), else ask. Use an absolute path ending in `.figcraft`.
- There is no slide file kind and no file kind for Figma's "Slides" or "Make": the `slides` template builds slides as frames in a design file.

## Step 2: Create it

`run_command`:

```json
{"command": "file.new", "params": {"name": "Shop screens"}}
{"command": "file.newBoard", "params": {"name": "Flow map"}}
{"command": "file.newFromTemplate", "params": {"template": "design-system", "name": "Kit"}}
```

The result is `{index, kind}` (or `{index, template}`): `index` is the tab, not the document id. The new file is in front. Call `run_command {command: "doc.list"}` and take the `id` of the new row: pass it as `document` in every later call.

## Step 3: Save it

`save_file {document: <id>, path: "<abs>/<name>.figcraft"}`. The first save needs `path`; later saves reuse it. Until then the file exists only in the MCP server's memory (headless) or as an unsaved tab (attached).

## Step 4: Set it up (design files)

Optional, as the task needs:

- pages: `page.rename {id: 1, name}`, `page.add {name}`
- a phone frame: `frame.create {preset: "Android Medium" | "iPhone 17" | …}` (`frame.presets` lists them), or `node.create {type: "frame", width, height}` for the repo's own canvas size
- colour profile: `file.colorProfile {profile: "srgb" | "displayP3"}`
- tokens, styles and components: `figcraft-tokens`, `figcraft-components`

Then `save_file {}` again.

## Notes

- A file from a template is a full starter (the `design-system` one has pages, paint and text styles, Light and Dark variables and components). Read it with `inspect_document` before building on it.
- With the attached app (`figcraft-app`), `file.new` opens a new tab in the owner's window.
- Offline, with no MCP session: `figcraft-cli run setup.json --out <path>.figcraft` creates a new design file from a command script (`ezg-figcraft-bridge` § CLI).
