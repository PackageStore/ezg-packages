# EZG FigCraft Bridge

Imports a FigCraft design file into Unity as native UGUI prefabs:
screens, components, variants, image fills, renders and fonts, driven from an editor window and
a settings asset. Cloned from `com.ezg.figma-bridge` 0.8.19: everything after the document is
read (prefab building, 9-slice, instances, tint, fonts, post-processors, the visual check) is the
same code; the Figma REST API, the access token and the EZG Tools hub are gone.

## Install

Feature Hub (**Ezg > Feature Hub**, UPM Packages tab), or add it directly:

```json
"scopedRegistries": [
  { "name": "Easygoing code base", "url": "https://upm-registry-worker.developer-a1f.workers.dev", "scopes": ["com.ezg"] }
],
"dependencies": { "com.ezg.figcraft-bridge": "0.1.15" }
```

Requires Unity 6000.3 or newer and FigCraft's command-line tool `figcraft-cli` (found in
`~/.local/bin`, `/opt/homebrew/bin`, `/usr/local/bin` or `PATH`, or set **FigCraft CLI Path**).
It can sit beside `com.ezg.figma-bridge` in one project: its own namespace (`FigCraftBridge`),
assemblies, menu, settings asset (`Assets/FigCraftBridgeSettings.asset`) and cache paths.

## Setup

1. Open **Tools > EZG Technical Art > FigCraft Bridge**.
2. **File**: pick the `.figcraft` file (stored relative to the project, e.g. `Design/game.figcraft`).
   **FigCraft app**: start FigCraft with `--control 7979` and open the file; the import reads the
   file in front, unsaved changes included (image fills still come from the saved file).
3. Press **Refresh from file**, pick screens and components, then **Sync from .figcraft file**.

Screens come from the page named `Screens`, components from `Components` (both settable).

## Headless import (agents, CI)

The window is for people; agents and CI import without it.

```bash
python3 <bridge>/Tools~/figcraft_import.py                # only the screens that changed; nothing changed = Unity is not opened
python3 <bridge>/Tools~/figcraft_import.py Screen-A,Screen-B
python3 <bridge>/Tools~/figcraft_import.py --all
python3 <bridge>/Tools~/figcraft_import.py --list         # print which screens changed
```

`<bridge>` is the package folder (`Library/PackageCache/com.ezg.figcraft-bridge@<hash>`, or the path
of a `file:` reference). Run it from the project root with no Editor open on the project. The script
hashes each screen frame outside Unity with `figcraft-cli convert` (~0.2 s): its layer subtree without
the frame's canvas position, every component it uses (transitively), the styles and variables it
names and its image hashes, salted with the bridge version. It then runs Unity in batchmode for the
changed screens only, prints a timing table and each screen's visual check, and records the hashes of
the screens that passed in `Library/FigCraftBridge/import-state.json`; a failing screen is retried on
the next run. Exit 0 = imported and every check passed; 1 = import error, low check or time-out
(90 s + 9 s per screen, at least 180 s; a log silent for 180 s is a hang); 2 = could not run.
`--help` lists the rest: `--file`, `--offline`, `--no-check`, `--seed`, `--build-target`, `--restore`
(files Unity rewrites on open, put back from git when they were clean before), `--clean`, `--json`.

Underneath is the batch entry `FigCraftBridge.Editor.Batch.FigCraftBatch.Import`
(`-batchmode -executeMethod`), driven by environment variables: `FCB_FILE`, `FCB_SCREENS` (comma
separated; empty = every screen), `FCB_ROOT`, `FCB_OFFLINE=1`, `FCB_CHECK=0`, `FCB_REPORT`. It writes a
JSON report (`Library/FigCraftBridge/batch-report.json`: per screen the prefab, pass, lowest score,
failing containers and crop folder, plus read / import / check seconds) and exits with the same
codes. Every override lives in memory: the settings asset on disk is left byte for byte as it was.
In an open Editor (an agent through Unity MCP) call `FigCraftBatch.RunAsync(new FigCraftBatch.Options { ... })`,
which returns the same report.

## Skin target: put a design on an existing game prefab

An import makes a new prefab that is only the drawing. When the game's screen is a prefab built by code or by
hand (controllers, buttons, serialized references, runtime fields), skin it instead: the imported screen's rects,
images, text styles, masks and alpha go onto the game prefab, and the game's components, references, text content
and localization stay.

