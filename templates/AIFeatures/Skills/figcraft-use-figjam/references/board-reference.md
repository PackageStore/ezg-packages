# Board reference (FigCraft 0.18.1)

Tested commands and facts for board items. The command list with every parameter: `.claude/skills/ezg-figcraft-bridge/references/commands.txt` (grep `^board\.`).

## Sticky notes

- `board.sticky {x, y, text, color, author?: false, parent?}`. A sticky is 200 x 200, text Inter Regular 24, dark `#1E1E1E`, auto height inside 16 px padding.
- `author` defaults to your name shown on the sticky; pass `false` for template content.
- A grid of stickies: compute x/y yourself (for example 200 + 24 gap). Never scatter or stagger them.
- `board.nextSticky {id, side}` adds one of the same colour beside another, as the shortcut does.

## Shapes with text

- `board.shape {shape, x, y, width, height, text, color, parent?}`. Default size 160 x 160; text Inter about 16, centred.
- Bigger text: `board.setStyle {ids: [<shape>], fontSize: 24}`.
- Change the shape kind after creation: `board.setStyle {ids, shape: "ellipse"}`.
- `board.addConnected {id, side}` adds the next shape of the same kind, size and colour, joined by a connector.

## Connectors

- Ends are layer ids or free page points `{x, y}`; `fromSide` / `toSide`: `auto|top|right|bottom|left`; `fromAt` / `toAt`: `[fx, fy]` fractions of the layer box.
- `style`: `straight`, `elbow`, `curved`. Caps: `none`, `lineArrow`, `triangleArrow`, `circleFilled`, `diamondFilled` and more; the default is an arrow at the end.
- `label` on create, or `board.label {id, text}` later. The label is a separate top-level frame (id in the result).
- Move an end: `board.reattach {id, end: from|to, target, side?}`. Bend an elbow run: `board.reshape {id, portion, x, y}`.
- Dashes and weight: `set_properties {ids: [<connector>], props: {dashes: [10, 8], strokeWeight: 3}}`.

## Sections

- `node.create {type: "section", x, y, width, height, name}`; fill with `set_properties {props: {fill: "#F5FBFF"}}`.
- Children made with `parent: <section>` use x/y relative to the section.
- Hide a section's content: `section.toggleContents {ids, hidden}`.
- Size the section to its content in a reflow pass: read the children's bounds with `get_node {id, depth: 1, fields: ["x","y","width","height"]}`, then `set_properties {props: {width, height}}`.

## Text

- `text.create {text, x, y, width?, parent?, props: {fontSize, fontStyle, fontFamily, fill}}`. Inter is the board font; styles `Regular`, `Medium`, `Bold` work. A fixed `width` wraps the text and grows its height.
- Lists: one multi-line text node (`\n` between items), then `text.listStyle {ids, style: "bulleted"}`. Never one node per bullet.
- Edit text: `set_properties {ids: [<text id>], props: {characters}}`; many at once: `edit.findReplace {find, replace}`.

## Tables

- `board.table {cells, x, y}` (page coordinates; no `parent`). Each column is 160 wide, each row about 40 high.
- The result's `cells` is a grid of TEXT ids: set any cell with `set_properties {props: {characters}}`.
- `board.tableEdit {id, action, index?}` adds or removes a row or column.

## Colours

Board colour names: `yellow`, `orange`, `red`, `pink`, `violet`, `blue`, `green`, `gray`. Hex works everywhere a colour does. Colours in FigCraft are `"#RRGGBB"` or `"#RRGGBBAA"` strings; there is no `{r, g, b}` 0 to 1 form and no `hex/255` conversion.

Accent and tint palette for board layouts (ported from the FigJam board guide):

| Role | Hex |
| --- | --- |
| Text black | `#121212` |
| Text gray | `#595959` |
| Attention (gold, "look here") | `#D9A61A` |
| Attention light / bg | `#FFD933` / `#FFF5D9` |
| Problem (orange) | `#B86114` |
| Critical (red) | `#BF2E2E` |
| Healthy (green, small marks only) | `#1F804D` |
| Info (blue) | `#3866BF` |
| Decision (pink) | `#B33373` |
| Exploration (purple) | `#734DA6` |
| Section tints | white `#FFFFFF`, gray `#F9F9F9`, green `#EBFFEE`, teal `#F1FEFD`, blue `#F5FBFF`, violet `#F8F5FF`, pink `#FFF0FA`, red `#FFF5F5`, orange `#FFF7F0`, yellow `#FFFBF0` |

## Position and many changes at once

- x/y are relative to the parent (section or frame), page coordinates when there is none. `absoluteBounds` in inspect output is always page space.
- Move: `set_properties {ids, props: {x, y}}`, `transform.move {ids, dx, dy}`, `transform.moveTo {ids, x, y}`. Align and spread: `align.*`, `distribute.*`.
- Reparent: `edit.cut {ids}` then `edit.paste {parent, x?, y?}`.
- Many items: one `set_properties` with many `ids` (one undo step), or one `batch` with a step per item. `node.find` first to collect ids.
- Delete: `edit.delete {ids}`.
