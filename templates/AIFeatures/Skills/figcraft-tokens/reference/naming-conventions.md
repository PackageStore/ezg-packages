# Naming conventions

Forked from `natdexterra/work-with-design-systems`
`references/build/naming-conventions.md`. The upstream framework mapping tables
(React / Vue / Tailwind / CSS variables) are removed: this file targets Unity UGUI
through the project's Unity import (`figcraft-to-unity` and
`.claude/skills/figma-to-unity/reference/prefab-contract.md`
have the naming rules), so a design-file name must read well to a Unity developer,
not to a CSS author.

This file governs **variable and token names**. Node, screen and container names
are governed by `.claude/skills/figcraft-hygiene/SKILL.md` (S-2, S-3) and
`.claude/skills/psd-to-figcraft/SKILL.md`. Where they
overlap, those two win.

## Variable naming

| Rule | Example | Why |
|---|---|---|
| `/` as group separator | `color/text/title` | builds the folder tree in FigCraft's Variables panel and the Assets panel |
| Lowercase, hyphen inside a segment | `color/surface/bar-fill-gold`, `space/row-pitch` | One casing rule for all tokens, so no token name needs remembering |
| No dots | `color/text/title`, never `color.text.title` | Dots read as a separator in some code exports |
| Maximum three segments | `color/text/title`; `color/ink` needs only two | `color/bg/surface/card/inner` is unreadable and unfindable |
| Role names, never value names | `space/gutter`, `radius/bar-track` — not `space/24`, `radius/34` | The role survives a value change; a value-named token is a leftover of the retired primitive tier |
| One collection | `Semantic` | No primitive tier; every token is a literal value named for owner and role |

**Casing split, stated once:** tokens are `lowercase-with-hyphens`; nodes,
components, screens and styles are `PascalCase-Segments` joined by a hyphen
(`Card-Offer`, never `Card_Offer`). The underscore is banned from every name
except the `slice_ROW_COL` cell contract — `figcraft-hygiene` S-9 gates it. Token
names and node names still do not mix.

## Collection and mode naming

| Collection | Modes |
|---|---|
| `Semantic` | `Value` |

One mode each. No `Light`, no `Dark`, no brand modes — see
`token-taxonomy.md`.

## Component and component-set naming

The file's existing names are the convention. Do not renumber or re-case them.
Read the real names out of the project's id map/registry (or a `component.list` /
`componentPropertyDefinitions` census) before you add one — the patterns below say what shape a new name takes,
not what any particular component is called.

| Observed pattern | Shape a new name takes |
|---|---|
| PascalCase for a public component | `<Role>`, `<Role><Noun>` |
| `Btn-` prefix for buttons | `Btn-<Purpose>` |
| `Bg-` prefix for backgrounds | `Bg-<Owner>` |
| `Frame-` prefix for containers and holders | `Frame-<Content>` |
| `Container-` prefix for layout groups | per `figcraft-hygiene` S-3 |
| Hyphen between segments, never `_` | `Card-Offer`; the only `_` allowed is `slice_ROW_COL` (figcraft-hygiene S-9) |

**Do not adopt upstream's `C{section}.{number} {Name}` numbering.** It would
rename every component set in the file and break the project's component
registry, id maps and the Unity prefab import names, for no gain.

## Variant property naming

The axis properties are named `Type`, `Color`, `Icon` and `State`; read the
actual values a set uses from its `componentPropertyDefinitions`. Value naming per
axis:

| Axis | Property | Value naming |
|---|---|---|
| Kind | `Type` | PascalCase role or subject — the currency, rarity tier, button function, or slot state the variant represents |
| Colour | `Color` | the plate colour, PascalCase (e.g. `Green`, `Yellow`, `White`) |
| Icon | `Icon` | the icon identity |
| State | `State` | see the rule below |

Rules:

- **`State` values are `Default` / `Pressed` / `Hover` only.** No `Normal`,
  `Disabled`, `Active` or `Focused` may be added: there is no keyboard focus
  ring and no form. Upstream's web state ladders do not apply — ignore them. An
  existing set that still ships `Normal`, `Disabled` or `Active` is debt; rename
  it only in a pass that also updates the project's id map and re-imports its
  prefabs.
- **Every variant name must be unique within its set.** A duplicate variant
  name puts the set into an error state and breaks variant lookup.
- Placeholder values such as generic default layer names are debt. Rename to the real
  role when you touch that set; do not add more.

## Layer naming inside components

`figcraft-hygiene` S-2 is the gate: zero nodes named `Frame`, `Frame N`, `Group` or
`Group N`. ``scripts/audit.py naming`` reports these as `genericNames`, and reports
any name containing a space as `spacedNames`.

| Layer role | Convention | Example |
|---|---|---|
| Grouping frame | `Container-<Content>` | `Container-Rows` |
| Text | Content role | `Row-Name`, `Price-Value`, `Text-Desc` |
| Icon | Role-based | `Icon-Close`, `Icon-Star` |
| 9-slice piece | `slice_ROW_COL` (the one underscore exemption) | `slice_0_0`, `slice_1_1` |
| Art | Purpose | `Bg-Plate`, `Art-Hero` |

Clear any live violations ``scripts/audit.py naming`` reports as `genericNames`
(bare `Frame`/`Group`/`Rectangle` names) before handing off.

## Anti-patterns

- Abbreviating a token role: `color/txt/pri` instead of `color/text/primary`
- `color1`, `space2` — meaningless names
- Versioning in a name: `Btn-Buy-v2`. Use the component description instead.
- A token that aliases another token, or a second collection
- A token named for its value (`radius/34`, `color/dark-700`) instead of its role
- A token minted for a value that appears once in the file
- Setting `codeSyntax.WEB` — this file has no CSS export
- Renaming existing components to match an external convention
