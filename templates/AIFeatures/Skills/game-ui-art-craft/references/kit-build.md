# Kit build

Read from `game-ui-art-craft` §Lenses 2 and 3 when a task builds or changes components, tokens, text styles or popups. Generic rules for any design tool. The tool skills (`figma-components`, `figma-tokens`, `figma-hygiene` and their `figcraft-*` twins) hold the tool mechanics and win on any tool rule.

## Base set first

- Build the base set before the screens: text template, currency, button system, popup frame. Without it a screen comes out flat and cannot be changed in bulk. [1 repo]
- Build a new component family to kit standard on the first pass: a base component holds the art and layout once, a colour layer overrides colours only, the content (label plus icon) is its own component, and the set exposes the label, the icon (instance swap) and its state. Auto layout, bound tokens, text from the template, counts as booleans; hex-filled absolute drafts were rebuilt. [5 repos]
- Each chain sits in a steps frame with a demo of its states, inside a section per screen family. Tiny decor (corner gems) stays layers inside a component, never a component of its own. [4 repos]
- New UI copies the layer recipe, colours and variables of the nearest kit component. Engine code gives it only size, position and behaviour, never its colours or gloss. [1 repo]

## Text

- One font, run through a small type scale of text styles (at most about 15, fitted to the sizes the game really uses). Every text is an instance of one text template with only outlined and plain (or muted) variants; the outline colour is a variable and the size is bound to a style. Never raster text. A missing font or weight is reported, never swapped for another. [7 repos]
- One font is locked per game: another look is a material or style preset, never a second font. Do not propose fonts; delete the trial copies once the owner decides. Font changes go through the styles, since an instance's font override ignores the master. [owner rule]
- Font sizes and shown values are whole numbers. An instance scale that gives a size like 23.8 px is a defect: pick a scale that maps the base sizes to integers, or resize the box instead of scaling it, so the text keeps its style size. [1 repo]

## Colour, stroke, radius, effects

- Never invent a hue. A colour the person hand-tunes is written into its existing token and every variant is rebound. A new colour family for a feature reuses a palette the game already approved; invented tints were rejected. [2 repos]
- Before editing a shared token, list its consumers. A global change (every button colour) is previewed on one screen first; a fix for one card never goes into the shared token; a card recolour moves its whole palette (face, rim, lip, inner slots), not the rim alone. [2 repos]
- Rank and rarity colours live in one shared tag set and go into the style doc the day they are chosen, so later screens reuse them instead of deciding again. [1 repo]
- Stroke colours are one decision per set, synced through variables: a slightly different outline beside another reads as a mismatch. Stroke joins are one file-wide value; a new vector left on the tool default reads harder than everything around it. [2 repos]
- One corner language across the kit: outer shells, inner wells, buttons and badges each keep one rounding, never mixed between neighbours. A big button needs a larger radius than a small one to look as round: drive the radius from a size token, not one fixed value. Icon-only buttons in a row stay square. [3 repos]

## Masters and instances

- Fix at the master. When one screen should match another or an instance shows a defect, fix the shared component and check every variant for the same fault (ask before touching variants a lead owns). A shared effect, colour, text style or size is set once there, never by instance overrides. [4 repos]
- A master that also serves screens that must not change: name those screens or add a variant first. A screen that does not follow a master change holds copies that are not instances (a nav tab, bars drawn per card): swap kit instances in. [3 repos]
- Instance overrides carry content only (state, text, a notification dot). A style override, such as a fill on a background layer, stops master edits from reaching the screen: reset it. After a promotion, scan the instance overrides for fills and turn each repeated one into a variant. [2 repos]
- Replace, then delete: move every instance to the kept component or variant with its colour, label and size, then delete the old set and its hidden leftovers, and compare images before and after. A variant swap can drop text or boolean overrides. Save a named version before a bulk delete; it cannot be undone. [4 repos]
- Screen states (locked, claimable, timer on or off, step 1/2/3, free, ad or ticket, empty) are variants or boolean properties of one component, switched on one frame, never duplicated screens. A frame of its own only for a state that changes the whole screen (a main tab, a mode, an overlay). The interactive `State` axis keeps the values the tool skill fixes. [3 repos]
- Lay a state set out as a grid, one row per type and one column per state in the same order. Keep every state the code needs, even when no screen shows it yet. [2 repos]
- A different box size (an icon, a button, a card) is a resized instance (backgrounds stretch, content centred), never a Small/Large size variant; the text never scales with it. A count of cells is cells in auto layout, each with a boolean, so a hidden cell collapses. Optional stamps and labels are booleans, the item is an instance swap, the currency is an icon nested in the button. [1 repo]
- A big component (a top HUD row) is made once; variants go only on the sub-part that changes. [1 repo]
- Art shown in cards (hero, pack, item, key art) and generated art placed on a screen is a component on the icons or art page, one section per feature, swapped by property. Never a loose image rectangle or an image pasted into the card: the owner cannot resize or swap it. [3 repos]
- Every icon is a type variant of an icon set grouped by where it is used (nav, currency, item, offer, rank), in sections of the icons page. No loose icon components and no single giant set. Audit the masters against what the live screens show and regroup when they drift. [3 repos]
- Component internals stay minimal and named by role (back art, content, front art; rows as `Row-*`), with the variant switch on the instance panel so nobody has to open the component. [1 repo]

