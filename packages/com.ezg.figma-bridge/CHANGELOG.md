# Changelog

## [0.8.45] - 2026-12-10
### Fixed
- **A layer wider than the frame clipping it was placed off-centre when an instance gave it its own render.**
  Figma cuts a node's `absoluteRenderBounds` at the clipping frames above it, and `ClippedRenderBounds` grows
  the bounds back to the size of the server render from the side that was not cut. Which side was cut was
  guessed: the placement whose centre was nearer the node's own box. A band 1192 wide, rotated, inside a
  backdrop instance on a 1080-wide screen is cut on both sides; the guess kept the screen's left edge and the
  band was imported 45 px right of where Figma draws it (anchored x 509 in the screen, 464.2 in the component,
  whose band is cut on one side only), so its bottom-left corner left the screen behind showing. The cut side
  is now the one lying on the edge of the clip above the node (the intersection of the boxes of the frames
  with `clipsContent` around it) that the node's own box goes past: the render keeps the other side, or is
  centred on the node's box when both were cut (464.6 for that band). Bounds not on a clip edge (cut by a
  "Use as mask" sibling, or a shadow cut where the box itself ends on the clip) keep the older rule, so the
  0.8.28 progress-mask case is unchanged.
- The Figma document had no override there: the instance's band has the component's transform. Only its
  render bounds differ, because the screen clips it and the component set clips the component.

## [0.8.44] - 2026-12-09
### Fixed
- **The drop shadow of a card placed as an instance with other corners than its component left the
  background showing at both bottom corners.** A stroke-only frame filled by its children draws its drop
  shadow as a `[Shadow]` child (`ContentShadow`), cut to the frame's own rounded box. An instance that
  overrides the corner radius (a card with radius 61 over a component with radius 51) or is scaled (radius
  66 → 59.44, offset 8 → 7.21) had its stroke and fills built again from the instance's data, but the
  shadow child kept the component's sprite: a shadow cut at radius 51 under a card with radius 61 leaves a
  crescent between the card and its shadow where the screen behind shows through. Placing an instance now
  draws its content shadows again from the instance-side node (`EffectManager.ApplyInstanceContentShadows`,
  called from `ComponentManager.ApplyFigmaProperties`); an instance whose shadow matches the component's
  gets the same sprite (shapes are named by content hash) and the override is pruned as before.
- `ContentShadow.Apply` no longer reorders a shadow child that is already first, so redrawing it inside a
  prefab instance does not try to move a child of the instance.
- Found by a project-side check that now guards it: draw each node holding a `[Shadow]` child on a clear
  background and measure, at both bottom corners, the clear pixels between the node and its shadow (more
  than 1 px fails). Before this fix 25 of 252 shadows in one project failed with a 6 px gap; after it none.

## [0.8.43] - 2026-12-09
### Fixed
- **0.8.42 broke prefabs it rewrote right after the save that connects the built tree.** Rewriting that
  file inside the asset-editing block made Unity re-sync the scene objects to a prefab whose ids had moved
  under them: a component lost all its children, rows of a screen moved to its root, instances lost their
  source prefab or were unpacked, and node markers and placeholders were left on nested objects (8 of 839
  prefabs after one import; the next import then failed on them). The connecting save is no longer
  rewritten. An existing prefab is first saved without connecting, through `StableSave`, so the file
  already holds the stable ids; the connecting save that follows matches every object by name and keeps
  them. Ids the connecting save still adds are counted and logged once per prefab
  (`StableSave.ConnectedDrift`). EditorPrefs `UnityFigmaBridge.StableSave.Connected` now turns off this
  priming save.
- A rewrite is written only when it changes nothing but ids and document order (`PrefabDocs.SameButIds`);
  anything else is logged as a `[FigmaBridge][StableSave]` error and the file Unity wrote is kept.
- Font material presets are no longer created again on every import. A preset whose shader, keywords and
  properties match the file on disk keeps the file untouched; a changed one is copied into the existing
  material, which keeps its guid (`MaterialPresetFile`). The 4 presets were the only files besides prefabs
  that changed between two imports of the same data.

## [0.8.42] - 2026-12-09
### Fixed
- **Importing the same Figma data again writes the same prefabs, byte for byte, at every step.** Two
  imports of the same 8 screens still differed in 132 of 839 prefabs, and every save in between differed
  too, so 0.8.41 still added about 2 GB to Library/Artifacts per import. Unity draws a random id for every
  object a save creates and keeps only the ids of the objects it matches by name; the import creates a
  node marker on every node, a placeholder for every nested component, the instances that replace them,
  stroke rings after the build, and each of these came back under new ids, with every override another
  prefab holds on them. Each prefab save of the import now goes through `StableSave`: the save and a
  rewrite of the file Unity just wrote, in one asset-editing block, so Unity imports only the rewritten
  file. Component instances take the id their key had before the import, else before the save, else a
  hash of the prefab guid and the key, level by level so an instance placed inside another one follows it
  (`InstanceIdKeeper`; instances of one name no longer trade ids). Every other object new in the save
  takes, by its place in the tree (`ObjectIdKeys`), the id the object there had before the save, else
  before the import, else a hash (`StableObjectIds`): a stroke ring added after the build gets its old id
  back. The file is then written in the order Unity writes (`PrefabDocs`; the end-of-import id rewrite left
  documents in the order of the old ids). Ids Unity kept are not touched. A new prefab is saved as before.
  EditorPrefs `UnityFigmaBridge.StableSave` (all saves) and `UnityFigmaBridge.StableSave.Connected` (the
  saves that connect the built tree, whose scene objects follow the rewritten prefab when Unity imports
  it) turn the rewrite off. The memory line of an import shows how many saves were rewritten.
- **Node markers are removed component by component, inner components first.** The removal went in
  document order, so a prefab cleaned before a component it places kept a removed-component entry and a
  node id override on markers that component no longer had (128 of the 132 prefabs above, about 400
  dead overrides). Prefabs are now cleaned in the order of their nesting, and overrides whose target no
  longer exists are dropped (`PrefabUtility.RemoveUnusedOverrides`); a prefab is saved only when a marker
  or an override went.
- Image downloads, instance sidecars and axis-intent files are written only when their bytes change, so an
  unchanged file keeps its time and is not imported again.

## [0.8.41] - 2026-12-09
### Fixed
- **Importing the same screens again no longer adds about 2 GB to Library/Artifacts each time.** Unity
  keys an artifact by what it imports, and every import of a prefab is also a new import of every prefab
  nesting it. A prefab that places component instances was saved with new random PrefabInstance ids,
  imported, and imported again once `StableInstanceIds` wrote the old ids back at the end of the Sync, and
  every save in between (9-slice collapse, stroke rings, temporary components, behaviours) carried the
  random ids too: none of those artifacts could be met again by the next Sync of the same screens, and
  reopening the Editor did not remove them (12 -> 14 -> 16 GB for two Syncs of the same 8 screens). The save that places instances now writes the old ids
  back before Unity imports the file (`StableInstanceIds.SaveKeepingIds`: the save and the rewrite of
  that one prefab inside an asset-editing block; nested components are placed first and are already
  imported with their ids), so the prefab is imported once, every later save of it is the same as in
  the previous Sync, and the rewrite at the end has nothing left for it. A prefab where no instance was
  placed is not saved by that step, and the removal of temporary components does not save a prefab
  that has none: each such save only imported the prefab and every prefab nesting it again. The
  prefabs written are meant to stay byte for byte those of 0.8.40.

## [0.8.40] - 2026-12-08
### Fixed
- **An Editor that imports again and again no longer keeps a weak reference to every UnityEvent it ever
  loaded.** In the Editor, Unity 6000.3 adds a `WeakReference<UnityEventBase>` to the static
  `UnityEventBase.s_UnityEvents` each time a UnityEvent is deserialized and empties that list only on a
  play mode change. An import loads and saves each prefab it touches several times, and every save
  deserializes again the Button / Toggle / ScrollRect events of that prefab and of every prefab nesting
  it, so an Editor importing in Edit mode kept millions of them: a memory walk after one group of 15
  screens reached 5.9 million, after the second more than 10 million (the walk's limit), with managed
  memory used after collection 1.2 GB then 3.1 GB, and every collection walked them all. `UnityEventRegistry`
  removes the entries whose event is already collected, which changes nothing Unity does with the list:
  in `ImportMemory.Collect` (end of a Sync, offline steps, post-processors, visual checks; the memory line
  now shows the list size and how many were pruned) and, once the list has grown by 200 000, between the
  prefab saves of a Sync (`StablePrefabSave`, placing component instances, removing temporary
  components). On a Unity version without that list it does nothing.

## [0.8.39] - 2026-12-07
### Fixed
- **An image fill on disk that is not a sprite no longer leaves a white box in place of the art.** A png
  another tool writes into the image fill folder (an offline fetch of missing fills, a copy) keeps the
  Default texture importer, and a fill whose file is current is never downloaded or imported again, so
  the node pass loaded no Sprite from it and saved the Image with none: a flat white box. It showed when
  the owner of a fill moved to a new component whose folder already held that art from such a fetch (a
  star icon shared with a new banner): every instance of the star turned white. The check of existing
  sprites now walks the whole image fill folder (fills named by node path sit in sub-folders; it read
  only the top level) and imports every png that is not a sprite with the settings a download gives it,
  with a warning listing them. A fill that still gives no Sprite (missing, or not a texture) is warned
  once per import with the first node that uses it (`FillSpriteLoad`).
- **Component instances keep their ids across imports, so a partial import no longer loses overrides.**
  An import saves each component with placeholders and then places its nested components as new
  instances, so every PrefabInstance got a new random id on every import, and with it every object of
  that instance. A screen not imported again kept its overrides on the old ids: re-importing one screen
  (or importing in groups) left another screen showing the component's sample title and card texts.
  `StableInstanceIds` reads the instances of each prefab before its first save in the import (key: the
  transform it sits under, its name, its component, its place among siblings of the same kind), and
  once every prefab is saved writes the old PrefabInstance ids back into the YAML together with every id
  derived from them (`(instance ^ source) & 0x7FFF...`, at every nesting depth) in all prefabs of the
  import, then reimports them. All or nothing; a binary prefab is left as saved. Checked on a 794-prefab
  project: re-saving 379 components without their screens left 76 911 dangling override targets, 7 058
  after the fix (the 6 930 the project already had before the import).
- **The Editor gives back the memory of an import.** A long Editor session grew to 10-19 GB importing a
  280 MB document in a few rounds (one batch process doing the same peaked at 7 GB): each read of the
  document (offline plan, download import, Sync, every Visual Check) built a tree of gigabytes, and any
  leftover reference to one node kept a whole tree alive. Now the document is unlinked node by node
  when a Sync, an offline step (`WriteOfflineDownloadPlan` / `ImportOfflineDownloads` /
  `RecordOfflineRenders`), the post-processors-only run or a Visual Check is done with it
  (`ImportMemory.ReleaseDocument`), the import's lookups are dropped (`FigmaImportProcessData.Release`,
  `HugRowLayout.End`), and the heap is collected with unused assets unloaded at the end of a Sync. The
  memory line is logged (`UnityFigmaBridgeImporter.LastMemoryReport`), as a warning above 12 GB.