```bash
python3 <bridge>/Tools~/figcraft_skin.py Screen-A,Screen-B --art-folder Assets/Game/UI/Skin
python3 <bridge>/Tools~/figcraft_skin.py Screen-A --art-folder ... --no-import --dry-run   # match and report only
```

Tag the design with FigCraft plugin data:

| Where | Key | Value |
|---|---|---|
| screen frame | `unity` | game prefab path (`Assets/.../screen_x.prefab`) |
| screen frame | `unityKeep` | game nodes left as they are, comma separated paths |
| layer | `unity` | game node: path from the prefab root (`screen_x/Panel/Title`), or relative to the nearest tagged ancestor (`Title`, found by name suffix) |
| layer | `skin` | `rect`: take only the rect; the game sprite and rotation stay |
| layer | `component` | components the game node must have, comma separated (`Button`, `TextMeshProUGUI`, `ScrollRect`, `Toggle`, or a full type name); added when missing |
| layer | `bind` | serialized fields the node fills, comma separated: `field` (a component on the prefab root, else on the node's nearest ancestor that has it), `Type.field` (the nearest component of that type; Unity's `m_Field` form is found too, e.g. `ScrollRect.content`), `field[i]` (one element), `field[]` (the whole array, in layer order) |
| layer | `active` | `design`: the layer's visibility turns the game node on / off (template parts a screen hides); without it a hidden layer leaves the on / off state to the game |

FigCraft is the only source of layout: a tagged layer whose game node is missing makes it (a RectTransform child
named by the tag's last segment, under the node the rest of the tag names; `--no-create` turns this off). A made
node whose layer is a text gets a `TextMeshProUGUI` with FigCraft's sample text; a made or `component`-tagged
`Selectable` targets its own Graphic, or a clear touch area when it has none. `bind` sets each field with the node's
GameObject or its component of the field's type (`SerializedObject`); a field that does not exist, is not a
reference, takes a type the node lacks, or is bound by two layers fails the screen and nothing is saved. Fields
marked `[FigBind("expected/path")]` (`FigCraftBridge.Runtime.UI.FigBindAttribute`, or any attribute class of that
name) that stay empty are listed as `unbound`.

Every game node a layer lands on gets `FigCraftBridge.Runtime.UI.FigCraftNodeId` (frame id + layer id). The next
skin of that frame matches by id first and by the `unity` tag after, so a layer renamed, moved or re-tagged in
FigCraft keeps its game node and its references. `--list-fields` reports each layer's game node and every field of the game's
own components that references a node of the prefab (`layerMap`, `fieldRefs`), to write the `bind` / `component` tags
of a screen that code wired. A marked node no layer takes is an orphan: listed, and with
`--prune off` turned off or `--prune delete` deleted when its layer is gone (never a node without a mark, a kept
node, or one that holds a node the design still uses).

What a skin does, per tagged layer: the game node gets the layer's rect (in a parent's layout group: a
`LayoutElement` of that size, and the group takes its cell size, spacing, start corner, column or row count and
padding from where the FigCraft cells sit; an `AspectRatioFitter` is turned off), its Image (sprite, colour, type, material;
a game `Filled` image keeps how it fills), `Mask`, `CanvasGroup` alpha and text style (font, size, colour,
gradient, case, alignment, spacing, wrap; a legacy `Text` gets the project TTF whose family is the design's).
Untagged layers under it are copied in as `fc_` decor, in FigCraft's order (a game prefab that is a Prefab Variant: decor its base already holds is updated in place as overrides, never stacked); game graphics the design has no layer
for are turned off, or kept as a clear touch area when they take touches. A second run first removes the earlier
`fc_` decor. Assets the game prefab now uses from the import folder are copied into `--art-folder`, named by a hash
of content and import settings, so the prefab never points into the import output. Two visible layers naming one
game node fail the screen; a hidden one loses to a visible one.

Screen anchors: on a frame of the design size (`--design WxH`, default the most common frame size on the screens
page), a layer left on FigCraft's default constraint (top-left) inside a parent that spans the frame is anchored
by position: spanning the frame stretches, otherwise centred horizontally and anchored to the bottom when its
centre is in the lower half (bottom pivot), to the top otherwise. A constraint set in FigCraft wins. The highest
layer holding such blocks gets `FigCraftBridge.Runtime.UI.FrameFit`, which scales the page evenly when the safe
area is shorter than the design height (notch phones), so top and bottom blocks never overlap.

The script imports the screens first (`figcraft_import.py`, unless `--no-import`), writes a job
(`Library/FigCraftBridge/skin/job.json`), runs the batch entry `FigCraftBridge.Editor.Skin.FigCraftSkin.Run`
(`FCB_SKIN_JOB` = job path) and prints each screen's report (`<output>/<screen>.report.json`: unresolved tags,
bind and component errors, references left in the import folder, made nodes, bindings, unbound `[FigBind]` fields,
orphans, warnings, layout notes, turned-off graphics, rect error). Exit 0 = every tag found, every bind set and no
reference left; 1 = a screen failed (its prefab is not saved); 2 = could not run. `--keep-name`
(game node names never touched), `--wrap-min-lines`, `--restore`, `--clean`, `--build-target`, `--json` as above.
`--git-add` stages the untracked sprites, materials and assets the saved game prefabs point to (read on through new
`.mat` / `.asset` files), so a skinned prefab never lands without its art (a white box on every other checkout).
Both scripts run in ONE Unity pass (`FigCraftBridge.Editor.Batch.FigCraftPipeline`: imports of every `--file`,
the skin, an `--after` static method): with the project open in an Editor they drop a request in
`Library/FigCraftBridge/requests/` that the Editor runs when idle (not compiling, not in Play mode), else one batch
Unity runs it (`--batch` forces that). Direct calls: `FigCraftSkin.SkinJson(jobJson)`, `FigCraftBatch.RunAsync` /
`FigCraftBatch.Start`, `FigCraftPipeline.Start(requestPath, done)`.

