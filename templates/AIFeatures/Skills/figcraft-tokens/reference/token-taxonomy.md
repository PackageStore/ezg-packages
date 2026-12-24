# Token taxonomy

Forked from `natdexterra/work-with-design-systems` `references/build/token-taxonomy.md`
and rewritten for a single-theme game UI file. Read before creating any variable
collection.

Project values live in the project's own settings, not in this prose: the
target `.figcraft` file, the page names and the body font (`{family, style}`).
The **live FigCraft file is the source of truth for the token and style
inventory**: take the census with the audit scripts (`scripts/audit.py tokens`,
`scripts/audit.py inventory`, `scripts/audit.py variables`) and the
`variable.list` / `style.list` commands, and record what you find — never trust a
count copied into a doc, this one included.

## Two classes of art — generic UI vs special asset

Read this section first. It sets the size of the whole job, and it is a policy
decision, not a description of the current file.

This is a hybrid file: some art is uploaded PNG, some is already real
geometry, and text is always real text. The **target** state splits art
into two classes:

| Class | What belongs here | How it is built | Tokenizable |
|---|---|---|---|
| **Generic UI** | Button plates, panel and popup backgrounds, bars, slot frames, dividers, rows, badges, borders, simple flat icons | Real geometry: `RECTANGLE`/`FRAME` with a SOLID fill, a stroke, a `cornerRadius`, and 9-slice where it stretches | **Yes — this is the goal** |
| **Special asset** | Characters, banners, splash art, decorative or illustrative icons, anything hand-painted | PNG `IMAGE` paint | No, and that is correct |

A colour variable binds only to a `SOLID` paint, never to an `IMAGE` paint. So
**genericizing UI chrome is what unlocks the token layer** — the two jobs are one
job. Every plate that becomes a real rounded rectangle with a solid fill turns
into three bindable properties (fill, stroke, radius) that were previously a
single flat sprite.

| Bindable | Not bindable — leave alone |
|---|---|
| SOLID fill on any shape or frame | PNG paint on a **special asset** |
| TEXT fill colour | The layout-grid style (a style, not a variable) |
| Stroke colour and `strokeWeight` | Absolute `x`/`y` of a child of an INSTANCE |
| Effect colour (via effect styles) | Font family and style (gated to the project body font) |
| Auto-layout `padding*` and `itemSpacing` | |
| `cornerRadius` per corner | Type properties — the text styles are the type layer, no variables |

### Image paints use `scale_mode: fit`, not `fill`

Where a PNG legitimately stays (special assets), its paint must be
`scale_mode: fit` — the whole image inside the box, aspect ratio preserved.
FigCraft's `image.place` defaults to `fill`, which crops whatever does not fit
(`mode: fit` places it fitted; `set_properties {fills: [...]}` changes it).

Census the image paints before any flip, by `scale_mode` (FigCraft names them
in lower case: `crop`, `fill`, `fit`, `tile`):

| scaleMode | Verdict |
|---|---|
| `CROP` | Correct as-is. These are the `slice_*` 9-slice pieces; CROP is how a 9-slice piece places its region. Do not touch. |
| `FILL` | The actual candidates for the flip to FIT. |
| `FIT` | Already correct. |
| `TILE` | Not used for UI art; investigate any that appear. |

So "switch fill to fit" is a **FILL-only** job — usually a small fraction of the
total image-paint count, once the CROP slice pieces are excluded.

`'FIT'` and `'FILL'` render identically **only** when the node's aspect ratio
already equals the image's. Where a paint is aspect-mismatched (measure the
mismatch per paint; anything over ~1% is visible) that flip changes the picture.
Each such flip must go through the screen's numeric verify pass (the `psd-to-figcraft` contract), because art
tolerance is 0.00 px (`N-1`). Never flip `scaleMode` in bulk without re-verifying
the affected screens.

