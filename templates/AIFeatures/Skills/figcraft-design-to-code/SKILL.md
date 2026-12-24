---
name: figcraft-design-to-code
description: "Implement a FigCraft design (a frame, screen or component in a `.figcraft` file) as code in the user's project, using FigCraft's Dev Mode inspect commands (`inspect.code`, `inspect.componentCode`, `inspect.properties`, `inspect.assets`) as the reference. Use when the user wants to implement, build, port or code up a FigCraft design: 'implement this FigCraft screen', 'build this from the .figcraft file', 'FigCraft design to code', 'turn this FigCraft frame into code'. FigCraft counterpart of figma-design-to-code; for figma.com designs use figma-design-to-code."
disable-model-invocation: false
---

# FigCraft design to code

Load `ezg-figcraft-bridge` first (server choice, connect, the missing-MCP rule). Open the design with `open_file {path}` and find the target layer id (`inspect_document {depth: 1, fields: ["name","type"]}`, `node.find {name}`, or the ready-for-dev list below).

## Context

FigCraft has no single `get_design_context` call. The same evidence comes from four commands, all read-only, run with `run_command` (or one `batch`):

| Need | Command | Returns |
|---|---|---|
| Visual target | `screenshot {ids: [id]}` (or `export {ids, format: "png", scale: 2, path}`) | PNG of the layer |
| Reference code | `inspect.code {id, language}` | `{code, language, connected}` for the whole layer tree |
| Component props | `inspect.componentCode {id, language}` | properties with params, types and defaults; the definition; the connected snippet |
| Exact values and tokens | `inspect.properties {id}` | layout, auto layout, typography, fills, strokes, effects, each row with its style or variable name (`token`) |
| Assets | `inspect.assets {ids: [id]}` | image (PNG) and icon (SVG) layers to hand over |
| Redlines and notes | `annotation.list {ids: [id]}`, `devMode.measurements {id}`, `devResource.list {id}` | designer notes with pinned properties, kept measurements, dev links |

`language` is one of `css` (default), `html`, `react`, `leptos`, `vue`, `tailwind`, `swiftui`, `compose`, `arkui`, `flutter`. Pick the project's stack. `tailwind` gives React with Tailwind v4 classes; its theme comes from `variable.export {format: "tailwind"}`.

- You MUST take a `screenshot` of the target before editing code. It is the visual target the implementation must match.
- You MUST implement from `inspect.code` + `inspect.properties` output. The screenshot is the target, NEVER an implementation asset.
- `inspect.code` on a big frame is long. If it is too coarse for a part, run it again on that child's id (from `get_node {id, depth: 1}`), several children in one `batch`.
- Handoff status: `inspect.readyForDev {}` lists frames and sections marked ready for dev; `status: "changed"` lists the ones that changed since they were marked. `dev.compare {id}` lists what changed (added, removed, modified layers) since the mark or since a saved version.

## What the reference code is (facts, 0.18.1)

- Positions are **absolute**: a non-auto-layout frame becomes `position: absolute; left; top` (or `.offset`, `Modifier.offset`). Auto layout frames become flex, `HStack`/`VStack`, `Row`/`Column`.
- A bound variable shows as the token: CSS `var(--brand-coral, #FF7A6B)`; SwiftUI and other languages use the variable's `codeSyntax` name when set (`variable.update {variable, codeSyntax: {iOS, WEB, ANDROID}}`), else the raw value.
- **A component connected to code** (`codeConnect.set`) prints its import and snippet instead of generated markup (`connected: true` on that call, or the snippet inside a parent's code). See `figcraft-code-connect`.
- An unconnected component instance prints as a call to a generated component named after it (`<Button label="Start" />`); `inspect.componentCode` gives that component's generated definition.
- **Images print as a placeholder** (`background: url(image.png)`), not as a file name.
- **Vectors and icons do not print as SVG.** They come out as empty boxes with borders (CSS) or `Image("Vector")` with a comment to export the asset (SwiftUI). Use the exported SVG files.
- There are no download URLs. Assets come from export (Assets section below).

## Implementation

- You MUST adapt the reference code to the project's stack and conventions, and look at likely project paths BEFORE editing. Treat the reference as a high-fidelity, non-interactive prototype: turn absolute positions into the project's own layout unless the design can only be expressed with fixed positions. Find which parts are meant to be interactive and build them as interactive code.
- You MUST look in the project and its installed design libraries for components, assets and tokens that match the design BEFORE editing. Reuse or compose them instead of raw markup, inline styles or hardcoded values. Change or extend them ONLY when they cannot express the design. `inspect.properties` names the variable and style behind each value: map it to the project's token of the same role.
- You MUST use a Code Connect snippet exactly where it appears, and reuse that connected component directly UNLESS it cannot be configured or extended to express the design. Styling or wiring effort is NOT an exception.
- You MUST use every visible static asset (image or SVG) in the EXACT place the design uses it, substituting only an EXACT match that already exists in the codebase or design library. NEVER omit, edit, redraw, extract paths from, inline, substitute or misuse an asset. Keep imagery that comes from an API, a prop or data dynamic. Do not override an exported SVG's root `width` and `height` when you style its wrapper; avoid broad 100% × 100% sizing.

## Assets

1. `inspect.assets {ids: [id]}` → `{assets: [{id, name, kind: image|icon|export, exports}]}`.
2. `file.exportLayers {ids: [id], assets: true, dir: "<project asset folder>"}` writes each asset: icons as SVG, images as PNG, layers with their own export settings as set. Run it with `assets: true`: without it the command fails when no layer has export settings.
3. One layer at another format or scale: `export {ids: [layerId], format: "svg"|"png"|"webp"|"pdf", scale, path}`.
4. Leave NO reference to a placeholder (`image.png`, `Image("Vector")`) in code. Read only metadata and root size of an asset file unless the task needs its bytes.

## Verification

- You MUST verify only the requested screen or component. Note pre-existing out-of-scope mismatches; do not change them.
- You MUST verify, for EVERY visible static asset: a non-empty local file, the design slot or layer it belongs to, its call site, and its rendered size and position. Fix EVERY in-scope mismatch before finishing. One substituted, mismatched or misproportioned asset is a FAIL.
- Compare the running implementation with the `screenshot` from the start, at the same size.

## What FigCraft lacks here (facts, 0.18.1)

- No `get_design_context`-style bundle (code + screenshot + asset URLs in one call): run the commands in the Context table.
- No "sparse response" signal: decide yourself when a frame is too coarse and inspect its children.
- No asset download URLs: export assets to disk.
- No SF Symbol names in the output (see `figcraft-swiftui`).