## Agent loop tools: tags, captures, gates, kit library

The loop one screen goes through: edit the FigCraft file → skin → shoot the running game → gates → review. These
tools serve that loop; every one is headless and project-neutral (paths and floors are flags).

```bash
python3 <bridge>/Tools~/figcraft_bindtags.py Screen-A --file Design/Menus.figcraft --art-folder Assets/Game/UI/Skin [--write]
python3 <bridge>/Tools~/figcraft_text_clearance.py Library/FigCraftBridge/capture-live/*.json [--min-v 8 --min-h 12 --center 6] [--json out.json]
python3 <bridge>/Tools~/figcraft_kitlib.py publish --kit Design/Kit.figcraft      # then, per screen file:
python3 <bridge>/Tools~/figcraft_kitlib.py update Design/Menus.figcraft           # takes the library update, puts lost tags back
python3 <bridge>/Tools~/figcraft_kitlib.py relink Design/Menus.figcraft           # library paths relative again (before commit)
python3 <bridge>/Tools~/figcraft_kitlib.py restore before.figcraft Design/Kit.figcraft [--want want.json] [--write]
```

- **`figcraft_bindtags.py`**: a screen whose game prefab was wired by code gets its `bind` / `component` tags from a
  dry-run skin with `--list-fields` (each game field that references a prefab node → the layer that lands on that
  node). Prints the plan; `--write` writes the tags into `--file`.
- **`UiCapture`** (`FigCraftBridge.Editor.Capture`): a UGUI tree to JSON (rects, sprites with rect and 9-slice border,
  texts with font, size, colour and glyph ink box, shadows, canvas-group alpha, nested prefab chains). Prefabs headless:
  `-executeMethod FigCraftBridge.Editor.Capture.UiCapture.Run` with `FCB_CAPTURE_JOB` = a job JSON (`output`,
  `frameWidth`, `frameHeight`, `render`, `items[] {key, prefab, keepRootSize, width, height}`); live in play mode:
  `UiCapture.WalkLive(root, key, jsonPath)`.
- **`UiStateShots.Run(dir, state, walkRoot, walkKey, devices, beforeShot, width, height)`**: proof of one screen state in
  play mode, for an execute-code tool. One Game view shot at the design size (the fixed resolution is found or added
  by size, never a per-machine index), plus a live `UiCapture` of `walkRoot` into `Library/FigCraftBridge/capture-live/`;
  `devices` adds Device Simulator shots (`"<friendly name>#<screen index>"`; `UiStateShots.FoldedAndUnfolded` = a
  foldable phone folded and unfolded). Each step waits until the player screen and safe area match the target and hold
  still, hides dev overlays (`UiStateShots.HiddenNodeNames`), finishes running tweens and keeps every ScrollRect where
  the first shot had it; `<state>.safearea.log` gives each shot's safe-area rects, `<state>.done` lists the files.
