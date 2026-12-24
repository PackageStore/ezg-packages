---
name: figcraft-use-figjam
description: "Board work in FigCraft: sticky notes, shapes with text, connectors, sections, tables, mind maps, stamps, marker, board templates, voting and the timer, in a FigCraft board file (`file.newBoard`, `board.*` commands). Use with figcraft-use when the user wants a whiteboard, retro, brainstorm, workshop, kanban, meeting or planning board in FigCraft or a `.figcraft` board: 'make a FigCraft board', 'retro board in FigCraft', 'add stickies in FigCraft'. FigCraft counterpart of figma-use-figjam; for FigJam (figma.com/board) use figma-use-figjam."
disable-model-invocation: false
---

# figcraft-use-figjam: boards in FigCraft

FigCraft has a board file kind: a light page with sticky notes, shapes with text, connectors, marker, stamps, tables, mind maps, a shared timer and voting. Agents build boards with the `board.*` commands through the FigCraft MCP tools. Load `ezg-figcraft-bridge` (connect, files, verify) and `figcraft-use` (command rules) first; this skill adds the board part.

All commands below were run on FigCraft 0.18.1 headless.

## Files and inspection

- New board: `run_command {command: "file.newBoard", params: {name}}` returns `{index, kind: "board"}`. A board from a starter: `board.templates` lists `retrospective`, `brainstorm`, `weeklyPlanner`, `flowChart`, `kanban`; `board.template {name, x?, y?}` places one and returns its `ids`.
- A board has one page. `page.add` exists, but keep a board to one page and group content with sections, as a FigJam board does.
- `inspect_document {depth, fields}` and `get_node {id, depth, fields}` read boards like any file. Board layers carry `board: {type: "sticky" | "shape", shape?}`. Stickies and shapes are FRAMEs with a TEXT child; connectors are VECTORs; a connector label is its own top-level FRAME named `Label`.
- Find layers: `run_command node.find {text?, name?, type?}`.
- There is no separate read tool for boards, and none is needed: the normal inspect tools work.

## Node types

| Need | Command | Returns |
| --- | --- | --- |
| Sticky | `board.sticky {x, y, text?, color?, author? (false: none), parent?}` | `{id, text}` (text = the TEXT child id) |
| Next sticky beside one | `board.nextSticky {id, side: right\|below\|left\|above, edit?}` | `{id, text}` |
| Shape with text | `board.shape {shape, x, y, width?, height? (default 160), text?, color?, parent?}` | `{id, text}` |
| Next connected shape | `board.addConnected {id, side?, at?}` | `{id, text, connector}` |
| Connector | `board.connector {from, to (layer id or {x, y}), fromSide?, toSide?, style?: straight\|elbow\|curved, startCap?, endCap?, label?}` | `{id, label?}` |
| Label on a connector | `board.label {id, text}` (empty text removes it) | `{id, label}` |
| Section | `node.create {type: "section", x, y, width, height, name}` | `{id}` |
| Text | `text.create {text, x, y, parent?, width? (fixed width wraps), props: {fontSize, fontStyle, ...}}` | `{id}` |
| Table | `board.table {cells: [[...], ...] \| rows, columns, x?, y?}` (max 50 x 20) | `{id, rows, columns, cells: ids}` |
| Table rows / columns | `board.tableEdit {id, action: addRow\|addColumn\|removeRow\|removeColumn, index?}` | |
| Mind map | `board.mindMap {x?, y?, text?, children? (max 20)}`, `board.mindMapAdd {id, relation: child\|sibling, text?}` | node ids; the map lays itself out |
| Stamp | `board.stamp {x, y (centre), stamp: thumbsUp\|heart\|plusOne\|star\|question\|check}` | `{id}` |
| Marker | `board.ink {points \| path, highlighter?, color?}` | `{id}` |
| Image | `image.place {path \| data, x?, y?, width?, height?, parent?}` | `{id, ...}` |

Shapes: `rectangle`, `roundedRectangle`, `ellipse`, `diamond`, `triangle`, `triangleDown`, `parallelogramRight`, `parallelogramLeft`, `trapezoid`, `pentagon`, `hexagon`, `octagon`, `star`, `plus`, `arrowLeft`, `arrowRight`, `chevron`, `speechBubble`, `database`, `document`, `predefinedProcess`, `manualInput`, `internalStorage`.

Board colours by name: `yellow`, `orange`, `red`, `pink`, `violet`, `blue`, `green`, `gray`, or any hex. Details and a palette for board layouts: [references/board-reference.md](references/board-reference.md).

FigJam node types with no FigCraft board command: **code block** (use a section with a monospace `text.create`; FigCraft has no syntax highlighting) and the numbered **label** callout (use a small `board.shape {shape: "ellipse", width: 40, height: 40, text: "1"}`).

## Rules

1. **Build a board in one `batch` per part**, steps linked with `as` and `{"$ref": name}`. A part is one section with its content. Several parts in one batch are fine; a batch is one undo step and rolls back on the first error.
2. **Always pass `color`** on stickies and shapes. Without it a new one takes the colour used last, not a fixed default.
3. **Put content in sections with `parent`.** `board.sticky`, `board.shape`, `text.create` and `node.create` take `parent`; x/y are then relative to the section. `board.table` takes no `parent`: tables stay on the page at page coordinates, so place them inside the section's area or beside it.
4. **Connectors and their labels live on the page**, not in a section, even when both ends are in one. Moving a section moves its children; the connectors follow their ends.
5. **Change text** with `set_properties {ids: [<text id>], props: {characters}}` on the TEXT child id that the create command returned (or `edit.findReplace {find, replace}` for many). No font loading step exists.
6. **Restyle board items** with `board.setColor {ids, color}` (stickies, shapes, connectors, ink) and `board.setStyle {ids, shape?, fontSize?, style?, startCap?, endCap?}`. Sections and frames are not board items: use `set_properties {props: {fill}}`.
7. **Dashed or thick connectors:** `set_properties {ids: [<connector>], props: {dashes: [10, 8]}}` or `{strokeWeight: 4}`.
8. **Verify by image.** `export {ids: [<section>, <connectors>, <labels>], format: "webp", path}` composites them into one picture; without `ids` it exports the selection only. Or `screenshot {ids}` to look inline. Fix cut text and overlaps before you report.
9. **Save** with `save_file {path: "<abs>/<name>.figcraft"}`. A headless board is lost when the session ends.

## Live sessions on a board

Only useful on the attached server (`mcp__figcraft-app__*`), where people are in the app:

- Timer: `board.timer {action: start|pause|resume|add|stop, minutes?}`, `board.timerState`.
- Voting: `board.vote {action: start, votes?, on?: all|stickies|selection}`, then `end`; `board.voteResults` lists results once ended.
- Grid: `board.grid {style: dots|lines|graph|none, spacing?}`.

## Planning board content

For any board-content request (template, retro, brainstorm, ice breaker, meeting board, decision board), read [references/plan-board-content.md](references/plan-board-content.md) first: design principles, spacing grid, type scale, colour meaning, workflow (plan, build in parts, reflow, audit) and archetypes. Load the references you need in one parallel read.

## Images on a board

`image.place {path, x, y, width?, parent?}` (an absolute path on disk) or `{data: <base64>}`. FigJam needed `upload_assets`; FigCraft reads the file directly.

## Diagrams

Flowcharts, architecture, sequence, state, ER and gantt diagrams on a board: skill `figcraft-generate-diagram`, which lays them out with a script.
