# Unity uGUI: engine rules for UI

Engine-only rules for a game whose UI ships in Unity Canvas UI (`engine=unity-ugui`, `game-profile` §Axes). Read the section the task touches before you build or fix in the engine. The design-file rules are in `game-ui-art-craft` §Lenses; the import route is the `figcraft-to-unity` skill (`figma-to-unity` for a Figma file); the texture budget is `game-ui-art-craft` §Lenses 10. The repo brief wins on conflict.

## Layout and scaling

- Every menu canvas uses Scale With Screen Size at one fixed reference resolution; the brief sets the match (Expand, or match height for a full-height portrait layout). Anchors alone cannot fit a full-height portrait layout onto a shorter screen: the canvas has to scale. An older canvas moved to the standard is re-audited value by value. [when engine=unity-ugui · 4 repos]
- A centred popup root pins its canvas match to width, so it does not look smaller on a wider ratio than in the design; full-screen HUDs keep stretch anchors. [when engine=unity-ugui · 2 repos]
- Test every UI change at three or more screen ratios with the safe area on, and stretch-test anchored screens on a taller and a shorter copy. The same wrong gap everywhere is a spacing constant; a gap that changes with the ratio is an anchor or canvas mismatch. Report what anchors cannot solve. Every UI subagent brief carries this capture line. [when engine=unity-ugui · 2 repos]
- A horizontal row gets proportional column anchors; left anchors with a fixed x drift left on wider ratios and leave a gap on the right. [when engine=unity-ugui · 1 repo]
- One safe-area component per screen, on one node: remove a nested template's own safe area when its parent has one, or the margin applies twice. The full-bleed background and the safe-area content sit on separate branches; only the background bleeds under the notch. Check in the running build which branch is active. [when engine=unity-ugui, platform=mobile · 3 repos]
- Safe-area insets are recomputed on every resolution change during play, not read once at boot. [when engine=unity-ugui, platform=mobile · 1 repo]
- A HUD part placed next to a group reads that group's live position at runtime, never a hard-coded coordinate. [when engine=unity-ugui · 1 repo]
- A node that scales (press, bounce, breathe, pop) has a centred pivot; a corner pivot shrinks it into its anchor corner and drifts it sideways. [when engine=unity-ugui · 2 repos]
- Every row, column or grid of two or more siblings is driven by a layout group; scroll areas and tab bars are instances of the kit templates, never a hand-added scroll component or a tab row inside the content. [when engine=unity-ugui · 1 repo]
- Button content padding is a ratio of the button's own height, so one kit button keeps its padding at any size. [when engine=unity-ugui · 1 repo]
- A corner badge or check on a grid card sits inside the card's padding; a tag that overhangs a card's top reserves a gap to the row above sized to its overhang. [when engine=unity-ugui · 1 repo]

## Sliced sprites, masks and fills

- A sliced image shrinks its 9-slice border per axis when drawn smaller than the border: use a sprite whose border is under half the bar height, or raise Pixels Per Unit Multiplier (§Lenses 10); check that a sprite has vertical borders at all before using it for more than a horizontal bar. [when engine=unity-ugui · 2 repos]
- A timer or progress bar is a track plus a fill of the same radius, as the kit's other bars; a Filled image stretched over a rounded sliced sprite turns its caps into wedges. [when engine=unity-ugui · 2 repos]
- Clip with RectMask2D. A Mask uses the stencil, breaks batching and leaves jagged corners: keep it to the rare rounded clip, zoom on its edge and cover the seam with a smooth outline sprite. [when engine=unity-ugui · 2 repos]
- A Mask clips only its children, never its own graphic: put the art to clip inside the mask object. [when engine=unity-ugui]
- Art that overflows a card keeps its full source rect and is clipped by a rect mask; fitting the sprite into the clipped bounds squashes it. [when engine=unity-ugui · 1 repo]
- Raster frame art can carry a built-in shadow margin: measure its opaque bounds and place it with that margin, or the bodies shrink and the gaps close. [when engine=unity-ugui · 1 repo]

## Text and fonts

- Keep the text face material clean: no thick face-material outline (it fattens glyphs until letters touch), no synthetic bold, no bold or outline toggle on the text component, also in text builder tools. [when engine=unity-ugui · 3 repos]
- Text stroke and shadow come from one shared outline component or a text layer behind the face; check that a third-party shadow or outline component really draws, since a compatibility stub draws nothing. [when engine=unity-ugui · 3 repos]
- A font that replaces the kit's font is checked for weight at small sizes against the kit's own; a non-default weight is proven in a Play-mode capture, since a runtime component that enforces defaults can revert it. [when engine=unity-ugui · 2 repos]
- Icons inline in text come from a sprite asset at about 1.1–1.2 em with side padding; force a mesh update after setting the text, or the sprite renders empty on the first open and on device. [when engine=unity-ugui · 2 repos]
- The legacy (non-TMP) Text component does not shape text: a script whose marks stack on a base letter needs shaped glyph variants, not a font swap. [when engine=unity-ugui · 1 repo]

## Atlases and textures