- **`figcraft_text_clearance.py`**: the text gate over captures. Fails a text whose ink comes closer than `--min-v` /
  `--min-h` px to the face of the button or box it sits in, sits more than `--center` px off its centre, leaves its
  box, or overlaps an icon. Sprite faces are measured from the art (Pillow); `--insets` / `--rules` JSON give measured
  insets or per-path floors for art the scan reads wrong. Exit 0 = clean.
- **`figcraft_kitlib.py`**: a kit library file holds the masters; screen files hold only instances. FigCraft drops
  instance children's plugin data (the skin tags) and per-run text styles when a master changes or a file takes a
  library update: `update` snapshots tags and own text first, takes the update, puts them back by id or layer path
  and reads them again (still wrong → the file is put back, exit 1; `--drop-lost` accepts layers the kit deleted).
  `restore` does the same between two saved copies of one file after a master edit. `relink` turns absolute library
  paths (MCP saves write them) into relative ones, mapping a path in another checkout or worktree onto this one.

## Regression suite before a version raise

`Tools~/figcraft_bridge_regress.py` imports a fixed fixture of 30 frames (one per class of bridge defect met so far:
glyph ink, wrap, kerning, 9-slice, bevels, paint, glow, rotation, constraints, auto layout, gamma, hidden layers,
library masters, round plates, zero-height lines, text opacity, icon scale, near wrap, `[ignore]` groups, slots,
resized pills, three skins, deep overrides, variable modes, image crops, text runs) with one bridge version, runs the
visual check plus prefab checks, imports a second time to check the object ids, and compares against a baseline run. Raise the version a project pins only when the new one passes.

```bash
python3 <bridge>/Tools~/figcraft_bridge_regress.py 0.1.48                                  # baseline run
python3 <bridge>/Tools~/figcraft_bridge_regress.py 0.1.49 --baseline 0.1.48                # exit 0 = no container worse
python3 <bridge>/Tools~/figcraft_bridge_regress.py ~/ezg-packages/packages/com.ezg.figcraft-bridge --baseline 0.1.48
python3 <bridge>/Tools~/figcraft_bridge_regress.py build                                   # rebuild the fixture only
```

- Runs in the Unity project of the current folder (`--project`): a git repo with TMP Essential Resources, a bridge
  settings asset, no Editor open on it and no uncommitted change under `Packages/`. It writes the bridge under test into
  the manifest, runs that version's own `figcraft_import.py` and `figcraft_skin.py`, then puts `Packages/` back from git
  (`--keep-manifest` keeps it). Screens land where the settings asset puts them; the skin's game prefabs in
  `Assets/_BridgeRegress` (removed after the run).
- The fixture is built with figcraft-cli into `Library/BridgeRegress/fixture/` on the first run and again when the
  fonts or panel art change. Fonts: `--display-font` (Bold, default `Cinzel`) and `--body-font` (SemiBold, default
  `EB Garamond`) must be installed for FigCraft and reachable for the bridge (a project font or the Google Fonts
  download). `--panel-art` gives a 72 px 9-slice image (border 24); without it the script draws one.
- Unity flags pass through to the bridge scripts: `--build-target`, `--unity`, `--settings`, `--restore`, `--clean`.
- Output: `Library/BridgeRegress/<label>.json` (`<label>` = the version, or `<version>-<commit>[-dirty]` for a folder)
  and a FigCraft | Unity | diff sheet `<--proof-dir>/<label>.webp`. Exit 0 = every frame and check passes, 1 = a
  failure, 2 = could not run.

## Gamma vertex colours across the project

An import turns `Canvas.vertexColorAlwaysGammaSpace` on for the screens it writes; in a Linear project every other UI
canvas of the game needs it too, or dark colours lose their channels. Audit (and fix) the whole project headless:

```bash
python3 <bridge>/Tools~/figcraft_gamma.py [--root Assets/Game] [--fix]
```

It lists canvases in prefabs and scenes with the flag off (`--fix` turns it on and saves them; a canvas inside a
nested prefab instance is fixed in its own prefab), scripts that make a canvas at run time without setting it
(`file:line`, fixed by hand), and UI shaders that ignore `_UIVertexColorAlwaysGammaSpace` (the shader file and the
files it includes are read), with their materials and users. Report: `Library/FigCraftBridge/gamma-audit.json`;
exit 0 = nothing left, 1 = findings, 2 = could not run. Batch entry `FigCraftBridge.Editor.Gamma.GammaAudit.Run`
(`FCB_GAMMA_ROOTS`, `FCB_GAMMA_FIX=1`, `FCB_GAMMA_REPORT`); in an open Editor `GammaAudit.Audit(roots, fix)` (scenes
are checked in batch mode only).