For anything that stretches — plates, panels, bars — neither mode is the answer.
Build it as 9-slice (`slice_*` cells, `figcraft-build` `nineSlice`; Unity `Image` type `Sliced`).

### Sizing the genericization backlog

Triage every image paint into **genericize / keep-png / unclear**. A name-and-owner
heuristic gives an **upper bound, not a work order**: most flagged nodes are
`slice_*` pieces of an existing 9-slice, and replacing a painted 9-slice with a
solid-fill 9-slice is only right where the art carries no bevel, gradient or
texture that a fill plus stroke cannot reproduce. That call needs eyes on the art,
per component set.

keep-png is normally small and clear: the illustrated icon set (characters /
creatures) plus a handful of banners.

Work the Components page first, because a master converts once and every screen
instance follows. Record the backlog per owner:

| Column | Content |
|---|---|
| Owner | component set or node that owns the paints |
| Paints | count of image paints under it |
| Page | Components / Icons / Screens |

Screens-page paint counts very likely include instance children that inherit
their master's paint — census nodes on screens are `I`-prefixed instance copies.
If so, converting the Components-page masters clears most of the screen-side count
for free. **Confirm that overlap before sizing the screen work**; the two figures
may not be additive.

### Order of work

Genericizing before binding is strictly cheaper than the reverse. A colour
token minted for a sprite you are about to delete is wasted, and a sprite
replaced after its neighbours are bound leaves an unbound hole in the middle of
a finished set. So: triage first (Phase 2b in `SKILL.md`), genericize the UI
chrome, then bind.

## Taking the census — read the live file, not this doc

There is no fixed variable/style inventory in this skill: it changes every build.
Before Phase 3, and again in Phase 6, read the current state from the file and
record it. Four censuses drive the whole job.

### 1. Variables that exist now

Read `variable.list` and, per variable, record:

| Column | Content |
|---|---|
| Collection | `Semantic` — the only collection in the file |
| Name | e.g. `color/ink`, `color/btn/green/green-face-1` |
| Value | the literal value; there are no aliases |
| Scopes | the explicit scope set — flag any `ALL_SCOPES` or `[]` |

Two rules this census enforces:

- **Every token carries a literal value.** An alias, or a second collection, is a
  leftover of the retired primitive tier: flatten it to the resolved value.
- **A binding outside a variable's scopes still applies.** Scopes only filter the
  picker UI, so a too-narrow scope produces a working but *undiscoverable* token
  rather than an error. When you find a hardcoded value that a scoped variable
  should have owned, widen the scope rather than minting a duplicate.

### 2. Styles that exist now

Read the local text / paint / effect / grid styles. Per text style record name,
`fontSize`, `lineHeight` (note `AUTO` vs an explicit pixel value) and
`letterSpacing`. Rules:

- **Read `fontSize` from the live style (`style.list`), never type a rounded literal.** The file
  stores design pixels at full float precision; a rounded literal (typing `42.67`
  for a `42.66666…` style) nudges every bound node's `fontSize` and breaks the
  ink tolerance. Mint the exact float the style reports.
- **A mature type ramp makes the type tier a binding job, not a design job.** If
  the styles already exist and cover the text, you are binding to them, not
  designing a new ramp.
- **Byte-identical duplicate styles** (same size / lineHeight / letterSpacing)
  must be resolved *before* building the type tier: either merge them, or make the
  one property that is supposed to differ into a variable. Deciding after you have
  bound them is more expensive.
- Note zero-use styles (delete or apply) and any style on the wrong font weight —
  see "Known artifacts".

### 3. The type surface — text styles are the type layer

There are **no type variables**. The text styles carry `fontSize`, `lineHeight`
and `letterSpacing`; a `font-size/*` variable would only duplicate the style it is
bound to, and `lineHeight: AUTO` cannot become a variable at all (trap 1). What
this census checks instead:

- **Confirm near-identical sizes before keeping both styles.** Two sizes a
  fraction of a pixel apart (e.g. `37` vs `37.333`) are almost certainly one
  intended size typed twice; merge the styles.
