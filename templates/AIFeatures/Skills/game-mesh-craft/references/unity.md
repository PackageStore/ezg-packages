# Unity

Unity import contract, settings, traps, proof and optimization for meshes, rigs and clips; the three-d-artist reads it only when the repo brief §Project names Unity as the engine.

Every line names the Unity version and render pipeline it held on; a game on another version or pipeline proves it again before relying on it. Blender side: any 5.x. Tags: `game-profile` §Rule tags; `render=3d` is implied; a `[1 repo]` line is seen in one game only (`PROPOSAL`, never `BLOCK`).

## Import contract

### Game file

- The committed game file is the FBX the export script writes from the `.blend`. The `.blend` source lives outside `Assets/`; never import a `.blend` directly as the default. [owner rule]
- The export script writes only the game objects (a named collection), never a helper, camera, light, cutter or test mesh. Keep live modifiers in the source and apply them only in the export. (6000.2-6000.3, URP and Built-in) [5 repos]
- A prefab points only at the exported FBX, never at a hand-converted or baked copy; a builder errors out instead of falling back to another file. (6000.2-6000.3, URP and Built-in) [6 repos]
- Keep `.blend` and `.blend1` files, drafts and large source files out of `Assets/` (or in a folder whose name ends in `~`) and out of every `Resources/` folder. (6000.2-6000.3, URP and Built-in) [5 repos]
- Unity names a mesh sub-asset after the Blender object, not the mesh data, and its fileID comes from that name. Never rename an object a prefab uses, never let a `.001` suffix in; replace a model by exporting the new mesh under the same object name. Fix after a rename: rename back, or re-point every MeshFilter, then scan prefab mesh fileIDs against the model's sub-assets. (6000.2-6000.3, URP and Built-in) [4 repos]
- Before you measure, rebuild or capture, check that the exported file's time is after the change and that the reimport ran: Unity reimports only out of Play. (6000.3, URP and Built-in) [3 repos]
- Reimport only the assets that changed, never a whole folder. (6000.3) [1 repo]

### A project that imports a `.blend` today

- A `.blend` in `Assets/` imports through the Blender installed on that machine (Unity runs it in the background to write an FBX). Every machine that imports it, build machines included, needs the same Blender version; without it the model does not load and the build ships placeholders. (6000.2-6000.3, URP and Built-in) [8 repos]
- That converter exports every object not excluded from the view layer: an eye-hidden helper, camera, light, cutter or test mesh becomes a sub-asset. (6000.2-6000.3, URP and Built-in) [5 repos]
- It gives one take named `Scene` holding only the active action. Until the family moves to FBX, several clips need every clip as an unmuted NLA strip from frame 0 and `Unity-BlenderToFBX.py` patched to `bake_anim_use_nla_strips=True` on every machine (re-patch after each Unity install, then reimport). (6000.2-6000.4, URP and Built-in) [5 repos]
- With Bake Axis Conversion on, store mesh data Y-up inside an object turned 90° on X (as asset-pack models ship); it stands up with no prefab rotation. A local offset (dx, dy, dz) in that object maps to Unity localPosition (dx, dz, dy), no X flip. Do not apply that rotation: the mesh then lies flat. (6000.3, URP and Built-in) [2 repos]
- Moving a family to FBX: export it by script, move the `.blend` out of `Assets/`, re-point every prefab to the FBX, then scan prefab mesh references against the FBX sub-assets and render each prefab. [owner rule]

### Axis and forward