## Structure and resizing

- Build resizable parts so a resize never distorts them: a notched tag is a stretching body plus a fixed-width tail pinned to its side; corner ornaments and gloss dots are pinned to their corner at a fixed size matched to the radius; a bevelled frame is one shape with corner cuts pinned to the edges, never stacked inset polygons. [2 repos]
- Every background layer stretches on both axes, in the screen and in the master. [1 repo]
- Scale instances uniformly: a square slot, card or icon box is never stretched into a rectangle, and art is never squashed to fit a shorter button. Keep the centre and the area; change the strip around it. [3 repos]
- An outline that must keep its weight when the instance grows is a filled shape, not a live stroke, which does not scale. [1 repo]
- Flush means gap 0 with widths that sum exactly. Never fake a flush border with negative spacing or overlaps: the overlap shows the moment someone recolours a part. [1 repo]
- Wrapper and group frames hug their children: no child overflowing, no transparent extra area, no full-screen wrapper around a popup. Only the root content frame is screen size. [1 repo]
- Count the nesting level before styling a frame inside a popup: the level on the popup face carries the fill, rim and inner shadow; a level inside a well is flat, with no stroke or shadow and a smaller radius, so borders never stack on borders. [1 repo]
- Art that must overflow a card edge is one image inside a mask open on that edge, never a second copy: copies break when the owner scales or moves the art. [1 repo]
- A tag that can sit on either edge has a direction variant, not a mirrored instance. A value that needs its own outline is a second text node; a stroke on part of a string is not possible. [1 repo]

## Popups and shared templates

- One shared popup component is the only popup frame: title, close button and frame (header, body, border), an optional footer, and optional full-bleed art behind the content as a toggle. A new popup is an instance with its title set by a property; a popup with its own ribbon hides the title plaque. One close-button component serves popups and full screens, differing only by size. [4 repos]

## Shared design file & collaboration

Read from `game-ui-art-craft` §Lenses 11 when editing a design file shared with a human or another session:
- Read current node state before writing; set only properties of task-named nodes. Before replacing a node (frame → instance, rebuild), capture child positions, sizes, and overrides, save a checkpoint, and reapply them; ask before fixing unrelated spots. [4 repos]
- When the person hand-tunes an instance or edits by hand, read its exact structure/values, write them into the bound token/mode/master before syncing, reset overrides, propagate to siblings/variants (never as a new variant), and report what changed. Never revert their edits or overwrite with an older source. [3 repos]
- Settled game art stays: a "redo it like this" mock redoes frame, layout, buttons, and text while keeping icons, sprites, and characters; ask before regenerating art unless named. Structural frame changes regenerate the frame instead of patching slices. [1 repo]
- Options never overwrite what the person views: number them with one marked pick on duplicated frames, a demo section, or a temporary token mode beside the original (redesigns as V2 frames); archive unpicked options after selection. [5 repos]
- Before applying a restyle to a real screen, save a named version and keep old nodes hidden with an `Old-` prefix for one-step compare/revert. [1 repo]
- Cleanup is part of every build: delete your own orphans (rejected copies, unused components/variants/modes/tokens, temporary frames, empty sections, origin strays) while keeping anything with live instances, and report the count. Never delete or restyle human-drawn shapes (even placeholders): rename and ask. [3 repos]
- Work held by another owner: duplicate a lead's screen as `<Screen>_<variant>` and edit only the copy; get owner approval before changing a lead's shared component or studio base template; archive rather than delete a lead's screen. [owner rule]
- Drop unused carried-over text styles/variables from cloned files before building. [1 repo]
- Keep design-file texture budgets tidy: upload images near display size and downscale reference/cover images (keep screen art lossless). [2 repos]
- If node IDs keep changing or edits revert, another writer is active: stop and report instead of blindly re-applying. [2 repos]