- Byte-identical duplicate styles (same size / lineHeight / letterSpacing) merge,
  or the one property meant to differ becomes the difference.
- `letterSpacing` is typically uniform (often `0 PERCENT`); no token is needed.

### 4. Binding coverage — what is bound, what stays unbound

In Phase 6, count bound vs unbound bindable properties (exclude image paints —
they are not bindable) and record every remaining unbound property with the reason
it stays. Most remainders are correct to leave; the recurring reasons:

| Reason a property stays unbound | What to do |
|---|---|
| Missing `textStyleId` where every candidate style differs in `lineHeight` | Leave it. Applying one changes leading and breaks the 2 px ink tolerance — a design decision, not a script fix. |
| Stroke/fill hex is a debug or selection artifact | Delete the stroke; do not tokenize it. |
| Hex is a near-duplicate typo of a canonical colour | Canonicalize to the colour that already has the uses, then bind. |
| Value is under the 3-occurrence bar | Leave hardcoded until it recurs. |

**A token whose only real uses came from COMPONENT_SET-root chrome is a phantom**
(see trap 000): the set-root `padding`/`itemSpacing` inflated the histogram, and
once you exclude it the token has zero genuine uses. Either delete it or keep it
as a deliberate scale step — but do not believe a histogram that counted set-root
chrome.

## The 3-occurrence bar and the AUTO lineHeight rule

Two thresholds govern minting, and they recur across every census above:

- **A value earns a token when it recurs three or more times; used once or twice,
  it stays hardcoded.** An unused token is worse than a missing one — it shows
  up in every picker and invites a wrong binding.
- **Only styles with an explicit pixel `lineHeight` can be bound.** Most text
  styles use `lineHeight: AUTO`, which cannot become a variable (trap 1). Leave
  `AUTO` alone unless the design actually wants a fixed leading.

## Known artifacts and bugs, not design values

The census will surface these classes. Each is a defect to fix, not a value to
tokenize:

- **Debug / selection strokes** — a thin stray stroke (often a vivid non-palette
  hex at weight 1) left on a root node. Delete it; do not tokenize it.
- **Near-duplicate hex** — the same intended colour typed two ways (a one- or
  two-digit slip in the hex). Canonicalize to the variant that already carries the
  uses.
- **Wrong font weight** — a TEXT node off the gated body style (a heavier or
  lighter weight than the gated one). Per the text gate (the `psd-to-figcraft` contract) this is a **bug,
  not accepted debt**: it cannot be pinned.
- **Missing `textStyleId`** — bind on the MASTER, never the instance. Many such
  nodes sit inside clipping frames that a normal walk misses, so a naive audit
  under-counts them; walk into clipped children. A node whose size has no matching
  style either reuses an existing same-size style or gets a real new one — do not
  leave it unstyled.
- **Zero-use styles** — delete or apply; do not leave them dangling.

## Architecture — one collection, one mode

```
Semantic                       (the only collection; every value is literal)
color/ink                      color/text/title       color/surface/plate
color/btn/green/green-face-1   color/btn/green/green-shadow   radius/bar-track
space/gutter                   space/btn/small        radius/button/outer
```

**There is no primitive tier.** A value-named layer (`color/ink-900`,
`space/24`, `radius/16`) with a role layer aliasing it is a web-design-system
habit: it exists to feed a CSS export and to swap palettes per theme. This file
exports UGUI prefabs through the bridge, has one theme, and the bridge reads the
resolved value only — so the primitive layer was pure indirection. It was
deleted; every former alias was flattened to its literal value.

**Grouping is by owner and part, not by hue.** `color/btn/green/green-face-1`
says which component, which colour variant and which part of the plate; a
designer finds it without knowing the hex. Keep that shape for every new group.

