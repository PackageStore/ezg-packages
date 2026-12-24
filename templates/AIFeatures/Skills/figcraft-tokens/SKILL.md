---
name: figcraft-tokens
description: Build and audit the single-collection design-token layer of a Unity / game UI FigCraft file (.figcraft) — literal Semantic variables, scopes, bindings, text/effect styles, and component descriptions — with FigCraft commands and headless audit scripts. Use when asked to "set up tokens in FigCraft", "create FigCraft variables", "audit the FigCraft design system", "find hardcoded colors in the figcraft file", "bind values to variables in FigCraft", "fix ALL_SCOPES in FigCraft", "write component descriptions in FigCraft", or when a game UI FigCraft change needs a token instead of a pasted value. Does NOT cover web/app multi-theme CSS token libraries (use figcraft-generate-library), does NOT build screens (use figcraft-build), does NOT build component sets (use figcraft-components), does NOT check structure or 9-slice (use figcraft-hygiene). Figma files use figma-tokens.
---

# Design tokens (FigCraft)

The FigCraft counterpart of `figma-tokens` for **Unity / single-theme game UI**
design files (single `Semantic` collection, literal values, no `codeSyntax`).
For multi-theme web/app CSS token libraries, use `figcraft-generate-library`
instead — never combine the two. Provenance: `PROVENANCE.md`.

**Target file and pages:** the `.figcraft` path, the page names and the body
font come from the project's own settings. Never hardcode a path, page id or
font in a script or in this prose.

## Prerequisites

1. **Core FigCraft mechanics** (`batch`, `$ref`, `save_file`/reload protocol,
   `#RRGGBB`, font checks, `file.saveVersion` ban, no-captures): load
   `ezg-figcraft-bridge` and `figcraft-use` before any write.
2. `figcraft-hygiene` runs inline pre/post on any write. This skill covers the
   token layer that hygiene does not check.
3. Read `reference/token-taxonomy.md` before creating a single variable.

`<scripts>` is this skill's `scripts/` dir (`figcraft-cli run`, stdlib only).

## Critical rules

1. **Generic UI, not PNG.** General UI chrome — button plates, panel and popup
   backgrounds, bars, slot frames, dividers, rows, borders, flat icons — must be
   real geometry: a shape with a solid fill, a stroke, a `cornerRadius`, 9-slice
   where it stretches. PNG is reserved for **special assets**: characters,
   banners, splash art, decorative icons. A colour variable binds only to a
   solid paint or a gradient stop, so genericizing the chrome is what creates
   the token surface — the two jobs are one job.
2. **A PNG that legitimately stays uses `scale_mode: fit`, not `fill`.** Census
   the image paints by `scale_mode` before any flip: `crop` paints are `slice_*`
   9-slice cells and are correct as they are; `fill` paints are the flip
   candidates; `fit` is already correct. Fit and fill render alike only when the
   node and image aspect ratios match; where they differ the flip is a visible
   change and goes through the screen's verify pass (art tolerance 0.00 px).
   Never flip in bulk unverified.
3. **One variable, one explicit scope set.** Never all scopes (the default;
   `variable.list` then leaves `scopes` out), never `[]`. Empty scopes hide the
   variable from every picker and from `scripts/fix_hardcoded.py`, which indexes
   by scope.
4. **Do not bind `lineHeight` on a style that is `auto`.** A variable holds a
   pixel number; auto has no number. Minting the nominal size shrinks the line
   by several px and breaks the 2 px text ink tolerance. Only styles with an
   explicit pixel lineHeight are safe to bind.
5. **Do not set `codeSyntax`.** There is no CSS export here. A missing
   `codeSyntax` is not a defect — never report it as one.
6. **One collection, `Semantic`, one mode `Value`, literal values.** No primitive
   tier, no aliases, no Light/Dark, no brand modes. Tokens are named for owner
   and role (`color/btn/green/green-face-1`), never for the value.
7. **Bind inside the master, never on an instance.** A binding on an instance is
   an override, the thing tokens exist to remove. A child of an instance cannot
   be moved (FigCraft refuses it), and a resize is stored as a `size` override.
