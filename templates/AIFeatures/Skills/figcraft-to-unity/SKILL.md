---
name: figcraft-to-unity
description: Import FigCraft screens (a `.figcraft` file) into Unity as UGUI prefabs with the EZG FigCraft Bridge (com.ezg.figcraft-bridge), which reads the file through `figcraft-cli`, skin the import onto code-built game prefabs, and prove the result matches FigCraft with the bridge's visual check. Use when asked to "import a screen from FigCraft", "bring the FigCraft UI into Unity", "re-import after the FigCraft design changed", "the screen imported from FigCraft looks wrong", "check the import against FigCraft", or when given a .figcraft file and a screen to build in Unity. Figma links and Figma files use figma-to-unity.
argument-hint: [.figcraft file and frame name]
hooks:
  Stop:
    - hooks:
        - type: command
          command: 'python3 .claude/skills/figcraft-to-unity/scripts/check_gate.py'
          timeout: 30
---

# FigCraft to Unity screens

Import only a screen or component built on an approved blockout, and only after
the owner's final pick of the real UI; without both the work is refused
(`game-ui-art-craft` §0 References, blockout, then the real UI; the hand-off:
`figma-to-unity` §Hand-off).

The reverse route, a design file rebuilt from a running Unity game, is
[references/engine-to-design.md](references/engine-to-design.md).

**The rule:** a FigCraft COMPONENT is a Unity prefab; a FigCraft INSTANCE is a
prefab instance; a COMPONENT_SET is a folder of prefabs, one per variant.
Screens contain prefab instances, not baked copies of component internals.

> **Missing `FigCraft` app or `figcraft-cli`?** Never ask the user where to download it — install the latest stable release directly from `https://github.com/storytold/figcraft/releases/latest` (website: `https://getartcraft.com/apps/figcraft`; full macOS/Windows/Linux install & MCP setup in `.claude/skills/ezg-figcraft-bridge/references/install.md`).

## The importer: com.ezg.figcraft-bridge

A clone of `com.ezg.figma-bridge` 0.8.19 that reads FigCraft directly: no Figma,
no token, no EZG Tools hub. Everything after the document is read (screens,
components, 9-slice, instances, constraints, tint, fonts, post-processors, the
visual check, "Never restart Unity") is the figma-bridge code: read
`figma-to-unity` §§ *Pages and the selection*, *Adding a screen*, *9-slice*,
*Instances and variants*, *What the importer does well*, *What it does not do*
and `.claude/skills/figma-to-unity/reference/prefab-contract.md`. The package README lists settings and
behaviour; its CHANGELOG is the list of fixed defects.

| Step | How |
|---|---|
| Source | **File**: a saved `.figcraft`, read headless through `figcraft-cli mcp` (no app). **App**: the file in front in the FigCraft app (`--control <port>`), unsaved changes included; image fills still come from the saved file |
| Document | one `inspect_document`, converted to the importer's REST shape (`Source/FigCraftToRest.cs`), cached in `Library/FigCraftBridge/FigCraftOutput.json`. What `inspect_document` leaves out (text `features`, vertical alignment `align_v`) is read from the archive's `document.json` |
| Renders | FigCraft `export` of each node the bridge does not draw, at 1x, shadows and outside strokes included |
| Image fills | straight from the archive (`images/<sha256>`) |
| Visual check | reference = FigCraft's export of the frame; crops FigCraft / Unity / difference in `Library/FigCraftVisualCheck/<screen>/`; pass SSIM ≥ 0.85 per container, ≥ 0.75 for text |

Ids: a layer keeps its id (`12`); a page becomes `0:<page id>`; a layer inside
an instance becomes `I<instance>;<master layer>`, paired with the master's layer
at the same place.

Settings asset `Assets/FigCraftBridgeSettings.asset`: the file path (relative to
the project), screens and components page names (`Screens`, `Components`),
`AssetsRootFolder`, `OnlyImportListedScreens`, `FontOverride` or a font folder
(turn off the Google Fonts download when the game has its fonts),
`GammaVertexColors` and `CompensateLinearAlpha` (both on; they matter only in a
Linear project). Menu: **Tools > EZG Technical Art > FigCraft Bridge**;
**Re-import from cache (offline)** rebuilds from the cached document without
FigCraft.

## Run it headless

The window is for people; agents run the package's `Tools~` scripts at the
project root through `scripts/bridge_tool.py`, which picks the version the
manifest pins (a local `file:` folder, else `Library/PackageCache`). No project
wrapper is needed; project flags go on the command line.

