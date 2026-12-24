# Engine to design file: rebuild screens from a running Unity game

The reverse route: a game that already runs in Unity gets its design file (Figma or FigCraft) built or re-seeded from the engine, so the file is a reskin of the real screens.
Node names, data and the screen list come from the game. After the rebuild the design file is the source again and screens go back through `figma-to-unity` or `figcraft-to-unity`. Engine-only facts: `game-ui-art-craft/references/unity-ugui.md`.

## When

- Seed or re-seed the design file from the running game, never from a blank frame, when the game exists and the file is empty or stale. [4 repos]
- Run the repo's own capture and build scripts over the design-tool bridge; never rewrite them for one screen and never write a screen with bulk hand-written design-tool code. [owner rule]
- Before the first write, check that the design file belongs to this project and which editor instance is connected; never guess which file is a blank or a test file. [2 repos]

## Order

1. **Foundation kit first.** Text template, currency chip, button system (plate, content, price bar, icons) and popup (title, close, frame) exist and the person approved the Components page before any screen is imported. A file with a hand-built kit gets a read-only kit scan first; import only after the person accepts its report.
2. **Screen list.** The import unit is what the player sees at runtime: hub, every tab and sub-tab, panels, popups, offers, battle steps, results, tutorials. List states from controller code, keep only screens reachable from build scenes and runtime entry points (no constants, registry tables, editor or cheat branches), and show the list with reasons.
3. **Inventory.** Keep the screen inventory as a spreadsheet the person can open: per screen a thumbnail, the shot file, the link and have / broken / missing, updated after each screen. Diff the engine's screens against the frames to find the missing ones. A sister game with the same gameplay may give the list. [2 repos]
4. **Capture, build, verify** one trial screen; show before and after; then the rest.
5. **Promote** before any restyle: chrome to vectors, repeats to components, colours to variables, hygiene and tidy; only then the per-screen visual passes. [2 repos]

## Capture

- One frame per layout. States that differ only in data (icon, text, number, colour) share one representative frame; element states (locked, owned, max) are component variants, never extra screen frames.
- UI built in code with no screen prefabs needs a capture driver that opens each state in Play mode, seeds a late-game save and writes one frame per state. [2 repos]
- The pull is one scripted pass: per screen canvas, upload its images plus its text as real text layers, open screens through the game's UI manager (cheats to reach them, game time sped up for result screens), then export, close and open the next in the same call. [3 repos]
- Reach locked features, offers, chests and results with the game's own cheats or a save edit: back up the save first, edit it only with play stopped, prefer unlock flags over stage changes, undo each condition after the capture, and restore the backup only when asked. Report any save change. [owner rule]
- Scroll each list back to its start; make the frame tall enough for the whole list and mark the real screen edge with an ignored viewport line. [1 repo]
- Capture only when the screen is still (finite tweens done, the UI tree unchanged for a moment), then force-rebuild every active layout group deep to shallow and force a canvas update; a fixed wait catches half-played intros. [when engine=unity-ugui]
- Instantiate does not copy layout-driven rects: copy them from the live object, then disable layout groups on the copy, built under a disabled parent with game scripts stripped. A screen whose open code writes the save or loads scenes gets a display-only harness. [when engine=unity-ugui]
- Capture gaps: a third-party mesh effect not built on the engine's own effect base is skipped (count stroked texts after capture); read sprite pixels from the source texture, not the editor atlas; key built-in sprites by id; a stencil mask is a binary alpha clip. [when engine=unity-ugui]
- The engine tints a sprite through the image colour and the design tool cannot: bake each sprite and tint pair to its own image. [when engine=unity-ugui · 1 repo]
- The game screenshot is the display truth, the captured data only the data truth: hide layers the game does not draw (with the reason recorded), and set tweened layers (shine sweeps) from the screenshot, off at rest.
- Text ink is the union of the visible characters' glyph quads (`textInfo.characterInfo[i]` with `isVisible`: `topLeft`, `bottomRight`), never `TMP_Text.textBounds`: textBounds spans the font's ascender to descender (about 1.3 × size), so a builder that puts the design text's measured glyph top on it lifts every text by about 10 px. Fall back to textBounds only when no character is visible. Captures taken with the old ink are re-measured once (rebuild each text off-screen with the same font, size, alignment and spacing; store the dx / dy) and the built text layers moved by that delta, once. [when engine=unity-ugui · 1 repo]
- Capture what the state shows, not the default: a locked tint, a round minimap disc or a runtime colour is read from the live screen, or the design frame shows the unlocked default. [1 repo]

## Build

- Engine effects become native design-tool effects, never baked images, so the UI artist can edit them: shadow to drop shadow, text outline to stroke, gradient to gradient fill, additive to a dodge blend, blur to layer blur. [1 repo]
- The engine hierarchy is not the truth: remove pure wrapper frames and keep their children's positions; keep functional units (buttons, scroll plus content, component usages, nested prefab roots); never move a node to another parent unasked. Fix only clear errors (clipped text, a misalignment of a few px among same-size repeats); mark the rest for the reviewer, never redesign. [2 repos]
- Auto layout only where spacing is regular within 1 px, with whole-number gaps and padding; revert when a child moves; leave HUD frames absolute. [1 repo]
- Never build junk: hidden branches, alpha-0 groups, transparent hit areas, disabled graphics, empty rects, zero-size leaves, empty text, blocks outside scroll masks.
- Repeats become components (`game-ui-art-craft` §Lenses 3); after the instances go in, the screen diff may rise only a fraction of a percent and the image must still match. Clean hidden layers inside components only after every state is captured. [owner rule]
- Placing an existing kit: popup instances stretch to the engine frame size, text instances take the engine's colour and size, buttons and currency chips keep their main size, centred.
- A type scale once applied is frozen; snapping a size up can wrap one-line text in a fixed box, so compare one-line widths before and after and revert where it wraps.
- Screens come from the engine at the design frame size and scale 1, so anchors are rebuilt from the prefab data; prove them by stretching copies to two other ratios before calling a screen responsive. [1 repo]

## Re-import

- A re-import never overwrites hand edits in the design file: warn first. Stamp each frame with a fingerprint of its data and code; a frame edited by hand where the engine also changed gets only the engine-changed nodes in a temporary frame and a conflict list. [2 repos]
- Never force-rebuild or merge a hand-edited frame unasked; build a new screen instead. Any script that edits frames outside the import run re-stamps the frames that were clean, or the next run takes them for hand-edited. [2 repos]
- Duplicating a node copies its engine mapping data: fix the mapping on the copy, or the next import writes into the wrong place. [1 repo]
- After a re-import, restore the names that the rename pass changed (ignored layers) and update the role rules before the next one, or manual fixes revert. Remove deleted or merged screens from the import list and save the section order. [1 repo]

## Verify

- After a script moves many layers at once (a text shift), diff the design file's convert JSON against the parent commit per top frame (`git show <parent>:<file> | git lfs smudge > old.figcraft`, `figcraft-cli convert` both): outside the frames rebuilt on purpose only the moved layer kind may change, and only its transform; check each move over 15 px on a game render. [1 repo]
- Per screen: the image beside the game capture plus a pixel-difference percent, never a screenshot per layer. The residue is text raster; the percent misses small colour shifts on big areas, so sample colours when in doubt. Score a popup on its content area only. [1 repo]