8. **Never touch font identity or the text style.** Every TEXT node stays on the
   body font with a text style (`styles.text`). A font or style-binding
   violation is a bug, not accepted debt — it cannot be pinned.
9. **Work incrementally: one component set per write, verify, then continue.**
   One `batch` (or one `scripts/fix_hardcoded.py --apply`) per set. Never build
   on unverified work.
10. **Match verification depth to the change.** Binding, scope, description and
    rename changes are deterministic — read them back (`get_node {fields:
    ["boundVariables"]}`, `variable.list`, `get_node {fields: ["description"]}`)
    right after the write. Only structural changes (new variant, restructured
    auto layout, new property) need a `screenshot`. FigCraft has no rate limit
    on reads; the rule stays to keep context small.
11. **Never detach a component.** Vary content with a variant, a boolean, an
    instance swap, or a slot.
12. **Alpha lives on the layer, not on a bound paint.** FigCraft keeps a bound
    paint's opacity (trap 00), but the Unity import and the exports were never
    checked for it. Give a translucent face its own node (a `Bg` child) with
    layer opacity, and keep the bound paint at opacity 1.
13. **A usage scan leaves specimen sheets out.** A sheet that shows a swatch of
    every variable makes every variable look used. Name such a sheet as a
    specimen, leave it out of every "is this variable used" scan, and delete a
    variable's swatch together with the variable.

## Workflow

### Phase 1 — Audit (read-only)

| Command | Input | Returns |
|---|---|---|
| `python3 <scripts>/audit.py inventory --file F` | — | every component set and standalone component, variant count, page, instances |
| `python3 <scripts>/audit.py variables --file F` | — | variables with all scopes, empty scopes, alias values, names off the `a/b/c` pattern |
| `python3 <scripts>/audit.py tokens --file F --set ID [--scale ...]` | set id | unbound fills/strokes/blur/radius/padding/gap, unstyled text, `spacingHistogram` |
| `python3 <scripts>/audit.py naming --file F --set ID` | set id | `genericNames` (hygiene S-2), `spacedNames` |
| `python3 <scripts>/audit.py states --file F --set ID` | set id | missing `State` values per game archetype |

Live equivalents over MCP: `component.list`, `variable.list`, `style.list`,
`get_node {id, depth, fields: ["boundVariables", "fills", "strokes", "layout", "styles"]}`.

Start with `inventory`, then loop the per-set modes over what it returns.
Present the findings and **stop** — do not write until the scale is agreed.

Detached instances: FigCraft keeps no trace of them. `component.detach` turns
the instance into a plain FRAME with no link to its main, so no audit can find
past detaches in a local file. `library.usage` counts detaches only for
components of a team library on a FigCraft server.

### Phase 2 — Derive the spacing scale

Derive the scale from the live file, not from this prose. Run `audit.py tokens`
with no `--scale` (discovery mode), read `spacingHistogram`, keep the values
that recur 3+ times, and pass them as `--scale`. The screen-grid anchors
(column width, gutter, margin, row pitch — from the grid style) are enforced
at screen level and rarely appear inside a component, so they are
screen-composition tokens, not component ones.

Re-derive after Phase 2b: genericizing PNG chrome adds auto-layout spacing
that does not exist yet.

### Phase 2b — Genericization triage

Do this BEFORE minting colour tokens. A token minted for a sprite you are
about to delete is wasted work, and a sprite replaced after its neighbours are
bound leaves an unbound hole in a finished set.

For every image paint (`fills[i].type == "image"`), decide one of three:

- **genericize** — UI chrome: plates, panel and popup backgrounds, bars, tracks,
  fills, slot frames, rows, dividers, borders, flat single-colour icons. Rebuild
  as real geometry, 9-slice where it stretches.
- **keep-png** — special asset: characters, creatures, banners, splash art,
  illustrated icons. Set `scale_mode: fit` and re-verify any node whose aspect
  ratio differs from its image's.
- **unclear** — do not guess. List it and ask.

Reference pattern: the file's existing generic plates are the most
sophisticated geometry in it — a linear-gradient body plus a paired
inner-shadow rim (a lighter top rim over a darker bottom rim). Find those
plates and match that construction rather than inventing a flatter one.

### Phase 3 — Create foundations

