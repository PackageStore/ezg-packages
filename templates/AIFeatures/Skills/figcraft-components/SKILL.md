---
name: figcraft-components
description: Build and grow the component layer of a Unity / game UI FigCraft file (.figcraft) — single-axis component sets, State ladders, component properties, slots, promotion of repeated screen art into masters, and instance adoption — with FigCraft commands and headless scripts. Use when asked to "add a component in FigCraft", "add states to a FigCraft button", "make this reusable in figcraft", "the FigCraft Components page is thin", "extract this card into a FigCraft component", "add a variant in FigCraft", "swap the copies for instances in FigCraft", or when a game UI FigCraft screen holds art that repeats. Does NOT cover web/app multi-theme CSS libraries (use figcraft-generate-library), does NOT create variables or bind tokens (use figcraft-tokens), does NOT build screens from a plan (use figcraft-build), does NOT run the structure or 9-slice gate (use figcraft-hygiene). Figma files use figma-components.
---

# Components (FigCraft)

The FigCraft counterpart of `figma-components` for **Unity / single-theme game UI**
files (one fixed frame, three pages `Screens`/`Components`/`Icons`). For web/app
multi-theme code-driven libraries, use `figcraft-generate-library` instead —
never combine the two.

A new or changed component needs its references and an approved blockout
first, or the work is refused (`game-ui-art-craft` §0 References, blockout,
then the real UI). Provenance: `PROVENANCE.md`.

## Project settings

Every project value — the target `.figcraft` file, the body font, the frame
size, the grid style and geometry, and the page names — lives in the project's
own settings, never in this skill.

| Placeholder | Means |
|---|---|
| `F` | the target `.figcraft` file |
| `<body-font>` | the project's one font `{family, style}` |
| the frame size | the one fixed screen size |
| the grid style | the file-local grid style (`style.list {type: "grid"}`) |
| Screens / Components / Icons | the three page names (a fixed convention); ids from `page.list` |

The scripts take a file, page names and node ids as inputs and never hardcode
any of them.

## Prerequisites

1. **Core FigCraft mechanics** (`batch`, `$ref`, `save_file`/reload protocol,
   `#RRGGBB`, font checks, `file.saveVersion` ban, no-captures): load
   `ezg-figcraft-bridge` and `figcraft-use` before any write.
2. `figcraft-hygiene` runs inline pre/post on any write. `S-6` (component
   reuse) is the rule this skill exists to satisfy; `S-2`/`S-3` govern the
   node names inside every master; `S-10` governs where each master sits.
3. `figcraft-tokens` owns variables, scopes, text styles and naming. This skill
   **binds** to tokens that already exist; it never mints one. A colour,
   radius or spacing value with no token: hand that job to `figcraft-tokens` first.
4. Read `reference/component-spec.md` before building any set, and
   `reference/component-creation.md` before writing the steps. Read
   `reference/instances-and-overrides.md` before editing a master that has
   instances, or swapping or resetting instances.

`<scripts>` is this skill's `scripts/` dir (`figcraft-cli run`, shares `figcraft-tokens/scripts/fc_read.py`).

## Ownership boundary

| Job | Skill |
|---|---|
| Create a variable, set scopes, mint a text style | `figcraft-tokens` |
| Bind an existing token to a component property | **this skill**, using `figcraft-tokens` names |
| Node naming, `Container-` prefix, hyphen rule, generic names | `figcraft-hygiene` (S-2, S-3, S-9) |
| Variant property names and the `State` ladder | `figcraft-tokens/reference/naming-conventions.md` |
| 9-slice construction | `figcraft-build` (`nineSlice`) |
| Screen structure, auto layout, grid style presence | `figcraft-hygiene` |
| Component set, variant axes, component properties, slots, promotion | **this skill** |

## The grid contract

Every screen is the project frame size on the file-local grid style: a fixed
number of equal columns with a fixed gutter and side margin, plus one row band
marking the bottom safe zone. Read the geometry from the grid style; never
hardcode it here.