- Saving screens, components and pages no longer records Undo for each prefab connection
  (`InteractionMode.AutomatedAction`): hundreds of full-hierarchy Undo records stayed in the Editor
  after an import, for scene objects the import destroys anyway.

### Added
- `FigmaVisualCheck.RunAll(paths)` checks several screen prefabs on one read of the document; the
  window's Visual Check button checks every selected prefab this way.
- `ImportMemoryWalk.Run()` finds what keeps document data alive after an import: it walks every managed
  reference from the static fields of the loaded assemblies and from every ScriptableObject /
  MonoBehaviour the Editor holds, and writes the path from a root to the first nodes, documents, import
  records and parsed prefab files it reaches, with the most reached types and the size of the strings
  reached (`Logs/FigmaBridgeMemWalk.txt`). A clean Editor reaches none. With the environment variable
  `FIGMA_BRIDGE_MEMWALK=1` it runs after every Sync (`UnityFigmaBridgeImporter.LastMemoryWalk`).
  Measured on a 280 MB document in 15-screen Syncs in one Editor: managed memory still in use after
  the end-of-Sync collection grew 0.9 -> 1.9 -> 3.0 GB, so something outside the unlinked tree still
  holds about 1 GB per Sync.

### Changed
- A Sync collects the heap again once the Editor is idle (`EditorApplication.delayCall`), outside the
  import's stack frames that the conservative collector scans, and updates `LastMemoryReport`; the
  scene canvas and prototype controller of the Sync are no longer kept in static fields after it.

## [0.8.38] - 2026-12-04
### Added
- **Excluded subtrees.** `ExcludedSubtrees` rows (`ScreenPattern`, `NodePath`; `*` and `?` in every
  segment, case ignored) drop a subtree below a screen frame from the parsed document as `[ignore]`
  does, but chosen in the project instead of renamed in Figma: a battle screen's sample board
  (`World`), a cut-in's battle backdrop (`World`, `SquadHUD`), a home screen's scene picture
  (`SceneBg`) that the game draws itself no longer bring their image fills, server renders and
  GameObjects into the project. The import, the offline plan (`WriteOfflineDownloadPlan`), the
  post-processors and the Visual Check containers all see the same tree; the cached JSON keeps the
  nodes, so removing a row brings them back on the next offline re-import.
  `SubtreeExclusions.Preview(file, rows, screensPageName)` lists the matches without removing them.
- **Blocks: a subtree of a screen as its own prefab.** `BlockExports` rows (`ScreenName`, `NodePath`
  of GameObject names from the screen root, optional `PrefabName`, `Disabled`) are saved under
  `BlockPrefabFolder` (default `<root>/Blocks`) after every import when `ExportBlocksAfterImport` is on,
  or from the window's **Export Blocks (no Sync)** button and `UnityFigmaBridgeImporter.ExportBlocks()`.
  Nested components stay prefab instances (an instance root exported alone becomes a variant), the
  block root keeps the RectTransform it had under its parent, and object ids of a block already on
  disk are kept (`StablePrefabSave`). A node inside a component instance is refused with a reason.
- **`TextPaddingStaysInParent`** (off by default). The padding `FixedRectAutoSize` adds to an
  auto-resized text stops at the edge of the nearest frame wider than the text, so a button label
  no longer gets a box wider than its button (a 344 px label centred in a 426 px container padded
  1.25 to 430); a text already past that edge in Figma keeps its box, a rotated one is padded as before.

### Fixed
- **Component instances with the same name keep their object ids on every save.** `StablePrefabSave`
  told nodes of the same name apart only among plain GameObjects, so two instances placed under
  two buttons with one name (`Prev/Icon-Arrow` and `Next/Icon-Arrow`, `Prev/Noti` and `Next/Noti`)
  swapped or renewed their PrefabInstance ids each time the prefab was written (a block exported twice
  came out different). The root of a component instance placed in the tree is now marked by its path
  like any owned node; objects inside the instance still belong to the component.

## [0.8.37] - 2026-12-02
### Added
- **Offline re-import with files fetched outside Unity.** For an Editor that has no Figma token,
  `UnityFigmaBridgeImporter.WriteOfflineDownloadPlan(path)` writes as JSON every image fill and server
  render the cached document needs that is missing, out of date or stale on disk, with the path the
  import reads it from (and `use_absolute_bounds` for renders). A tool that can reach the REST API
  downloads them there; `ImportOfflineDownloads(path)` gives them the importer settings a download gets,
  `SyncDocumentOffline()` rebuilds, and `RecordOfflineRenders(path)` marks the renders current so the
  next online Sync reuses them. No request reaches Figma from Unity.

