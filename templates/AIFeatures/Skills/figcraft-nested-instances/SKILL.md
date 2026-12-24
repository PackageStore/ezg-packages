---
name: figcraft-nested-instances
description: Explains and applies the "nested instances" technique in FigCraft (.figcraft files) — combining component variants that were never drawn together by nesting instances of independent single-property component sets inside each other and overriding each nested instance's own variant per placement. Use when asked to reduce a large flat variant matrix (Type x Status, Size x Color x State) in a FigCraft file into small composable sets, when inspecting a FigCraft file for how a combination "appears" without being a drawn variant, or when deciding whether a FigCraft set can be restructured this way. Figma files use figma-nested-instances.
disable-model-invocation: false
---

# FigCraft nested instances — combining variants without drawing every combination

The FigCraft counterpart of `figma-nested-instances`. Load `ezg-figcraft-bridge`
and `figcraft-use` before any FigCraft call; `figcraft-components` owns the
mechanics of sets, variants and exposed instances.

## What this technique is

Instead of one component set with N properties fully enumerated as a flat grid
(5 Type values x 2 Status values = 10 authored variants), build each property
as its **own small, independent component set**, then **nest an instance of
one inside a component of another**. Each nesting level adds one visually
independent layer, and each nested instance's own variant is overridden per
placement. Every Property-A x Property-B x Property-C look comes from stacking
a few small sets, not from drawing every combination.

### Reference example

Checked in FigCraft 0.18.1:

- **Color** — set, property `Color` = `Red` / `Cyan` (a filled square)
- **Shape** — set, property `Shape` = `Square` / `Round`; each variant clips and
  nests an instance of the Color set
- **Stroke** — set, property `Stroke` = `None` / `6px`; each variant nests an
  instance of the Shape set

No set has a variant for "cyan round shape with a 6px stroke". An instance of
`Stroke=6px` shows exactly that after two per-placement overrides: its nested
Shape instance set to `Round`, and that one's nested Color instance set to
`Cyan`. 2x2x2 = 8 looks from 2+2+2 = 6 authored variants.

**Important:** the outer instance's own properties
(`component.properties {id: <outer instance>}`) list only its own set's
property (`Stroke`). The other choices live as ordinary overrides on the nested
instances (`overrides: ["component"]` on each), set by addressing the nested
instance itself — not as properties on the parent, unless you expose them
(`component.exposeInstance` in the master).

## The precondition — check this before proposing nesting

This only works when each property is a **separable visual layer** that
composites cleanly over what it wraps (a fill colour, an outline or mask shape,
a stroke ring, an icon overlay).

It does **not** apply to baked art. If each combination is one hand-painted or
pre-rendered image with nothing nested inside it, there is nothing to override:
nesting cannot make a combination that was never drawn. Applying it there first
needs an artist to redraw the art as separable layers (a shared body per type
plus a swappable open/closed overlay) — an illustration task, not a structural one.

### How to check (read-only)

Read the leaf components' trees:

```json
{"tool": "get_node", "args": {"id": <leaf component or set id>, "depth": 5, "fields": ["name", "type", "fills", "mainComponent"]}}
```

or headless on a file on disk, one level per step:
`figcraft-cli run <steps.json> --in <file>` with
`{"command": "node.get", "params": {"id": <id>, "fields": ["name", "type", "fills", "mainComponent"]}}`
(no `--out`: nothing is saved). `figcraft-tokens/scripts/fc_read.py` `tree()`
walks the whole subtree that way.

- Every leaf is a `COMPONENT` holding one `RECTANGLE` / `VECTOR` or an image
  fill (`fills[i].type == "image"`), with no child `INSTANCE` → the art is baked.
  Nesting will not create new combinations without redrawing it. Say so plainly
  rather than restructuring for no visual benefit.
- Leaves already hold child `INSTANCE`s (with `mainComponent`) of other sets →
  nesting is viable; those nested instances' variants can be overridden per
  placement.

## How to build it (when the precondition holds)

1. Build each independent property as its own small set first: a base named
   `<Axis>=<Value>`, `component.addVariant` per value, rename the set
   (`figcraft-components` § Phase 2, `scripts/variants.py`).
2. Nest an instance of the inner set inside each variant of the outer set:
   `instance.create {component: <inner variant>, parent: <outer variant>, x, y}`.
   The outer set is whichever layer visually wraps the others (a stroke ring
   wraps a shape mask wraps a colour fill). A mask layer clips (`clip: true`),
   named `Mask-*` per `figcraft-hygiene` S-7.
3. For each placement, override each nested instance's own variant:
   `instance.setProperties {ids: [<nested instance id>], properties: {"Shape": "Round"}}`.
   Read the nested ids from `get_node {id: <outer instance>, depth: 3}`.
   Swapping a nested variant keeps the ids of the instances inside it.
   Do not expect the outer instance's properties to list every nested choice
   unless you expose the nested instances in the master on purpose.
4. Look at the result: `screenshot {ids: [<instance>]}` or
   `figcraft-cli export <file> --node <id> --out <png>`. Nothing checks that
   arbitrary nested overrides look good together; that is a design judgement.

## When asked to apply this to an existing flat variant set

Always run the precondition check first and report the finding honestly. If the
art is baked (flat images or vectors with no nested instances), do not silently
redraw or restructure it — state the constraint and offer the real options:
keep the flat set as it is, redraw the art into separable layers (a scoped art
task; get explicit sign-off before starting), or build lightweight per-property
reference sets for documentation only, without expecting new combinations.

## What differs from figma-nested-instances

| Figma | FigCraft |
|---|---|
| `use_figma` script walking `node.children` | `get_node {depth}` (MCP) or `node.get` steps / `fc_read.tree` (file on disk) |
| `figma.combineAsVariants` | `component.addVariant` from a base named `<Axis>=<Value>` |
| `node.setProperties()` / variant swap on the nested child | `instance.setProperties` on the nested instance id |
| `get_metadata` / `get_screenshot` | `get_node` / `screenshot`, `figcraft-cli export` |