| Measure | Token |
|---|---|
| Column width | `space/column` |
| Gutter | `space/gutter` |
| Side margin | `space/margin` |
| Row pitch | `space/row-pitch` |

**Column spans.** `span(n) = n × column + (n − 1) × gutter`. Compute the table
once from the grid style and size new masters to it
(`scripts/promote.py promote --col --gutter` reports the span).

**A new master snaps to `span(n)`. An existing one does not get retro-fitted.**
An imported master off the column grid is pinned debt: art tolerance is
0.00 px, so resizing it fails the verify pass on every screen that instances it.

**The safe zone binds the master, not just the screen.** A component placed at
the bottom of a screen must sit above the bottom safe zone. The top edge has no
safe zone.

**Minimum touch target is ≈44 pt.** Convert it to a px floor at the design
width and hold every tappable master to it. Anything smaller needs a
transparent hit frame, with the reason in the description.

## Critical rules

1. **Bind, never paste.** Every fill, stroke, radius and auto-layout gap in a
   master binds to a `Semantic` variable from `figcraft-tokens`
   (`variable.bind`). A raw value in a master is a defect. A shape nested in
   another shape's corner binds the inner token of its radius pair
   (`radius/<owner>/inner`) — `figcraft-hygiene` V-5.
2. **Never detach a component.** Vary content with a variant, a boolean, an
   instance swap, an exposed instance or a slot (`reference/slots-guide.md`).
3. **Bind and edit inside the master, never on an instance.** FigCraft refuses
   moving a child of an instance and stores a resize as a `size` override.
   Only fills, text, name, visibility and properties belong on an instance.
4. **`State` is `Default` / `Pressed` / `Hover`.** No `Normal`, `Disabled`,
   `Active`, `Focused`, `Loading` or `Error`.
5. **Component properties are set-level with a single default; bindings are
   per layer.** A property added after the variants exist binds only the layer
   it was added on: add properties on the base before making variants, or bind
   each variant's layer (`component.bindProperty`). When the value must follow
   the variant, give each variant its own nested instance and expose it.
6. **Every variant name is unique within its set,** and the set's axis matrix
   has no holes: FigCraft silently gives an instance a near variant for a
   missing combination (`scripts/validate.py` checks both).
7. **One axis per set; compose, never multiply.** A set carries one variant
   axis, `State` included. `State` is the outer set, the interactive root;
   every other quality is its own set, nested as an exposed instance: N colours
   and 3 states are N + 3 variants, not N × 3. Size flows from the nested set:
   the outer variant is auto layout, hug on both axes, and the nested instance
   hugs with no size override. Keep two axes in one set only when one axis's
   recipe reads the other axis's value. The 30-combination cap stays as the
   backstop. A bigger icon or button is a resized instance, never a `Size`
   variant (`reference/instances-and-overrides.md` § Construction). Add no variant
   nobody asked for: after a change, count each variant's instances, delete the
   unused ones and tidy the set. See `reference/component-spec.md` *Composed sets*.
8. **One `instanceSwap`, never a variant per icon.**
9. **Clip content off on every master, slot and container** (`clip: false`).
   **FigCraft components clip by default:** pass `clip: false` at creation. The
   only frames that may clip are scroll lists and `Mask-*` frames —
   `figcraft-hygiene` S-7.
10. **Generic UI is real geometry; special assets stay PNG.** A component built
    from an image fill has no bindable surface. Genericize the chrome first
    (`figcraft-tokens` Phase 2b).
11. **Never touch font identity or the text style.** Every TEXT node stays on
    `<body-font>` with a text style (`styles.text`).
12. **New masters live on `Components`; icons on `Icons`.** No page per
    component. `object.moveToPage` moves a node between pages.
13. **One component set per write, verify, then continue.** Never build on
    unverified work. In the attached app, never run two writers on one page.
