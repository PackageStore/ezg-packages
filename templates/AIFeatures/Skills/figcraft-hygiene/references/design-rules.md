# FigCraft Hygiene — Detailed Design Rules & Construction Guides

Detailed construction rationales and edge cases referenced from `SKILL.md`. Where prose and `rules.json` disagree, `rules.json` wins.

## Reuse rule — component overrides & composition (S-6)

- Screens maximize instance usage; raw image rects are acceptable only for one-off art or where no master renders pixel-identically.
- Never hide a master layer and stack a duplicate on top — use the master's own slot.
- **Text:** override `characters` on the instance's own text layer (`set_properties`). If a slot is too narrow, fix the master's box or alignment once.
- **Icon or image:** override the fill on the instance's icon node when the render size matches. Only a size-mismatched sprite may be an overlaid sibling (prefer adding a variant). FigCraft refuses adding, removing or reordering layers inside an instance, so a sibling goes next to the instance.
- **Hiding an instance child** is only for genuinely absent elements (e.g. an unused badge), never as a prelude to overlaying a replacement.
- **Reset:** `component.resetInstance` restores every slot; `component.resetOverride {id, group}` restores one group (`fills`, `characters`, `visible`, …).
- **Compositions nest like prefabs:** keep blank art, symbol and combination as separate components (blank cards by rarity, symbols by type, combined card as instances of both) and never fold the combination back into the art's set.

## Clip content & mask frames (S-7)

A clipping frame silently cuts outside strokes and overhanging art (outer strokes inside an 80×80 slot, badges overhanging a card). When art looks cut, uncheck `clip` on the parent first — never move the stroke to INSIDE or shrink the art.

A **mask frame** is the parent of what it masks, like UGUI `Mask`: `clip: true`, corner radius = mask shape, no fill (a fill shows as the mask graphic), constraints STRETCH/STRETCH when its parent resizes. Children carry radius 0. The bridge imports it as `RectMask2D` (radius 0) or `Mask` with a generated 9-sliced rounded sprite (radius > 0). Never use "Use as mask" (`object.mask`, `isMask`): they mask siblings, and UGUI has no sibling mask.

```
Mask-Pattern      FRAME, Clip content ON, radius 84, no fill
  pattern         RECTANGLE, PATTERN fill, radius 0
```

Exemptions implemented in `predicates/s7-clip.js`: screen-size frames, scroll lists (`Scroll`), `Mask-*` frames, and 9-slice frames (`isSliceFrame`: frames whose children are `slice_ROW_COL` cells).

## Corner radius — concentric math (V-5)

When an inner shape sits in an outer shape's corner with the same inset `d` on both edges (±1 px) and `d < r_outer`:

```
r_inner = max(0, r_outer − d)
```

- Outer shape = smallest shape drawn below the inner one whose box holds it (parent or earlier sibling like `Bg`).
- A radius counts at most half the short side (clamped), so a pill inside a pill follows the rule automatically.
- **Exempt:** image-fill art and 9-slice plates (radius is in the PNG), children of `Mask-*` frames (radius 0), and imported masters pinned as `V-5` debt (`pinned-geometry`).
- **Tokens:** a concentric pair is two literal tokens, `radius/<owner>/outer` and `radius/<owner>/inner`; V-5 checks they agree.
- **Vector curves:** nested vector corners stay concentric only when each outer corner is the offset of the innermost one (`outer tangent = inner tangent + d`, `outer Bézier handle = inner handle + 0.5523 × d`). Derive outward from the innermost radius.

## Face area — content on the face (V-6)

Every button, plate, chip and pill has thickness: its lip (bottom inner-shadow band or separate `lip` layer) and outline are not face.

- **Face:** innermost layer named `face` or `plate` (any case), minus the band its inner shadow's offset paints (e.g. `offset y −8` takes 8 px off the bottom; spread does not count).
- **Content:** every visible layer next to the face whose centre lies on the face (labels, icons, numbers, bars, icon windows). Construction layers (`lip`, `stroke`, `outline`, `gloss`, `highlight`, `rim`, `shine`, `shadow`, `track`, `bg`, `background`, `hit`) are excluded. Name construction layers from that list (`Highlight`, not `Edge`) so they do not skew the centre.
- **Centred & inside:** content group's centre matches the face's centre within 1 px on both axes; no content layer reaches into the lip or past the face edge. Confirm V-6 centre findings on rendered text ink before moving a label whose box is wider/taller than its ink.
- **Ancestral clip:** a clip or viewport around a button does not move its centre; face and content are measured by full geometry (a cut label counts by its text box). A mask inside the button counts by what it shows.
- Plates taller than 240 px (popup/card plates) lay out rows and are excluded.

