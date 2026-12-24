# Instances and overrides (FigCraft)

The FigCraft side of `figma-components/reference/instances-and-overrides.md`. The FigCraft lines were checked on FigCraft 0.18.1 headless (`figcraft-cli run` on a scratch file); a Figma trap not listed here was not checked on FigCraft.

## Where FigCraft differs from Figma (checked)

- Inserting a layer into a master, and adding a text property on a master, keep the instances' text and fill overrides.
- Applying a text style on a master's text keeps the instances' text overrides.
- `component.addVariant` keeps the component-property bindings of the variant it copies: a text property set on an instance of the new variant changes its label.
- `instance.swap` keeps the instance's name.
- Deleting every variant of a set leaves an empty `COMPONENT_SET` in place: delete it, or add the new variants to it.
- A colour variable bound to a master's fill renders as the variable's colour in the master and in its instances' exports.
- `fill.pattern {source, ids}` applies a pattern fill from a source layer: no owner click needed.

## Same as Figma (checked)

- `component.resetInstance` resets every override, the instance's name included. To clear one kind of override use `component.resetOverride {id, group}` (`fills`, `characters`, `size`, `padding`, …). Before any bulk swap or reset, record each instance's id, name, size, position and fills, and diff after.
- Moving a component to another page (`object.moveToPage`) keeps every instance linked.
- Overrides beat master edits: a master change that does not show on a screen meets leftover overrides on that instance (fills, strokes, hidden layers, a stale image). After you change the master or swap its art, find those overrides and reset them; make edits on the master in the first place.
- An instance takes padding overrides and arc overrides (`arcSweep`). So per-instance position of art: wrap the art in an auto-layout frame and move it with padding; per-instance fill amount (a bar, a ring): one layer drives it (a mask's height, a hard-stop gradient on the fill or mask layer, or an ellipse's arc). Say so in the description; never make a variant per percent.

## Swaps, nested instances and tags (hit on FigCraft 0.19 in real UI work)

- `instance.swap` on an icon nested inside another instance (a tab icon inside a nav bar instance) returns ok and changes nothing. Swap it through the parent instance's instance-swap property (`instance.setProperties {Icon: <component id>}`), then export and look.
- A swap through an instance-swap property resets the nested icon to its master's size: set width and height again after every swap, and give the icon master scale constraints so its art follows.
- `instance.swap` drops the children's pluginData tags and keeps their old position and size overrides: set the tags again and run `component.resetOverride` with `position` and `size`.
- A variant switch, or a text change on the master, does not reach an instance that overrides that text: set the text property on each instance.
- A layer that a boolean property drives stays as the boolean says: hiding it on the instance has no effect. Set the boolean.
- Resizing a vector icon instance (width, height) does not scale its inner shapes: use `transform.scale` by the factor.
- A round master (disc, pill) resized at the instance keeps the master's corner radius and turns into a rounded square, in the file and after import: set the instance's corner radius to half its size.
- A constraint edit on a master can wipe the pluginData tags of its instances' children in the whole file, other screens' frames included. After any master edit, diff the tags against the last commit and restore them.
- Widening a master does not reach instances with a `size` override: after a master resize, list its instances' overrides and reset each `size`.

## Construction (any tool)

- Plan a variant or property up front for what an instance should not change by hand: a nested instance's size, a nested icon's size (use icon size tiers), the auto-layout direction.
- A different box size is a resized instance, never a `Size` variant: backgrounds stretch, content stays centred and the text keeps its style size (`game-ui-art-craft/references/kit-build.md` § Masters and instances).
- A stretched vector face skews a notched corner when the slot is resized: use a fixed-size corner vector anchored to its own corner.
- Button content is a fixed frame (the label area) with centred auto layout and hugging children. A hug frame inside a plain frame grows from its top-left and shifts the label.
- A text block with hug height anchored to the top jumps when a sub-label below it is hidden. Give the text container a fixed height and centre the text vertically.
- A component frame carries no fill or stroke of its own: a background layer at the bottom and a border layer on top, so a dark header cannot cover the top edge.
- To recolour an instance of a set with a `Color` axis, switch the variant.
- A set whose width changes with its state can give each variant its own fixed size. After converting such a set to auto layout, compare the render.