**Tier 3 (component tokens) is not built.** Revisit only when a component needs
a value that contradicts its semantic role. A file with roughly twenty component
sets is below the 15+ threshold where the redirection layer pays for itself —
count the sets before assuming you need it.

### One mode per collection

Every collection has exactly one mode, named `Value`. Do **not** create
`Light`/`Dark`.

Why: this is a single-theme game UI. A second mode doubles the value count and
forces a decision for every token with nothing to put on the other side. The
upstream skill makes Light/Dark mandatory on the Semantic tier because it
targets themeable web apps; that requirement does not transfer.

### No status group

Do not create `color/status/{success,warning,error,info}`. Upstream calls this
mandatory for app UIs. This is a game: it has no validation messages, no error
toasts and no info banners. The game's real functional axes are different, and
they already exist as variant properties:

| Web concept | Game equivalent | Where it lives |
|---|---|---|
| `error` / `success` | Affordable vs unaffordable | the buy / upgrade-row sets |
| Severity ramp | Rarity ramp | the rarity frame set (`Type=<tier>`) |
| Brand accent | Currency identity | the currency resource-bar set (one variant per currency) |
| Primary vs secondary | Button colour | the button plate sets (`Color=<colour>`) |

Model these as semantic colour groups (below), not as status.

## Groups — what exists and the shape a new token takes

Collection name: `Semantic`. One mode: `Value`. Every token is a literal value
with a role name; the groups below are the live file's, read them back with the
census before adding to them.

| Group | Pattern | Notes |
|---|---|---|
| Palette anchor | `color/{role}` | `ink` — the darkest value: every text and plate stroke, every ink drop/inner shadow, the bar track. One token, because those uses never diverge. Add a second top-level anchor only for a value with the same all-owners reach. |
| Button plate, per colour | `color/btn/{color}/{color}-{part}` | parts: `face-1`, `face-2` (gradient stops), `gloss-1`, `gloss-2` (rim, the `-2` at 30 % alpha), `shadow`; optional `icon`, `icon-stroke` for a glyph that sits on that plate. One full set per `Color=` variant of the plate. |
| Button, shared | `color/btn/{role}` | `plate-low` (the light rim under a plate); `pressed`, `hover` — the state overlays, black and white at low alpha. One value serves every colour: a state token never reads the plate colour (`figcraft-components` rule 7). |
| Text | `color/text/{role}` | e.g. `title`, `row-title`, `row-label`, `on-dark`, `stroke-title`, `stroke-light` — the dark outline is `color/ink`, not a text role |
| Surface | `color/surface/{role}` | e.g. `popup`, `plate`, `row-plate`, `slot`, `bar-fill`, `bar-fill-gold`, `overlay` |
| Border | `color/border/{role}` | e.g. `container`, `row-plate`, `bar` — the ink outline is `color/ink` |
| Spacing — screen | `space/{role}` | `margin`, `gutter`, `column`, `row-pitch` — read from the layout-grid style; screen composition only |
| Spacing — component | `space/{role}`, `space/{owner}/{size}` | `tight`, `default`; `btn/small`, `btn/long` |
| Radius | `radius/{role}`, `radius/{owner}/{part}` | e.g. `plate`, `popup`, `slot`, `bar-track`; `button/outer`, `button/inner` |

Groups worth adding when the art needs them: `color/currency/{type}` and
`color/rarity/{tier}` — both are already variant axes, so a designer changing one
currency's hue in a single place is the concrete win that justifies the layer.

Rules for a new token:

- **Literal value, read from the live node** — never a rounded literal typed from
  memory, never an alias.
- **Named for role and owner, never for the value.** `radius/bar-track`, not
  `radius/34`; `color/surface/overlay`, not `color/dark-700`.
- **One token per role, and a role can span owners.** Two owners sharing a hex
  get two tokens only when the values could ever diverge; when they cannot (the
  ink outline on text, plates and shadows), one anchor token serves them all.
