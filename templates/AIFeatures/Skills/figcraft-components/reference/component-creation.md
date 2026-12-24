# Component creation in FigCraft

How to build masters, sets, properties and instances with FigCraft commands.
The FigCraft rewrite of `figma-components/reference/component-creation.md`;
every step was run on FigCraft 0.18.1. `<body-font>` is the project body font.
Load `figcraft-use` for the general command rules.

## 1. Check before create

Every create is idempotent or it is a bug: a re-run must not produce `Button`
and `Button 2`. Look first:

```json
{"command": "component.list", "params": {}}
```

returns `[{id, name, type, page, instances, folder, label, library?}]` for every
component, set and variant. A name already on the target page means update it,
not create another.

## 2. The base master

Build the base fully, bind it, then make variants. Binding after the set
exists is the most common cause of a set where every variant looks the same.

```json
[{"command": "page.select", "params": {"id": 1}},
 {"command": "node.create", "as": "base", "params": {"type": "component", "name": "Color=Green",
   "x": 0, "y": 0, "width": 240, "height": 96,
   "props": {"layout": "horizontal", "padding": [20, 24, 20, 24], "sizingH": "hug", "sizingV": "hug", "clip": false}}},
 {"command": "variable.bind", "params": {"ids": [{"$ref": "base"}], "field": "fill", "variable": "color/btn/green/green-face-1"}},
 {"command": "text.create", "as": "label", "params": {"text": "Buy", "x": 0, "y": 0, "parent": {"$ref": "base"},
   "name": "Text-Label", "props": {"fontFamily": "<family>", "fontStyle": "<style>"}}},
 {"command": "style.apply", "params": {"ids": [{"$ref": "label"}], "style": "<text style id>"}}]
```

- **A new component clips its content by default** (`clip: true`). Rule 9
  wants `clip: false` on every master, slot and container: pass it at creation.
- `variable.bind` takes a variable id or name. A name works only when it is
  unique in the file.
- `node.create {type: "component"}` makes a new master; `component.create {ids}`
  turns an existing frame into one **in place** (same id, same parent).

## 3. Variants

`component.addVariant {id, property, value}` duplicates a variant and changes
one property. On a standalone component it makes the set.

- **Name the base `<Axis>=<Value>` first.** `addVariant` knows only the axes in
  the variant names; on a base named `Tab` it fails with
  `unknown variant property State`.
- Two axes: name the base `Size=S, Color=Red`, then add from whichever variant
  differs in one axis (`scripts/variants.py` does this from an axis JSON).
- The new set is named `Component 1` (hygiene S-2): rename it at once.
- FigCraft stacks the variants in one column inside the set. Lay them out on the
  grid (last axis on columns) and size the set; `scripts/variants.py` and
  `scripts/states.py` do both, then place the set per S-10.
- `edit.duplicate` of a main component makes an **instance**, not a variant.
  `component.combineVariants {ids}` combines existing standalone mains into a
  set (names without `=` become `Property 1=...`).
- **A hole is silent.** `instance.setProperties` with a combination the set
  lacks lands on a near variant without an error. `scripts/validate.py` checks
  the variant count against the axis product.

## 4. Component properties

```json
{"command": "component.addProperty", "params": {"id": <layer or component>, "name": "Label", "type": "text"}}
```

Types: `text`, `boolean`, `instanceSwap` (`layer`, `preferred`), `variant`,
`slot`. `component.properties {id}` reads definitions, current values and
`conflicts`; `instance.setProperties {ids, properties}` sets them on an
instance (variant properties switch variants).

- **Properties are set-level, bindings are per layer.** A property added after
  `addVariant` is defined for the whole set, but only the layer it was added on
  is bound: the other variants' copies of that layer ignore it (an instance of
  `State=Pressed` kept "Play" after `Label` was set to "Go"). Add properties on
  the base **before** making variants, or bind each variant's layer with
  `component.bindProperty {layer, property, field: "characters" | "visible" | "mainComponent" | "slot"}`.
- One definition, one default, per set (as in Figma). When a swapped default
  must follow the variant, give each variant its own nested instance and
  expose it (§5).
- A boolean only shows or hides its layer. If toggling moves anything, it is a
  variant.

## 5. Nested and exposed instances

```json
[{"command": "instance.create", "as": "bg", "params": {"component": <plate variant id>, "parent": <master id>, "x": 0, "y": 0}},
 {"command": "node.set", "params": {"ids": [{"$ref": "bg"}], "name": "Bg", "absolute": true,
   "constraints": {"horizontal": "leftRight", "vertical": "topBottom"}}},
 {"command": "component.exposeInstance", "params": {"id": {"$ref": "bg"}, "exposed": true}}]
```

- `instance.create` takes a component or a set (a set gives its default
  variant). Pass the exact variant id when the plan names one.
- `instance.exposed {id}` on a placed instance lists the nested instances it
  exposes; set their own variants with `instance.setProperties` on the nested id.
- A child of an instance cannot be moved (refused) and a resize is stored as a
  `size` override: per-instance art that differs in size is a variant.
- `absolute: true` takes a child out of the auto-layout flow (Figma's
  `layoutPositioning = ABSOLUTE`).

## 6. Descriptions

`node.set {ids: [<set or component>], description}` writes it. **Read-back gap:**
for a COMPONENT_SET, `get_node`, `node.get` and `inspect_document` do not
report the description (0.18.1), though it is saved. Read it with
`fc_read.descriptions(path)` (from `figcraft-tokens/scripts`), which converts
the file to FigCraft JSON with `figcraft-cli convert`. Components report it
normally.

## 7. Placement

- New masters go on `Components`, icons on `Icons`. `object.moveToPage {ids, page}`
  moves a node to another page.
- A new top-level node goes to the end of the page's last row, 100 px right of
  its rightmost node (`figcraft-hygiene` S-10). `fc_read.s10_home` computes it
  from `node.get {id: <page id>}`.
- After the last write to a page, tidy it with `figcraft-hygiene`.

## 8. Instances on screens (adoption)

`edit.copy {ids: [master]}` then `edit.pasteReplace {ids: [copies]}` swaps each
loose copy for an instance in place: same parent, position and z-order. The
instances take the **master's** name; rename each to its copy's name.
`scripts/promote.py adopt` does all of it, refusing size mismatches and nodes
inside instances.

## 9. Verify

- Deterministic changes (variants, properties, bindings, names): read back with
  `scripts/validate.py` or `component.properties` / `get_node` right after the write.
- New geometry: `screenshot {ids: [<set id>]}` (MCP) or
  `figcraft-cli export <file> --node <id> --format webp --out <out.webp>`, and look at it (owner proofs must be `.webp`).