- Fix one import contract per project, per family where needed, in scripts on both sides: the Blender export script and an AssetPostprocessor. A new model copies the importer settings of a shipping model of its family by script, never by hand. A wrong Bake Axis Conversion flips the winding (the mesh looks inside out) or turns the model 90-270°. (6000.2-6000.3, URP and Built-in) [9 repos]
- FBX contract A, shipped with no axis or scale fix: Blender `axis_forward='-Z'`, `axis_up='Y'`, `apply_unit_scale=True`, `apply_scale_options='FBX_SCALE_ALL'`, `bake_space_transform=True` on static props only, `add_leaf_bones=False`, deform bones only, `use_triangles=True` and `use_tspace=True` on static props (triangulate first), `mesh_smooth_type='FACE'`; Unity Scale Factor 1, Use File Scale on, Bake Axis Conversion on. (Blender 5.2, Unity 6000.3, URP and Built-in) [4 repos]
- FBX contract B, shipped: `apply_scale_options='FBX_SCALE_UNITS'`, `use_space_transform=True`, `bake_space_transform=False`, one clip per export; Unity Bake Axis Conversion off. Pick A or B per project, never both. (Blender 5.2, Unity 6000.3 Built-in) [1 repo]
- Toggling Bake Axis Conversion on a model that prefabs use moves their children: re-set child rotations in every prefab and render each (upright, on the floor, text the right way round) before and after. (6000.3, URP) [2 repos]
- Changing `axis_forward` at export does not turn a model in Unity. Fix facing in the importer: measure a known part (the head) and turn a child under a wrapper root by 180°. Add to the root rotation, never replace it: replacing drops the 90° axis turn and lays the model flat. (6000.3, Built-in) [2 repos]

### Scale and origin

- Import scale 1, prefab scale 1, 1 Blender unit = 1 m. Scale in Blender and apply. A size factor lives in the mesh or a data row, never in a prefab node scale: a root scale other than 1 breaks joint anchors and inertia, and a node scale hides the real size from every tool. (6000.2-6000.3, URP and Built-in) [7 repos]

### Materials and shaders

- Material import None; remap to the family's shared material. (6000.2-6000.3, URP and Built-in) [5 repos]
- Unity orders submeshes by the first face of each material in the evaluated mesh (after modifiers), not by slot order. Sort faces by material before export (bmesh sort, or a Sort Elements node before any face-rebuilding modifier); after a source edit, check material count = submesh count on every prefab that uses the mesh; assign materials by asset or embedded name, never by slot index. (6000.3, URP and Built-in) [4 repos]
- Normals = Import, not Calculate, so sharp edges and custom normals survive; import tangents only where the shader reads them. (6000.2-6000.3, URP and Built-in) [4 repos]
- Triangulate concave n-gons before import: Unity splits them wrongly and n-gons break tangents. (6000.3, URP and Built-in) [2 repos]
- Inverted-hull outline on flat-shaded meshes: bake the averaged normal of coincident vertices into tangents at import (an AssetPostprocessor; it works with GPU skinning), opt in per model by an explicit list that includes rig files, never on a normal-mapped mesh; outline width 0 culls the pass. (6000.3, URP and Built-in) [5 repos]
- Open cloth under an inverted-hull outline gets a hem strip so the outline closes. (6000.3) [1 repo]
- Give Blender materials and textures the same names as their Unity materials and textures. (6000.3, URP) [2 repos]
- Vertex colours reach Unity as sRGB bytes: author exact mask values as byte colour through `color_srgb`, and export sRGB in a Gamma-space project. (Blender 5.2, Unity 6000.3, URP and Built-in) [4 repos]
- Cutout leaves: make alpha hard 0/255 in the source before compositing, and set Alpha Is Transparency on import; soft edges against white give a white fringe that mips spread. (6000.3, URP) [2 repos]
- Audit shader-pack materials on import: alpha test off and the opaque queue on solid props; keep a separate cutout copy only for foliage. Packs and third-party inspectors set both silently. (6000.2-6000.3, URP) [when platform=mobile · 2 repos]
- Mobile shaders: never sample a texture or call fwidth, ddx or ddy inside a dynamic branch; compute both sides and blend with step. Adreno on Vulkan draws block noise otherwise, on the phone only. (6000.3, Built-in) [when platform=mobile · 1 repo]
- Recolour in the texture, not with a material tint or hue shift. In Gamma colour space the tint multiplies before the hue shift, so bake hueshift(image × tint) into the texture, then reset the material. (6000.3, URP) [1 repo]
- Port a procedural Blender material: bake only its noise nodes to texture, write its coordinates to UV0, and rebuild its colour ramps in the engine shader. (6000.3, Built-in) [1 repo]
- Per-object custom-property colour variants work only in Blender: each colour needs its own material in Unity. (6000.3) [1 repo]