```bash
T=.claude/skills/figcraft-to-unity/scripts/bridge_tool.py
python3 $T figcraft_import.py [Screen-A,Screen-B | --all | --list]     # only screens that changed; none → Unity not opened
python3 $T figcraft_skin.py Screen-A --art-folder <tracked folder> --git-add [--file <x.figcraft>] [--prune off|delete]
python3 $T figcraft_bindtags.py Screen-A --file <x.figcraft> --art-folder <folder> [--write]
python3 $T figcraft_text_clearance.py <captures>/*.json [--json out.json]
python3 $T figcraft_kitlib.py publish --kit <kit.figcraft> | update <cluster.figcraft>… | relink <file>… | restore <before> <file> [--write]
python3 $T figcraft_gamma.py --root <Assets folder> [--fix]
```

- Import hashes each screen (its subtree, the components, styles, variables and
  images it uses, salted with the bridge version) and skips unchanged screens;
  a screen that fails its check keeps its old hash and is retried.
- With an Editor open on the project the scripts hand it a request (it runs when
  idle); else one batch Unity runs, with a time limit, and files Unity rewrites
  on open are put back (`--restore <path>`, only those clean before the run;
  `--clean <path>` deletes leftovers; `--build-target` for the project's
  platform).
- Exit 0 = done and every check passed, 1 = a screen failed, 2 = could not run.
- Run imports in your own checkout or worktree, never while a script is being
  edited (a domain reload kills the import).

## Skin: the import is a drawing

The bridge writes raw prefabs (no controller, every fill an `Image`). A game
whose screens are built by C# builders (controllers, buttons, runtime fields)
keeps those prefabs and takes only the look: a skin pass copies rect, sprite and
text style from the imported prefab onto the matching game node and keeps every
game component and reference.

- Map by tags in FigCraft `plugin_data` (`node.set {pluginData: {...}}`): on the
  screen frame the game prefab path and a keep list of game nodes left as they
  are (runtime backdrops, cheat menus); on a layer the game node path from the
  prefab root, or a suffix relative to the nearest tagged ancestor (kit masters
  carry their own tags such as `Label`, `Icon`); a `rect`-only tag sets the rect
  and keeps the game's sprite. Untagged layers are decor copied under the
  nearest tagged game node with a prefix.
- Save the game prefab only when every tag resolves on both sides and nothing
  points into the import folder (copy used sprites to a committed folder, named
  by content hash). Re-running a builder drops the skin: skin again after it.
- What the skin must handle, each found on real screens:
  - Game graphics absent from the design are disabled (the component, not the
    GameObject); an image kept only for raycast stays as a clear hit area.
  - A parent with a LayoutGroup drives the child: give it a LayoutElement of the
    design size instead of setting its rect.
  - An `AspectRatioFitter` on the game node overrides the design rect at
    runtime: turn it off when the design rect wins.
  - A FigCraft clip frame imports as Image + `Mask` with the graphic hidden:
    copy the Mask too, or the frame's white image covers the area.
  - A `rect`-only node keeps the game's rotation (a chevron flipped 180°), set
    around a centred pivot so the rect does not shift.
  - Legacy `Text` in old templates: font = the TTF behind the TMP font asset
    (read `m_SourceFontFileGUID`), turn off its old Shadow / Outline / Gradient.
  - Anchors: a design built at one frame size has top-left constraints
    everywhere. Turn them into stretch, top-centre or bottom-centre by where the
    block sits in its full-frame parent; then on a short safe area (notched
    phones, 9:19.5) the top and bottom halves overlap: put one scale-to-fit
    component on the highest page that holds such blocks, scaling it evenly when
    its parent is shorter than the design height.
  - Text case: game strings come from localisation, so an upper-case design
    style becomes TMP `UpperCase` on the game text, never baked characters.
  - Wrap: a design text box at least 2.2 × its font size tall wraps on the game
    text, which is longer than the sample text.
- `--git-add` stages the untracked sprites, materials and assets the saved
  prefabs point to: a prefab that lands without them is a white box on every
  other checkout.
- A screen whose prefab code wired: `figcraft_bindtags.py` writes its `bind` /
  `component` tags from a dry-run skin's field list (print first, `--write`
  after reading the plan).

## The loop and its gates

One screen: edit the FigCraft file → skin → shoot the running game → gates →
review. Proof is shot at the commit being reported, in your own Unity.

- **Shots:** in play mode, through an execute-code tool,
  `FigCraftBridge.Editor.Capture.UiStateShots.Run(dir, state, walkRoot,
  walkKey, devices, beforeShot, width, height)`: one Game view shot at the
  design size plus a live capture of `walkRoot` into
  `Library/FigCraftBridge/capture-live/<walkKey>.json`; `devices`
  (`UiStateShots.FoldedAndUnfolded`, or `"<Device Simulator name>#<screen>"`)
  adds device shots for the owner. Read `<state>.safearea.log`: an `OFF` line
  or `NOT MATCHED` makes the shot unfit.
- **Captures without play mode:** `UiCapture.Run` in batchmode on prefabs
  (`FCB_CAPTURE_JOB` = job JSON).