- **Do not invent ramps.** No 10-shade hue ladder, no t-shirt spacing scale. A
  value earns a token when it recurs (the 3-occurrence bar); once or twice it
  stays hardcoded.

### Deriving the spacing scale — do this before writing any space token

The screen layout grid, from `figcraft-hygiene`, is the anchor: read its column
width, gutter, side margin, row pitch and safe-zone insets from the file's
layout-grid style (do not hardcode them here). Those anchors are enforced at
**screen** level and typically do not appear inside a component — so they are
screen-composition tokens, not component tokens.

`scripts/audit.py tokens` runs in discovery mode (no `--scale`) and
returns `spacingHistogram` — every unbound padding and `gap` value with
its occurrence count. Derive the scale from that histogram, keep the values that
appear three or more times, name each for its role, and only then pass
`--scale` so on-scale violations become errors instead of
warnings.

A value that appears once is a one-off dimension. Leave it hardcoded — do not
mint a token for it.

### Radius surface

Histogram every node's `cornerRadius`; a radius earns a `radius/{role}` token
when it clears the 3-occurrence bar. Two things to exclude:

- **The set-frame radius FigCraft gives COMPONENT_SET roots** (a small value like
  `5`, applied to every set) is editor chrome, not a design value. Never mint a
  token for it — see trap 000.
- Radii used once or twice — leave hardcoded.

**Concentric pairs.** A shape nested in another shape's corner takes
`r_outer − d` (`figcraft-hygiene` V-5). Variables cannot calculate, so the pair is
two literal tokens, `radius/<owner>/outer` and `radius/<owner>/inner`. Mint the
inner token with its outer, even under the 3-occurrence bar. When the outer
value or the inset changes, change the inner token in the same pass.

For a radius applied to top corners only (`cornerRadius: [r, r, 0, 0]`), check
the binding reads back on the corners you meant (trap 0a).

## Variable scopes — mandatory, and the one thing you cannot get wrong

Set explicit scopes on every variable at creation time.

| Token type | Scopes |
|---|---|
| Surface / background colours | `["FRAME_FILL", "SHAPE_FILL"]` |
| Text colours | `["TEXT_FILL"]` |
| Stroke colours | `["STROKE_COLOR"]` |
| Effect colours | `["EFFECT_COLOR"]` |
| Spacing | `["GAP", "WIDTH_HEIGHT"]` |
| Radius | `["CORNER_RADIUS"]` |
| Button plate parts (fill stops and rim effects) | `["ALL_FILLS", "EFFECT_COLOR"]` |
| Button state overlays (`color/btn/pressed`, `color/btn/hover`) | `["SHAPE_FILL"]` |

Two failure modes, both real:

- `ALL_SCOPES` (the default) puts every variable in every picker. A colour
  variable then offers itself as a corner radius.
- `[]` (empty) is worse: the variable is invisible in **every** picker, so the
  designer pastes a hex value by hand and the token is dead on arrival. It also
  makes the variable invisible to `scripts/fix_hardcoded.py`, which
  indexes candidates by scope.

## codeSyntax — deliberately not set

Do not set `codeSyntax.WEB`. Upstream makes it a critical rule because its
Phase 6 emits `tokens.css` from it. This file has no CSS: screens reach Unity as
UGUI prefabs through the Unity import (`figcraft-to-unity`), which never reads
`codeSyntax`.

If a variable needs a Unity-side name, put it in the variable **description**.
A missing `codeSyntax` is not a defect in this file — do not let an audit report
it as one.

## Traps

Checked on FigCraft 0.20.0. Where FigCraft behaves unlike Figma, the entry says so.

000. **A COMPONENT_SET root's `cornerRadius` (and any layout it shows) is editor
   chrome, never a design value.** FigCraft gives a new set root a radius of 5 and
   lays the variants out itself. A spacing or radius histogram that counts set-root
   chrome mints phantom tokens. Skip `type == COMPONENT_SET` when auditing or
   binding (`scripts/audit.py` and `scripts/fix_hardcoded.py` do).