## How it reads FigCraft

| Step | FigCraft call |
|---|---|
| Document | one `inspect_document` (every page, full depth) through `figcraft-cli mcp`, converted to the importer's REST-shaped document (`Source/FigCraftToRest.cs`) and cached in `Library/FigCraftBridge/FigCraftOutput.json` |
| Renders (vectors, ellipses, booleans, shapes with stroke, radius, gradient or effect) | FigCraft's own `export` of each node to PNG at 1x, shadows and outside strokes included |
| Image fills | read straight from the `.figcraft` archive (`images/<sha256>`), no export |
| Visual check reference | `export` of the screen frame at its layout box |

Ids: a FigCraft layer keeps its id (`12`); a page becomes `0:<page id>`; a layer inside an
instance becomes `I<instance>;<master layer>`, paired with the master's layer at the same place,
so overrides and swaps resolve against the component prefab.

Known gaps (improve in later versions): rotated layers use FigCraft's x/y as the transform origin;
gradient handles come from FigCraft's `from`/`to`/`width`; per-character text styles are not read;
no prototype links are read from FigCraft interactions.

A file that uses a FigCraft library (`library.add` / `library.place`) is self-contained: FigCraft keeps read-only
copies of the library masters on a hidden page, `Library components`, and the bridge reads that page as a source of
components like any other. figcraft-cli 0.19+ runs headless confined to automation roots: the bridge passes the
project folder (write) and the file's folder (read).

## Settings

The settings asset drives every path and toggle. The fields below sit in closed foldouts of the window. The fields worth knowing:

| Field | Controls | Foldout |
|---|---|---|
| `AssetsRootFolder` | root for every generated asset; blank = `Assets/_Project/UI` | Output Folders |
| `ScreenPrefabFolder` | where screen prefabs are written; blank = `<root>/Screens` | Output Folders |
| `ComponentPrefabFolder` | where component prefabs are written; blank = `<root>/Components` | Output Folders |
| `PagePrefabFolder` | where page prefabs are written; blank = `<root>/Pages` | Output Folders |
| `ImageFillFolder` | parent of the sprite folders; image fills go in `<folder>/<document name>`; blank = `<root>/Sprites` | Output Folders |
| `OnlyImportListedScreens` | import just the named screens instead of every frame | main view |
| `CollapseSliceGrids` | collapse a 9-slice plate into one sprite with borders | Layout & Nine-Slice |

## Behaviour worth knowing

These are on by default and shape the output:

- **9-slice collapse.** A plate built as a grid of `slice_*` cells is imported as a single
  sprite carrying `Sprite.border`, not as nine child images.
- **Node-named image fills.** Sprites are named after the node and its owner rather than the
  image hash, so a re-import produces stable, readable asset names. A fill whose art
  is already on disk under one of its names keeps that file, so new art in FigCraft never renames
  (or swaps the art behind) the sprites that were there before it.
- **Stable object ids on re-import.** A component, screen or page prefab keeps the object id of
  each node that stayed at its place (same name path, same order among same-named siblings), even
  when many nodes share one name, so overrides other prefabs hold on it stay on that node. The
  component instances placed in it keep their ids too. Placed instances carry no override that only
  repeats the component's own value.
- **Text style runs.** Characters in another size, colour, weight or slant than the first one become
  TextMeshPro rich text tags; the component itself has the first character's style.
- **Image crops.** A FILL or crop-mode image fill that shows part of its image gets a cropped copy
  beside the fill (`_cover-…`, `_crop-…`).
- **`[ignore]` nodes.** A node whose name contains `[ignore]` (any case) is dropped from the
  document with its whole subtree before anything else runs: no sprite, no server render, no
  GameObject, not in the screen list. An ignored component master leaves its instances in place;
  they import as regular frames with their own children.
- **Plain `Image` output.** Every fill is a stock `UnityEngine.UI.Image`; there is no bridge
  image component or shader. A childless node with a stroke, corner radius, gradient, ellipse or
  star is server-rendered once and imported as a sprite sized to its render bounds. A frame with
  children that carries one of those keeps a flat coloured Image and is listed in
  `FigmaImportContext.ShapeOnlyNodes` for a post-processor.
