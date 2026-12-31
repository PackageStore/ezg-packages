# Changelog

## [0.1.56] - 2026-12-31
Two settings for kits whose components game code fills at run time. Both are off by default: an import without them is
unchanged.
### Added
- **`StretchWrappedText`.** The text of a component that holds one text (auto layout, nothing else) covers the
  component's box, with its pivot and no `ContentSizeFitter`, so a view sizes the box and the text follows. The insets
  keep the glyphs where FigCraft draws them; a text that hugs its glyphs is aligned to the side its box holds it to
  (`WrappedTextFit`).
- **`IconShapeLayer`.** The image layer with this name in an icon component (its only layer, scaling with the box)
  covers the icon box and keeps its aspect. Its sprite is a `_icon-` copy of the image with the margin as clear pixels,
  so the icon looks the same and a sprite set at run time fills the whole box (`IconFrame`, `IconShapeFit`). An icon of
  vectors only was already one image of the whole box.
- Regression frames `Reg-WrappedText` and `Reg-IconFrame` (`figcraft_regress_kit.py`).

## [0.1.55] - 2026-12-30
### Fixed
- **A render smaller than its layout box keeps its shape.** An arc, a pie slice or an open path draws in a part of its
  layout box, and FigCraft exports only that part. The bridge could place only a render larger than the box, so the
  image was stretched over the whole box. Such a render is now placed by its pixels too, wider but shorter ones
  included, and the image takes the size and place of the part that draws (`RenderBoundsFit`).
- **An instance keeps the render bounds of its component.** A screen set the layout box over the size its component
  prefab held, for a render that is larger or smaller than its box. A layer that draws its component's render now takes
  the component's bounds (`RenderBoundsShare`).
- **Thin lines at a fractional position** are placed: the two exports differ along the edges, which was read as no match.
- **A resized box that paints nothing itself and pins its children to its edges** (a group of sparkles over a card) gets a
  render of its own. The component's render was squashed to the new size. Each such instance adds a sprite.

### Changed
- The render cache format is 8: the first import after the update fetches every render again.

## [0.1.54] - 2026-12-30
Fixes figma-bridge had after this package was cloned from it (its 0.8.21 – 0.8.45).
### Fixed
- **Placed components keep their object ids on a re-import.** Every import gave the component instances in a prefab new
  random ids, so a screen that was not imported with a component lost its overrides on it, and two imports of one file
  never wrote the same prefab. Instances, and the objects a save adds, now take the id their place had before the import,
  else one made from the prefab and the place (`StableInstanceIds`, `StableObjectIds`, `StableSave`). So does a component
  added to a placed instance, such as the CanvasGroup of a layer opacity, which figma-bridge 0.8.45 does not cover. From
  the second import on, an unchanged file writes the same bytes. The first import of a new prefab still takes Unity's
  ids. Off switch: EditorPrefs `FigCraftBridge.StableSave` = false.
- **An override two instances deep stays in the component prefab.** A card that sets a text size inside a component of a
  component showed the master's size when the card came first on the page. Components are now connected innermost first,
  the ones an instance swaps in or holds in a slot included.
- **An instance recoloured by a variable mode draws its own image.** Placed straight in a frame or a variant, it took its
  component's image in the default colours. It is now compared with its component, and with the same instance in the
  nearest component around it.
- **Cropped image fills.** A fill in crop mode showed the whole image. It now gets a `_crop-` copy of the part FigCraft
  shows, clear where the crop reaches past the image edge.
- **Style runs of a text.** A run of another size, colour, weight or slant became plain characters in the layer's style.
  It is now a rich text tag, and the text component takes the style of the first character. A gradient run takes its
  average colour; a run in another family keeps the component's font.
- **A line layer** imported without an Image and drew nothing. It is now rendered like a vector path.
- **A prefab holding a Missing Script** can be replaced again: its dead components go before the ids are matched.

### Changed
- **`figcraft_bridge_regress.py`:** frames `Reg-DeepOverride`, `Reg-ModeRecolour`, `Reg-CropPast`, `Reg-TextRuns` and a
  repeat import check (object ids), in `figcraft_regress_parity.py`. `--display-style` sets the display font weight.

## [0.1.53] - 2026-12-22
### Fixed
- **Skin: repeated cells of a template are not decor.** A grid drawn in FigCraft as N cells (instances of one or two
  masters) whose tags all name ONE game cell the game clones at run time: the first cell took the game nodes, every
  other cell was copied whole as decor (`fc_Slot-Bag3` …) over the clones. A branch with a layer that names a game node
  owned by a layer outside it (not its ancestor) is now a repeat: it adds no decor, only the game children its own
  layers lead to (report `counts.repeats`, one `layout` line per node). Its rect still measures the layout group: a
  cell tagged onto the game's template gives `FitGrid` / `FitLine` every repeat (cell size, spacing, column count).
  A hidden layer that loses its node to a shown one is a repeat too (no inactive copy).
- **Skin: `skin: rect` on a node the skin made.** `rect` keeps the game's look, but a node the prefab lacked has none:
  an art instance tagged `skin: rect` onto a missing node (`…/gear_doll/lord`) got an empty RectTransform. A node made
  this run or an earlier one (`FigCraftNodeId.created`) takes the layer's art (Image, decor) like any other node.
- **`figcraft_skin.py` on a Windows console:** the report's `→` stopped the script with `UnicodeEncodeError` (cp1252)
  without `PYTHONUTF8`; stdout / stderr are UTF-8 now.

### Changed
- **`figcraft_bridge_regress.py`:** frame `Reg-SkinGrid` (a game grid of one template cell, two masters, cells tagged
  and untagged, plus an art node the game lacks) skinned twice; check `skin Reg-SkinGrid`.
- **`figcraft_bridge_regress.py --body-style`:** the body font's weight was fixed at `SemiBold`; a project whose body
  family ships other weights (only Medium / Bold) got fallback glyphs in FigCraft and a false text mismatch. The flag
  sets the weight of every body text in the fixture and of the width probe, and is part of the fixture key.

## [0.1.52] - 2026-12-18
### Fixed
- **Skin: layer ids are `long`.** figcraft-cli 0.21 numbers a layer `page << 32 | n`; the skin job, its maps and
  `FigCraftNodeId` held ids as `int`, so ids of layers on different pages were cut to the same number: a frame mixing
  layers of several pages failed with `KeyNotFoundException` or hung the Editor. `FigCraftNodeId.frame` / `id` are now
  `long`; `FigCraftNodeId.Current` reads marks written before 0.21 (`page × 10⁷ + n`) in today's numbering, so a skin
  still finds their nodes by id.
- **Skin: decor owned by another frame stays.** When two frames skin the same prefab (a second state, a sibling page),
  a run dropped old decor under nodes it does not map or keeps, wiping the other frame's skin. Only decor under a node
  this run maps is dropped now.
- **`figcraft_bridge_regress.py` on Windows:** the open-Editor check called `lsof`; it now tries to open
  `Temp/UnityLockfile`, which a running Editor holds without sharing. It also finds `TMP Settings.asset` in a
  package's Resources (a project that takes TMP Essential Resources from a package was refused).