0000. **An INSTANCE reports its master's bindings.** Unlike Figma, `get_node`
   on an instance shows the master's `boundVariables`. So an audit of instances
   reads them as bound; audit MASTERS anyway, because a binding written on an
   instance is an override (the `overrides` field lists it), which is the thing
   tokens exist to remove. Never "fix" an instance by binding it.

00. **Binding a colour keeps the paint's opacity.** Unlike Figma's
   `setBoundVariableForPaint`, `variable.bind {field: "fill"}` on a paint with
   `opacity: 0.4` keeps 0.4. Still verify `fills[i].opacity` after a bind, and
   keep rule 12 of the skill (alpha on the layer): the Unity import and the
   exports have not been checked for bound translucent paints. An opaque bound
   fill renders as the variable's colour, not the paint's raw base colour, in
   the master and in its instances' exports (checked 0.20.0); Figma renders the
   raw base colour there.

0. **Gradient stops accept a variable binding** by field path:
   `variable.bind {field: "fills/<i>/stops/<j>/color", variable}`. It reads back
   as `boundVariables["fills/<i>/stops/<j>/color"]`. Mint one token per
   recurring stop colour, named for owner and part (`color/btn/{color}/{color}-face-1`,
   `-face-2`; `-gloss-1`, `-gloss-2` for the rim).

0a. **`cornerRadius` binds and reads back as one key.** `variable.bind {field:
   "cornerRadius"}` reads back as `boundVariables.cornerRadius`. There is no
   per-corner bind field in the command list; a shape with mixed corners
   (`[r, r, 0, 0]`) takes the variable on every corner, so read `cornerRadius`
   back and keep such a shape unbound when the variable would flatten its corners.

0b. **Bound-variable keys.** First paint: `fill` / `stroke` (or `fills/0/color`);
   later paints: `fills/<i>/color`; padding: `paddingTop`, `paddingRight`,
   `paddingBottom`, `paddingLeft`, or `paddingHorizontal` / `paddingVertical` for
   a pair; gap: `gap`. `scripts/fc_read.py` (`is_bound`, `pad_bound`) reads them all.

0c. **Scopes.** `variable.list` leaves `scopes` out when a variable has every
   scope (`ALL_SCOPES`, or a list that covers every scope of its type). `[]`
   reads back as `[]`. An unknown scope id is refused (`isn't a scope for color
   variables`). `scripts/audit.py variables` lists both failure modes.

1. **`lineHeight` is `auto` on most text styles, and auto cannot become a
   variable.** `style.bind` takes `lineHeight` in px only. AUTO renders at a
   value computed from the font's metrics, not from a ratio you can compute
   reliably (a nominal ~42.7 px size can render near 51 px), so minting the
   nominal size for an AUTO style would SHRINK the rendered line by several px
   and break the 2 px text ink tolerance. Only styles that carry an explicit
   pixel lineHeight are safe to bind. Leave the rest auto.
2. **A file publishes as a library only when you publish it.** Variables and
   styles are local until `library.publish` (or `library.publishToServer`); another
   file then reaches them with `library.add` and `library.importVariable` /
   `library.applyStyle`. A game file that publishes nothing keeps `variable.list`
   as the only source.
3. **A child of an INSTANCE cannot be moved, and a resize becomes an override.**
   FigCraft refuses `x`/`y` on an instance child (`A layer's position comes from
   the main component`) and stores a width or height change as a `size`
   override. Binding a spacing variable inside a master is fine; expecting the
   instance to absorb a new value by moving its children is not.
4. **Bind inside the master, never on the instance.** An override recorded on an
   instance is the thing tokens exist to remove.
5. **Font identity is gated.** Every TEXT node must stay on the project's body
   font, with a text style (`styles.text` on the node). A token pass that swaps a
   font or drops a style binding is a **bug**, not accepted debt.
