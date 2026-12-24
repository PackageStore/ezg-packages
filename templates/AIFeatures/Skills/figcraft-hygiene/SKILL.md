---
name: figcraft-hygiene
description: Pre-flight and post-flight contract gate for FigCraft design files (`.figcraft`). Checks structure (no flat screens, naming, grouping, a tidy canvas with nodes at most 100 px apart) and visual integrity (9-slice, component reuse, text style binding, layout grid, concentric radius, face centre) on FigCraft's own layer JSON. Runs inline before and after any FigCraft write workflow and blocks on failure. Use when the user says "figcraft hygiene", "check the FigCraft file", "tidy the FigCraft canvas", or types /figcraft-hygiene. Figma files use figma-hygiene.
---

# FigCraft Hygiene Gate

Enforces structural and visual contracts on the target FigCraft design file.
Runs **inline** (never as a wait-for subagent) pre-flight and post-flight via
`node scripts/audit.mjs` and `node scripts/tidyCanvas.mjs`, blocking if any
blocking contract fails. Counterpart of `figma-hygiene`: same rule ids and debt
codes, reading FigCraft layer JSON (`inspect_document`, `get_node`).

Connecting, files and MCP servers: skill `ezg-figcraft-bridge`. Writing fixes:
skill `figcraft-use` first. Safe-area rule: `y 0` = safe-area top
(`.claude/rules/ui-safe-area.md`).

## When this skill fires

| Trigger | What runs |
|---|---|
| **Pre-flight** (before any FigCraft write workflow) | Structure + naming checks (Tier 1) on the target screen |
| **Post-flight** (after the FigCraft write completes) | Full contract gate (Tier 1 + Tier 2) + `tidyCanvas.mjs --mode tidy` on touched pages |
| **Manual** (`/figcraft-hygiene`) | Full contract gate on a given screen or all screens |

## Design rules

Summary of the human contract (`rules.json` is its machine form; where they
disagree, the table wins). Deep construction math and edge cases live in
[references/design-rules.md](references/design-rules.md).

### Layout grid — the backbone (V-4)

Every screen is composed on a 6-column grid, in FigCraft and Unity alike:

- Design frame is **1080×2400** portrait: **6 columns of 150 px**, **24 px gutters**, **30 px side margins**. Column left edges: **x = 30, 204, 378, 552, 726, 900**.
- Safe zone: no interactive element in the **bottom 60 px**. The top edge has no safe zone (`y 0` = safe-area top).
- Every screen-size frame must carry an applied layout grid style (`style.create {type: "grid"}` + `style.apply`; checked by `V-4`).
- Spanning: full-width panels span 6 columns, cards span 2, item-grid slots span 1.5–2. Unity anchors to the same column math.

### Reuse rule — components and instances (S-6)

Anything used more than 2 times MUST be a FigCraft component with instances
(imported by `figcraft-to-unity` as `PrefabUtility.InstantiatePrefab` links; see
`.claude/skills/figma-to-unity/reference/prefab-contract.md`). Override text/icon
in the master's own slot — never hide a master layer and stack a duplicate on top.

- **Icons:** a hand-drawn icon that duplicates an icon already in the file, an
  enabled library (`component.list`, `library.*`), or FigCraft's `0.20.0` built-in
  icon libraries (`icons.libraries`, `icons.search`, `icons.insert`) is a reuse
  finding. **Advisory only:** report a warning, never block the gate.

### Clip content — off by default (S-7)

Every frame, component, component set and instance has **Clip content OFF**
(`clip: false`). FigCraft creates frames, components and component sets with
clip ON by default, so always pass `clip: false`. Only four frame kinds may
clip: screen-size frames, scroll lists (`Scroll`), `Mask-*` frames (no fill,
STRETCH/STRETCH, children radius 0; never `isMask`), and 9-slice frames
(`isSliceFrame`: frames holding `slice_ROW_COL` children). See
`references/design-rules.md` § Clip content.

### Concentric radius (V-5) & Face area (V-6)