## [0.1.51] - 2026-12-17
### Fixed
- **figcraft-cli 0.21 files: layers inside an instance are mirrors.** 0.21 saves them (in `document.json` and in `convert`
  output) as `mirror: true` + `source` + only their own values, with no `type` or `name`; `figcraft_import.py` stopped
  at once with `KeyError: 'type'` and the C# readers of `document.json` (text `align_v`, kern, case, runs) skipped every
  text inside an instance. One rule on both sides fills a mirror in from its source chain as FigCraft itself reads it
  (`inspect_document` / `get_node` give the same values): own values win, plugin data merges key by key, a mirror whose
  `kind.type` is `instance` becomes an instance of `kind.component`, a mirror with its own characters keeps none of the
  master's runs. Python: `figcraft_import.resolve_mirrors` (used by `load_doc`, so import, skin and bindtags; kitlib
  reads with `plugin_data=False`, its own tags only). C#: `FigCraftMirrors.Resolve` on the archive document. Files
  from older figcraft-cli have no mirrors and read as before. Test `MirrorLayersReadAsWholeLayers`.
- **Windows: every read of a `.figcraft` file failed with "Null object cannot be converted to a value type".** Mono
  writes a UTF-8 BOM into the CLI's stdin as it opens, figcraft-cli answers the first line with a parse error whose
  `id` is null, and `FigCraftCli.Request` read that id as an int. The CLI now starts with a BOM-free stdin, and an error
  with a null id is reported at once instead of throwing on its id or waiting for the timeout.
- **Windows: `figcraft_import.py` crashed printing Unity log lines** that hold characters outside the console code page
  (`UnicodeEncodeError: 'charmap'`); stdout and stderr now replace them.

## [0.1.50] - 2026-12-03
### Added
- **`Tools~/figcraft_bridge_regress.py`: the bridge regression suite, moved in from a game project and made neutral**
  (README § Regression suite before a version raise). It builds a 25-frame fixture with figcraft-cli into
  `Library/BridgeRegress/fixture/` (no .figcraft ships with the package; fonts and panel art are flags, the near-wrap
  box is measured from the installed body font), imports it with the bridge version under test through that version's
  own `figcraft_import.py`, skins two frames with its `figcraft_skin.py`, runs the visual check plus the prefab checks
  (hidden twins, library hidden layer, slot shape, skin ignore, skin line, resized pill, zero line, text opacity, font
  assets left untouched) and compares against a baseline run. Unity flags pass through (`--build-target`, `--unity`,
  `--settings`, `--restore`, `--clean`).

## [0.1.49] - 2026-12-03
### Added
- **The agent loop tools a game built around the bridge needs, moved in from a game project and made neutral** (paths,
  sizes and floors are flags; README § Agent loop tools):
  - `FigCraftBridge.Editor.Capture.UiCapture`: a UGUI tree to JSON (rects, sprites + 9-slice, texts with glyph ink box,
    effects, alpha, prefab chains); prefabs headless (`FCB_CAPTURE_JOB`) or the live tree in play mode (`WalkLive`).
  - `FigCraftBridge.Editor.Capture.UiStateShots`: proof shots of a screen state in play mode at the design size, plus
    Device Simulator devices on request, waiting for the player screen and safe area to match; the Game view size is
    found or added by width × height instead of a per-machine size index.
  - `Tools~/figcraft_text_clearance.py`: text clearance gate over captures (gap to the face, off-centre, outside the
    box, icon overlap).
  - `Tools~/figcraft_kitlib.py` (`add`, `publish`, `update`, `relink`, `restore`): kit library work that puts back the
    skin tags and own text styles FigCraft drops from instance children on a master edit or a library update.
  - `Tools~/figcraft_bindtags.py`: `bind` / `component` tags for a code-wired screen from a dry-run skin's field list.
- **`figcraft_skin.py --git-add`**: stages the untracked sprites, materials and assets the saved game prefabs point to.

## [0.1.48] - 2026-12-03
### Added
- **Skin: a `component` tag that names `HorizontalLayoutGroup` / `VerticalLayoutGroup` sets that group from the layer's own
  auto layout on every skin** (direction, gap, padding, main / cross alignment, reverse order; children's size controlled,
  no force expand), and a child frame that hugs on an axis with such a group takes that size from the group (LayoutElement
  −1) instead of FigCraft's skin-time size. A cost line (icon + value box) skinned from fixed boxes kept a left-aligned
  value in an 80 px box, so its ink sat 19–24 px left of the button face centre for every price; tagged `component:
  HorizontalLayoutGroup` on the row and the hugging value box, it now centres on what the game writes (10, 75, 1.2K…).
  Layers without such a tag skin as before. The skin job carries each auto layout frame's `line`, `gap`, `mainAlign`,
  `crossAlign`, `reverseZ`. Test `ComponentTagLineCentresIconAndHuggingValue`.

## [0.1.47] - 2026-12-03
### Fixed
- **Skin: a line layout group a ContentSizeFitter sizes to its preferred size takes FigCraft's padding on that axis.**
  The padding fit only moved the cells onto their FigCraft place (on a centred line by the same amount left and right),
  so a pill that hugs a game text kept the game's old margin whatever FigCraft drew: a reward tag `×1` drawn with
  16 px each side kept 10 px and its text sat 11 px from the pill's edge. When the FigCraft auto layout frame hugs on
  that axis too, its padding is now copied as is (not when the line also lays out a game child no layer names); a frame
  of fixed size keeps the old fit, since its content sits centred in spare room. The skin job carries each auto layout
  frame's `padding` and `hugFrameW` / `hugFrameH`.
  Regression frame `Reg-SkinLine`: pill drawn 18 / 18 on a game pill of 12 / 12 → 0.1.46 kept 12 / 12; now 18 / 18.

## [0.1.46] - 2026-12-03
### Fixed
- **Skin: the run-centre padding fit of 0.1.45 applies to the main axis of a centred line only.** 0.1.45 matched the
  cells' centre on every centred axis and the aligned edge of all the cells on start / end axes, so a row whose game
  cells are taller than FigCraft's (a money bar in a button) got a new vertical shift (padding top / bottom 10 / −10).
  Cross axes and start / end alignment keep the first cell's edge again, as up to 0.1.44.

## [0.1.45] - 2026-12-03
### Fixed
- **A shape drawn while the screen pass batches imports keeps its sprite.** The screen pass places instances inside
  `AssetDatabase.StartAssetEditing`, where an import is only queued: a shape sprite drawn there for the first time (an
  instance layer resized off its master, such as a 40 px rounded pill made 44 px tall) loaded as null, and the layer
  imported as a flat, square Image with no sprite. `FrameShapeSprite` and the clip mask sprite now import a new file with
  the batch closed (`AssetEditingBatch.Now`). Regression frame `Reg-ResizedPill`: 0.1.44 sprite override → none; now the
  pill's own shape.
- **Skin: a line layout group that also lays out a game child no FigCraft layer names keeps its padding** and warns.
  That child (a game text written at run time) takes its run-time size in the line, so the cells' skin-time place said
  nothing about the padding: an icon + text row got padding −158 / +158 and sat 158 px left once the text was written.
- **Skin: a text that hugs its characters in FigCraft keeps the game text's width** in a layout group (LayoutElement
  min / preferred width −1, not FigCraft's width), so a pill or row hugs what the game writes. `figcraft_skin.py` sends
  `hugW` per text layer (auto width, or hug in an auto layout).