- **Text gate:** `figcraft_text_clearance.py` on the live captures, exit 0
  before any director pass. Its floors are flags (`--min-v`, `--min-h`,
  `--center`); a project that sets other floors writes them in its own art
  rules and passes them.
- **Kit library:** masters live in one kit file, screens are instances of it.
  FigCraft drops instance children's plugin data (the skin tags) and their own
  text runs when a master changes or a file takes a library update:
  `figcraft_kitlib.py update` takes updates and puts them back (rolls back and
  exits 1 when it cannot); after a master edit in place, `restore` from a copy
  saved before the edit. `relink` before every commit: MCP saves write
  absolute library paths.

## Text rules for the round trip

- **Kerning off on both sides.** TMP font assets usually store no pair
  adjustments, so Unity does not kern while FigCraft kerns by default; FigCraft
  text came out 5–14 % narrower. Set `features: {kern: false}` on every text
  style and text layer in the design file. The bridge warns once per font when a
  kerned text maps to a font asset without pairs.
- **Auto line height** is the font's own line height in FigCraft; the bridge
  reads it off the TMP font asset (fixed in 0.1.4).
- **Wrap follows `textAutoResize`.** Auto-width text never wraps in Unity; a
  fixed box less than two lines tall does not wrap either. A box meant to wrap
  gets a fixed width and `textAutoResize: "height"` in FigCraft.
- **Fonts:** install the game's font files on the machine before the FigCraft
  MCP server starts (a running server keeps rendering fallbacks); a condensed
  face is its own family, never mapped onto the base family.

## Linear colour space

FigCraft blends in sRGB, a Linear Unity project in linear light. The bridge
compensates: each screen root gets its own Canvas with
`vertexColorAlwaysGammaSpace` (dark colours keep their 8-bit channels),
translucent layers and soft textures get fitted alphas or `_linalpha` copies.
The game's own canvases need the same flag, including nested and runtime-added
ones, and every UI shader must honour `_UIVertexColorAlwaysGammaSpace`: a dark
fill a few steps off its token (#190F07 shown as #160D0D) is that flag off, not
the capture.

## Verifying: the round trip

1. **Baseline.** Import, check; keep the scores.
2. **Look.** Open each low crop (FigCraft | Unity | difference) and name the
   defect class.
3. **Read the data first.** The node in `FigCraftOutput.json` and in FigCraft
   (`get_node`, or `figcraft-cli convert`). A wrong value in the JSON is a
   conversion fix (`FigCraftToRest`); a right value built wrong is an importer
   fix. Both are bridge fixes with a test screen.
4. Geometry parity is not colour parity: sample each skinned fill in the game
   and in FigCraft at the same canvas point and compare with the token.
5. **At least 3 rounds** on a bridge change; the last starts from a clean
   output folder and matches the previous round.

**The gate.** A Stop hook (`scripts/check_gate.py`) blocks a turn's end once
when a local `file:` bridge's `.cs` changed in the session and no passing visual
check is newer. In `agy` sessions, frontmatter `Stop` hooks are not run
automatically unless bridged by `hook-bridge.py`, so run
`python3 .claude/skills/figcraft-to-unity/scripts/check_gate.py` explicitly
before finishing a bridge edit.

## Fix the bridge, do not work around it

The bridge is EZG's tool and still young: a defect or an improvement found while
importing is fixed in the package source (monorepo `ezg-packages`,
`packages/com.ezg.figcraft-bridge`) at once: version bump, `CHANGELOG.md` line,
commit on `main`, push publishes; then raise the version in the game's
manifest. Test it first through a local `file:` reference that does not land.
Agent routes (batch, MCP, API) come before window UI. A feature figma-bridge has
and the clone lacks is ported from it. A project-side workaround names the
bridge gap it covers, so it can be removed once the bridge is fixed.

## Known gaps

The package CHANGELOG lists what is fixed; open as last checked:

- A vector path with a bevel stretched sideways keeps its bevel in Unity (9-slice
  border) while FigCraft scales it: build masters from rects and slices, not
  stretched paths.
- A translucent glow loses its layer opacity: keep the alpha in the gradient
  stops.
- Gradient handles come from FigCraft's `from` / `to` / `width`.
- Style runs are read, but one font is drawn per text; prototype links are not
  read.

## Older route

Before the package existed, a FigCraft file went in through figma-bridge's
offline re-import: `scripts/figcraft_to_rest.mjs` wrote `Assets/FigmaOutput.json`
plus fills and renders, and `scripts/figcraft_roundtrip.py` imported and scored.
Use it only in a project that has figma-bridge and cannot take the FigCraft
package.

## Definition of done

- The headless import exits 0 on the screen and its visual check passes.
- The import logs no missing fill, render or font warning.
- A skinned game prefab saved with every tag resolved, captured in the running
  game beside the FigCraft export.
- The FigCraft file is the source: no change made only in the prefab.