- **Tint.** A layer that paints in one RGB imports as a white sprite and its colour goes in
  `Image.color`, so recolouring it in FigCraft or by variant changes a colour override, not a sprite.
  A server-rendered layer is **not** tinted when anything in it has a gradient, an image, pattern,
  video or shader paint, more than one RGB across its paints, any visible effect, a mask, a
  non-normal node or paint blend mode, or text with per-range styles; nor when it has no visible
  paint at all, or the node is also exported or is a pattern source. A frame shape (a frame with
  children whose own fills and stroke the bridge draws) is **not** tinted when the fills and stroke
  it draws are not one SOLID RGB (a gradient, two colours), or when it has a visible inner shadow
  that is not black or whose blend mode is not normal: a shape with a coloured inner shadow keeps
  a baked sprite. For a frame shape, children, masks, node and paint blend modes, shader fills, an
  `OUTSIDE` stroke and other effects (drop shadow included) are not read. A layer that is not
  tinted keeps its coloured sprite.
- **Pattern fills.** A *pattern* paint (a node repeated across a shape) has no bitmap of
  its own; the bridge renders the source node once in FigCraft into `ServerRenderedImages/` and draws
  the fill as a tiled `Image` at design tile size. One render per distinct source.
- **Axis-intent output.** A component set writes `axis-intent.json` beside its variant prefabs
  recording each variant axis. Variants are separate prefabs; there is no runtime state code.
- **Fonts.** Font families named by the document are fetched from Google Fonts and placed
  in `Assets/TextMesh Pro/Fonts`. A family Google does not serve needs a substitute set in the
  settings asset (`FontOverride` for every text, `FontAliases` for one family).

## Post-processing and offline work

The prefabs the bridge writes are raw output: no controller, no project templates, every fill
an `Image`. A project shapes them into its own screens with a **post-processor**:

```csharp
using FigCraftBridge.Editor.PostProcess;

public sealed class MyScreenBuilder : IFigmaImportPostProcessor
{
    public int Order => 100;
    public void OnDocumentImported(FigmaImportContext ctx)
    {
        foreach (var screen in ctx.Screens)           // raw screen prefab + its component instances
            foreach (var instance in screen.Instances) // NodeName, HierarchyPath, ComponentPrefabPath, SourcePathChain
                { /* map instance.ComponentPrefabPath to a project template, build a variant, ... */ }
    }
}
```

Drop the class in any Editor assembly; `TypeCache` finds it. It runs at the end of every
`Sync Document`, and again from **Run Post-Processors (no Sync)** without calling FigCraft:
each import writes a `<Screen>.instances.json` sidecar beside the screen prefab carrying the
instance data the prefab itself no longer holds once the bridge markers are stripped.

**Re-import from cache (offline)** rebuilds the whole output from
`Library/FigCraftBridge/FigCraftOutput.json` (the document the last Sync read) and the sprites
already on disk, without calling FigCraft. Use it to iterate on settings.

Settings worth knowing:

| Setting | Use it when |
|---|---|
| `AddLayoutElements = OnlyUnderAutoLayout` | nothing reads the per-node `LayoutElement`; only children of auto-layout frames keep one. |
| `FontOverride` | the project has one font and the design's family should never be downloaded. |
| `FontAliases` | a design family is drawn in Unity with another font asset: a family extended for one language (`Cinzel Viet` → `Cinzel-Bold SDF`, whose fallback list holds the extra glyphs). |
| `TextFitMode = FixedRectAutoSize` | the real font differs from the design's, so auto-resized labels need a padded fixed rect and TMP auto-size instead of a `ContentSizeFitter`. |
| `StretchWrappedText` | the kit's texts are components of one text: game code sizes the component's box and the text follows, with no `ContentSizeFitter`. Needs `TextFitMode = ContentSizeFitter` and `EnableAutoLayout` off. |
| `IconShapeLayer = "Shape"` | icons are components of one image layer with that name, drawn a margin inside the box: the layer covers the whole box, its sprite holds the margin, and a sprite set at run time fills the box. The margin is whole pixels of the image: art of fewer pixels than its box shows up to a third of a pixel off. |
| `ButtonNamePattern = ""` | the project adds its own Button stack; the bridge must not guess buttons from names. |
| `NumberDuplicateSiblings` | bindings resolve nodes by name and the design has two siblings with one name. |

## Companion skill

`figcraft-to-unity` drives this package from Claude Code and checks the import against
FigCraft's render; its `scripts/bridge_tool.py <script> [args]` runs a `Tools~` script of the version the project's
manifest pins, so a project needs no wrapper of its own.

## Licence

MIT. See [LICENSE](LICENSE) for the full notice and copyright holders.