- **Skin: padding fit on a centred axis matches the cells' centre**, on a start / end axis the aligned edge of all the
  cells (not the first cell's left edge), so a hugging text cell narrower or wider than FigCraft's sample stays centred.
  Regression frame `Reg-SkinLine` (row icon + untagged game text, pill with a hugging text): 0.1.44 padding 12 / −12 and
  text width 45 → padding 0 / 0 + warning, width −1.

## [0.1.44] - 2026-12-02
### Fixed
- **A shape added into an instance's slot is rendered.** Inside an instance the import renders only the sublayers its
  component draws and the instance restyles; a layer the instance adds into a slot (a stroke-only rim placed in a
  popup template's Content slot) has no component-side id, so `NeedsOwnRender` found no counterpart and returned "not
  restyled": no render, and the layer imported as a flat Image with no sprite and alpha 0 (a red "not enough" rim on a
  button vanished on re-skin). Such a layer (not an instance itself) now always gets its own render; an instance in a
  slot still draws with its component's render. Regression frame `Reg-SlotShape` (shown + hidden rim in a slot): 0.1.43
  no sprite → sprite on both.

## [0.1.43] - 2026-12-02
### Fixed
- **The visual check leaves out "[ignore]" layers, as the import does.** The importer drops every layer named with
  "[ignore]" with its subtree, but the FigCraft reference of the visual check was rendered with them shown: a state drawn
  over a skin source's template rows in a "Rows [ignore]" frame scored its list well 0.50 although the import was right.
  `FigCraftSource.RenderLayer` (the visual check's reference) and `RenderReference` now hide every "[ignore]" layer
  under the layer in one step (`node.find`), export and undo it. Regression frame `Reg-VcIgnore`: 0.723 → pass.

## [0.1.42] - 2026-12-02
### Fixed
- **A fixed width text breaks where FigCraft breaks it.** A text box one line tall was kept on one line unless TMP set
  the characters more than 15 % wider than the box, a margin for TMP's slightly wider advances. FigCraft breaks the text
  as soon as its one-line width passes the box, so a text 7 % too wide (a perk row's 666 px line in a 620 px box) showed
  two lines in FigCraft and one overflowing line in Unity. The file source now asks FigCraft for that width
  (`TextLineWidths`: each candidate set to auto width in one step, its width read, the step undone) and stores it on the
  node as `figcraftLineWidth`, cached with the document for offline imports; the wrap follows it, and the TMP margin
  stays only for a text FigCraft could not measure (a read-only library layer). Test `FigCraftLayoutMatchTests`.
- **An instance resized with scale-constraint children gets a render at its own size.** An instance placed on its own
  (not inside another instance) always took its component's render, stretched. For a vector icon resized 160 → 240 the
  strokes came out 1.5 times thicker and blurred, where FigCraft scales the geometry and keeps the stroke widths. Such an
  instance, and a box inside an instance whose children scale with it, now gets its own render; a box whose children are
  pinned or stretched still uses the sliced component render. Test `FigCraftLayoutMatchTests`.

## [0.1.41] - 2026-12-02
### Fixed
- **A text without a stroke or shadow keeps its layer opacity and visibility.** The text branch of
  `FigmaNodeManager.ApplyUnityComponentPropertiesForNode` returned as soon as the text had no stroke or drop shadow,
  before the shared code that adds the CanvasGroup for a layer opacity below 1 and sets the GameObject active from the
  layer's visibility. Such a text came out fully opaque (a claimed mission row at opacity 0.45 had its labels at 100 %)
  and a hidden text stayed active. The branch now only picks the effect material when there is an effect and falls
  through. Test `TextOpacityTests`.
- **A translucent group of several colours matches FigCraft in a Linear project.** The linear-alpha pass gave a group
  (a CanvasGroup below 1) one alpha for all its graphics. In linear light each colour needs its own alpha to land on
  FigCraft's sRGB blend, so a group of a dark fill under a gold rim at opacity 0.45 came out with the fill far darker
  than FigCraft (#0E0803 drawn as #070302). A group of two to eight opaque graphics now has each graphic fitted on the
  pixels it draws on top, against the group drawn at 1 and blended at the design opacity; the group keeps the largest
  alpha and each graphic's colour alpha takes the rest. Unity applies a group alpha to each graphic on its own, so the
  result draws the same at run time and a script that fades the group still fades all of it.

## [0.1.40] - 2026-12-02
### Fixed
- **FrameFit keeps a page inside its safe area.** On a layer that also holds a safe area component (`SafeArea`, which
  sets the layer's anchors to the device safe area), FrameFit wrote the anchors back to the full parent (0..1, or its
  centre when it shrank the page), so on a notch phone the page header sat under the notch. FrameFit now leaves the
  anchors to that component and fits the page inside the box they span: full size there when the box is tall enough,
  else scaled by box height / design height in its middle. Layers without such a component work as before. No
  re-skin is needed: the runtime component finds the safe area component itself.

## [0.1.39] - 2026-12-02
### Fixed
- **A SCALE constraint keeps the box it was placed with.** The anchors of a layer with a SCALE constraint were set from
  its layout box, while a server render is placed at its render bounds. A line 0 high with a 5 px stroke (a phone
  glyph's speaker slot) got a rect 0 high and drew nothing, and every scaled render lost its outside strokes and
  shadows on the scaled axis. The anchors now span the box placed: the render bounds for a render, the layout box
  otherwise (unchanged there).

## [0.1.38] - 2026-12-02
### Fixed
- **The skin skips "[ignore]" layers as the importer does.** The importer drops every layer whose name contains
  "[ignore]" (any case) with its subtree, but `Tools~/figcraft_skin.py` still put them in the skin job: a tagged layer
  there was not found in the imported prefab (unresolved, so the skin refused to save the game prefab), and an untagged
  one was looked for as decor. The job now leaves them out with their subtree, before duplicate names are numbered, so
  the `nth` of the siblings matches the importer's.

## [0.1.37] - 2026-12-02
### Fixed
- **An instance whose layers differ from this file's copy of its main is built from its own layers.** A file keeps a
  read-only copy of each library main its instances use; when the library main changed and the copy here did not (a
  popup master copied in later carries a close button made from the newer main), the instance's layers no longer match
  the main's. The importer paired them by place with layers the instance does not have: a diamond close button drew only
  its shadow (its Outline sprite landed on the old main's Cross, the rest had no art; visual check 0.574–0.581). Such an
  instance (layer count or a layer type differs from its main) is now built as a frame of its own layers, as FigCraft
  draws it; inside another instance it pairs with the main-side copy built the same way. The import warns with each
  instance and its main, so the library copy can be updated. Test `StaleMainInstanceTests`.

## [0.1.36] - 2026-12-01
### Fixed
- **An instance resized from a fully round master draws its own corners.** A layer whose corner radius is half its
  short side (a 128 disc with r 64, a 42 high pill with r 21) renders with no stretch zone on that axis, so an instance
  that resized it took the master's render stretched: a 240 instance keeping r 64 showed a disc instead of a rounded
  square, a pill made taller showed oval ends. Corners are now compared clamped to half the short side, and a fully round
  corner whose short side changed counts as drawn differently, so the instance layer gets its own render (ported from
  com.ezg.figma-bridge `CornersRenderDifferently`). Test `InstanceCornerRenderTests`.

## [0.1.35] - 2026-12-01
### Added
- **Warning when Unity draws characters in another family than FigCraft.** A game title font with no digits draws
  them through a fallback of another family (a body font), while FigCraft draws the layer's own digits unless a style
  run names another family: the glyphs differ, so the text is wider or narrower and shifts 2–3 px in its box (small
  chips and pills failed the visual check at SSIM 0.62 with no hint why). The import now reads each text's style runs
  from the archive (`figcraftRuns` on the REST node; one font per text is still drawn) and warns once per FigCraft /
  Unity family pair with the characters and up to 6 layers: TMP's drawing family (the mapped asset, else the first
  fallback that has the character) against the run over the character, else the layer's family. A family extended
  from another ("Cinzel Viet" / "Cinzel") counts as the same; white space and characters no asset has are skipped.
  Fix in the design file (a run of the fallback's family at the size the game draws it) or in the font asset.

## [0.1.34] - 2026-12-01
### Fixed
- **A gap changed in FigCraft reaches a game layout group.** Skinned cells under a game `GridLayoutGroup` or
  `Horizontal` / `VerticalLayoutGroup` only got a `LayoutElement` of their size, so the group kept the game's spacing
  and a new gap between FigCraft cells never reached the game (a result grid's row step had to be set by hand). The
  skin now reads the group's values off the FigCraft cells: grid cell size, spacing, start corner, start axis and the
  fixed column / row count (when FigCraft shows more than one row / column); line spacing between neighbouring cells
  (kept when child force expand spreads them); and padding on the side the group aligns to, so the first cell lands
  on its FigCraft place. A line group that does not control its children's size now also gets the cell rect at the
  FigCraft size (it never read the `LayoutElement`). Cells of a layer hidden in FigCraft (a state the frame does not
  show) are not read. Only groups with a skinned cell change; each change is a `layout` line of the report, and
  cells still off FigCraft after it are a warning. Tests `GridTakesCellSizeGapsAndPaddingFromFigCraftCells`,
  `RowTakesSpacingAndPaddingFromFigCraftCells`.

## [0.1.33] - 2026-12-01
### Fixed
- **A render an older slicer left is sliced again.** The importer marker held only the hash of the PNG, so a render
  downloaded again byte for byte (one the older slicer had not cut down: a 128 disc with a border of 63) matched it and
  kept the old border: after 0.1.32 such a disc still imported Sliced, not Simple at node size. The marker now carries the
  slicer version, which is the render cache format (`figcraft-bridge-sliced:v7:` + MD5); a render with an older marker is
  sliced again. The render cache format goes to 7, so renders cached by 0.1.32 are downloaded and sliced again. One an
  older slicer cut down (offline, with no fresh download) keeps its border and gets the new marker, as its band is gone.

## [0.1.32] - 2026-12-01
### Fixed
- **A round shape stays round at any size.** A circle (a disc, a rim, a halo: corners of 9999 or half the side) had its
  near-flat top read as a band of equal lines, so the slicer cut its middle out and gave it a border of about half its
  side: drawn Sliced at another size it became a rounded square with flat sides. An axis whose corners or strokes meet
  across it now keeps all its pixels and no border (a circle imports Simple at node size); a pill keeps its stretch zone
  along the long side, as server renders now clamp a 9999 radius to half the short side. The render cache format goes to 6,
  so renders sliced by the old rule are made again.

## [0.1.31] - 2026-12-01
### Fixed
- **Skin no longer stacks decor inside a tagged `fc_` node.** Old decor was collected only at its top level, so the decor
  copies under a tagged node named with the prefix (`fc_Tab-On` / `fc_Tab-Off`) were never old decor: each skin added one
  more set (a screen's tabs held 6 copies of Edge / Face / Highlight after 6 runs). The decor children of old decor that
  is, or holds, a target of the run are now checked as old decor too and removed when this run does not reuse them.

## [0.1.30] - 2026-12-01
### Fixed
- **A hidden layer of a main copied in from a library gets its image.** A library main is read-only in the file that
  uses it, so showing its hidden layer for the export (a state the game turns on: a button's NotEnough stroke) failed and
  the layer imported with no sprite, a solid colour block in Unity. When the layer cannot be shown in place, the bridge
  now places a temporary instance of its main, shows the same layer there (an instance override), exports it and undoes
  both changes.

## [0.1.29] - 2026-12-01
### Fixed
- **Skin no longer deletes a tagged node whose name starts with `fc_`.** A layer may name a game node with the decor
  prefix (a tab skin layer the game turns on and off by name, `fc_Tab-On`); the skin listed it as old decor, deleted it
  after this run's decor pass and made it again on the next run, and from 0.1.27 the leftover pass then touched the
  deleted transform and the whole screen failed (`MissingReferenceException` in `DisableLeftovers`). Old decor that is,
  or holds, a target of this run stays; the leftover pass skips destroyed targets.

## [0.1.28] - 2026-12-01
### Fixed
- **A layer hidden in the design gets the same linear-alpha fix as a shown one.** A state layer kept hidden in the frame
  (a tag, a badge or a plate the game turns on at run time) skipped both linear-alpha passes: its texture kept the raw
  sRGB alpha (no `_linalpha` copy) and its colour / CanvasGroup alpha stayed at the design value, so when the game showed
  it, it drew brighter and more opaque than its shown sibling (a translucent rounded plate at 0.6: alpha 153 against 97;
  a tag group at 0.85: 0.85 against 0.723). Both passes now measure a hidden layer shown, with the shown siblings it
  stands in for (half or more of its box) hidden for the draw, then restore the frame.

## [0.1.27] - 2026-12-01
### Fixed
- **Skin keeps Preserve Aspect of game images a sample layer stands for.** A layer with no image (a placeholder for art the
  game sets at run time: a hero figure, an icon) imports with Preserve Aspect off, and the skin copied that onto the game's
  Image, so the art was stretched to the layer's rect. The skin now copies Preserve Aspect only from a layer that has an
  image (on for a Fit fill, off for Fill / Crop); otherwise the game node keeps its own.

## [0.1.26] - 2026-12-01
### Fixed
- **Skin keeps decor object ids.** A second skin of a prefab removed every `fc_` decor and copied it in again, so each run
  gave the decor new object ids (a large prefab diff for no change) and a Prefab Variant's overrides on its base's decor
  lost their target when the base was skinned again. The earlier decor is now written in place by name (rect, active,
  component values, children); only decor no layer takes any more is removed.

## [0.1.25] - 2026-12-01
### Added
- **Instance slot content is imported.** Layers an instance holds of its own (content put in a slot of the master, an id
  with no instance path) had no object in the component prefab and were dropped with a log line. They are now built as on
  a page under the instance's slot frame, in FigCraft's layer order, and the instances inside them are placed at once.
- **Skin `active: design`.** A tagged layer whose plugin data has `active: design` sets its game node on or off from the
  layer's visibility (a template part a screen turns off: a popup's close button, second button, well). Other hidden
  tagged layers still leave the on / off state to the game.

### Fixed
- **Skin keeps a Prefab Variant linked and clean.** Decor a base prefab already holds under a node (a variant skinned from
  an instance of its base's design) is updated in place as overrides (rect, active, component values, children by name)
  instead of a second copy stacked on the inherited one, which an earlier run could not remove. Only an added copy moves
  in the child order.
- **Skin orders the tagged children of a `skin: rect` node** in FigCraft's layer order (a slot well behind a list); such
  a node still takes no decor.

## [0.1.24] - 2026-12-01
### Fixed
- **Hidden layers keep their art.** A layer hidden in FigCraft (a Glow inside a component master that instances or game
  code turn on) got no render: the render queue skipped hidden layers, and FigCraft's `export` draws a hidden layer as
  a blank image. It imported as an `Image` without a sprite, so turning it on showed a flat colour block. Hidden layers
  below a page's top level are now queued like shown ones, exported shown (`visible` set for the export and undone
  after) and built inactive; an instance sublayer that stays hidden but is restyled (a gradient that differs only in
  alpha) gets its own render, and a render root is compared and tinted by its look, not its own visibility.

## [0.1.23] - 2026-11-30
### Fixed
- **Layers inside a turned instance or frame keep their own box.** A server-rendered layer under a turned ancestor
  (a diamond close button: a 120 px Btn-Raised face turned 45°) was placed from absolute boxes, which are the turned
  outline (170 px), so every stretched child came out 50 px too large or too small and off centre. Such a layer is
  now placed in its parent's own space: its size plus its own stroke / shadow / blur outsets, at its relative
  position; the parent's turn turns it in Unity (`NodeRenderBounds.Outsets`).

## [0.1.22] - 2026-11-30
### Changed
- **The import no longer writes kerning pairs into the project's font assets.** 0.1.12 filled an empty pair table from
  the font file whenever a document held a kerned text, which re-spaced every game text drawn with that asset and
  dirtied the asset on each import (100k+ lines of diff). Pairs are now loaded only into the assets the bridge
  downloads itself (`<family>_<weight>_SDF.asset` beside its `.ttf` in the fonts folder). A kerned text on a project
  asset without pairs keeps the warning: turn kern off on the FigCraft text style, or bake the pairs into the asset.

### Fixed
- **Skin: lists open at their top.** A ScrollRect content, or a node with a vertical ContentSizeFitter, anchored to
  its top or bottom edge gets the pivot of that edge (y 1 / 0, position 0). The import's centre pivot opened lists
  scrolled to their middle and pushed the first card up.

## [0.1.21] - 2026-11-30
### Added
- **Skin `--list-fields`** (job `listFields`): the report gains `layerMap` (each layer id and the game node it landed on)
  and `fieldRefs` (every object-reference field of the game's own components that points into the prefab, read before
  the skin: owner, type, field, index, target, target type). A project script turns them into `bind` / `component`
  tags for screens a C# builder wired, so their layers carry the wiring from then on.

## [0.1.20] - 2026-11-30
### Added
- **One Unity pass: `FigCraftBridge.Editor.Batch.FigCraftPipeline`.** A request (imports of any number of FigCraft
  files, a skin job, a static `after` method such as a capture) runs in one Unity session: batch entry
  `FigCraftPipeline.Batch` (`FCB_REQUEST`), or the Editor open on the project, which picks
  `Library/FigCraftBridge/requests/<id>.request.json` when idle and writes `<id>.result.json`.
  `FigCraftBatch.Start(options, done)` starts an import with a callback.
- `Tools~/figcraft_import.py` and `figcraft_skin.py` use it: with the project open in an Editor they run there (no
  second Unity, no "close the Editor"); else one batch Unity does import + skin (before: two). `--file` is
  repeatable (several cluster files in one pass; import hashes are kept per file), `--batch` forces a batch Unity,
  `figcraft_skin.py` takes `--offline`, `--no-check` and `--after Namespace.Type.Method`.
### Fixed
- A made node whose tag has several segments (`Content/Label` under a made row) makes the missing segments too.
- The skin no longer turns off TMP's own `TMP_SubMeshUI` objects (fallback-font glyphs) as graphics the design lacks.

## [0.1.19] - 2026-11-30
### Fixed
- **figcraft-cli 0.19.** Its headless `mcp` exits unless it gets `--automation-read-root` and `--automation-write-root`
  (and may route calls to the open app without `--headless`): every read failed with "figcraft-cli exited". A CLI
  whose `mcp --help` lists them now starts `mcp --headless` with the project folder as write root and the file's
  folder (or the project) as read root; an older CLI still starts plain `mcp`.
- **Library instances.** A file that uses a FigCraft library keeps read-only copies of the masters on a hidden page
  (`Library components`) that `inspect_document` does not list: its instances had no main component and imported
  empty. Pages the saved archive holds but the listing leaves out are now read too (`get_node`), so library masters
  import as components like those of the `Components` page.

## [0.1.18] - 2026-11-30
### Added
- **Skin makes missing nodes.** A layer whose `unity` tag names a game node the prefab lacks makes it (a RectTransform
  under the node the rest of the tag names), in FigCraft's child order; a text layer's node gets a TextMeshProUGUI.
  `--no-create` / job `create = false` keeps the old unresolved failure. Report: `created`.
- **`component` tag.** Components the game node must have (`Button`, `ScrollRect`, a full type name), added when
  missing; a made or tagged Selectable targets its own Graphic or a clear touch area.
- **`bind` tag.** Fills controller fields from the design: `field`, `field[i]`, `field[]`, `Type.field` (Unity
  `m_Field` too), through `SerializedObject`. A missing field, a wrong type or a double bind fails the screen
  (`bindErrors`, nothing saved). `[FigBind]` fields left empty are listed (`unbound`); report `bindings`.
- **Stable layer ids.** `FigCraftBridge.Runtime.UI.FigCraftNodeId` (frame id, layer id) on every skinned node; the next
  skin matches by id before the `unity` tag, so renaming, moving or re-tagging a layer keeps its node.
- **Prune.** Marked nodes no layer takes are listed (`orphans`); `--prune off|delete` (job `prune`) turns off or
  deletes those whose layer is gone. Unmarked, kept and still-used nodes are never touched.
- EditMode tests (`Tests/Editor`, add the package to `testables`): made node, single and array binds, re-tag by id,
  prune, bind errors.

## [0.1.17] - 2026-11-30
### Fixed
- **Every layer under a layout-driven layer.** 0.1.16 kept only the direct children of a layout-driven layer (a list row)
  at their FigCraft offset; their own children and the decor copied into them (button faces, labels, an icon in a ring)
  still took the row's skin-time drift (121 px below the button they belong to). Every placed layer and every decor
  copy under a layout-driven ancestor now keeps its FigCraft offset from that ancestor's top-left, and the final rect
  check skips them all.

## [0.1.16] - 2026-11-30
### Fixed
- **Children of a layout-driven layer.** A layer whose parent a game layout group places (a list row) was placed at its
  FigCraft world position, measured against the parent's skin-time position. That position is not the run-time one
  when the list content has a centre pivot and a fitter sizes it from rows FigCraft does not draw (one extra row: every
  row's children 121 px below the row at run time). Such a child now keeps its offset from the parent's top-left
  corner, and the final rect check skips it.
- **Dashed strokes.** A stroke's dash pattern (FigCraft `dashes`) was dropped, and the 9-slice stretched one dash into a
  solid line (an empty-slot frame drawn dashed in FigCraft came in solid). The pattern now reaches the node
  (`strokeDashes`), the shape sprite draws dashes and gaps along the stroke's centre line, and a dashed shape is kept
  at its size, not sliced.

## [0.1.15] - 2026-11-29
### Added
- **Project-wide gamma vertex colour audit**: `Tools~/figcraft_gamma.py` / batch entry
  `FigCraftBridge.Editor.Gamma.GammaAudit.Run` / `GammaAudit.Audit` in an open Editor. Lists canvases in prefabs and
  scenes with `vertexColorAlwaysGammaSpace` off (`--fix` turns it on and saves; a canvas in a nested prefab instance
  is fixed in its own prefab unless the instance overrides the flag), scripts that make a canvas at run time without
  setting it, and UI shaders that ignore `_UIVertexColorAlwaysGammaSpace`, with their materials and users
  (one project: 571 prefabs, 18 scenes, 160 canvases in 20 s).
### Fixed
- A shader that reads `_UIVertexColorAlwaysGammaSpace` in a file it includes (a TMP `.cginc`) no longer counts as
  ignoring the flag.

## [0.1.14] - 2026-11-29
### Fixed
- **SCALE constraint.** A layer with a SCALE constraint was anchored like LEFT_RIGHT / TOP_BOTTOM (fixed margins), so it
  drifted once its parent grew at run time (a 200 × 100 bar at 100, 50 in a 400 × 200 card: card at 800 × 300 gave
  600 × 200, FigCraft 400 × 150). Its anchors now sit at its edges' fractions of the parent, with no offsets. A turned
  layer keeps the margins.

## [0.1.13] - 2026-11-29
### Fixed
- **Clip content inside a turned frame.** A `RectMask2D` clips to an axis-aligned box in canvas space, so a clipping
  frame turned by other than a multiple of 90° (itself or an ancestor) cut its children along the wrong edges (a child
  square inside a frame at -20° came out a sliver: visual check 0.948 → 0.992). Such a frame gets the stencil `Mask`
  with a square mask sprite instead.
- **Skin target, turned layers.** The world rect of a turned layer was read from two corners and solved as if the
  layer were not turned, so a turned layer landed off its place and size (three layers at 45° / -60°: 157.7 px off →
  0.0 px). The game node now takes the layer's pivot point and size in world units after its rotation is set; the box
  used for anchoring and the rect check is the box around all four corners. Unturned layers land where they did
  (six skinned screens: every node rect the same).

## [0.1.12] - 2026-11-29
### Fixed
- **Kerning.** FigCraft kerns a text unless its kern feature is off; TMP kerns only by the pair records stored in the
  font asset, and a static asset (or a dynamic one filled with font features off) has none, so kerned text was set
  wider in Unity (EB Garamond 80 "AVAV WAVE TAVERN": FigCraft 763 px, Unity 833 px). When a kerned text uses an asset
  (or a fallback of it) with an empty pair table, the importer now reads the GPOS pairs of its font file (the source
  font, else the file the asset's source GUID names) for the glyphs the asset holds: 763 px in both, Cinzel 696 / 697.
  The warning stays for an asset whose font file cannot be found or has no GPOS pairs.
- A text with kern off in FigCraft has TMP's `kern` feature off; skin target copies the text's font features onto
  the game text.

## [0.1.11] - 2026-11-29
### Fixed
- **Long text in a fixed width box shorter than two lines.** FigCraft breaks a fixed width text at word boundaries
  once it is wider than its box, whatever the box height (the lines overflow below); the importer set every box under
  two lines NoWrap, so a long name ran out of its box on one line (a 1000 × 210 box at size 84: visual check
  0.842 → 0.977 on that block). A box under two lines now wraps when its text has a break point and TMP sets it more
  than 1.15 × the box width; a shorter overflow stays on one line (TMP advances differ from FigCraft's by a few %).

## [0.1.10] - 2026-11-29
### Added
- **Skin target mode**: put an imported screen onto an existing game prefab (built by code or by hand) instead of
  replacing it. The frame's plugin data `unity` names the game prefab, a layer's `unity` the game node (path from the
  prefab root, or relative to the nearest tagged ancestor), `unityKeep` the game nodes left alone, `skin = rect` a
  rect-only layer. Rects (layout-group children get a `LayoutElement`, an `AspectRatioFitter` is turned off), images
  (a `Filled` game image keeps how it fills), masks, canvas group alpha and text styles (a legacy `Text` gets the
  project TTF of the design family) go onto the game nodes; untagged layers become `fc_` decor in FigCraft's order
  (removed and remade on the next run); game graphics without a layer are turned off or kept as clear touch areas;
  assets taken from the import folder are copied to a tracked art folder by content hash, and a file of the same
  bytes and import settings already there is reused. A text sample typed in capitals keeps upper case on the game's
  strings. A visible layer wins over a hidden one naming the same game node; two unrelated visible layers naming one
  node are reported. A screen with unresolved tags is not saved and copies no asset. `Tools~/figcraft_skin.py` (imports first,
  builds the job from `figcraft-cli convert`, runs the batch entry `FigCraftBridge.Editor.Skin.FigCraftSkin.Run` with
  `FCB_SKIN_JOB`, prints a report per screen, exit 0 / 1 / 2); `FigCraftSkin.SkinJson` in an open Editor.
- **Screen anchors by position** (skin target): on a frame of the design size, a layer left on the default top-left
  constraint inside a parent that spans the frame stretches when it spans it too, else is centred horizontally and
  anchored to the bottom (bottom pivot) or top by the half its centre is in. A constraint set in FigCraft wins.
- **`FigCraftBridge.Runtime.UI.FrameFit`**: added to the highest layer holding such blocks; scales the page evenly
  when the safe area is shorter than the design height (notch phones), so top and bottom blocks never overlap.
- README: skin target section; install snippet names the current version.

## [0.1.9] - 2026-11-29
### Added
- **`FontAliases`** in the settings asset: design family (and weight, 0 = every weight) → TMP font asset, checked
  before the project search by family name. For a family extended for one language (e.g. `Cinzel Viet`, Cinzel
  plus Vietnamese) whose glyphs the game draws through the base family's asset and its fallback list: the design
  file names the full family, so FigCraft renders every glyph, and Unity keeps the game's asset.
### Fixed
- **Text case of texts inside instances.** `inspect_document` leaves out `textCase` on a text inside an instance whose
  text style sets the case, so an upper-case button label imported in its sample case ("Về Chốn Trú" where FigCraft
  draws "VỀ CHỐN TRÚ"). The case now comes from the archive's `document.json` (`style.case`) for every text layer
  without one, as `align_v` and kern already do.
- **Characters a fallback font draws are no longer reported as errors** (ported from figma-bridge): only characters
  that no fallback covers either (font asset fallback list, TMP Settings fallbacks, default font) are listed, as a
  warning.

## [0.1.8] - 2026-11-29
### Added
- **Headless import for agents and CI.** `FigCraftBridge.Editor.Batch.FigCraftBatch.Import` is a batch entry
  (`-batchmode -executeMethod`) driven by `FCB_FILE`, `FCB_SCREENS`, `FCB_ROOT`, `FCB_OFFLINE`, `FCB_CHECK` and
  `FCB_REPORT`: it reads the file, imports the named screens, runs the visual check on each, writes a JSON report
  (per screen: prefab, pass, lowest score, failing containers, crop folder; read, import and check seconds) and
  exits 0 / 1 / 2. `FigCraftBatch.RunAsync` does the same in an open Editor and returns the report.
- **Import only the screens that changed.** `Tools~/figcraft_import.py` hashes each screen frame outside Unity
  with `figcraft-cli convert` (layer subtree without the canvas position, components used transitively, styles,
  variables, image hashes, salted with the bridge version), opens Unity only for the changed screens and records
  the hashes of the screens that passed; nothing changed costs ~0.2 s and no Unity start. Time limit, silent-log
  hang detection, files Unity rewrites put back from git (`--restore`), timing table, `--json` result.
### Fixed
- **A batch run no longer rewrites the settings asset.** The importer saves the asset when it refreshes its page,
  screen and component lists; the batch entry puts the file back byte for byte and reloads it at the end, so
  overrides for one run never reach git.
- README: the install snippet named 0.1.0; the headless route is documented.

## [0.1.7] - 2026-11-28
Import of 39 screens of a Linear project against 0.1.6: 113.0 s → 34.1 s (45.5 s on the first run, before the
shape cache fills); all 39 pass with the same visual check minimum on every screen. Without the three linear-alpha
passes: 89.0 s → 10.5 s. One screen with 5 components: 6.7 s.
### Changed
- **A frame shape is drawn once.** `FrameShapeSprite` drew and PNG-encoded every rounded, stroked or gradient
  background on every import (up to a screen-size texture per node) only to find the file by its hash. The draw
  inputs are now hashed (fills, stroke, inner shadows, size, radii, package version) and mapped to the sprite in
  `Library/FigCraftBridge/shape-sprites.json`; a known shape loads its sprite (build nodes 41.8 s → 0.4 s).
- **Screen prefabs are saved in batches.** The screens of a page are saved once that page is built, before the next
  page, so a component saved later reimports no screen prefab: the prefabs they replace get
  their `StablePrefabSave` name marks in one `StartAssetEditing` batch, and an import of a selection writes all
  screens unconnected in a second batch (`StablePrefabSave.SaveAsPrefabAssetDeferringNames`). The instance pass,
  which opens every screen anyway, takes the marks off, so the extra `ApplyPrefabInstance` save is gone (mark,
  save and apply 21.7 s → 1.4 s). A whole-file import still saves connected, since page prefabs nest the screens.
- **Screen instance placement and marker removal import once.** Both passes save inside one asset batch; a
  prefab now drops only its own `FigmaNodeObject` markers (a nested instance's belong to its component, which
  drops them itself), so the order of the saves no longer matters (7.3 s → 1.6 s and 10.5 s → 1.0 s).
- **The document is read once.** `SyncDocument(FigmaFile)` builds from the document the caller just read with
  `DownloadCurrentDocument` (to pick screens, say), with the same source, instead of reading the file again.

## [0.1.6] - 2026-11-27
39 screens of a Linear project against 0.1.5: all 39 pass, none lower beyond noise; FieldHud SoulMight row under
the stash plate 0.925 → 0.987, RuneForge-Fuse 0.936 → 0.941. 4 extra copies, 27 Images; import +8 s.
### Fixed
- **A soft texture used over very different backdrops matches each of them.** One curve per texture is fitted
  over all its uses, so a near-opaque dark plate over bright icons (most uses of the same plate sit on dark
  panels) let the icons show through. A new pass after layer compensation measures every use again over the
  backdrop the player sees, with each translucent layer under it already fitted; a use whose own curve stays
  4 alpha levels (RMS, weighted by what it draws) from the shared curve and removes enough error gets a copy
  of its own, `<name>_linalpha_<8 hex>.png` (uses with near curves share one), set on that Image as an override.
  Measured before compensation, the curve of a use followed a backdrop that changed afterwards; weighed by the
  largest gap at any alpha, a band with almost no pixels sent most uses to a copy of their own.

## [0.1.5] - 2026-11-27
39 screens of a Linear project against 0.1.4: all 39 pass the visual check (was 38), none lower beyond noise;
FieldHud 0.757 → 0.911, WingsPanel-Wings 0.948 → 0.976, BossIntro 0.946 → 0.987, Vip 0.977 → 0.988. Import of the
39 screens 171 s → 111 s (linear alpha textures 52 s → 7 s, layer compensation 16 s → 10 s).
### Fixed
- **Very dark colours keep their channels in a Linear project.** A Canvas converts each vertex colour to linear
  and stores it in 8 bits, so #0E0A06 drew as (13, 13, 0) and #14100D as (22, 13, 13). Each screen prefab root
  now holds its own Canvas with `vertexColorAlwaysGammaSpace` (UI/Default and the TextMeshPro shaders convert
  the colour per pixel, exact to the 8-bit value; a nested Canvas keeps its own flag whatever its parent says),
  the TextMeshPro shader channels and a GraphicRaycaster. The import warns about any shader under a screen that
  ignores `_UIVertexColorAlwaysGammaSpace`. The bridge's own canvases (visual check, linear-alpha passes) set
  the flag too. Setting `GammaVertexColors` (on); a Gamma project is untouched.
- **The faint edge of a glow no longer shows a speckled band or a hard box.** Where the alpha curve lowers a
  faint alpha, the copy keeps the texel's alpha and darkens its colour in linear light instead: one alpha level
  near 0 is about 13 sRGB levels of white over black, so a dithered 0 / 1 alpha showed as specks. Copies are
  written again (marker version 3).
- **A flat translucent layer keeps its hue.** White at 0.18 over brown came out neutral grey: one alpha could
  match the brightness, not the colour. A layer of one flat colour (a solid fill, a text, or a frame at
  opacity < 1 holding one fill) now gets its colour scaled per channel in linear light as well, with the alpha
  that the most demanding channel needs.
- **Layer compensation measures each layer alone.** Graphics drawn over the layer are hidden while it is
  measured, as the texture pass already did, so a translucent rim or plate on top no longer counts as the
  layer's backdrop (a white slot over a dark panel was fitted over (105, 96, 91) instead of (22, 7, 0)).
- **Kerning warning only for kerned text.** `inspect_document` carries no OpenType features, so every text read
  as kerned. `features.kern` now comes from the archive's `document.json` (the layer's own, else its text
  style's `paragraph.features`), like the vertical alignment.
- **More uses of a soft texture are measured** (24 per screen, was 3), so a near-opaque plate over bright icons
  (FieldHud stash plate) weighs in its curve.
### Changed
- Faster linear-alpha passes: corrected copies are written with their `.meta` (the bridge file's settings, the
  copy's own GUID kept) and imported once, in one batch, instead of twice each; prefabs are repointed by
  rewriting their sprite references in YAML and imported in one batch, instead of opening and saving each one;
  layer compensation reads back only the layer's box. The report line gives the time split.

## [0.1.4] - 2026-11-27
39 screens of a Linear project against 0.1.3: 38 pass the visual check (was 28), none lower beyond noise;
Gear 0.781 → 0.953, WingsPanel-Wings 0.839 → 0.948, RewardPopup 0.712 → 0.944, RuneForge-Fuse
0.574 → 0.937, Revive 0.831 → 0.988.
### Fixed
- **Soft textures match FigCraft in a Linear colour space project.** A glow, a soft rim or a plate at
  texture alpha 240 (colour alpha 1, the softness in the texture) blended brighter than FigCraft's sRGB
  blend, and a colour alpha could not fix it: each texel needs its own correction. `LinearAlphaTextures`
  measures every soft texture the imported screens draw (drawn hidden, forced opaque, and as an alpha map,
  with every Graphic drawn over it hidden), fits an alpha curve `a → a'` per band of 8 alpha levels by
  least squares in linear light against the sRGB blend (non-decreasing, over every use of the texture on an
  opaque backdrop), bakes it into `<name>_linalpha.png` beside the bridge's file (ordered dither between the
  two nearest alpha levels, so the faint edge of a glow does not band) and points every Image of
  the imported prefabs at the copy. The bridge's own file is never changed, so crops and caches derived from
  it stay as they were. Runs before the per-layer alpha fit, under `CompensateLinearAlpha`; a Gamma project
  is untouched; no runtime cost.
- **A popup's dim counts as a backdrop.** Both linear-alpha passes skipped every pixel whose backdrop was
  not fully opaque, so a layer over a popup's dim (black at 0.86) kept its design alpha. A backdrop with
  alpha 200 or more now counts, its colour taken as drawn over black; a HUD over the game view (alpha 0)
  still keeps its design alpha.
- **Auto line height is the font's own.** FigCraft spaces an Auto line height by the font's line height
  (Cinzel Bold 40: 53.9 px); the import took 1.2 × size (48 px). Auto now leaves `lineHeightPx` 0 and the
  importer reads the line height off the TMP font asset for the line spacing, the half leading, the first
  baseline and the one-line test.
- **A slice grid shorter than its two corners keeps its corners.** Rows and columns of a 9-slice grid were
  ordered by their place on the frame; in a box shorter than both corners (Panel-Clean 1020 × 44, corners
  24) the middle row starts below the bottom row, the bottom edge was read off the middle row and the
  density came out 6× too high, so a 24 px corner shrank to 4 px. They are ordered by where each cell's
  crop sits in the image.
- **Font material presets no longer land in the game's font folder.** An empty `FontMaterialPresetsFolder`
  now means `<Assets Root>/FontMaterials` (was the fonts folder), so an import into another root writes no
  material beside the game's fonts.
### Added
- A warning, once per font, when a FigCraft text is kerned (the default) but the TMP font asset it maps to
  stores no kerning pairs, so Unity sets it wider. `TypeStyle.kern` carries the layer's `features.kern`.

## [0.1.3] - 2026-11-27
### Fixed
- **Translucent layers match FigCraft in a Linear colour space project.** FigCraft blends a layer below
  alpha 1 in sRGB, Unity UI in a Linear project blends it in linear light, so a light layer at low alpha
  over a dark one came out much brighter (a white slot at 0.18 over a dark panel). After each screen
  prefab is saved, `LinearAlphaCompensation` fits the alpha of every translucent Graphic and CanvasGroup
  on the screen itself: the screen is drawn with the layer hidden and at alpha 1, the sRGB blend of the
  two at the design alpha is the target, and the alpha is a least-squares fit in linear light over the
  pixels the layer changes over an opaque backdrop (parents first); a layer over a see-through part of
  the frame, such as a HUD over the game view, keeps its design alpha. Setting `CompensateLinearAlpha`
  (on); a Gamma project is untouched. Component prefabs have no backdrop and keep the design alpha; a
  screen writes the corrected alpha as an override on the instance it holds.
- **Vertical text alignment comes from the archive.** FigCraft's layer JSON leaves out a text box's
  vertical alignment; it is read from `align_v` in the saved archive's `document.json`, so a box centred
  in FigCraft no longer imports top-aligned.
- **A box one line tall does not wrap.** A fixed text box without a line break whose height holds less
  than two lines imports with no wrapping, as FigCraft shows it on one line; TMP's wider advances broke
  words ("PLA / Y").

## [0.1.2] - 2026-11-27
### Fixed
- **9-slice grids keep the art's own corners.** A `slice_ROW_COL` cell shows a crop of the shared image
  (FigCraft paint `crop`), but the crop was dropped when the file was converted, so the border was
  measured as the whole texture spread over the grid: a plate drawn larger than its art came out with
  thick, zoomed-in corners (Frame-Item, Panel-Clean, Btn-Raised bodies). `FigCraftToRest` now writes the
  crop as the paint's `imageTransform`, and the 9-slice pass reads the border in texels and the density
  off the corner cells' crops (`SliceGridCrop`, as in com.ezg.figma-bridge). A resized Btn-Raised
  instance therefore keeps a full body instead of a thin pill.
- **One image backing grids of different sizes.** The texture keeps the reference 100 pixels per unit
  and each sliced Image carries its own density in `pixelsPerUnitMultiplier`; before, the density was
  baked into the texture importer and the grid collapsed last won for every grid that shared the art.

## [0.1.1] - 2026-11-21
### Fixed
- **A frame's stroke draws above its children, as FigCraft draws it.** A node with children gets
  its whole stroke band (inside, center or outside) as the `[Stroke]` child, placed after the
  children, and its own shape sprite keeps only the fills. Before, the stroke was baked into the
  node's sprite under the children, so a child that crossed the frame's edge (a tag, a badge)
  hid the stroke that FigCraft shows on top. A node without children is drawn as before.
- **Per-side stroke weights are drawn.** A frame whose sides carry their own weights
  (`individualStrokeWeights`) was baked with its single `strokeWeight`: a card with 10 px sides
  and a base weight of 4 got a 4 px border. The shape sprite and the `[Stroke]` ring now draw each
  side at its own weight, inside, center or outside.

## [0.1.0] - 2026-11-21
### Added
- **First version, cloned from `com.ezg.figma-bridge` 0.8.19.** Imports a FigCraft file as UGUI
  prefabs with the figma-bridge pipeline (screens, components, variants, 9-slice, tint, fonts,
  post-processors, the visual check), reading FigCraft directly:
  - **File** source: a saved `.figcraft`, headless through `figcraft-cli mcp` (no app needed).
    **App** source: the file in front in the FigCraft app (`--control <port>`), unsaved changes
    included.
  - The document comes from one `inspect_document` call, converted to the importer's REST shape
    (`FigCraftToRest`): instance layers get `I<instance>;<master layer>` ids paired with the
    master by place, auto layout, sizing, constraints, corner radii, per-side strokes, gradients,
    effects and text styles are mapped.
  - Renders come from FigCraft's own `export`, shadows and outside strokes included; image fills
    are read straight from the `.figcraft` archive; the visual check's reference is FigCraft's
    render of the frame.
  - Own namespace (`FigCraftBridge`), assemblies, GUIDs, menu (**Tools > EZG Technical Art >
    FigCraft Bridge**), settings asset and cache paths, so it installs beside figma-bridge.
### Removed
- The Figma REST API (`api.figma.com`), the personal access token, the document URL, the EZG Tools
  hub (`ws://127.0.0.1:39410`) and the HTTP retry logic.