### Textures and compression

- Mobile default ASTC 6×6 on Android and iOS for environment, prop and skin textures; 4×4 only for exceptions the artist names (fine UI, a close-up skin). (6000.2-6000.3, URP and Built-in) [when platform=mobile · 5 repos]
- Size each texture by its use on screen: distant small props and FX 256; palettes, props and creature cells 512; faces and close-up characters 1024. Set Max Size at most about 1.2× the displayed size, picked by a before and after capture at device resolution. A prop texture over 512 px or a face or character texture over 1024 px raises a `COST` line for the owner. (6000.2-6000.3, URP and Built-in) [when platform=mobile · 3 repos]
- A mip-mapped non-power-of-two texture silently skips ASTC and ships RGBA32: set Non-Power of 2 = ToNearest or turn mips off. Read/Write off. (6000.2-6000.3, URP and Built-in) [when platform=mobile · 3 repos]
- A shared atlas's per-platform Max Size = its source size. Check Max Size before cutting cells: a 2048 4×4 palette imported at 1024 gives 256 px cells. (6000.3, URP) [3 repos]
- Palette texture: Point filter, no lossy compression. (6000.3, URP and Built-in) [2 repos]
- Many small props with one texture size: one Texture2DArray read by one material (map materials 24 → 14 held). (6000.3) [1 repo]
- Replace an asset by copying the new file over the old one with its `.meta` kept, then ForceUpdate reimport it and its sidecar data before judging. A new file saved beside it needs the material re-pointed. (6000.3, URP and Built-in) [3 repos]

### Rigs and clips

- Rigs: Generic with the avatar from this model (rig None drops the skin); Skin Weights = the family's influence count (4 by default; `choices.md` §Bone influences per vertex) on every Quality level, not only the editor's (the mobile level defaulted to 1); Optimal compression 0.5 / 0.5 / 0.5; Remove Constant Scale Curves on; Optimize Game Objects only when no code reads or writes bones. (6000.3, URP and Built-in) [7 repos]
- Several clips: the export script writes them into the committed FBX, or into extra-clip FBX files on the same skeleton; variants that share a skeleton share one extra-clips FBX. Code finds clips by scanning the model, never by hard-coded take names. (6000.2-6000.4, URP and Built-in) [5 repos]
- When an FBX gains a take or a take changes length: clear the importer clip list, reimport, and reset each clip's first and last frame. (6000.2-6000.3) [2 repos]
- Multi-object animated FBX from Blender 5.2: set the scene frame range, export with `bake_anim_use_nla_strips=False` and `bake_anim_use_all_actions=False` to get one take. Either flag True gives one AnimationStack per object with slotted actions, and the Unity clip moves one part. Check: count `AnimationStack` in the file, reimport, measure motion per part. (Blender 5.2, Unity 6000.2 URP) [1 repo]
- Strip object-level Transform curves from clips of a multi-object model in an import postprocessor; keep bone curves. (6000.3, URP) [2 repos]
- A clip-only FBX lacks the mesh node, so its transform tree differs from the rig FBX: add an empty named like the mesh beside the armature (Generic), or let each clip file make its own avatar (Humanoid). (6000.3, Built-in) [1 repo]
- When a Humanoid avatar is used: put an AI A-pose mesh in a T-pose rest before building the avatar, and read the bone map (a "valid" avatar can map Head onto a neck bone). (6000.3) [2 repos]
- Timing events are markers in the clip source. Never copy an FBX clip into a separate `.anim` asset just to add events (one reached 90 MB). (6000.3) [1 repo]
- Rebuild clips copied out to `.anim` by overwriting in place, which keeps the GUID; delete and re-create empties override-controller slots silently. (6000.3, URP) [2 repos]
- After a builder run, re-save and reassign the controller; never run a full builder to install one clip. (6000.3) [1 repo]
- With Write Defaults on, keep every clip-driven prop disabled in the base prefab, or it leaks into clips that do not key it. (6000.3, URP) [2 repos]
- Place carried items in LateUpdate, after the Animator, from the socket rotation relative to the prefab rest pose; springs follow the unit root and add lag on top. (6000.3) [2 repos]
- Never swap two weapon objects with enable/disable keys between clips: Unity does not blend object toggles across layer transitions. Use one weapon node with transform keys, inside the upper-body mask. (6000.3, URP) [1 repo]
- Walk and carry run as two layers: an upper layer that masks the arms and a light spine layer. (6000.3) [1 repo]
- A playback speed change goes to the one source that both the state speed and the damage timer read: raising only the state speed left the timer on clip length. (6000.3, Built-in) [1 repo]
- A death needs both a trigger and a clip; with a clip, code does not also rotate the transform. (6000.2) [1 repo]
- Write tuned spring values into the prefab before review; a spring component does not disable itself when its bone list is empty. (6000.3, Built-in) [1 repo]