- **V-5 (blocks):** an inner shape inset evenly by `d` in an outer shape's
  corner takes `r_inner = max(0, r_outer − d)` within 1 px (exempt: image-fill
  art, 9-slice plates, `Mask-*` children, `pinned-geometry` debt). Concentric
  token pairs use `radius/<owner>/outer` and `radius/<owner>/inner`.
- **V-6 (blocks):** in every button, plate, chip and pill (height ≤ 240 px), the
  content group is centred on the **face** (innermost `face`/`plate` minus its
  bottom inner-shadow lip) within 1 px on both axes, and no content reaches into
  the lip or past the face edge. Construction layers (`lip`, `stroke`, `outline`,
  `gloss`, `highlight`, `rim`, `shine`, `shadow`, `track`, `bg`, `background`,
  `hit`) are excluded. Detail: `references/design-rules.md`.

### Popup composition (S-8)

Every popup lives inside one root-level `Container-<Feature>Popup` frame
directly under the screen frame (footprint encloses overhang, left/right on
column edges, bottom above safe zone, CENTER/CENTER, `clip: false`). Main plate
and each stacked panel sit in sub-containers; corner overhangs (close button,
badge) are absolute children of their panel. Detail: `references/design-rules.md`.

### Naming (S-9) & Visible layers

- Every node, component, screen frame (`Screen-<Name>[-<State>]`) and style uses
  PascalCase segments joined by hyphens (`Card-Offer`, never `Card_Offer` or
  spaces). Single underscore exemption: 9-slice cells `slice_ROW_COL`.
- Screen frames hold only visible layers (no alpha-0 debris, empty frames, or
  off-viewport scroll rows). Detail: `references/design-rules.md`.

### Canvas layout — one glance per page (S-10)

- Dark grey canvas fill (never white). Feature screens grouped in `SECTION`s on
  `Screens` (play order); every master (`COMPONENT` / `COMPONENT_SET`) sits in
  its family `SECTION` (prefix before `-` or `/`) on `Components`. Retired parts
  wait in `Unused`. Never touch designer reference images (`designer-intent`).
- Rows pack left-to-right (sections/masters tallest first; screens in play
  order) toward ~1.6:1 aspect, gaps ≤ 100 px, zero overlaps, section padding
  100 px, all children inside section bounds.
- Run `node scripts/tidyCanvas.mjs --mode tidy` on every touched page after the
  last write (except pages with page-level `designer-intent` debt).

## Contract tiers

One table, `rules.json`, holds every rule. One CLI, `scripts/audit.mjs`, runs
every row. `Blocks` is the row's `blocks` field: `yes` fails the run, `no` is
reported as a warning only.

### Tier 1 — Structure (pre-flight + post-flight)