### Fixed
- **A cropped STRETCH image fill that reaches past its bitmap is cropped too.** `ImageFillCover` cut a
  STRETCH crop only when `imageTransform` stayed inside the image, so a banner art cropped to 95 % of
  its width and nudged up 1 % (8 rows above the bitmap, hidden by the banner's mask) showed the whole
  bitmap: the boss, the minions and the lava fall came out smaller and moved toward the centre, and a
  sprite zoomed out to stand in the lower part of its box was stretched over the whole box. Such a fill
  now gets its crop, `<fill>_crop-<x>-<y>-<w>x<h>.png` (a negative offset written `m<n>`), with the
  part past the bitmap left transparent, as Figma draws it. A crop that shows the whole bitmap within a
  pixel, no pixel of it, or more than four times it, and a rotated fill, keep the bitmap as before;
  crops inside the image are cut exactly as before.
- **A stroke-only card whose inside is filled by several children casts its whole shadow.** The box
  shadow of `ContentShadow` was drawn only when one child alone covered the box inside the stroke. A
  card whose art is moved up inside its clipping mask, with a cloud covering the strip the art leaves
  at the bottom, fell back to a `UI.Shadow` of the hollow stroke ring: shifted by the offset, the ring
  showed only offset minus stroke below the card, leaving a strip of background between the stroke and
  the shadow. The opaque fills below the node, each cut by the frames that clip it, now count together
  (`CoveredTogether`).

## [0.8.36] - 2026-11-30
### Fixed
- **A TILE image fill is tiled as Figma tiles it.** Figma lays tiles of the image's pixels times the
  fill's `scalingFactor` from the node's top-left corner; the Image was tiled at the image's own
  size (a cloud pattern at 1.35 came out at 1) from the bottom-left corner, so the cut row was the
  top one and ran across the panel's border and dashed line. The fill's `pixelsPerUnitMultiplier`
  now gives the Figma tile size (from the source texture's pixels, before any max texture size), and
  the new runtime mesh effect `FigmaTiledFill` lays the tiles from the top-left corner at any size.
  A PATTERN fill gets the same origin.
- **A rounded node filled with one tiled image is drawn in Unity, not rendered.** A corner radius sent
  such a node to a Figma render at its design size: the striped fill of a progress bar (a 48 px tile
  at 0.636, in a 188 x 28 pill) came back as one 188 x 28 image and every longer bar stretched its
  stripes. A childless rectangle-like node whose only visible paint is one TILE image fill, without
  stroke or effect (`TiledFill.DrawsLocally`), is no longer a shape render: `FigmaTiledFill` draws its
  tiles inside its corner radii (Figma's clamping, a half-unit anti-aliased edge), so the stripes keep
  their size at any bar length. A sprite that cannot repeat (atlas-packed, Clamp) keeps UGUI's tiling.
  The tiles are mapped onto the sprite's whole rect, not its outer UV: a sprite imported with a Tight
  mesh has its outer UV trimmed to the opaque pixels, which would make every tile larger than the image.
- **Auto-layout children are placed where their layout puts them.** The REST document can keep a
  position the layout no longer gives: a text-template instance hugging its "Lv.1" (60 wide) kept the
  text at x = 140, half of what the master's 341-wide sample shrank by, so the hero card's level was
  imported right of its frame while every instance in Figma shows it at the frame's left edge (554
  one-text frames in one document). `StaleLayoutPositions.Repair` runs before the document is read:
  in a frame that hugs its primary axis, does not wrap and whose children's sizes add up to its own,
  a child more than 1 unit from its packed position (start padding, item spacing) is moved there, on
  the counter axis too (padding and counter alignment), with its subtree's absolute bounds. Frames
  whose sizes disagree are left alone. The frames are in `StaleLayoutPositions.LastReport`.
- **A row that hugs its width is laid out again when its texts change.** Without Unity layout groups
  (`EnableAutoLayout` off) a row such as "120 -> 148 +28" kept the sample's positions, so "1333" ran
  into the arrow after it. With the new setting `RelayoutHugRows` (on by default, read only when
  `EnableAutoLayout` is off), a horizontal auto-layout frame that hugs its width, draws nothing, does
  not wrap or space its children apart and has two or more children of which one can change length (a
  one-line auto-width text, a row, or a frame hugging one) gets the runtime `FigmaHugRow`: when a text
  marked `FigmaHugText` changes or a child is shown or hidden, it packs its children from the left
  padding with Figma's spacing (each child's design length plus its texts' and nested rows' growth)
  and resizes around the edge `HugTextGrowth` finds for it (its constraint, or the side its parent
  keeps: the end of a space-between row grows to the left). Nothing moves while the content is the
  sample's. The texts of such a row are aligned left in their box and, in `FixedRectAutoSize`, draw at
  their design size past it instead of shrinking or ending in an ellipsis (Figma never shrinks a
  hugging text). `HugTextGrowth.RowOf` tells which row a text grows in.
- **A hugging frame next to a child that fills its row keeps the edge Figma keeps.** In a fixed row
  laid out from the left with a `Spacer` that fills it, the values after the spacer keep their right
  edge in Figma (the spacer takes what they give back); `HugTextGrowth` read only the row's alignment
  and grew them from the left, past the row's right padding. A child before every filling child
  (`layoutGrow` or FILL) keeps its left edge, one after all of them its right edge, one between them
  its centre.

## [0.8.35] - 2026-11-28
### Fixed
- **A one-line auto-width text in an auto-layout frame grows the way Figma grows it.** Figma grows
  a text placed directly in a frame from its text alignment, which the bridge already followed, but
  a text inside an auto-layout frame is placed by that frame: a frame that hugs its width grows from
  its horizontal constraint (measured over the instances of one document: 44 of 44 hugging frames
  with different widths kept the edge their constraint names), and a fixed or filling frame keeps
  its children where its alignment puts them. A player name in a `Name` frame that hugs it,
  constrained LEFT, holding a CENTER aligned text, was imported as a fixed box centred on the
  sample, so every other name was centred on the sample's middle instead of starting at the left
  edge. `HugTextGrowth` walks up the hugging auto-layout frames to the one placed by its own
  position and takes its constraint (LEFT, RIGHT or CENTER; a stretching constraint keeps the
  text's alignment), or the alignment of the first fixed-width frame on the way (primary axis in a
  row, counter axis in a column, ends of a space-between row); the TMP text is aligned to that side
  and, in `FixedRectAutoSize`, the padded box grows away from it. The sample does not move: the
  project font rarely draws a line as wide as Figma's box, so `KeepSamplePlace` sets the TMP
  margin that puts the sample where its own alignment drew it (measured on the full import: the new
  alignment alone moved 538 Visual Check containers by a few pixels). A multi-line text keeps its
  alignment, and so does a text in a hugging frame that draws a fill, stroke or effect, since without
  auto layout in Unity that plate keeps its design size.
- **A repeated node id no longer mixes two components.** A document spliced from snapshots can hold
  a standalone component and the variant it later became with one id; instances got the prefab of
  the first one met (the old copy, without the variant's newer layers) while the node lookup kept
  the last one. `DuplicateNodeIds.Resolve` runs before the document is read: of components sharing
  an id it keeps the variant inside a component set (or the first one when none or several are
  variants), drops the others from the build (their prefab is not written again) and warns with
  both paths; any other repeated id is a warning. The lines are also in `DuplicateNodeIds.LastReport`
  for callers of the import API.

## [0.8.34] - 2026-11-27
### Fixed
- **Component prefabs are connected inner components first.** The overrides an instance sets
  inside a nested component live on that component's placeholder objects. Components were
  connected in document order, so when an outer component (a quest card) came before the
  component it places (a reward slot scaled 140 -> 150), connecting the inner one later replaced
  the placeholders and the outer prefab lost every override below the first level: the slot kept
  the master's 28 px amount in a 26 x 34 box, a 116 px icon and the master's rim insets, while
  screens (connected after all components) showed the instance's 30 px. `NestedFirst` orders the
  component prefabs so each comes after the components it places.
- **A server render does not keep the empty line it is rounded up to.** Figma renders a node at
  the next whole pixel: a box 93.03 high comes back 94 rows, the last one empty. The Image is the
  render bounds' 93.03 units, so a bottom border ending in that empty row drew a 4 px bottom
  stroke one pixel higher than in Figma. A right column or bottom row past the rounded render
  bounds is now dropped when nothing is drawn on it (`ServerRenderSlicer.TrimRoundingLines`); a
  fraction of .5 or more keeps its line.
- **A stroke ring is drawn over the frame it clips with.** A card made of an inside stroke and a
  child frame that clips its content on the stroke's inner edge drew the ring as its own Image,
  under the children, and clipped with a stencil `Mask`, which keeps or drops whole pixels: the
  panel showed a staircase over the inside edge of the ring at every rounded corner, where Figma
  draws the stroke over the children with an anti-aliased clip. The ring is now drawn again as
  the last child `[Stroke]` of the clipping frame, covering the parent's box; the stencil cuts it
  to the inside edge, so the outside edge and other layers do not change (`ClipEdgeStroke`).

## [0.8.33] - 2026-11-27
### Fixed
- **A Bridge import reads only the pages it uses, chosen before the read.** `BridgeSnapshot`
  listed every page and snapshotted all of them; `OnlyImportSelectedPages`, `ImportSelectionOnly`
  and `OnlyImportListedScreens` only filtered afterwards, and `[ignore]` pages were pruned after
  the read. A 88,881-node reference page that no screen uses took 39–46 s per import and, on one
  run, dropped the Unity lane mid-read ("Figma page 'Reference' ... did not snapshot: Figma file
  disconnected"). Now the settings pick the start pages before anything is read (the screens page
  and the pages of ticked components with `ImportSelectionOnly`, the selected pages without it),
  the EZG Tools op `doc.pages` adds the pages that hold the mains their instances use and drops
  `[ignore]` pages, and only those pages are snapshotted. On the measured file the import reads
  Icons, Screens and Components and skips Reference and UX; the plan costs about 2 s. Unread pages
  stay in the document as empty pages marked `bridgeUnread`, so the page-list check, the page list
  and the screen and component rows of those pages are unchanged; the font check skips them. The
  window's list refresh reads the screens page and every page that holds a component. A plugin
  without `doc.pages` reads the start pages plus every page that holds a component, with a
  warning to reopen it.
### Added
- **`ReadOnlyUsedPages`** (main view, Bridge source, on by default): off reads every page as
  before. A ticked component on a page the last read skipped is named in a warning instead of
  being dropped without a word.

## [0.8.32] - 2026-11-27
### Fixed
- **Per-side stroke weights are drawn.** A locally drawn shape (`FrameShapeSprite`) read only
  `strokeWeight`. Figma sends `strokeWeight` 0 with `individualStrokeWeights` for a band on some
  sides only, such as the 8 px `Inner-Shade` at the bottom of a card (a rectangle with no fill,
  25 % brown, bottom 8). Such a layer was imported as an empty transparent Image, so every card
  lost the thick base inside its brown border. The stroke band is now drawn per side, inset
  corner by corner as in `com.ezg.figcraft-bridge`, and `SolidTint` reads the same per-side
  weights. A frame that reports `strokeWeight` 1 with sides 6 / 0 / 6 / 0 (a head band) now
  draws 6 px top and bottom and no side band instead of 1 px all round.
- **The drop shadow of a stroke-only card is cast by the whole card.** A frame with no fill of
  its own, only a stroke, whose child fills the box inside the stroke (a card: brown ring around
  a gradient panel) got a `UI.Shadow` on its own Image, which is the hollow ring. The shadow was
  a copy of the ring: under the bottom border it started 2 px late (8 px offset minus 6 px ring)
  and nothing was cast by the panel. Such a frame now gets a `[Shadow]` child Image drawn before
  its children: the rounded box offset, spread and blurred as Figma does, cut by the box itself,
  reaching past the rect. Frames that clip their content, frames with a fill, and frames whose
  children do not cover the box keep `UI.Shadow`.

## [0.8.31] - 2026-11-27
### Fixed
- **A layer is only bound to a MonoBehaviour that has a script asset.** Behaviour binding matched
  a layer name against every MonoBehaviour type, nested and private ones included. A layer named
  `Host` took a game's private nested class `ArtPacks.Host`, which has no script asset, so the
  prefab was saved with a Missing Script on that layer (a "referenced script is missing" warning
  on every instantiation), and the next import could not save the old prefab to keep its object
  ids ("You are trying to save a Prefab with a missing script", from `StablePrefabSave`): those
  screens lost their stable ids. Binding now only takes types with a runtime `MonoScript` (a .cs
  file of the same name or a plugin DLL), and before marking the old prefab `StablePrefabSave`
  removes the Missing Script components of its own nodes (the tree is replaced right after), so a
  prefab written by an earlier version imports cleanly once and stays clean.
- **The [ignore] report is one short line, and the Visual Check no longer repeats it.** Every
  ignored node was listed one by one, a single line of several KB in a large document (187 nodes,
  3.4 KB), and an `IndexOutOfRangeException` was logged from inside Unity's logging of that line
  (its stack ends in `Debug.Log` under `FigmaDataUtils.ReportIgnored`, whose own code cannot
  throw there). Each name is now listed once with its count (`Map x49`),
  at most 40 names. The Visual Check reads the cached document once per screen and now reads it
  quietly (`FigmaApiUtils.LoadCachedDocument(false)`), so checking 63 screens no longer logs the
  list 63 times.

## [0.8.30] - 2026-11-27
### Fixed
- **Corner radii are clamped to half the short side before an instance layer is compared or
  sliced.** Since Figma's API change of 2026-11-26, a layer inside a resized or scaled instance
  reports its master's radius (999) or that radius times the scale (999 x 1.28 = 1274) instead of
  the radius it draws, clamped to its size. A 56 high progress-bar track then matched its 36 high
  pill component (999 = 999), kept the component's render with its 18 px ends and lost its rounded
  ends when 9-sliced to 56. Radii are now compared as drawn (`FigmaDataUtils.ClampedCornerRadii`:
  each corner at most half the node's short side), and a fully round corner only matches a node
  with the same short side, so the bar gets its own render with 28 px ends; the 9-slice border of
  a render (`ServerRenderSlicer`) uses the same clamped radii. Layers whose clamped radii and short
  side match their component still share its render.

## [0.8.29] - 2026-11-26
### Fixed
- **A shape collapsed to zero along one axis is drawn at the size it can grow to.** A childless
  rounded (or stroked, or gradient) rectangle under one unit wide or high, such as the "Use as
  mask" value layer of a progress bar's 0 % variant (0.01 x 28), was sent for a server render,
  and Figma returns a 1 px transparent strip for it. Code that widens the layer at runtime then
  got a mask that writes no alpha, so the masked stripe fill never showed on any instance of the
  0 % variant. Such a shape is now drawn locally (`CollapsedShape`, `FrameShapeSprite`) at the size
  of its parent along the collapsed axis, with the corners Figma would clamp at that size, and
  9-sliced: the collapsed size still draws nothing, and any width set later draws the shape with
  its own rounded ends. Inside a scaled instance Figma reports such a layer's corner radius
  clamped to its collapsed size (so none at all); the radii then come from the component-side
  node. Shapes with a size of at least one unit on both axes are unchanged.

## [0.8.28] - 2026-11-25
### Fixed
- **A sublayer two instances deep is also compared with the component its prefab comes from.** A
  node `I<a>;<b>;<c>` inside an instance was compared only with `<c>` of the innermost component,
  but the instance is built from the prefab of its nearest component, which can restyle its own
  nested instance: a Wide card variant set an orange colour mode on its Base, and a screen setting
  the Base's default pink mode back on one card matched the innermost Base and kept the variant's
  orange render. Such a node is now compared with both `<c>` and `I<b>;<c>` in the nearest
  component, and gets its own render when it draws unlike either (so no render the innermost
  compare gave is dropped). A kept render takes the instance's tint when either of those renders is
  a tint render.
- **A render clipped by a mask or a clipping frame keeps its own size.** Figma cuts a node's
  `absoluteRenderBounds` at the masks and clipping frames above it, but the server render of the
  node is not cut, so the bridge squeezed the render into the cut box: a striped progress fill
  748 px wide under a 40 % mask reports 299 px and drew its 748 px render in 299 px (and the
  component's 188 px fill in 75 px), a cloud cut by its card's frame drew about 8 % squashed.
  Before the renders are processed, a render whose PNG is larger than its bounds gets the
  unclipped box, grown from the side it was not cut on (`ClippedRenderBounds`), and a layer inside
  an instance that shows its component's render takes its own box grown by that render's
  outsets. The UGUI Mask of the mask or frame clips it as Figma does.
- **A layer masked by a "Use as mask" sibling takes its instance's changes and keeps its box.** The
  build pass parents masked layers under the mask's object (a UGUI Mask only masks its children),
  and the instance pass looked for each layer only among the direct children of its Figma parent,
  so a masked layer was skipped: its own render, colours, text and visibility never reached the
  instance (a 748 px bar kept the component's 188 px stripe render). Masked layers are now found
  under the mask that precedes them, and in both passes the layer keeps the box it has in its Figma
  parent once under the mask (`MaskedSiblings`).

## [0.8.27] - 2026-11-23
### Fixed
- **The 0.8.26 instance-root check walks into instances with children again.** It matched any
  instance whose component passed the server-render test, and a component of instances, frames and
  vectors (an icon with a nested disc) passes it, so the walk stopped at the instance and never
  reached the sublayers a variant restyles. The check is now limited to a childless instance of a
  childless shape component (the plate case 0.8.26 fixed).

## [0.8.26] - 2026-11-23
### Fixed
- **An instance placed straight in a frame that changes its own corner radii, fills or stroke gets
  its own render.** A childless component with a stroke or a corner radius (a Box-Light card plate)
  is one server render, and its instances reuse it. Only sublayers inside an instance were checked
  for a restyle: the instance's own root never was, since an INSTANCE is not a shape render type.
  A Box-Light rounded 48 on top and 21 at the bottom imported rounded 48 on all four corners. The
  root of such an instance is now compared with its component like a restyled sublayer and, when it
  draws differently, rendered under its own id.
- **Per-corner radius overrides count as a restyle.** Figma lists a changed corner as
  `topLeftRadius`, `topRightRadius`, `bottomLeftRadius` or `bottomRightRadius` in `overriddenFields`;
  only `cornerRadius` and `rectangleCornerRadii` were recognised.
- **Corner radii compare by the corners they draw.** A node with four equal `rectangleCornerRadii`
  and one with the same `cornerRadius` no longer count as different, so they share one render.

## [0.8.25] - 2026-11-23
### Fixed
- **A file with a baseline-aligned auto layout decodes.** Figma sends `counterAxisAlignItems:
  BASELINE` for text rows aligned on their baseline; the enum did not know it and the whole file
  failed to decode. `BASELINE` is placed like `MIN`.
- **One image fill shared by slice grids of different sizes keeps each grid's corners.** The
  density of a collapsed grid was baked into the texture importer's pixels-per-unit, so the grid
  collapsed last set it for every Image using that art (a panel plate and a card frame cut from
  one image: the first grid's border shrank or swelled). The texture keeps the reference PPU and
  each collapsed Image carries its density in `pixelsPerUnitMultiplier`.

## [0.8.24] - 2026-11-22
### Fixed
- **A text whose line is taller than its fixed box keeps its size.** Figma centres a line's ascent
  and descent in its line height and lets a line taller than a fixed text box overflow it at full
  size. The half-leading margins (`ApplyLineMetrics`) assumed the lines fit, so a 48 px label box
  with a 58 px line height left TMP a content area shorter than the glyphs and auto-size shrank a
  34 px tab label to 25.7. The overflow of a fixed box's explicit lines now comes off the vertical
  margins (both halves when centred, the far edge when top or bottom aligned), with a pixel to
  spare so a line that exactly fills the box is not shrunk by rounding.

## [0.8.23] - 2026-11-22
### Fixed
- **A variant that recolours a nested instance through a variable mode gets its own render.** An
  instance placed directly in a frame or a variant (a plain node id, no `;`) was never compared with
  its component, so every variant of a set that sets a mode on a nested server-rendered instance
  took the component's one render: 30 Badge variants each set a colour mode on one Base-Hex and all
  imported the default purple hex. Such an instance is now compared with the component its
  `componentId` names (the root's own type, opacity and blend mode are the placement's and are left
  out), and one that draws differently is rendered on its own like a restyled sublayer.
- **A slice grid named `Slice-ROW-COL` is collapsed, with the border its cells crop.** Only
  `slice_ROW_COL` was recognised, so a plate cut into `Slice-0-0` … cells imported as six images,
  each showing the whole plate (a 144 × 64 pill drew six pills). Both spellings are cells now (one
  pattern, shared by the 9-slice pass, the fill namer and the FILL crop). The border is read off the
  crop each cell takes of the shared image (`Paint.imageTransform` of its STRETCH fill,
  `SliceGridCrop`): the corner crops give the border in texels and crop texels over the cell size
  the pixels per unit, so a grid without a middle row or column, or a plate drawn at another size
  than its art, keeps the art's corners. Grids without crops keep the design-size measure.
- **A cropped STRETCH image fill shows the part Figma shows.** A STRETCH fill whose
  `imageTransform` picks part of the bitmap (an icon zoomed in past its margins) imported as the
  whole bitmap, so the art drew about 30 % smaller than in Figma. Such a fill now gets a cropped
  copy, `<fill>_crop-<x>-<y>-<w>x<h>.png`, next to the fill, like a FILL crop. A transform that
  reaches past the image edge or rotates keeps the whole bitmap.

## [0.8.22] - 2026-11-22
### Fixed
- **A thick text stroke no longer covers the next letter.** TextMeshPro draws a glyph's outline and
  face in one quad, so where glyphs sit close the outline of a later glyph is drawn over the face of
  the one before: a Tag-Label "COMMON" with a 6 px stroke read "CCMMCN", "EPIC" lost half its I.
  Figma draws the stroke of the whole line under every face. A stroked text now gets a `[Face]` child
  (`TextFaceLayer`) that draws the face again above the line, with the same effect preset but a
  transparent outline and no shadow, so it shows exactly the face Figma shows (eroded by the inside
  half of a centred stroke). The node's own component keeps the stroke and shadow and stays the one
  game code reads and writes: the runtime `FigmaTextFace` copies its text, colour, size, alignment and
  spacing whenever they change. A text whose stroke is removed in Figma loses the child on re-import.
- **Image adjustments on an image fill are applied.** Figma keeps exposure, contrast, saturation,
  temperature, tint, highlights and shadows on the paint (`Paint.filters`, not read before), so one
  shared image shows differently per node: a pattern with saturation −1 and exposure +1 imported as
  the raw blue art instead of pale cream. A paint with adjustments now gets a filtered copy of the
  bitmap it shows (the fill or its FILL crop), `<image>_f-<key>.png`, keyed by the adjustments and
  rebuilt when the source changes (`ImageFillFilters`). Figma does not publish its formulas; the copy
  uses the usual photo-editor ones (exposure 2^(1.5·e), contrast around mid grey, saturation against
  Rec. 601 luma, temperature / tint shifts, highlights / shadows on each half), close to its renders
  for the values files use.

## [0.8.21] - 2026-11-21
### Fixed
- **A text in more than one style keeps its sizes and colours.** A TEXT node whose characters carry
  style overrides (`characterStyleOverrides` into `styleOverrideTable`, a field `Node` did not read)
  imported every character in the node's default style: "638 +11" lost its smaller green "+11",
  "21  (-15% dmg taken)" drew its 38 px number at the 28 px default. The runs now become TextMeshPro
  rich text (`TextRuns`): the component takes the style of the first character, as Figma does when a
  text is typed over (so a game that sets the text at runtime gets the leading run's size), and each
  run that differs is wrapped in `<size=N%>` (relative, so auto-size scales the runs together),
  `<color=#RRGGBBAA>` and `<b>` for a heavier weight. Line metrics, auto-size limits and the text
  effect's size follow the first character's style. A run in another font family keeps the node's font.
- **A character a fallback font draws is no longer reported as missing.** The glyph check after baking
  logged an error for every character the mapped font file lacked, even when the font asset's
  fallback list or the TMP Settings fallback list / default font has it (a project fallback holding
  → ★ ☆). Those characters are now looked up in the fallbacks first, the way TextMeshPro draws them;
  only characters no fallback covers are reported, as a warning.

## [0.8.20] - 2026-11-21
### Fixed
- **A dashed stroke on a frame stays dashed.** A frame with children draws its own stroke locally
  (`FrameShapeSprite`, and `OuterStroke` for the part past its box), and both drew `strokeDashes` as a
  solid line: `Node` did not read the field at all. A popup frame's inner dashed border (dash 24, gap
  16, weight 6, round caps) imported as one solid line, and the visual check still scored it 0.97.
  `Node` now reads `strokeDashes` and `strokeCap`. When a frame has a dashed solid stroke, its shape
  sprite keeps the fills only and the whole stroke is the `[Stroke]` child (`DashedStroke`), drawn
  `Tiled` from one white sprite per stroke style: the four corners are fixed and each edge holds one
  dash cycle, so the dashes stay even when an instance or the frame is resized. As in Figma, every
  edge and corner arc holds a whole number of cycles (the cycle stretched to fit) and a dash sits on
  each joint; round caps add a half disc to each dash, square caps half the weight. A gradient or
  image stroke keeps the old solid drawing.

## [0.8.19] - 2026-11-03
### Fixed
- **A large file no longer wedges a Figma lane on Sync.** The Bridge source asked the plugin for
  every page in one `doc.snapshot` call. On a big file (t003, about 36 MB of JSON) that call ran
  past its 120 s limit, and the cancel never ended it in the plugin, so the lane stayed busy with no
  holder. The source now lists the pages (`inventory`) and asks for one page per call, each with its
  own 120 s limit, logs each page's time, and joins the pages as the plugin does (page order kept;
  components, component sets and styles first page wins). A failed page names itself in the error.
  A plugin without `inventory` still gets the one whole-file call.

## [0.8.18] - 2026-10-31
### Fixed
- **A rotated text keeps its Figma box.** A node's layout element took its minimum size from
  `absoluteBoundingBox`, which under a rotation is the rotated outline, not the node's box. A hug
  text rotated 12° (a stamp "×2" on a tilted tag) got a minimum about 12 px wider and 10 px taller
  than its box, and its content size fitter grew the text rect from the top-left pivot, so the ink
  slid about 7 px right and 4 px down. The minimum now comes from the node's `size`, the same as
  the preferred size; an unrotated node imports as before.

## [0.8.17] - 2026-10-31
### Fixed
- **A hidden layer keeps its outside stroke and shadow.** Figma leaves `absoluteRenderBounds` null on
  a layer that does not render (hidden, or under a hidden parent), and the import then sized its
  server render by the layout box alone. A hidden state of a button (a Ready, Locked or Wait face, an
  edge cue that shows later) imported its outside stroke 4 px short on each side, so it changed size
  when it was shown in place of the visible state. The render box of such a layer is now the layout
  box grown by its visible outside strokes (half for a centred stroke, per side when the sides
  differ), drop shadows and layer blur. The transform, the slicer border and the visual check read
  the same box (`NodeRenderBounds`); the render cache format moves to 5, so sliced renders are
  made again.

## [0.8.16] - 2026-10-30
### Fixed
- **A mirrored layer imports mirrored once, as Figma draws it.** A server render already shows
  every mirror above it and its absolute bounds are in page space, but it was placed in the local
  space of a parent the import mirrors with a negative scale, so the render and its place were
  flipped back. Under a parent mirrored on one axis, a render is now placed from the parent's
  mirrored edge, and a node's own render takes the parent's flip (a negative local scale) so it
  shows as rendered; a render an instance keeps from its component still follows the instance's
  mirror. Horizontal and vertical mirrors both; a rotated parent keeps the old placement.
- **A mirrored layer inside a component stays mirrored in its instances.** Each instance applies
  the transform again to the layers of the component prefab, and the mirror toggled the scale sign,
  so a layer the prefab had mirrored was flipped back. The sign is now set from the Figma transform,
  and a mirrored layer takes its rotation from its own transform, not its parent's.

## [0.8.15] - 2026-10-27
### Fixed
- **An icon placed at another size keeps its shape.** A server render of plain art (no corner
  radius, stroke or shadow) with a run of equal rows, such as an arrow shaft, got a sprite border
  on that axis only and was compacted. The Image became Sliced, so at any size but the master's
  the two axes scaled differently: smaller it squashed, larger the run stretched. Such a render
  now keeps its pixels and no border, and imports Simple.

## [0.8.14] - 2026-10-21
### Fixed
- **A node with no geometry no longer stops the import.** Figma sends a boolean group with no
  shapes left inside with every cell of `relativeTransform` and `size` null, and no
  `absoluteBoundingBox`. A null cell cannot become a float, so the whole document failed to decode
  and nothing was imported. A null cell now reads as NaN, and such a node is removed from the
  document with its subtree, with one warning that lists each one by layer path and id, so it can be
  deleted in Figma. A node with no transform but a bounding box is kept, since a server render is
  placed from the box alone.

## [0.8.13] - 2026-10-14
### Fixed
- **A HUG frame that includes strokes in layout is as wide as in Figma.** "Include strokes in
  layout" adds the stroke to the frame's size, but the layout group padding left it out, so a
  pill with a 3 px INSIDE stroke hugged 6 px narrower and its row shifted. The group padding now
  adds the stroke on each side: an INSIDE stroke fully, a CENTER stroke half, an OUTSIDE stroke
  not at all, per side when the sides have their own weights. The space-between gap counts it too.

## [0.8.12] - 2026-10-14
### Fixed
- **A HUG auto-layout frame resizes to its content.** The transform pass gives every node a
  LayoutElement that holds its design size, and that element outranks the frame's own layout
  group, so the ContentSizeFitter and a parent group always read the fixed Figma size. With
  Enable Auto Layout on, the HUG axes of an auto-layout frame are now left unset, both on the
  frame and when it is a child of another auto-layout frame. A HUG row centred by its parent
  re-centres when a child hides or a text changes length.

## [0.8.11] - 2026-10-14
### Fixed
- **A layer renamed inside an instance keeps its instance name.** A child of a placed instance
  took the name of the component layer (`Value`, `Label`), so code that looks up the screen-side
  name (`Txt_Stage`, `Btn_Fight/Txt_Label`) found nothing. The child now takes the instance name
  when it differs from the component layer; names an import step gave the component stay.
- **An instance under a hidden parent is built.** The placeholder search skipped inactive objects,
  so an instance inside a hidden group stayed an empty marker. Inactive placeholders are now
  replaced too, and the instance keeps the placeholder's active state.
- **Hidden layers inside an instance are hidden.** A layer hidden on the instance side (a boolean
  component property such as `Show-Sub=false`, or a visibility override) stayed active. Each
  instance child now takes the visibility of the instance node data.
- **OUTSIDE and CENTER strokes are drawn past the box.** The frame shape sprite stops at the
  node's rect, so the outer part of the stroke was dropped. It is now a `[Stroke]` child Image
  that reaches past the rect, ignored by layout groups, and a square-corner clip of the frame
  grows by the stroke so it stays visible. A rounded clip (Mask) still hides it, with a warning.
### Changed
- **Enable Auto Layout builds usable layout groups.** Spacing, padding and both alignments carry
  over (the alignment was always overwritten with Middle Center before), space-between uses the
  gap Figma drew, and an ABSOLUTE child is ignored by the group. Each child keeps its Figma size
  through its LayoutElement, while a hugging text and a FILL child stretch and shrink. A HUG
  frame gets a ContentSizeFitter, unless an auto-layout parent already sizes it. The setting is
  still off by default.

## [0.8.10] - 2026-10-12
### Fixed
- **A node deleted during the download no longer stops the import.** The REST download reads the
  page list first and the top-level nodes after it, so a frame deleted in between came back `null`
  and the merge threw `Figma returned no node <id>`. The file is now downloaded once more; a node
  still missing after that is left out with a warning that names it, and the import goes on.

## [0.8.9] - 2026-10-12
### Fixed
- **The screens page is found without exact case.** A page matched Screens Page Name and
  Components Page Name only when the names were identical, so a page named `screens` or
  `Screens ` listed and imported no screen. Case and spaces at the ends are now ignored.
- **A missing screens page shows in the Figma Bridge window.** The only signal was one Console
  warning, and the screen list simply had no Screens tab. After a refresh, the window now shows a
  warning that names the page it expects and lists the pages the file has.

## [0.8.8] - 2026-10-12
### Fixed
- **A large document downloads over REST.** Sync asked for the whole file in one
  `/v1/files/<key>?geometry=paths` response. Glyph outlines of stroked text can make that a GB of
  JSON (one Screens page measured 1 GB), and Figma resets the HTTP/2 stream part-way: curl error
  92, `HTTP 200 Unknown Error`, every retry. The document now comes as a depth-2 page list plus
  `/nodes` responses of four top-level nodes each, merged into the same whole-file shape. A part
  whose stream drops is split in two and sent again; one node, and the page list, are tried three times.
- **`[ignore]` layers are dropped before the decode.** They were decoded in full and then pruned.
  A page or top-level node named `[ignore]` is not requested at all. A nested one still downloads
  with its parent, and the strip pass that drops TEXT glyph outlines now leaves it out too, so
  neither the decode nor `FigmaOutput.json` holds it.
- **A short 429 is waited out.** A document download that gets a Retry-After of 60 s or less
  waits and sends again, up to three times; a longer one fails with the retry-after shown.

## [0.8.7] - 2026-10-09
### Fixed
- **"First on top" auto layout.** A frame with `itemReverseZIndex` draws its first child on top:
  its children are built in reverse sibling order, and a layout group keeps Figma's placement with
  `reverseArrangement`. A chip whose icon overlaps its label (negative spacing) showed the label
  over the icon.
- **FILL image fills cover their box.** Figma scales a FILL image until it fills the box and crops
  the overflow, centred; a plain `Image` stretched the whole bitmap. A fill whose aspect differs
  from its box now gets a cropped copy, `<fill>_cover-<w>x<h>.png`, next to it (`ImageFillCover`),
  with the fill's importer settings and the fill's MD5 in its `userData`, so it is cut again only
  when the art changes. Slice-grid cells and rotated fills are left as they were.
- **Text strokes and drop shadows at design size.** TMP's distance-field units scale with the font
  size and the atlas: measured on its SDF shader, face dilate and outline width move an edge by
  G·k pixels per unit each side, underlay offset and dilate by G·k (G = gradient scale, k = font size
  / sampling point size). The fixed `strokeWeight × 0.1` outline and −0.6 underlay drew a 3 px
  stroke at about 1 px. Each preset now maps the stroke (OUTSIDE, CENTER, INSIDE), the shadow offset,
  spread and blur from pixels, with ratio scaling off (`RATIOS_OFF`). Presets are named in design
  pixels per font size (`_o3O-1a1a1aff_s1a1a1aff-0x2r0s0@38`).
- **Font atlas padding covers the effects.** An effect that reaches past the atlas padding is cut
  and the shadow picks up the neighbouring glyph. A dynamic font asset the bridge downloaded gets
  the padding its texts need (its atlas is rebuilt); any other font asset logs a warning.
- **Instance names and hidden layers survive the override prune.** Pruning redundant overrides
  rewrote an instance's modifications without the GameObjects' own name and active state, so an
  instance came back named after its component's root and hidden layers came back visible.
- **MULTIPLY layers darken.** UGUI blends every Image normally, which lightens a dark backdrop. A
  server render of a MULTIPLY node is rewritten as black at alpha a·(1 − luminance): exact for grey,
  close for the dark tints shades use. Render cache `FormatVersion` 4.
- **Art names ignore case.** "Fill" and "fill" are one file on the asset database and on macOS and
  Windows, so one render overwrote the other; the second now takes a longer name.
### Changed
- **Visual check passes at 0.85 per container and 0.75 for text-only containers** (was 0.90 and
  0.85). TMP styles text its own way and a Linear colour space project blends glyph edges in linear
  light, so text and the containers holding it stay a few points under Figma; icons drawn far
  smaller than their image alias a little.

## [0.8.6] - 2026-10-09
### Fixed
- **A component on the screens page is a screen.** A top-level COMPONENT on the screens page
  (`ScreensPageName`) is listed in the screen list and saved as a screen prefab, like a FRAME. It
  still gets its component prefab, because other screens can instance it; the screen prefab is
  saved from a copy of the built hierarchy, so both prefabs hold the same content. Its art is named
  under `Screens/<screen>/`, not `Components/`.
- **A screen is never flattened to one image.** A screen root (a top-level frame or component on
  the screens page) with an export setting is no longer sent as an `Export` render when
  `ServerRenderTopLevelExports` is on, and is never a substitution render, so it always imports as
  a prefab hierarchy. Top-level exports on other pages behave as before.

## [0.8.5] - 2026-10-06
### Fixed
- **Variable-mode variants keep their colour on server-rendered sublayers.** Figma resolves the
  colour into the document JSON but lists no override on the instance, and `RestyledNodeIds` read
  only `Node.overrides`, so no instance render was queued and every variant kept the master's
  colour. Restyle is now detected by comparing the instance subtree with its component subtree.
### Changed
- **Solid single-colour layers import as a white sprite plus `Image.color`.** A server-rendered
  layer is drawn white when every visible paint in it (fills and strokes, alpha may vary) is SOLID
  of one RGB, with at least one such paint, no visible effect, no mask, only `NORMAL` or
  `PASS_THROUGH` blend modes and no text with per-range styles. Only a substitution render tints:
  a node that is also exported or is a pattern source keeps its coloured render. A frame shape
  sprite (the bridge's own bake) is drawn white when the fills and stroke it draws are SOLID of one
  RGB and every visible inner shadow is black with a `NORMAL` or `PASS_THROUGH` blend; its
  children, masks, node and paint blend modes and other effects are not read. A shape with a
  coloured inner shadow keeps a baked, coloured sprite. `Image.color` carries the RGB at alpha 1;
  alpha stays in the sprite and node opacity stays on the CanvasGroup. Component variants and
  instances that only change that colour share one sprite and carry one `m_Color` override.
- **A render whitening pass runs on the server renders.** Every texel with alpha above 0 gets RGB
  255; alpha is kept. It writes only when a texel differs, so a re-import is a no-op, and it works
  offline on renders downloaded by 0.8.4. A render the slicer had already compacted keeps its
  slicer marker, restamped to the new bytes.
- **Instance restyle is detected by a subtree compare.** The instance subtree is compared with the
  component subtree found by the id suffix after the last `;`, leaving RGB out when both sides
  tint. The old `overrides` rule still queues an own render unless both roots tint, so changes the
  compare cannot see (image transforms, stroke dashes) keep one. An instance that keeps the
  component's render gets its own render tint in `Image.color`; an instance with its own render
  gets that render's tint, or white when it does not tint. A component node missing from the file
  keeps the old `overrides` rule alone.
- **`ServerRenderCache.FormatVersion` is 3.** Renders cached by 0.8.4 are fetched again once
  online (offline they are whitened). `Shapes/Shape-*.png` names change for every tintable shape,
  because the file name is a content hash; the old files are orphans.

## [0.8.4] - 2026-10-06
### Fixed
- **A "Use as mask" instance no longer deletes the layers it masks.** The siblings above a mask layer
  are built under it. A mask that was an INSTANCE was a component placeholder, and the placeholder is
  destroyed when the component prefab replaces it, so every masked layer was lost with it (a popup
  background image, its gradient and bottom bar disappeared). A mask instance is now built like a
  vector mask: one server render that carries the `Mask`, with the masked layers under it. The render
  keeps the mask's alpha, and the mask's own art is not drawn, as in Figma
  (`FigmaDataUtils.IsRenderedMask`). Masks that are frames or groups are unchanged.

## [0.8.3] - 2026-10-06
### Fixed
- **Bridge image fills no longer fail with 'Figma file disconnected'.** One images.get request
  asked for up to 100 fills. A reply over about 15M characters goes out in parts, and a bridge hub
  older than the EZG Tools plugin closes the plugin's connection on a part frame. Bridge now asks
  for 10 fills per request. When the file still disconnects, the request is split in half and sent
  again after the plugin reconnects (up to 15 s), so the import goes on. A warning names the old
  hub as the likely cause.

## [0.8.2] - 2026-10-06
### Fixed
- **Bridge server renders no longer stall at 0/N.** Bridge mode sent 300-node batches split into
  50-node exports with a fixed 60 s limit. Heavy renders passed the limit, the importer split the
  batch and started again from its first node, and the cancelled export kept running in the
  plugin, so each retry was slower. Bridge now sends 10 nodes per request
  (`BridgeFigmaSource.ExportBatchSize`), the limit is 60 s plus 10 s per node, and the importer
  batches at the same size, so the progress bar moves per group and a timeout retries only that
  group. REST batching is unchanged.

## [0.8.1] - 2026-10-06
### Fixed
- **Lists from another Figma file are no longer reused.** The page selection, the screen rows and
  the component ticks are keyed by node id, and ids repeat across files (every file has a page
  `0:1`). After a switch of file (Bridge to another open file, or REST to Bridge), Sync could import
  the page that was ticked in the old file and find no screens. The settings now record the file
  the lists came from (`ListsFileKey`, hidden). When Sync or Refresh gets another file, the lists
  are rebuilt from it: every page and screen selected, no component ticked, and a warning is logged.
- **Refresh updates page names.** A renamed page kept its old name in the page list.

## [0.8.0] - 2026-10-06
### Added
- **Source panel with REST API / Bridge (EZG Tools) tabs.** Only the panel content switches; the
  settings and the lists below it stay in place. Rest shows the document URL, the token field
  with Save and status, and the FileID check. Bridge shows the port, the live hub status and a
  picker of connected files. Bridge needs no DocumentUrl and no token: the file is taken from the
  Figma file open in EZG Tools, and a picker appears when several files are open. Unsaved files
  (no key) cannot be imported.
- **The bound Bridge file is remembered.** It is stored in the new hidden `BridgeFileKey` and
  `BridgeFileName` fields, written after a successful import. A Sync that would import a different
  file than the bound one asks for confirmation; in batch mode it aborts with an error.
### Changed
- **The token tab is removed.** The token field lives in the Rest block. The token store is
  unchanged (`PlayerPrefs`, per machine).
- **Settings sit in closed foldouts** (Output Folders, Pages & Naming, Text, Sprites, Layout &
  Nine-Slice, Advanced) with conditional fields. Foldout state is per user, not in the asset. The
  window, the settings asset inspector and Project Settings use the same drawer.
- **Labels and error messages are source-specific.** Bridge texts never mention URL or token. The
  `[Header]` groups on the settings class are gone.
### Upgrade
- Existing settings assets need no migration. The two hidden fields appear on the next save. No
  existing field is renamed, retyped or reordered.

## [0.7.0] - 2026-10-06
### Added
- **Bridge source: import from the open Figma file through the EZG Tools plugin.** The settings asset
  gains `Source` (Rest | Bridge, default Rest) and `BridgePort` (default 39410). With Bridge, the
  importer reads the document, the server renders and the image fills from the Figma file open in
  Figma desktop, over the plugin's MCP tab connection. There is no REST quota and no token, and no
  Claude or MCP client is needed in the import path. A font missing in Figma is logged as a warning
  and the import goes on.
### Changed
- **The first Sync after a source switch renders every server render again.** The render-cache
  hashes differ between sources, so nothing is reused until the second Sync. `Source = Rest`
  behaves as in 0.6.11.
- **The visual check takes its reference from the selected source.** With Bridge it compares against
  the plugin's render, not a REST render.

### Requires
- EZG Tools plugin with `doc.snapshot` and `images.get`, released from `ezg-figma-tools` `main`.
  The MCP tab must be connected. Bridge is only usable with the plugin up to date.

## [0.6.11] - 2026-10-01
### Fixed
- **Sync froze at "Downloading file" 0% on a file with stroked text.** An outside stroke on a TEXT
  node makes Figma return megabytes of glyph outline in `strokeGeometry` per node (one 6,500-node
  file came back as 593 MB, 515 MB of it text outlines). The bridge read the whole response into
  one string and decoded it in one call, which froze the editor. The document now downloads to
  `Temp/FigmaBridge/`, the progress bar shows the megabytes received, the `fillGeometry` and
  `strokeGeometry` of TEXT nodes are dropped while the file is copied (TMP draws text from the
  characters and style), and the result is decoded as a stream. The same file now caches at 8.9 MB
  in `Assets/FigmaOutput.json`. The offline re-import also decodes the cache as a stream. Server
  render hashes change once, because text nodes in the cached JSON lose their outlines.
- **A large document download that lost its HTTP/2 stream part-way failed the Sync** ("Curl error 92",
  reported as "HTTP 200 Unknown Error"). A connection error on the document download now retries up
  to 3 attempts.

## [0.6.10] - 2026-10-01
### Fixed
- **A Figma code shader fill broke the whole document download.** Figma REST now returns such a
  fill as `"type":"CUSTOM"` (with `customEffectId` and `componentPropAssignments`), and Newtonsoft
  failed on it with "Error converting value CUSTOM to type Paint+PaintType". `Paint.PaintType` gains
  `CUSTOM` and `UNKNOWN`, read through a tolerant converter (any unrecognised type becomes `UNKNOWN`,
  with one warning per value), so unknown or `CUSTOM` paints no longer break document decode. The
  shader data is kept opaque. A childless node with such a paint is rendered server-side as an
  image (an instance that stretches it gets its own render); local drawing (flat Image, frame
  shape sprite, clip mask, text colour) skips the paint instead of drawing it as white. A frame
  with children keeps its other fills and logs a warning: put the shader on a childless rectangle
  behind the children.

## [0.6.9] - 2026-09-29
### Fixed
- **Re-import moved the object ids of same-named nodes, so another prefab's override landed on
  the wrong node.** A prefab is replaced by saving a new tree over it, and Unity carries object ids
  across by GameObject name over the whole tree: the first new `Rectangle` took the id of one old
  `Rectangle` (not the one at its place) and the other eight got new ids. The nine cells of a slice
  plate, or the text under each repeated row, came back with ids moved between nodes, and an
  override held on one of them - by a variant or screen the import did not rebuild, or set by hand -
  moved another node: the bottom-right cell's position put the top-left cell of a popup frame
  outside the frame. Component, screen and page prefabs are now saved with every repeated name
  suffixed on both sides by its path of `name#occurrence`, then renamed back, so each node keeps the
  id of the node at its place in the previous import. A prefab written by an earlier version keeps
  its current ids from the first import on.
- **Every child of a placed instance carried an override.** Re-applying the Figma properties to an
  instance lays its children out again from absolute coordinates, a few thousandths of a pixel off,
  and Unity recorded each value as an override (nine cell positions and sizes for one slice plate).
  Overrides on an instance's children that only repeat the component's own value (within 0.01 px
  for positions and sizes, 0.0001 for other floats) are dropped before the prefab is saved; the
  instance root's place and size and real differences stay. Values are compared after the
  RectTransforms update, since pivot centring moves a node through its world position and its
  serialized `anchoredPosition` lags until then. The count is logged once per import.

## [0.6.8] - 2026-09-28
### Fixed
- **New art in Figma renamed the fills already on disk and swapped the art behind their GUIDs.**
  Names are claimed in `imageRef` order, so one new fill whose hash sorts early took the first free
  name of its family (every 9-slice cell called `Rectangle`) and pushed each later fill of that
  family down one name. 0.6.5 kept the old files under the shifted names, so the cells of a plate
  showed each other's art; 0.6.7 downloaded them again, which fixed the prefabs the bridge writes
  but left every sprite GUID holding another cell's art. A fill whose own art is already in its
  folder under one of its candidate names (or the counter form of the last one) now keeps that
  file, and only fills with no file on disk claim new names. The match is by SHA-1, which is
  Figma's `imageRef`, so no record of earlier imports is needed.

### Added
- The offline re-import warns about image fills whose file holds other art than the document
  (SHA-1 differs from the `imageRef`), next to the files it could not find.

## [0.6.7] - 2026-09-28
### Fixed
- **Re-import kept old art when a node's image changed but its name did not.** With
  `NameImageFillsByNodePath` a fill's file is named after its node, and a fill was downloaded only
  when no file existed at that path. New art on the same node, a name moved to another fill, or a
  vector that became a bitmap under the same name kept the old PNG. A named fill is now downloaded
  again when the SHA-1 of its file differs from its `imageRef`.
- **A re-downloaded fill kept the sprite border of the art it replaced.** The border is cleared when
  a fill is written; the 9-slice pass sets it again for a slice grid.

### Changed
- A fill's Image is no longer `Sliced` because its sprite already has a border. Only the 9-slice
  pass slices a fill, so a border left by an earlier import (a slice grid replaced by one image of
  the same name) or by another slice grid that shares the fill no longer changes the result. A
  border set by hand on a fill sprite is ignored.

## [0.6.6] - 2026-09-28
### Added
- **Frame shape sprites.** A frame, component or instance with children whose own look a flat
  Image cannot draw (corner radius, gradient, stroke, inner shadow, or more than one visible fill)
  gets a locally drawn 9-sliced background sprite: its visible solid and gradient fills (linear,
  radial, diamond, angular) composited bottom to top, its inside stroke, and its inner shadows,
  clipped to its corner radii. Sprites are named by content hash under
  `<ImageFillFolder>/<document>/Shapes/`, so nodes that look the same share one file. A clipping
  frame keeps that sprite as its Mask graphic.
- **Per-instance renders for stretched shapes.** An instance that resizes a server-rendered vector
  shape, or a render with an image or pattern fill, gets a render at its own size: the component's
  render could not be sliced to that size without distortion.
- **Text line metrics.** Figma's `lineHeightPx` becomes TMP line spacing, and the half leading
  above the first and below the last line becomes the vertical margins, so the first baseline
  sits where Figma puts it. `leadingTrim: CAP_HEIGHT` boxes (first cap line to last baseline) use
  negative margins and keep their Figma height. Figma letter spacing is added to
  `CharacterSpacing`.
- **Gradient text fills** become a TMP vertex gradient, sampled at the cap line and baseline.

### Changed
- `CharacterSpacing` defaults to 0 and is now an offset on top of Figma's letter spacing. The old
  -0.7 only matched Figma while the design font was substituted. Existing settings assets keep
  their value; set it to 0.
- Auto-width text (`WIDTH_AND_HEIGHT`) no longer wraps.
- Render cache format version 2: every render is fetched and sliced again once.

### Fixed
- **Sliced renders bled their border into the centre.** The compacted centre kept only 2 texels,
  so bilinear filtering faded the stretched centre into the border colour over a quarter of its
  width. One band texel now stays on each side of the centre, inside the border.
- A Google Fonts family that Figma names with run-together words ("Saira ExtraCondensed") is
  looked up spaced as well ("Saira Extra Condensed"), instead of falling back to LiberationSans.
- Frames and texts took `fills[0]` even when it was hidden: a hidden first fill disabled the
  whole Image. The top visible fill is used now, and hidden text strokes and drop shadows are ignored.

## [0.6.5] - 2026-09-24
### Added
- **Import timing report.** Every Sync (online or offline) logs one console report when it ends:
  wall-clock seconds and share of the total for each phase (document download and decode,
  server render cache check and requests, image download, image import into Unity, node build,
  component and screen prefab saves, instance placement, 9-slice, behaviour binding, each
  post-processor, final refresh), with counts such as nodes, requests, files and MB. A stopped
  import reports the time until it stopped. The last report is also in `FigmaImportTimer.LastReport`.
- **Server render cache.** An online import only asks Figma to render, and only downloads, the
  render nodes whose subtree changed since the last import. Each node is hashed from the raw
  document JSON, leaving out its position on the page but including resolved instance children,
  so a master component edit re-renders every render that shows it. The hash also covers render
  type, scale, slicing, wrap and sprite import settings, plus a cache format version. The manifest
  lives in `Library/FigmaBridge/server-render-cache.json` and records each PNG's length and write
  time after slicing, so a deleted or edited PNG is fetched again. Delete the manifest to force
  every render again. The slicer only processes renders downloaded in that import.

### Changed
- **Server renders are always made at scale 1.** Removed the `ServerRenderImageScale`,
  `AutoServerRenderScale` and `NativeScreenLongSide` settings and their window fields, along with
  `FigmaDataUtils.GetEffectiveServerRenderScale`. Every server render is one texel per design unit
  and imports at 100 pixels per unit; the render failure hint no longer gives scale advice and
  lists only the frames that were requested. Old settings assets still load: Unity ignores the stale keys.
- **Faster image download and import.** Image fills and server renders download up to 6 at a time,
  and the files import in two AssetDatabase batches instead of one Refresh and reimport per file;
  a file whose settings are already right imports once. An HTTP error response is no longer
  written over the image, and each download item reports `Succeeded`.
- **Faster behaviour binding.** One MonoBehaviour type lookup per import (from `TypeCache`) instead
  of a scan of every loaded type for every node. Types from Unity's own assemblies are no longer
  bound, so a node named `Image` or `Button` does not gain a UGUI component. With
  `ScreenBindingNamespace` set, the first type whose name and namespace both match is picked; types
  sharing a name are chosen in a fixed order (global namespace, then full name, then assembly).
  Prefabs that binding did not change are not re-saved.

### Fixed
- `UnityWebRequestAwaiter` no longer throws when a request completes before its continuation is set.

## [0.6.4] - 2026-09-24
### Changed
- **One tab per page in the screen list.** The window shows the rows of one page at a time
  (`Screens (29)`, `Components (60)`, ...) instead of every page one under another, so no page
  has to be scrolled past to reach another. The `All` and `None` buttons act on the open tab.
- **Rows are sorted by name** (case-insensitive) in the window. The settings asset keeps them in
  document order.

## [0.6.3] - 2026-09-24
### Added
- **Fixed pages: `Screens` and `Components`** (settings `ScreensPageName`, `ComponentsPageName`).
  Every file imported with the bridge must have both; an import or a list refresh warns when one
  is missing. Screens come only from the screens page. A frame on any other page is a container
  for components, never a screen, so it gets no screen row, no screen prefab and owns no art.
  Component rows come from every page but the screens page, at any depth (a component set
  inside a frame on `Components` gets a row), never from inside another component or instance.
- **Component rows in the screen list.** Each page now lists its component sets, and its
  components outside a set, placed on the page or in a section (`ComponentSelections`, filled by
  **Refresh from Figma**). A row shows whether it is a set, how many screens use it, and when an
  unticked row still imports because a ticked screen or component uses it.
- **Import the selection only** (`ImportSelectionOnly`, on by default). An import builds the
  ticked screens and components, plus every component they reach through instances; a variant
  pulls in its whole set. Only their renders and image fills are downloaded. Other prefabs and
  sprites keep what the last import wrote, and page prefabs are not written. Duplicate-name
  suffixes on component prefabs are counted over the whole document, so a partial build writes
  every component to the path a full build would. A component on a page that is not imported is
  still built when the selection uses it, and its art is named on that page.

### Changed
- With `ImportSelectionOnly` on, a component that no ticked item uses is no longer imported. A
  new component row starts unticked. Turn the setting off to import every component as before.
- **Art names no longer follow the ticks.** Image fills and renders are named over every page,
  and every listed screen owns its art whether it is ticked or not; the ticks and the page
  selection decide only what is downloaded. Before, unticking a screen moved art it shared with
  a ticked one to a new name, and an offline import then found no file. Art a component on an
  unselected page uses is now downloaded too, so those components get their sprites. Names move
  once with this update: the first import after it must be online.

## [0.6.1] - 2026-09-24
### Changed
- **Server renders are filed and named like image fills** (setting `NameServerRendersByNodePath`,
  on by default). A render goes to `<image fills>/Components/<component>/`,
  `<image fills>/Screens/<screen>/` or `<image fills>/Shared/`, named by its node path, instead of
  `ServerRenderedImages/<node id>.png`. Fills are named first and both claim names from one set,
  so a render never takes a fill's file. A render outside the imported pages and a top-level
  export keep their old paths. The first import after the update must be online: the renders
  download to their new paths, and the old `<node id>.png` files are no longer used.

## [0.6.0] - 2026-09-24
### Added
- **Clip content becomes a mask on the same GameObject** (`ClipContentMask`, setting
  `ClipContentAsMask`, on by default). A frame, component or instance with Figma "Clip content"
  masks its children like it does in Figma: radius 0 gets `RectMask2D`; a corner radius gets a
  `Mask` whose graphic is a generated white 9-sliced rounded rectangle
  (`<image fills>/Masks/Mask-R<radius>.png`, 2 texels per unit, border = radius). The graphic shows
  only when the frame has a visible fill; otherwise it is hidden and not a raycast target. A frame
  with an image or pattern fill keeps that sprite as the mask graphic and logs that its radius is
  not applied. Screen frames and scroll frames are skipped. Instance re-application gives the same
  result, so instances carry no added overrides.

### Fixed
- **Only a "Use as mask" layer masks its siblings.** The sibling pass took any GameObject with a
  `Mask` as a Figma mask layer, so the siblings after a clipping frame moved under its mask.

## [0.5.2] - 2026-09-24
### Added
- **Android and iOS texture override.** Every texture the bridge writes (image fills, server
  renders, baked 9-slice sprites) gets the Android and iOS override tabs turned on with
  `MobileTextureFormat` (default `ASTC_4x4`) and `MobileCompressionQuality` (default `Normal`).
  New downloads get it before their first import; a pass after the 9-slice pass applies it to
  sprites already on disk and reimports only the ones that change. Max size is copied from the
  Default tab only when a tab is first turned on. `OverrideMobileFormat` (on by default) turns it off.

## [0.5.1] - 2026-09-24
### Added
- **Import state for automation.** `UnityFigmaBridgeImporter.ImportInProgress`, `LastImportError`,
  `LastImportStartedUtc` and `LastImportCompletedUtc` (ISO 8601 UTC; completed is set only when a
  Sync finishes without an error). A script that starts `SyncDocument` / `SyncDocumentOffline` over
  MCP polls them instead of guessing from file times. Start it from a one-shot
  `EditorApplication.update` handler: an import holds the main thread, so a direct call does not
  answer, and `delayCall` does not run while the editor is unfocused. Set `SuppressDialogs` first so
  an error cannot wait on a modal dialog.
- **Visual check crops.** Every container below its pass score gets `low/<nn>-<path>.png`, Figma,
  Unity and difference side by side, worst margin first. The report carries `checkedAtUtc`.

### Fixed
- **Render slicing is idempotent.** A render the slicer wrote carries `figma-bridge-sliced:<md5>`
  in its importer `userData` and is skipped while the file is unchanged. Re-slicing a compacted
  render picked a faint shadow tail as its band and cut rows off on an offline re-import; lines with
  nothing drawn on them are no longer accepted as a band either.

## [0.5.0] - 2026-09-24
### Added
- **Server renders get a sprite border** (`ServerRenderSlicer`, setting `SliceServerRenders`, on by
  default). A render made at the component's size keeps its corner radius, strokes and shadows where
  an instance draws it at another size. A band of identical columns (rows) in the render becomes the
  border centre and is cut down to 2 px, averaged so Figma's dither does not streak; comparison is
  premultiplied with a 4 level tolerance. An axis with a gradient along it takes its border from the
  node geometry (radius, inside stroke, shadow reach, what draws outside the box) and keeps its pixels.
  Renders import at 100 x the scale they were made at (`FigmaImportProcessData.ServerRenderScale`)
  pixels per unit, so borders draw at design size.
- **Instances that restyle a server-rendered sublayer get their own render.** Instance `overrides`
  are read from the API (`Node.overrides`); a sublayer whose fills, strokes, effects, radius,
  opacity or visibility an instance changes is rendered under its instance-side id and its sprite
  replaces the component's in that instance.
- **Nested variant and instance swaps.** A nested instance whose component differs from the one its
  parent component was built with is replaced by the prefab of the component the node names.
- **Visual check** (`Verify.FigmaVisualCheck`, button in the Figma Bridge window). Captures a screen
  prefab at frame size in a preview scene and scores each container (a visible node with children)
  by SSIM against Figma's 1x render of the frame. Pass: 0.90, or 0.85 for a container that draws
  only text. Captures, a difference map and `report.json` go to `Library/FigmaVisualCheck/<prefab>`.

### Fixed
- Server renders were requested with `use_absolute_bounds=true`, which crops to the layout box, and
  then stretched over the render-bounds rect: outside strokes survived only at the corners, shadows
  were cut. Renders now cover the render bounds; pattern tiles alone keep the layout box.
- Instance sublayer ids (`I1:2;3:4`) are URL-escaped in render requests.
- `slice_ROW_COL` collapse wrote a border measured in design units as texture pixels and left the
  sprite at 100 pixels per unit, so a plate at any density other than 1 texel per unit lost its
  corners. The border and pixels per unit now follow the texture's density.

## [0.4.1] - 2026-09-24
### Added
- **Server-render settings** on `UnityFigmaBridgeSettings`: `AutoServerRenderScale`,
  `NativeScreenLongSide`, `ServerRenderTopLevelExports` and `ServerRenderBatchSize` (shown in the
  Figma Bridge window with the other settings).
- **Automatic render scale (opt-in, `AutoServerRenderScale`, default off).** When on and the
  document has a top-level frame whose long side is at least `NativeScreenLongSide` (default 2400,
  i.e. a 1080×2400 canvas designed at device pixels), server renders use scale 1 instead of
  `ServerRenderImageScale` — rendering such a file at ×3 only grows every texture ×9 without adding
  detail. One log line names the frame that triggered it. PATTERN tile sizing now reads the scale
  actually used (`FigmaImportProcessData.ServerRenderScale`), so tiles stay at design size either way.
- **`ServerRenderTopLevelExports` (default on = previous behaviour).** Turn it off to stop rendering
  whole top-level frames that carry an Export setting — full screens at scale 3 can make the render
  request time out (HTTP 504). The screen still imports as a prefab (`GenerateNodesMarkedForExport`),
  and the vector/shape nodes inside it are then scanned for server rendering like any other frame.
- **Troubleshooting hints in the error dialog.** A server render that still fails with 5xx/timeout
  after the retries lists the settings to check (`Server Render Top Level Exports` with the names of
  the Export frames being rendered, `Server Render Image Scale` / `Auto Server Render Scale`,
  `Server Render Batch Size`, or the node id that keeps failing). A document that fails to parse on
  an unknown enum value names the value, its type and JSON path, and points to updating the bridge
  or `Re-import from cache (offline)`.
- `FigmaApiRequestException` carries the HTTP status of a failed server-render request.

### Changed
- Server renders are requested in batches of `ServerRenderBatchSize` (default 300, as before). A
  batch that fails with 5xx or a connection error is split in half and retried; a single node that
  keeps failing is retried twice, then reported by id. 4xx errors (429, 403…) still stop at once.
- Upgrading from 0.4.0 changes nothing by default: every new setting defaults to the old behaviour.

### Fixed
- **Documents using Figma's new effect types no longer fail to parse.** `Effect.EffectType` gains
  `TEXTURE`, `NOISE` and `GLASS`, and any unknown effect type now reads as `UNKNOWN` (warned once
  per type) instead of throwing `JsonSerializationException` for the whole document. These effects
  are skipped at import, like blurs.

## [0.4.0] - 2026-09-17
### Added
- **`[ignore]` marker.** A node whose name contains `[ignore]` (case-insensitive) is pruned from
  the parsed document with its subtree, right after the JSON is read (online and from cache).
  Nothing downstream sees it: no image fill or font character is collected, no server render is
  requested, no GameObject is built, and it is absent from the page and screen lists. Any node
  type qualifies, screens and component masters included. An ignored master stays in
  `file.components`, so its instances import as regular frames with their own children. One
  log line lists what was skipped.
- **Shape nodes are server-rendered.** A childless `RECTANGLE`, `ELLIPSE`, `STAR`, `FRAME` or
  `COMPONENT` with a visible stroke, corner radius, gradient fill, or an ellipse/star shape is
  queued as a `Substitution` render and imported as a plain `Image` with that sprite
  (`FigmaDataUtils.NeedsShapeRender`). A frame with children is not rendered (its children would
  draw twice); it keeps a flat coloured `Image` and is listed in `ShapeOnlyNodes` as before.
- `Node.absoluteRenderBounds` is read from the API. A server-rendered node is sized and placed
  from it when present, so outside strokes and shadows land where Figma drew them instead of
  being squashed into the layout box.

### Removed
- **`FigmaImage`**, its shader (`Runtime/Resources/Shaders/FigmaImageShader.shader`) and its
  custom inspector. Every fill is a stock `UnityEngine.UI.Image`; the former `PlainImages`
  path is the only path. Image fills: FIT sets `preserveAspect`, TILE sets `Image.Type.Tiled`,
  a sprite with a border sets `Sliced`, FILL and CROP become `Simple` (the crop is lost).
  Prefabs generated by 0.3.x hold a missing script where `FigmaImage` was until re-imported.
- The `PlainImages` setting.

## [0.3.2] - 2026-09-08
### Added
- **Pattern fills.** A node filled with Figma's *pattern* paint (`fills[].type == "PATTERN"`,
  another node repeated across the shape) imported as a flat white `Image` because a pattern
  carries no `imageRef`. The bridge now server-renders the fill's `sourceNodeId` once
  (`ServerRenderedImages/<id>.png`, wrap mode Repeat) and draws the fill as `Image.Type.Tiled`
  (or, before 0.4.0, `FigmaImage` Tile) with the tile shrunk by `ServerRenderImageScale / scalingFactor` so it
  lands at design size. Hexagonal `tileType`s are drawn as a rectangular grid with a warning. An
  offline re-import without the render on disk logs the missing file, like a missing image fill.

### Removed
- The three action menu items added in 0.3.0 (`Tools/EZG Technical Art/Figma Bridge - Sync Document`,
  `… - Re-import from cache (offline)`, `… - Run Post-Processors (no Sync)`). The bridge is back to
  one menu item, `Tools/EZG Technical Art/Figma Bridge`, which opens the window; the three actions
  are buttons there. Scripts and MCP call `UnityFigmaBridgeImporter.SyncDocument()`,
  `SyncDocumentOffline()` and `RunPostProcessorsOnly()` directly instead of the menu paths.

## [0.3.1] - 2026-09-07
### Fixed
- `[FontManager] '<font>' has no glyph for N character(s)` was logged as an error on every
  re-import for characters the font already had. `TMP_FontAsset.TryAddCharacters` returns `false`
  and echoes the whole request as "missing" when it has nothing left to add, and the bridge took
  that at face value. Characters are now checked against the font's character table before and
  after baking; only the ones still absent are reported.
- Re-importing with some frames excluded deleted the `*.instances.json` sidecar of **every**
  screen while keeping the excluded screens' prefabs, so `Run Post-Processors (no Sync)` lost the
  instance data for them. Only sidecars whose prefab no longer exists are removed now.

## [0.3.0] - 2026-09-07
### Changed (defaults)
- `BuildPrototypeFlow` now defaults to **off**. Building the prototype flow opens the runtime
  scene and adds a `PrototypeFlowController` to its canvas, which is too large a side effect for
  a default. Existing settings assets keep whatever value they have serialized.
- Imported sprites no longer enable mipmaps (`SpriteMipmaps` = off). UI sprites are drawn at
  or near native size; mipmaps only blurred them. Wrap mode is now `Clamp` for every fill except
  the ones some node draws with scale mode TILE, which keep `Repeat`.

### Added
- **Post-processor hook.** Implement `UnityFigmaBridge.Editor.PostProcess.IFigmaImportPostProcessor`
  in any Editor assembly and it runs at the end of every import (found via `TypeCache`, no
  registration). The `FigmaImportContext` carries the settings, the document, the font map, every
  screen prefab with the component instances placed in it (recorded before the bridge strips its
  markers, so the component origin of each instance is known, nested ones included), the
  component id → prefab path map and the shape-only node list below.
- **`Run Post-Processors (no Sync)`** (window button + menu) re-runs the processors on the
  prefabs already on disk. Each import writes a `<Screen>.instances.json` sidecar beside the
  screen prefab so this works offline with the same instance data.
- **`Re-import from cache (offline)`** (window button + menu) rebuilds every output from the
  document cached by the last online Sync (`Assets/FigmaOutput.json`) and the sprites already on
  disk, without one Figma API call. Fills or server renders never downloaded are listed in one
  warning, not fetched. Use it when the seat's API quota is spent.
- `PlainImages`: every fill becomes a stock `Image` instead of a `FigmaImage`. Sprite, colour,
  visibility, `Sliced` (when the sprite has a border), `Tiled` (TILE fills) and `preserveAspect`
  (FIT fills) carry over. Stroke, corner radius, gradient and ellipse/star shapes cannot be drawn
  by a plain Image; the node still gets a flat Image and is listed in
  `FigmaImportContext.ShapeOnlyNodes` with what was lost. Done at generation time, not as a pass
  over finished prefabs, so component-instance overrides (sprite, colour) survive.
- `AddLayoutElements`: `Always` (0.2 behaviour) or `OnlyUnderAutoLayout`, which gives a
  `LayoutElement` only to children of a Figma auto-layout frame. A component instance now keeps
  one `LayoutElement` instead of gaining a second on every instantiation.
- `FontOverride`: one `TMP_FontAsset` for every text in the document. No project font search,
  no Google Fonts download; the characters the document uses are still baked into it and every
  effect material preset is derived from it.
- `TextFitMode`: `ContentSizeFitter` (0.2 behaviour) or `FixedRectAutoSize`, where an
  auto-resized text keeps a fixed rect grown by `TextWidthPadding` / `TextHeightPadding`
  (aligned edge stays put), with TMP auto-size down to half the design size and an ellipsis
  beyond that. `CharacterSpacing` exposes the value that used to be a hard-coded -0.7.
- `SpriteCompression`: `Uncompressed` (default) or `Compressed` for imported sprites.
- `ButtonNamePattern`: the rule that turned any node whose name contains "button" into a
  `Button` is now a case-insensitive regex (default `button`). Blank switches name matching off.
- `NumberDuplicateSiblings`: siblings sharing one name become `Name`, `Name_1`, `Name_2` in
  sibling order, with one summary warning per import listing every rename.
- API errors name the HTTP status and, for 429, the `retry-after` and rate-limit tier headers,
  instead of every failure reading as "check your token and url".

## [0.2.1] - 2026-09-03
### Changed
- Folder fields lost the browse button: the field is Unity's own folder object field, picked with
  its own picker or by dropping a folder in.
- A folder field now always shows the path it writes to: the folder's own path when one is set,
  the default in grey when the field is blank, or the path plus a note when the folder is not in
  the project yet.
- Field tooltips are Vietnamese: one line of description, then one example line. The two inline
  hints the folder field draws are Vietnamese too.
- The window dropped the resolved-folder summary box under the output folders, because each
  field now shows its own path.
- The Pages and Screens lists no longer sit in their own scroll boxes that shrank with the
  window. The tab has one scroll bar, the lists draw every row, and Sync Document is pinned
  below the scroll area so a long list cannot push it out of reach.

## [0.2.0] - 2026-09-03
### Changed
- Output folder defaults moved to `Assets/_Project/UI`: screens in `Screens`, components in
  `Components`, pages in `Pages`, image fills in `Sprites/<Figma document name>`. Blank fields
  use these.
- `ImageFillFolder` is now the parent folder: image fills always go in a subfolder named after
  the Figma document, so two documents imported into one project never share sprites.
- The five output folder fields are folder pickers (drag a folder or browse) instead of text.
  They still serialize as project-relative paths, so a folder that does not exist yet is created
  on import and a wiped output folder does not break the settings asset.
- A blank folder field shows the default it falls back to, greyed out, instead of an empty
  object slot; the Figma Bridge window also lists the resolved output folders under the fields.
- `Assets` itself is accepted as a folder value.

## [0.1.0] - 2026-09-03
### Added
- Initial release of `com.ezg.figma-bridge`: Figma document import into Unity as native UGUI
  prefabs, with an editor window and a settings asset driving every path and toggle.
- Configurable output folders (`ScreenPrefabFolder`, `ComponentPrefabFolder`, `ImageFillFolder`)
  so no path is fixed to one project layout.
- Selective screen import via `OnlyImportListedScreens`.
- 9-slice collapse: a plate built from `slice_*` cells imports as one sprite carrying
  `Sprite.border` instead of nine child images.
- Node-named image fills, so sprite names are stable and readable across re-imports rather than
  keyed on the Figma `imageRef` hash.
- Component-set axis-intent output: `axis-intent.json` written beside the variant prefabs.
- Figma personal access token stored per machine in `PlayerPrefs`, never in the project.
- Live Google Fonts resolution, with imported families placed in `Assets/TextMesh Pro/Fonts`.