### Colliders and Read/Write

- Colliders: a convex mesh collider holds at most 255 tris; give it its own `COL_` mesh. (6000.2-6000.3, URP) [3 repos]
- Read/Write on only for meshes whose collider, hull or bounds is built from vertices at edit or run time; off for all others. Without it a hull builder returns null with no log line. (6000.2-6000.3, URP) [3 repos]

## Settings

- Static prop import: Scale Factor 1, Use File Scale on, Bake Axis Conversion per the contract, Material import None, Normals Import, no cameras, lights, blend shapes or animation, Read/Write off, mesh compression per §Allowed choices, UV2 only for lightmaps. (6000.2-6000.3, URP and Built-in) [3 repos]
- Shadow distance = camera to the farthest view corner plus a margin, set per quality tier; one cascade; lower the resolution step by step; normal bias low; cascade border near 0.15. Shorter than the camera shows no shadows; longer blurs them into steps. (6000.2-6000.3, URP and Built-in) [when platform=mobile · 4 repos]
- Keep per-scene light and shadow values in that scene's own preset data, never in the shared pipeline asset or the Inspector. (6000.3, URP) [1 repo]

## Traps with fixes

- The open editor re-imports and re-serialises prefabs, materials and `.meta` files and can erase disk edits. Read the real GUID from the `.meta`, refresh before acting, never save a stale copy, save only your own assets (`SaveAssetIfDirty`, `SaveAsPrefabAsset`, never `AssetDatabase.SaveAssets()`), and check what the editor rewrote on its own before a commit. (6000.2-6000.3, URP and Built-in) [4 repos]
- No asset refresh, reimport, builder run, shader reimport or script change while the editor is in Play: it overwrites `.meta` import settings, breaks the running session or deadlocks the editor. Import menus refuse in Play. (6000.3, URP and Built-in) [6 repos]
- A prefab or mesh change does not reach instances already spawned: respawn or reload before judging. Values changed in Play are lost on Stop unless copied into the prefab first. (6000.3, URP and Built-in) [3 repos]
- With the editor window in the background, package import does not run and Play does not tick: bring Unity to the front, or force a player-loop update. (6000.3) [2 repos]
- With directory monitoring on, files written into `Assets/` import 1-2 minutes later and their postprocessors run then: poll the result files. It does not stop the stale-overwrite trap. (6000.2-6000.3, URP) [2 repos]
- Commit every asset with its `.meta`, and review any commit that touches many `.meta` files: a regenerated `.meta` has a new GUID and default settings (texture type Default, Bake Axis Conversion off, Generic with no avatar, clip list empty). (6000.3, Built-in) [3 repos]
- Never text-merge material or prefab YAML: take one side whole and redo the other side's change. (6000.3) [1 repo]
- An editor tool that rewrites an existing mesh asset: `Clear()` it, set each stream, call `UploadMeshData`. After `EditorUtility.CopySerialized` (to keep the GUID), call `Mesh.MarkModified()`, or the GPU keeps drawing the old or empty buffer. (6000.2-6000.3, URP and Built-in) [3 repos]
- An importer or prefab builder that regenerates materials, prefabs or import settings never writes over values the artist set by hand (shadow strength, AO, tone, texture size and compression): read them from the old output and re-apply them (a keep list), or hold them in the builder's own data so every run sets them. Check the source root is active before a rebuild. (6000.3, URP and Built-in) [3 repos]
- Everything in a `Resources/` folder ships, used or not: keep source files and stale baked meshes out. (6000.2-6000.3, URP and Built-in) [2 repos]
- Unity MCP (2026-10..11): a domain reload drops the connection and queued calls return "outcome unknown", so read the state before a retry; a modal dialog blocks the main thread; a game capture can pass the 4 MB response limit; `execute_code` compiles at C# 7.0 and needs full type names (`UnityEngine.Object`); the server starts through `npx` and needs Node.js. Fallback that held: an editor script, triggered by a flag file, that captures to disk. (6000.3) [3 repos]