| # | Contract | Pass condition | Blocks |
|---|---|---|---|
| S-1 | **No flat screens** | Every screen frame has at least one child that is a FRAME (not RECTANGLE/TEXT/INSTANCE at root) | yes |
| S-2 | **No generic frame names** | Zero nodes named `Frame`, `Frame N`, `Group`, or `Group N` in the screen subtree (FigCraft's default names are `Frame 1`, `Group 1`) | yes |
| S-3 | **Container- naming** | Every non-component FRAME with `minChildren` (2) or more children has a name that starts with an allowed prefix (`Container-`, `Btn-`, `Header-`, `Row-`, `Slot-`, `Group-`) or is an exempt name (`Title`, `Top-Bar`, `Bottom`, or one containing `Scroll`). A frame with one child is not a grouping frame. | yes |
| S-4 | **Auto-layout where uniform** | When 2 or more sibling instances of the same component have equal spacing, their parent is an auto-layout frame | no |
| S-5 | **Grid where grid** | When instances form an NxM pattern (N 2 or more, M 2 or more), their parent is a single container | no |
| S-6 | **Component reuse** | Art/structure repeating 3 or more times across the audited screens is a component, not loose nodes | no |
| S-7 | **No clip content** | Zero nodes with `clip: true` in the subtree, except the screen frame itself, scroll lists, `Mask-*` frames, and 9-slice frames (`isSliceFrame`: `slice_ROW_COL` children) | yes |
| S-8 | **Popup containment** | On a popup screen, the plate instance, its close button, its content containers and any stacked panels share one root-level `Container-*Popup` frame whose left/right edges sit on column edges and whose bottom edge sits above the bottom safe zone, constraints center/center, `clip: false` | no |
| S-9 | **No underscores** | Zero names containing `_` (or a space) in the subtree (nodes, instances, screen frame, and the styles they bind) except `slice_ROW_COL` cells | yes |
| S-10 | **Tidy canvas** | On the page the workflow writes to, every master sits in its family section, and in the page and in each section no two children overlap, every gap between row neighbours and between rows is at most 100 px, no row passes its wrap limit, and every child of a section lies inside the section's box | yes |

### Tier 2 — Visual integrity (post-flight only)

*(Rule ID `V-2` is retired; Tier 2 runs `V-1` and `V-3`–`V-6`.)*

| # | Contract | Pass condition | Blocks |
|---|---|---|---|
| V-1 | **9-slice usage** | Every button plate and frame background listed in the project's nine-slice registry is built as 9-slice (`slice_ROW_COL` cells), not one image fill | no |
| V-3 | **Text style binding** | Every TEXT node outside instances is bound to one shared text style (`styles.text`; a text whose ranges use several styles or none fails) | yes |
| V-4 | **Grid style presence** | Screen frame has an applied grid style (`styles.grid`) | yes |
| V-5 | **Concentric radius** | Every inner shape in an outer shape's corner has radius `max(0, r_outer − d)` within 1 px | yes |
| V-6 | **Face centre** | In every button, plate, chip and pill, the content group is centred on the face (the box minus the lip and outline) within 1 px and no content reaches into the lip | yes |

Rule parameters live in `rules.json` (`params`) and can be shallow-overridden in
`project.json` (`ruleParams`); `blocks` cannot be overridden. Projects with
code-bound names set `boundNamePattern` in `project.json` (honoured by `S-3`,
`S-9`).

## Running, debt, failure handling & adding rules

- **How it reads FigCraft** (`adapt.mjs`, `figcraft-cli convert` offline reads): `references/running.md` §How it reads FigCraft.
- **Commands & flags** (`audit.mjs`, `--attach 7980`, `--file`, `--from-json`, `tidyCanvas.mjs`): `references/running.md` §Running the checks.
- **Debt** (`<debtDir>/<debtKey>.json`, `debt-codes.json`), **Failure handling**, **Adding a rule**: `references/running.md`.

## What stays manual

| Rule | What to check |
|---|---|
| S-8 | That the plate sits at the root of the popup container and the panels read as one popup |
| S-6 | Cross-screen judgement: whether repeated art across screens deserves a master |
| Constraints | Duplicate a screen at a larger size, check anchors, run the gate, then delete the copy. Images in scalable components use Scale constraints; fit Fill-mode frames to image aspect; swapped silhouettes in one banner share frame size and baseline |

## Inline workflow integration

Run pre-flight and post-flight **inline in the current session** (do not spawn a
subagent just to wait on `audit.mjs`, per `.claude/rules/subagents.md`):

1. **Pre-flight:** run `node .claude/skills/figcraft-hygiene/scripts/audit.mjs` with Tier 1 rules (`--rules S-1,S-2,S-3,S-4,S-5,S-6,S-7,S-8,S-9,S-10 --fail-on block`). Proceed only if exit code is `0`.
2. **Write:** execute the FigCraft edits.
3. **Post-flight:** run `node .claude/skills/figcraft-hygiene/scripts/tidyCanvas.mjs --mode tidy` on every page written to, then run `node .claude/skills/figcraft-hygiene/scripts/audit.mjs --fail-on block` over all rows. Mark the screen done only if exit code is `0`.
