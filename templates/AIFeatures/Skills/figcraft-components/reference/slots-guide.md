# Variation and slots

The FigCraft version of `figma-components/reference/slots-guide.md` (forked
from `natdexterra/work-with-design-systems` `references/build/slots-guide.md`).
The decision tree is kept. What changed: FigCraft has native slots, which the
Figma file could not use.

Component and axis names below are illustrative — substitute the file's own.

## Slots exist in FigCraft

Checked on 0.18.1:

```json
[{"command": "component.makeSlot", "params": {"id": <frame inside a main>, "name": "Body", "preferred": [<component ids>]}},
 {"command": "instance.slotInsert", "params": {"id": <instance>, "slot": "Body", "component": <component id>}}]
```

A slot takes any number of instances; `instance.resetSlot` goes back to the
main's content and `component.removeSlot` removes the slot. On the instance the
slot reads back as a `slot` property (`{edited, layer, layers}`) and an
`overrides: ["slot"]` entry on the slot frame.

Whether the Unity import reads slot content has not been checked. Before a slot
goes on a screen that is imported to Unity, check it with `figcraft-to-unity`;
until then, use the fallback (steps 1–4) on such screens.

## The decision tree

For each customisable region of a component, in this order:

1. **Variant** — a fixed appearance change: kind, colour, state. Use when the
   option set is small and closed, e.g. one `Type` value per currency.
2. **Boolean property** — an element on or off, e.g. a `Show Plus` toggle on a
   currency bar. Booleans only control `visible`. **If toggling changes the
   layout, it is a variant, not a boolean.**
3. **Instance swap** — one predictable position changes identity, and the type
   is known. Icon slots — a swappable currency icon inside a currency bar.
4. **Nested exposed instance** — the content differs per variant and must stay
   editable on the screen. `component.exposeInstance {id: <nested instance>}`.
5. **Slot** (FigCraft only) — a genuinely open region: any content, any count.
   See the Unity check above.

Detaching is forbidden at every step.

## Why step 4 still matters

Component properties are **set-level with a single default**: an
`instanceSwap` property cannot carry a different default per variant. When the
swapped content must follow the variant — a different creature per rarity, a
different icon per currency — give each variant its own nested instance and
expose it. The exposed instance shows in the instance's properties on the
screen, and the designer swaps it there without detaching anything.

## What the fallback cannot do

An exposed instance accepts one component at one position. Where a slot is not
allowed (the Unity check), a genuinely open region has two acceptable
resolutions:

- **Make the region a variant.** If the real content set is closed (a few known
  card bodies, not infinite), it was never a slot.
- **Make the region its own master and instance it as a sibling.** The parent
  holds a fixed-size placeholder frame; the screen places the real component
  next to it. Record this in the description as a slot substitute.

Never resolve it by detaching, and never by hiding a master child and stacking a
duplicate on top. Hiding an instance child records a `visible` override;
`component.resetOverride {id, group: "visible"}` or `component.resetInstance`
is the way back.

## Region names

When a component has a content region, name it for its role, in the file's own
convention — not upstream's `Leading` / `Trailing` / `Header` / `Footer`.

| Region | Name pattern | Example |
|---|---|---|
| Leading visual | `Icon-<Role>` | `Icon-Close` |
| Primary label | `<Thing>-Name` or `<Thing>-Title` | `Row-Name`, `Card-Title` |
| Value readout | `<Thing>-Value` | `Price-Value`, `Stat-Value` |
| Body copy | `Text-Desc` | — |
| Action | `Btn-<Verb>` | `Btn-Buy` |
| Plate behind everything | `Bg` or `Bg-<Role>` | `Bg`, `Bg-Plate` |

`figcraft-hygiene` S-2/S-3 and `figcraft-tokens/reference/naming-conventions.md`
are the authority; this table is the component-side summary.

## Documenting the decision

Every compound component records its variation decision per region in the
`COMPOSITION` section of its description
(`figcraft-tokens/reference/component-description-template.md`):

```
COMPOSITION
- Icon: exposed nested instance. Chosen over instanceSwap because the default
  must follow the Type variant, and set-level properties carry one default.
- Price-Value: TEXT property. Content is always text.
- Plus button: BOOLEAN property Show Plus. Toggling does not move anything.
```

## Common compositions

| Component | Regions and mechanism |
|---|---|
| Currency bar | `Icon` exposed instance · `Show Plus` boolean · `Type` variant |
| Nav button | `Bg` instance of a plate master · `Type` variant per destination |
| Buy button | `Bg` instance of a button-plate master · price TEXT property |
| List row | `Bg` 9-sliced plate · name and value TEXT properties · nested buy button |
| Card | `State` variant · nested icon instance |