## Proof in the editor

- Proof frames: Play mode, the game camera rendered to a phone-aspect render texture (for example 1080×2340) or a game-view screenshot; captures saved outside `Assets/`. Edit-mode captures miss runtime spawns and baked shadow. (6000.3, URP and Built-in) [when platform=mobile · 2 repos]
- A skinned prefab at a clip frame in a preview scene: sample with AnimationMode or `clip.SampleAnimation` (Animator on Always Animate, Rebind before Update), then `SkinnedMeshRenderer.BakeMesh` into a temporary MeshFilter, transformed by the renderer's transform with its scale; check frames differ before sending a clip. Preview scenes do not re-skin between renders. (6000.3, URP) [2 repos]

## Optimization

- Batching: the Static flag on a prefab spawned at run time does nothing. Combine per (material, casts, receives) bucket yourself, or call static batching from code over a chosen list of roots. Baking shadows does not change batching. (6000.2-6000.3, URP and Built-in) [5 repos]
- Keep out of static batches anything that moves or whose shader reads the object origin (grass sway, distance fade): batching moves vertices to world space and the origin becomes (0,0,0). Animate only the dynamic child, never a whole tier with static parts. (6000.2-6000.3, URP) [3 repos]
- Static shadow: bake shadows of objects that never move into a texture looked up by world XZ, turn their realtime casting off, keep realtime shadow only for moving units, tint and darken the baked shadow to match realtime (0.35 held). Bake the source into the runtime prefab first, then the shadow; rebake after any ground-extent or decor change (texels outside the old extent bake black). (6000.3, URP and Built-in) [4 repos]
- AO into vertex colour at import (raycast, opt-in marker on the importer, strength on the material) when UVs overlap or there is no UV2; keep one import postprocessor class (a second one reimports every model). (6000.3, URP and Built-in) [3 repos]
- Shadow casting off where it buys no read: large receive-only ground (self-shadow draws a moving band), parts under about 0.2 m, tall casters beyond the shadow distance. (6000.2-6000.3, URP and Built-in) [3 repos]
- Skinned crowds: Mesh Deformation GPU Batched, 4 bones, Animator culling CullUpdateTransforms; confirm on device. (6000.3, URP and Built-in) [when density=crowd · 4 repos]
- Foliage wind in a vertex shader on a few shared materials (height-weighted, random phase per object), never per-object scripts or material copies. (6000.3, URP and Built-in) [2 repos]
- LOD: the engine LODGroup only, never custom switching, and only on assets placed many times. A LOD prefab without its LODGroup draws every level at once; an extra material slot on a one-submesh mesh draws it again. (6000.2-6000.3, URP) [2 repos]
- Measure draws and SetPass calls in the Frame Debugger or with ProfilerRecorder in Play, at the target resolution, in the real game scene (a test scene batches differently) with fixed camera poses (crowds at fixed sizes, units immortal); A/B one feature at a time. Stats "Batches" counts every draw, SRP-batched ones included; editor ms is reference only. (6000.3, URP and Built-in) [4 repos]

