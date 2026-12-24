# Token creation (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

Every command here was run on FigCraft 0.18.1. Architecture choices (simple,
standard, M3-style advanced) are the same as in
`figma-generate-library/references/token-creation.md` §1 and the skill's §8.

## 1. The spec route (preferred)

Write the tokens as a spec and run `scripts/tokens.py` (format in its header):

```bash
python3 <scripts>/tokens.py --spec tokens.json --file F --dry-run   # what it would create
python3 <scripts>/tokens.py --spec tokens.json --file F             # create or update, save
python3 <scripts>/tokens.py --spec tokens.json --emit-batch          # steps for MCP `batch` on a fresh file
```

It creates collections and modes, variables with per-mode values or aliases,
scopes (default `[]` for primitives), code syntax and descriptions. It is
idempotent by name: a second run updates values, never duplicates. It prints
the `{name: id}` map for the state ledger.

## 2. The commands

| Job | Command |
|---|---|
| Collection with modes | `variable.createCollection {name, modes: ["Light", "Dark"]}` → `{id}` |
| Add / rename / move / delete a mode | `variable.addMode {collection, name, from?}`, `variable.renameMode`, `variable.moveMode`, `variable.removeMode` |
| Variable | `variable.create {collection, name, type: color \| number \| string \| boolean, value \| values: {Mode: value}, description?}` → `{id}` |
| Alias | a value `{alias: <variable id or name>}` (same type) |
| Colour maths | a colour value `{alpha: {variable, opacity}}` or `{mix: {from, to, t}}` (no Figma equivalent) |
| Set one mode | `variable.set {variable, mode, value}` |
| Scopes, code syntax, description, hide from publishing | `variable.update {variable, scopes, codeSyntax: {WEB, iOS, ANDROID}, description, hiddenFromPublishing}` |
| Bind to a layer | `variable.bind {ids, field, variable}` (fields in `figcraft-tokens/reference/token-taxonomy.md` trap 0b) |
| Mode on a frame or page | `variable.setMode {ids, collection, mode}` (`null` = Auto) |
| Extend a collection (themes, brands) | `variable.extendCollection {collection, name}`; override with `variable.set`, undo with `variable.resetOverride` |
| Import / export | `variable.import {variables}`, `variable.export {format: json \| css \| tailwind}` |

Collections and variables are referenced by id or by name (a name must be
unique). In a `batch`, `as` + `{"$ref": name}` chains a new collection into its
variables.

## 3. Types

| Figma | FigCraft | Note |
|---|---|---|
| COLOR | `color` | hex `#RRGGBB` / `#RRGGBBAA`; read back as `{r, g, b, a}` floats |
| FLOAT | `number` | |
| STRING | `string` | |
| BOOLEAN | `boolean` | |
| TIMING, EASING | none | FigCraft has no motion variables |

## 4. Scopes

Same table as `figma-generate-library` §3 rule 5: background
`FRAME_FILL, SHAPE_FILL`; text `TEXT_FILL`; border `STROKE_COLOR`; spacing
`GAP`; radii `CORNER_RADIUS`; primitives `[]`. Also accepted: `ALL_FILLS`,
`EFFECT_COLOR`, `WIDTH_HEIGHT`. An unknown scope is refused
(`isn't a scope for color variables`). `variable.list` leaves `scopes` out when
a variable has every scope; `figcraft-tokens/scripts/audit.py variables` lists
those and the empty ones.

## 5. Code syntax

`variable.update {variable, codeSyntax: {WEB: "var(--color-bg-primary)", ANDROID: "colorBgPrimary", iOS: "Color.bgPrimary"}}`;
`""` clears one platform. FigCraft's own Dev Mode CSS prints
`var(--color-bg-primary, <hex>)` from either `var(--x)` or `--x`; keep the
`var()` form (naming-conventions §9).

## 6. Text and effect styles

```json
[{"command": "style.create", "as": "h1", "params": {"type": "text", "name": "Heading/H1",
   "value": {"font_family": "Inter", "font_style": "Bold", "font_size": 48, "line_height": {"unit": "auto"}}}},
 {"command": "style.create", "params": {"type": "effect", "name": "Shadow/Card",
   "value": [{"type": "dropShadow", "color": "#00000040", "offset": [0, 4], "radius": 8}]}},
 {"command": "style.bind", "params": {"style": {"$ref": "h1"}, "field": "fontSize", "variable": "typography/heading/font-size"}}]
```

- `style.create {type, name, from: <node id>}` takes the look from a layer instead.
- Style values use snake_case keys (`font_family`, `font_size`, `line_height`);
  `style.list` shows the shape.
- `style.bind` binds a variable into a style field: text `fontSize`,
  `lineHeight`, `letterSpacing` (px numbers), `fontFamily`, `fontStyle`
  (strings); effect `effects/<i>/<color|radius|spread|offsetX|offsetY>`; paint
  `fill` or `fills/<i>/color`. A style shows the value of the default modes.
- `style.apply {ids, style}` applies; `style.move {styles, folder}` files them.

## 7. Idempotency

Check before create: `variable.list` (collection and variable names),
`style.list` (style names). `scripts/tokens.py` does it for variables. Never
create `color/bg/primary` twice in one collection.

## 8. Validation

- Counts: `inspect.py` (collections, modes, variables per collection, styles).
- Aliases resolve: `variable.list` shows an alias value as `{alias}` per mode;
  bind a specimen and look (`scripts/doc_page.py` swatches show the resolved colour).
- Scopes: `audit.py variables` — empty `allScopes`; `emptyScopes` only for primitives.
- Code syntax: `variable.list` shows `codeSyntax` per variable.

### Token exit criteria

- [ ] Every planned collection exists with its modes, in the planned order.
- [ ] Every planned variable exists with a value for every mode.
- [ ] Semantic variables alias primitives; no duplicated raw values.
- [ ] Scopes set on every variable; primitives `[]`.
- [ ] Code syntax set on every semantic variable the code uses.
- [ ] Text and effect styles exist and match code.