Per `reference/token-taxonomy.md`: one collection `Semantic`, one mode, literal
values, explicit scopes at creation. Create a token only when a real value
recurs, and name it for its owner and role.

When the owner names a finished project as the style base, carry its colour
variables, text styles (with their effects) and key parts such as the popup
into the new file first (`file.import`, or `edit.copy` + `edit.paste`), and
build from them.

One `batch`:

```json
[{"command": "variable.createCollection", "as": "sem", "params": {"name": "Semantic", "modes": ["Value"]}},
 {"command": "variable.create", "as": "face", "params": {"collection": {"$ref": "sem"}, "name": "color/btn/green/green-face-1", "type": "color", "value": "#33CC66"}},
 {"command": "variable.update", "params": {"variable": {"$ref": "face"}, "scopes": ["ALL_FILLS", "EFFECT_COLOR"]}}]
```

Text and effect styles: `style.create {type: "text" | "effect", name, from: <node id>}`
or `value` (text: `{font_family, font_style, font_size, line_height: {unit: "auto"}}`;
effect: an effects array). A style field takes a variable with
`style.bind {style, field, variable}` (text: `fontSize`, `lineHeight`,
`letterSpacing` in px; never `lineHeight` on an auto style, rule 4). Resolve
any byte-identical duplicate text styles before binding (merge them, or make
their differing property a variable).

### Phase 4 — Bind

Two paths:

- **Manual**, per component set, one `batch` of
  `variable.bind {ids, field, variable}` steps (fields: `fill`,
  `fills/<i>/color`, `fills/<i>/stops/<j>/color`, `stroke`, `cornerRadius`,
  `gap`, `paddingTop`…, `effects/<i>/radius`…). Read the bindings back.
- **Fuzzy**, `python3 <scripts>/fix_hardcoded.py --file F --sets <ids> [--threshold 0.85]`.
  It prints `applied` and `skipped` without writing. **Review both lists with
  the user**, then run it again with `--apply`. A wrong high-confidence binding
  is harder to find later than an unbound value. Needs Phase 3 done and scopes
  right.

Hand edits silently unbind variables. When asked to "update the variables",
first scan for unbound and off-token paints (`audit.py tokens`), and ask only
where the token is shared by other parts. A text whose size is set by hand
apart from its style: round a fractional size to a whole number and apply the
style again; a size no style has needs a new style step first (Phase 3).

### Phase 5 — Descriptions

Write a description for every set with
`reference/component-description-template.md`:
`set_properties {ids: [<set id>], props: {description: "PURPOSE\n..."}}`. Use
UPPERCASE section headers only.

### Phase 6 — Verify

- Re-run `audit.py tokens` per set; the error count must drop, not move sideways.
- `audit.py variables`: empty lists for all scopes, empty scopes and aliases.
- Run the screen verify pass on any screen whose masters changed.
- Hand off to `figcraft-hygiene` post-flight.

There is **no code-export phase**. Tokens stop at the design file. FigCraft
can export them (`variable.export {format: "css" | "tailwind" | "json"}`);
nothing here uses it.

## Scripts ported from figma-tokens

| figma-tokens | figcraft-tokens |
|---|---|
| `inventory.js` | `audit.py inventory` (over `component.list`) |
| `audit-tokens.js` | `audit.py tokens` |
| `audit-naming.js` | `audit.py naming` |
| `audit-states.js` | `audit.py states` |
| `audit-detached.js` | none: FigCraft keeps no trace of a detached instance (Phase 1) |
| `fixHardcodedToTokens.js` | `fix_hardcoded.py` (dry run by default, `--apply` writes) |
| — | `audit.py variables` (scope and alias check; FigCraft lists it in one command) |
| — | `fc_read.py`: the shared file reader (`figcraft-cli run`), also used by `figcraft-components` |

## Related skills

- `figcraft-components` — component sets, variant axes, the `State` ladder and
  promotion of repeated screen art. It binds the tokens this skill mints and
  never creates one.
- `figcraft-build` — builds frames from a plan.
- `figcraft-hygiene` — structure and visual gate. Owns node naming (S-2, S-3),
  the layout grid (V-4), 9-slice (V-1) and text-style binding (V-3).
- `figma-tokens` — the same job in a Figma file.