## Allowed choices

Both sides are allowed; pick by the case and say which side and why. The format and the mesh choices: `choices.md`. [owner rule]

### Who ends Play before an import

- The agent ends Play, imports, then starts Play again  case: the artist works beside the agent and asked for it, no Play-mode values left to copy into a prefab, an unattended run (one that waited for Play to end froze overnight)  benefit: about 10 round trips of "exit Play, then tell me" saved over 23 sessions  [3 repos]
- Never touch the artist's Play: wait, or ask the artist to stop it  case: the artist is tuning values in Play that are not yet copied into the prefab  benefit: Play-mode edits are not lost (Stop drops them)  [2 repos]

Nothing imports during Play either way (§Traps with fixes). The repo brief may lock one side.

### Static prop mesh compression

- Off  case: the default import contract, parts that must meet exactly, vertex data a shader reads  benefit: positions, normals and UVs import as authored  [3 repos]
- Low  case: static props in a mobile build whose size matters  benefit: with tangents off and animation import off, about 3 MB (17 %) saved on 7 models  [1 repo]

The repo brief may lock one side.

### Bake Axis Conversion for animated FBX

- On  case: one setting for every 3D file, contract A (§Axis and forward)  benefit: the prefab model child stays at rotation 0 with no −90° X fix; static and animated files import the same way  [5 repos]
- Off  case: clips that stopped playing with it on, contract B (`FBX_SCALE_UNITS`, `use_space_transform=True`, one clip per export)  benefit: the clips play; child objects arrive at −90° X, harmless at run time  [2 repos]

One side per project. Before a switch, test it on a sample rig and re-set child rotations in every prefab (§Axis and forward). The repo brief may lock one side.

### Axis mapping with Bake Axis Conversion on

- Y-up mesh data inside an object turned 90° on X: Blender local (x, y, z) → Unity (x, z, y), no X flip  case: asset-pack models and `.blend` families stored that way (§A project that imports a `.blend` today)  benefit: the model stands up with no prefab rotation and matches the pack models  [2 repos]
- Blender X → Unity X, Blender +Z → Unity −Z  case: an import setup that measures this way: a prop's front authored on Blender +Z for a camera looking down Unity −Z, seats facing Unity +Z, a vehicle's nose on +X with wheels as separate objects  benefit: one known mapping kept seats and vehicles from arriving mirrored, backwards or sideways  [1 repo]

The two come from different import setups: measure the project's mapping on a known part before relying on either. The repo brief may lock one side.

### Texture source files

- PSD masters with smart objects  case: an artist paints textures by hand in Photoshop, decor sets on shared materials  benefit: one master (about 4K) per decor set that the artist edits in place; converting a PNG to PSD with its `.meta` kept keeps the GUID  [2 repos]
- Flat image files (PNG)  case: textures written by a script, a generator or a palette tool, no hand painting  benefit: Unity imports exactly the file; a PSD imports only its merged composite, where half-transparent pixels composite against white into a fringe (§Materials and shaders)  [1 repo]

The repo brief may lock one side.

## Budget table

Measured, one game per row unless counted. Every number is a default that warns: an approved asset over it ships with the owner's or the lead's word, and the brief may mark one number as a hard cap. [owner rule] Studio defaults: `SKILL.md` lens 3 and 9.

