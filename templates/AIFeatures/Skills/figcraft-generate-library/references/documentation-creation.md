# Documentation creation (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

Only when the chosen scope includes documentation. The layouts and section
contents are the same as `figma-generate-library/references/documentation-creation.md`
(cover, foundations, colour swatches, type specimens, spacing bars, shadow
cards, radius demo, component documentation frames); this file says how to
build them in FigCraft.

## 1. The page builder

`scripts/doc_page.py --file F --spec page.json [--font <family>]` makes a page
with a 1440-wide vertical auto-layout root (padding 80/80/120/80, gap 80), a
header (title 40 Bold, description 16 Regular) and one section per spec entry
(heading 24 Bold):

- `swatches`: one chip per variable, its fill **bound** to the variable (so a
  mode switch on the page recolours it), with the variable name below.
- `styles`: one specimen line per text style, the style applied.
- `text`: a paragraph.

It refuses a page name that already exists. `--emit-batch` prints the steps for
the MCP `batch` tool.

## 2. Other sections, as batch steps

All parent-relative, inside a section frame (`{"$ref": "<section>"}`):

| Section | Steps per item |
|---|---|
| Spacing bar | `node.create {type: rectangle, height: 16, props: {fill}}`, `variable.bind {field: "width", variable: "spacing/md"}`, a label `text.create` |
| Shadow card | `node.create {type: frame, width: 160, height: 100, props: {fill: "#FFFFFF", cornerRadius: 8}}`, `style.apply {style: <effect style>}`, a label |
| Radius demo | `node.create {type: rectangle, width: 96, height: 96}`, `variable.bind {field: "cornerRadius", variable}`, a label |
| Mode comparison | duplicate a section (`edit.duplicate`), then `variable.setMode {ids: [copy], collection, mode: "Dark"}` |

`variable.bind` accepts `width` and `height`, so spacing bars follow the token.

## 3. Cover page

`page.move {id, index: 0}` puts the cover first. Content: the library name
(text), version and date (text), a short description, and a frame filled with
the brand colour variable. No screenshot or capture image goes into the file:
proof stays on disk (`.claude/rules/figma-no-captures.md` applies to FigCraft
files too).

## 4. Documentation beside components

A frame next to the set (not inside it) with the component name, description,
usage notes and a row of instances showing the requested states; or annotations
on the set (`annotation.add`) and dev resource links (`devResource.add`).

## 5. Critical rules

- Bind swatches, bars and radius demos to variables; never paste the hex.
- Apply real text and effect styles to specimens.
- Keep documentation frames out of the component sets.
- One page per `doc_page.py` call; verify with a screenshot before the next page
  (`figcraft-cli render F --page <name> -o page.png`).
- Fonts: check with `text.fonts {family}` or `text.missingFonts` first; a
  missing style draws in the nearest face.