## Popup composition (S-8)

A popup is one object (one FigCraft frame → one Unity prefab root shown/hidden/animated as a unit):

- **One root container:** plate, title, close button, content, stacked secondary panels, and overhanging decoration all live inside one `Container-<Feature>Popup` frame directly under the screen frame. The screen root keeps only backdrop, dim layer, and visible surrounding chrome.
- **Footprint, not plate:** bounds enclose every child including overhang; left/right on column edges, bottom above the bottom safe zone. Plate spans whole columns, centred (pinned-debt plates stay centred, never resized).
- **Sub-containers:** main plate + content = one `Container-<Feature>`; each stacked card/panel is its own child of the popup container; uniform stacks use vertical auto-layout with a gap token (S-4). Inside a panel, group by region/state (`Container-<State>`), positioned relative to its panel.
- **Anchoring:** popup container CENTER/CENTER to screen frame; panels centred in popup container; leaves constrained to their panel; overhanging corner overlays (close button, badge) are absolute children of the panel constrained to that corner.
- **Reuse & clip:** plate = popup component instance; buttons = instances resized at instance root only; stretchable pills/plates = 9-slice frames; `clip: false` (container encloses overhang).

## Naming details (S-9)

- Component/frame type prefixes: `Container`, `Row`, `Cell`, `Slot`, `Item`, `Card`, `Btn`, `Text`, `Bar`, `Tab`, `Tag`, `Badge`, `Chip`, `Icon`, `Pill`, `Panel`, `Ribbon`, `Tile`, `Bg` (projects add beyond S-3's default list in `ruleParams`).
- Inner layers by role: `Bg`, `Outline`, `Text-Title`, `Text-Value`, `Icon`, `Container-<Part>`.
- Screen frames: `Screen-<Name>[-<State>]` (English, no spaces, no ` / `, no accented letters).
- Importer name mappings: store the importer name in `pluginData` (`node.set {pluginData}`) so a rename does not break mapping.
- Single underscore exemption: `slice_ROW_COL` (`slice_0_0` … `slice_2_2`).

## Visible layers only

A screen frame holds only what the player can see (no automated rule yet):

- No inactive branches, alpha-0 layers, empty frames, or single-child pass-through wrappers (one clean-up removed 57,000 hidden nodes with no visible change after a file grew past saveable size).
- Scroll lists hold one screen of rows: drop rows wholly outside view, keep a partially visible row as the scroll hint.
- Delete hidden leftovers file-wide only when git holds the previous clean commit (never `file.saveVersion`). A component's own on/off state layers stay hidden.

## Canvas layout & packing math (S-10)

- **Grey canvas:** pages and sections use dark grey fill, never white (white UI vanishes on white).
- **Grouping:** on `Screens`, each feature's screens sit in one `SECTION` in play order. On `Components`, every `COMPONENT` / `COMPONENT_SET` belongs in the `SECTION` named after its family (name up to first `-` or `/`, e.g. `Row-Golden` → `Row`). A master inside a kit-ladder frame stays with its frame; put that frame in the family section. Retired parts wait in `Unused`.
- **Reference images:** designer reference images on canvas are never moved, tidied or deleted; register `designer-intent` debt for their S-10 findings.
- **Row packing:** rows run left-to-right, top-aligned. Sections and masters pack tallest first; screen frames keep reading/play order. Row limit is chosen between widest child and single row so packed extent comes closest to `1.6` wide per tall; a multi-node row may not exceed `1.25 × limit`.
- **Gaps & containment:** neighbour and row gaps ≤ `100` px; zero overlaps; sections keep `100` px padding and contain every child inside their bounds (resize section to fit after adding/moving/resizing a child).
- **Placement:** new masters go in their family section; other nodes at the end of the last row; rebuilt screens keep the replaced frame's position. Never drop a frame at `(0,0)` on another node; test bounds against siblings first.
- **Page-level `designer-intent` debt:** never auto-tidy pages the owner chose to keep as laid out; still report S-10.