| family | platform | Unity, pipeline | on-screen size | tris | texture | materials | draws | LOD | games |
|---|---|---|---|---|---|---|---|---|---|
| building body | mobile | 6000.3 URP | tilted battle camera about 48° | 2.5k-7.5k verts; 1-segment bevel castle 9.8k; about 14k rejected | shared palette tile | 2 (non-metal, metal) | ×2 with outline | none | 1 |
| crowd unit, vertex colour | mobile | 6000.3 | 35-70 px; rig hidden under about 24 px | 1,500-2,000 near (1,732 held) / about 900 far | none, vertex colour | shared set | 94 units: 654 → 280 draws after merge | far = un-subdivide once | 2 |
| crowd unit | mobile | 6000.3 URP | about 140 px at 30 vs 30 | 4.3k-10.4k measured, too heavy; 2-3k target; separate crowd mesh when the prefab also serves close-ups | one atlas per unit | 1 | about 6 per unit with outline | none | 1 |
| small crowd customer | mobile | 6000.3 URP | about 25-30 on screen, shop camera | about 3.1k (from 14.8k) | palette 1024 (from 2048) | 1 | main + shadow pass | none | 1 |
| outfit layer over a shared body | mobile | 6000.3 Built-in | hero about 128 px | 1,000-1,260 faces; full special skin about 5.5k verts; shoulder piece about 300 | 512 cell of a 4096 8×8 atlas | 1 shared | - | none | 1 |
| companion pet | mobile | 6000.3 | small, beside the hero | 200-900 faces | 512 palette | 1-2 | - | none | 1 |
| background tree ring (457 copies) | mobile | 6000.3 URP | far background | 2.6k / 1.8k / 1.0k + 4-tri billboard | 1024×512 ASTC 6×6 | 1 after atlas | 1 per LOD | 23% / 5% / 1% / cull; no shadow | 1 |
| fern bush | mobile | 6000.3 URP | near ground | 312 / 200 / 100 | grass atlas | 1 | instanced | switch about 19 m / 37 m, cull 165 m | 1 |
| grass card clump | mobile | 6000.3 URP | ground cover | 20-59 | 1024 cells of a 4096 atlas | 1 | batched | 59→34 | 1 |
| leaf-card tree | mobile | 6000.3 URP | mid background (px not recorded) | LOD0 1.5k-2.6k | 1024-2048 leaf atlas | 1-2 | 1-2 | by card subset | 2 |
| static stadium crowd, merged | mobile | 6000.3 Built-in | background, about 57 visible | 34.9k → 7.3k (phone) / 11.7k (tablet) after cull | arena palette | 1 | 9 → 1 | none | 1 |
| island building, merged | mobile | 6000.3 Built-in | island fills a portrait frame | 14k-53k | 64×64 palette, Point | 1 | 13-28 renderers | none | 1 |
| static shadow + AO per map | mobile | 6000.3 URP | full board | - | 1024 ASTC 4×4 Best (height in a channel breaks lower) | - | 0 extra | - | 1 |
| realtime shadow map | mobile | 6000.3 URP | - | - | 1024 = 2 MB, 2048 = 8 MB; tiers 2048 / 1024 / 512 | - | - | 1 cascade | 2 |
| surface props array | mobile | 6000.3 | small-medium | 117-3,200 faces | Texture2DArray 1024 × 7, ASTC 6×6 | 1 (map materials 24 → 14) | - | none | 1 |
| card art from 3D | mobile | 6000.3 | card slot | - | 200×250, ASTC 6×6, max 256 | 1 sprite | - | - | 1 |
| clips | mobile | 6000.3 Built-in | - | - | 192 clip FBX at 120 fps, Optimal 0.5 → 103 MB, median 461 KB | - | - | - | 1 |
| frame target (not measured on a phone) | mid Android, iPhone XR+ | 6000.3 | 200 units | 300k max | art 30 MB max | - | 120 batches, 0 B GC per frame, 50 fps min | shadow tiers | 1 |