14. **Match verification depth to the change.** Variant, property, binding and
    rename changes are deterministic — read them back right after the write
    (`scripts/validate.py`, `component.properties`). Only new geometry needs a
    `screenshot`.
15. **Promotion changes screens.** Replacing loose nodes with instances writes
    the Screens page and must pass the screen verify pass (art tolerance
    0.00 px, text ink 2 px) plus the `figcraft-hygiene` post-flight.
16. **Never renumber or re-case an existing component.** Id maps and the Unity
    prefab names key off the current names. A new set is named `Component 1`:
    rename it in the same write.
17. **Keep the page readable at one glance.** A new master or set belongs in
    its family section; after the last write to a page, tidy it with
    `figcraft-hygiene` (S-10). Beside each complex set sits one
    default demo instance or a demo row of its states, with the master's
    booleans off so a new instance starts clean. Masters, test instances and
    demo frames never sit on the Screens page.
18. **Colour variants share one base; effects live in the shape.** Every
    colour variant is an instance of one base (face, lip, gloss) where only
    colours differ, bound to colour-family variables; bevel and rim colours
    come from each part's own fill, never one shared shadow colour. Shadow,
    bevel, rim and outline are the shape's own effects and strokes (outline =
    outside stroke on the face); layers only for real geometry. Effect colours
    are black or white at low opacity, set in the master: read and report the
    current values before changing them. [owner rule]
19. **Recolourable parts are one master plus colour modes or a `Color` axis.**
    Never recolour an instance by hand or clone a colour variant. A fill level
    is set per instance by a hard-stop gradient
    (`reference/instances-and-overrides.md`). A family sprite is never tinted in
    the engine (it goes muddy): re-hue it with a colour-filter effect or ship a
    sprite per colour. [3 repos]
20. **Faceted shapes and squircles are real geometry.** Every edge and corner
    facet has its own light or dark face (top-left lightest, bottom darkest) and
    chamfers stay concentric across base, rim and face; a bad corner is rebuilt,
    never hidden by stroke weight. A squircle is a superellipse vector, not a
    big radius with smoothing. A shape the owner starts drawing by hand is left
    alone. [2 repos]

## Workflow

### Phase 0 — Discovery (read-only)

`python3 <scripts>/coverage.py --file F --page Screens` (and `--page Components`,
`--page Icons`). Per screen: node count, top-level instances, free nodes, grid
style; repeated free nodes by name stem, size and type. Per components page:
sets, variants, axes, properties, descriptions, loose top-level nodes.

Read `reference/discovery-phase.md` to turn that into a plan. Present the
findings and **stop** — do not write until the scope is agreed.

When the owner names another file as the model, read its pages, screens and
component chains first, and copy its conventions exactly.

| Column | Content |
|---|---|
| Screen | screen frame name |
| Nodes | total node count |
| Instances | top-level instance count |
| Free nodes | non-instance nodes not inside an instance |
| Grid style | whether the grid style is applied |

The screen with the **lowest** free-node count is the standard; the **highest**
is the outlier to attack first. Every count is a snapshot, never a fact to quote.

### Phase 1 — Triage the candidates

For every repeated free node:

- **promote** — it repeats 3+ times, or twice across two screens, and the
  repeats are structurally the same. Becomes a master.
- **variant** — a master already covers it and the difference is one axis. Add
  a variant to the existing set; do not create a second set.
- **leave** — genuinely single-use.

`figcraft-hygiene` S-6 sets the floor: anything used more than twice **must** be
a component. Above that floor the call is judgement, and it is worth asking.

### Phase 2 — Build the master

Read `reference/component-spec.md` for the anatomy, then
`reference/component-creation.md` for the commands. Order:

1. Build the base as an auto-layout component (`clip: false`) with every visual
   property bound, and its text properties added.
2. Make the set: `python3 <scripts>/variants.py --file F --name <Set> --base <id> --axes '{"Color": [...]}' [--description ...]`.
   It names the base, adds one variant per value, names the set, lays the
   variants on the grid and places the set per S-10. Then change only the
   bindings that differ per variant. A second axis is a nested, exposed
   instance of its own set, built first.
