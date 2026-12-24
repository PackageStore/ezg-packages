# Component creation (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

The mechanics (base master, variants, properties, nested and exposed
instances, slots, descriptions, placement) are in
`figcraft-components/reference/component-creation.md`, tested on FigCraft
0.18.1. Read it first. This file covers what a code-driven library adds.

## 1. Architecture

- **Dependency order: atoms before molecules.** Build icons, then the parts a
  component nests (a plate, a badge), then the component. An `instanceSwap`
  property needs its icon components to exist.
- **Building blocks.** A part shared by several components is its own
  component, nested as an instance.
- **Private components.** A leading `.` or `_` keeps a component out of the
  published library (`component.hideWhenPublishing {ids}` adds the `.`).

## 2. Component page

Full library: one page per component (`page.add {name}`), matching the file's
convention; tightly related families may share a page. Single component: put it
in the existing component area. Separator pages: a page name starting with `-`
is a divider (`page.add {name: "- Components"}`).

## 3. Base component

Build the base as an auto-layout component with every visual property bound,
then the variants (bindings made after the set exists are the common cause of a
set where every variant looks the same):

- `node.create {type: "component", props: {layout, padding, gap, sizingH: "hug", sizingV: "hug", clip: false}}`
  (a new component clips by default).
- `variable.bind {ids, field: "fill" | "stroke" | "cornerRadius" | "gap" | "paddingHorizontal" | ..., variable}`.
- Text: `text.create` then `style.apply {style: <text style>}`; colour bound with
  `variable.bind {field: "fill"}`.
- Add `text` / `boolean` / `instanceSwap` properties on the base **before**
  making variants: a property added later binds only the layer it was added on.

## 4. Variant matrix

- Name the base `Size=Medium, Style=Primary, State=Default`, then
  `component.addVariant {id, property, value}` from a variant that differs in
  one axis; or run `figcraft-components/scripts/variants.py --axes '{...}'`, which
  does that, names the set (FigCraft calls it `Component 1`), lays the variants
  on a grid (last axis on columns) and places the set.
- Cap: more than 30 combinations → split (move an icon axis to `instanceSwap`,
  extract a building block, or split by the primary axis).
- A missing combination is not refused: an instance asking for it silently gets
  a near variant. Validate the axis product (`figcraft-components/scripts/validate.py`).
- Then apply the per-variant differences (`variable.bind` / `node.set` on each
  variant id).

Row and column header labels for a showcase: text layers beside the set, on the
page (not inside the set).

## 5. Component properties

| Figma | FigCraft |
|---|---|
| `addComponentProperty('Label', 'TEXT', ...)` + `componentPropertyReferences` | `component.addProperty {id: <text layer>, name, type: "text"}` binds that layer; other variants' layers: `component.bindProperty {layer, property, field: "characters"}` |
| BOOLEAN | `type: "boolean", layer` (binds `visible`) |
| INSTANCE_SWAP with `preferredValues` | `type: "instanceSwap", layer: <nested instance>, preferred: [ids]` |
| slots (beta) | `type: "slot"` or `component.makeSlot` (works) |
| read definitions | `component.properties {id}` (definitions, values, `conflicts`) |

## 6. Documentation on the component

- Description: `node.set {ids, description}`. A set's description is saved but
  not reported by `get_node`; read it back with
  `figcraft-tokens/scripts/fc_read.py` `descriptions()`.
- Links (Figma `documentationLinks`): `devResource.add {id, url, name}`;
  instances inherit them (`devResource.list`).
- Notes pinned to layers: `annotation.add {id, label, properties}`.
- A documentation frame beside the set: `scripts/doc_page.py` for whole pages,
  or a `batch` of `text.create` / `node.create` steps.

## 7. Validation

- Structure: `figcraft-components/scripts/validate.py --set <id>` (axis
  product, duplicates, positions, conflicts, unbound properties, unstyled text,
  clipping) and `scripts/validate.py --checks` for ids, names, types and child
  counts.
- Look: `screenshot {ids: [<set id>]}` or `figcraft-cli export F --node <id> --format webp --out set.webp` (owner proofs must be `.webp`).
  Check clipped or truncated text, overlaps, empty variants, wrong colours.
- Try an API: `component.playground {id, properties, language, path}` renders
  the component with given property values on a copy and returns its code,
  without changing the file.

## 8. Worked example: Button

1. `page.add {name: "Button"}` (full library) or pick the component area.
2. Base: component `Size=Medium, Style=Primary, State=Default`, auto layout,
   fill bound to `color/bg/primary`, radius to `radius/md`, padding to
   `spacing/sm` / `spacing/md`, a `Text-Label` with the label text style and a
   `Label` text property, an icon instance with an `Icon` instanceSwap property
   and a `Show Icon` boolean.
3. `variants.py --name Button --base <id> --axes '{"Size": ["Small", "Medium"], "Style": ["Primary", "Secondary"], "State": ["Default", "Hover", "Pressed"]}'`
   (12 ≤ 30).
4. Per-variant bindings: Secondary fills, Hover / Pressed overlays, Small padding.
5. Bind the `Label` property on every variant's text layer
   (`component.bindProperty`).
6. Description and dev resource on the set.
7. `validate.py`, then a screenshot of the set and of a review frame with
   instances of the requested states.
8. Code Connect (`references/code-connect-setup.md`) when in scope.