The texture budget of `game-ui-art-craft` §Lenses 10 [owner rule], step by step:
- **Measure the real size.** For each UI sprite, find every Image that draws it (prefabs, scenes, sprites loaded by code by name or path), and read the largest size it is drawn at, in canvas units at the canvas reference resolution (Scale With Screen Size: one unit = one pixel at the reference size). Take the larger side of the largest use. An Image that tweens or pops bigger counts at its peak scale.
- **Set the max size.** Target = largest drawn side × 1.2, rounded up; never above the source size (never upscale). Set it with the custom max size tool: Feature Hub package `com.ezg.texture-format-override` (menu Tools ▸ EZG Technical Art ▸ Texture Format Override, mode Custom Max Size; it takes any value 32–4096 and sets NPOT scale to None), or a repo copy of the same window (`CustomMaxSizeSetter`). The importer's own drop-down only offers powers of two, which wastes up to 4× memory.
- **9-slice and tiled sprites:** the corners are drawn at a fixed size, not stretched. Measure the drawn corner size, not the rect, and size the texture so the drawn corner is ≤ 1.2× its source pixels. After the change, check the corners keep their drawn size at the reference resolution; fix with `pixelsPerUnitMultiplier`, never by moving the borders by hand.
- **Pack sprite atlases.** One Sprite Atlas (V2) per group drawn together (one screen or one feature; the shared kit in its own atlas), so a screen pulls one or a few pages. Android and iOS overrides: format ASTC 6×6, max texture size 4096. No mipmaps, no rotation (UI Image does not support rotated packing), padding ≥ 4 px so blocks do not bleed. A big texture that fills the screen (splash, full backdrop) stays out of the atlas with its own ASTC 6×6 override, sized by the rule above.
- **One copy per sprite.** A sprite that is in an atlas and also in `Resources/` or in a different AssetBundle than its atlas ships twice. Check the atlas and bundle of every packed sprite.
- **Prove it.** Before and after: texture memory of the screen (Memory Profiler or the build report), and a full-frame capture of every touched screen at the reference resolution, laid over the before capture. No visible difference at 1×, else raise that sprite's size.
- Before trusting atlas or size work, read the editor's sprite packer mode (off means the atlases do nothing; it does not save in Play mode) and any importer script that forces a max size by folder or name prefix. [when engine=unity-ugui · 2 repos]
- Swapping a sprite keeps its file name and `.meta`, so prefab links hold; warn when several screens share the sprite. [when engine=unity-ugui · 1 repo]
- Icons generated per data row each get their own placeholder file, so real art for one row changes only that row. [when engine=unity-ugui · 1 repo]

## Performance

- Run the project's texture audit over every new screen folder (no compression, over max size) and a build-size audit for test art still referenced by a live scene or material. [when engine=unity-ugui · 2 repos]
- Measure the cost a HUD or overlay skin adds at the setting with the most parts on screen, not the default view. [when engine=unity-ugui, density=crowd · 1 repo]

## Prefabs and binding code

- A prefab is a true variant only when built from an instance of the base. A variant cannot reorder its base's children: an element that must draw over a base part is recorded as a deviation. [when engine=unity-ugui · 2 repos]
- A screen that shows a 3D scene behind its panel hides the opaque UI background layers while open and restores them on exit. [when engine=unity-ugui · 1 repo]
- Before filling a blank image by hand, check whether code assigns its sprite at runtime: a wired field code never assigns is a code bug. [when engine=unity-ugui · 1 repo]

## Edit mode, Play mode and capture

- Run screen builders, imports and prefab edits in edit mode: a live font or localization component rewrites text built in play, and prefab edits made in play are lost on exit. Stop play to import or to pull, and say so after. [when engine=unity-ugui · 3 repos]
- After saving a prefab, enter play again before judging. A change that seems ignored is often overridden by a nested prefab instance in the screen: read the live rects. [when engine=unity-ugui · 1 repo]
- A set call on a RectTransform through the editor bridge can report success and not apply: set it in executed code and read it back in the same call. [when engine=unity-ugui · 1 repo]
- A Screen Space Overlay canvas does not draw in an edit-mode capture: capture in play, or through a temporary camera into a render texture and restore the render mode from the serialized value, not the runtime getter. Pin the game view to the design resolution first. [when engine=unity-ugui · 2 repos]
- A popup root that opens from zero scale looks empty and measures zero: set it to full scale for the shot or measure, restore it before saving, and strip open animations only on a render copy. [when engine=unity-ugui · 2 repos]
- A screen that is hard to reach in play: read the running UI while the person plays, or write a harness that opens the state directly; never repeat a failed drive. [when engine=unity-ugui · 1 repo]
- Never keep exports, build plans or backups in a folder the editor wipes when it closes. [when engine=unity-ugui · 2 repos]
- A screen-scaffolding script runs once per screen: run again on a screen that exists, it wipes every hand edit since, so run it again only on an explicit ask. [when engine=unity-ugui · 1 repo]

## Import & sprite hand-off

Read from `game-ui-art-craft` §Lenses 8 when bringing design frames or replacement sprites into the engine:
- Check which demo state (locked/unlocked) a mock shows before copying face colours into the engine. [1 repo]
- Screen frames match the code's rendered device size; background art covers by crop, never stretch. Scroll screens, baked image filters, and import traps live in `figcraft-to-unity` (or `figma-to-unity`). [2 repos]
- Replacement sprites keep the exact file name, canvas size, pivot, 9-slice borders, inner anchors, and asset id so prefabs/code need no edits. Audit code first for layering, numeric limits, and animation/VFX/mask ties; show before/after rows for approval. [2 repos]
- Export art with transparent padding around the node box so drop shadows and outside strokes are not clipped; export scene art changes from lossless sources. [3 repos]
- Import hand-offs list each screen link, target frames, and design↔code behaviour deltas; sprite syncs list replaced/unchanged/unused sprites and flag aspect changes; strip dev/debug screens from design files so re-imports never pull them back. [1 repo]
- Code-built screens take design layers via a skin pass onto the game prefab (`figcraft-to-unity` §Skin), rerun after every builder run; fix bridge defects in the bridge and document workarounds. [1 repo]
- Design-to-importer tips: give dynamic names a 2-line text box (1-line boxes import as no-wrap); keep uniform spacing in laid-out rows (engine layout groups take one gap); size wrapping localized text boxes to preferred height with bottom-growing wells. [1 repo]