3. Add `text` / `boolean` / `instanceSwap` properties (`component.addProperty`),
   binding each variant's layer.
4. Write the description with
   `figcraft-tokens/reference/component-description-template.md`
   (`node.set {description}`; read a set's back with `fc_read.descriptions`).

### Phase 3 — States

Interactive masters need a `State` axis, in its own set (rule 7).

`python3 <scripts>/states.py --file F --component <Default master> --pressed-token color/btn/pressed --hover-token color/btn/hover [--pressed-offset <px | space/tight>]`.
It takes a standalone Default master that nests the plate set as a `Bg`
instance, exposes `Bg`, makes `State=Default/Pressed/Hover`, and applies the
colour-agnostic recipe from `reference/component-spec.md`: `Pressed` moves the
content down and lays a dark `Overlay` on `Bg`, `Hover` lays a light `Overlay`;
each overlay binds one state token. `noVisualChange` lists what needs hand work.

### Phase 4 — Adopt

`python3 <scripts>/promote.py promote --file F --source <best copy> --name <Name> [--col --gutter]`
makes the master from a copy of the source on `Components`, then
`python3 <scripts>/promote.py adopt --file F --master <id> --targets <ids>`
plans the swap (dry run) and `--apply` replaces the loose copies with
instances in place, keeping their names. Size mismatches and nodes inside
instances are reported, never replaced. Never hide a master layer and stack a
duplicate on top. Then run the screen verify pass on every screen touched.

### Phase 5 — Verify

- `python3 <scripts>/validate.py --file F --set <id> [--expected N]` per set:
  axis product, duplicate names, shared positions, one-axis rule, property
  conflicts, generic names, unstyled text, clipping masters, unbound
  properties, description.
- `figcraft-tokens/scripts/audit.py tokens` per set: the unbound count must drop.
- Screen verify pass on every screen whose masters changed.
- `figcraft-hygiene` tidy and post-flight on every page written to.

## Known live findings

The file drifts between sessions, so this skill carries no frozen defect list.
Run Phase 0 and record the recurring classes:

| Finding class | How it shows | Action |
|---|---|---|
| Screens with no grid style | coverage `gridStyle: false` | `figcraft-hygiene` V-4; apply the project grid style |
| A generically named component (`Component 1`, `Frame N`) | coverage set list or `looseTopLevel` | Hygiene S-2. Name it or delete it |
| A lowercase or placeholder variant value | coverage `variants` | Axis values are PascalCase and name a real role |
| Loose frames on `Components` | coverage `looseTopLevel` | Promote or delete |
| A registry entry not on the page | registry vs `component.list` | The registry is stale; refresh it |
| A set with more than one variant axis | `validate.py` error | Compose it per rule 7 unless a recipe reads another axis |
| A clipping master | `validate.py` `clipping` | `clip: false` (FigCraft's default is on) |

## Scripts ported from figma-components

| figma-components | figcraft-components |
|---|---|
| `auditComponentCoverage.js` | `coverage.py` |
| `validateComponent.js` | `validate.py` (adds the clipping check) |
| `createComponentWithVariants.js` | `variants.py` (`component.addVariant` from a named base) |
| `addStateVariants.js` | `states.py` |
| `promoteToComponent.js` | `promote.py` (`edit.copy` + `edit.pasteReplace` for adoption) |
| `cleanupOrphans.js` | `cleanup.py` |

## Related skills

- `figcraft-tokens` — variables, scopes, text styles, naming, component
  descriptions. Owns everything this skill binds to.
- `figcraft-hygiene` — the structure and visual gate. S-6 is this skill's mandate.
- `figcraft-build` — builds frames (9-slice included) from a plan.
- `figcraft-nested-instances` — combining variants by nesting single-axis sets.
- `figma-components` — the same job in a Figma file.
