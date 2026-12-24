# AI generation: pipeline, settings, prompts, failure modes

Read before any image-to-3D or image-generator run. The rules are in `SKILL.md` §AI generation; this file holds the step list, the settings per step, the prompt templates and the failure modes. Tool facts with dates: `tools.md`. Settings below carry the date they held; check the live tool before trusting a number.

## Step list that worked

1. **Source.** Pick the source by kind (`SKILL.md` §AI generation). A family whose first member is approved builds the rest in Blender from it.
2. **Concept.** Generate with the image generator from game references: a clean capture of the running game (game camera, UI off) or a render of the approved in-game model as the style reference; for a level or a scene, the game-camera shot as the structure image. For an outfit or skin, generate on an orthographic render of the real base body, front and back, and check proportions against it. Several clearly different structures when options are asked, never near-copies. No brand names, logos or text; check every image for text before it becomes a reference; log every outside source with its licence. Stop for the owner's pick. [5 repos]
3. **Check the concept.** Against the line-up of approved members of its family (same body, head, proportions, detail level), cell by cell at the same height; against the game camera's perspective; at phone size composited into a real game screenshot when the game is a crowd game. Fix defects now: crop the bad cell, fix it, paste it back with feathered seams. [3 repos]
4. **Input image.** One object, whole in frame, plain light grey or white background, even soft light, no cast shadow, no text, no effects, no glass or holes, no small repeated detail (grains, cracks: added later as scatter or shading). Single image: 3/4 view from slightly above. A part kit: plain body on one side, each part apart on the other. A character: the rest pose its rig expects (T-pose or A-pose: §Allowed choices), fists closed and apart, one figure per image, head to feet plus held items, real alpha (check the alpha channel: a painted checkerboard has alpha 255). Upscale small crops to 2K. Save the crop frame in world units when the input comes from a render of the base body, so the mesh can be measured against the design. [4 repos]
5. **Multi-view input** (when used; one sheet or separate images: §Allowed choices). Front, left, back, right at one object scale and one camera height; label left and right by the subject's own side and check each crop by eye; never relabel a batch by assumption. Fix scale by code from the bounding box, not by a new generation. Upload slots in the tool's order (`tools.md`). [1 repo]
6. **Batch.** 3-5 small props per run, stacked in one column with clear gaps, a complex item paired with a simple one, the same order in every view; or two outfits side by side in one frame (feet aligned, about 25% gap) with each position recorded for the split. [3 repos]
7. **Image-to-3D.** Settings table below. The agent runs the generator end to end after the artist's one sign-in, and asks the artist once, with the price, before each paid step. [owner rule] Set and read back every option before each paid click. Look at all samples of the run, rendered from fixed angles on one sheet, and let the owner pick; report the mesh check (shots or a numbers table: §Allowed choices); then spend on UV and texture.
8. **Cleanup** in headless Blender (order matters):
   1. bake the import rotation; root at origin;
   2. merge by distance (seam-split verts), then split merged items and sets by loose parts; give small shells that belong to the neighbour back to it;
   3. delete floor shards, junk under the body and invented features (extra legs, spikes, a snout, a ring groove, a dip in a flat top); pull single-vertex spikes to the neighbour average;
   4. close or hide open bottoms; rebuild broken loops (wheels as even circular rings joined to the body) instead of patching over them;
   5. clear custom normals, then smooth by angle;
   6. scale to the anchor (the player unit or the human character first, then props), origin at bottom centre, base at z = 0;
   7. reduce (§Allowed choices): a static prop may take a budgeted decimate with a deviation gate; a boxy prop is remodelled or left as is (topology cleanup gave near-zero gain); a deforming body follows `SKILL.md` §AI generation;
   8. own UV, own material, rename object, mesh, material and texture to the project names; export by the family contract.
   [8 repos]
9. **UV and texture.** Texture only after shape and UV are locked. In the tool: Smart UV best of four (keep the highest utilization), then texture last. In a headless Blender run: the mesh's own UV guide or orthographic renders as the structure image, the concept crop as the style reference, upscale the result to 2K, then project and bake or re-texture. A set of props asked together shares one atlas and one generation; warn the owner when texel density drops too low. A hero or skin keeps its own texture; a shared-atlas cell must still cover the on-screen size. [2 repos] Clean baked shadows and colour-border halos before atlasing (settings below).
10. **Rig.** Scale to the shared rig height, copy weights from a rigged mesh of the same rig (never bone-heat on a mesh with holes and loose shells), smooth skirt areas, rerun weights on real clips; plan a fit step for pieces the tool split apart (bare thigh, boots, shorts) and for arms shorter than the rig. Single-layer capes and skirts render double-sided, set in the builder so a rebuild keeps it. [2 repos]
11. **Prove in game** at the game camera, full screen (`SKILL.md` §Evidence rules). A generated mesh judged only in the tool's viewer is unverified.

## Settings per step (dated)

| Step | Setting that held | Seen |
| --- | --- | --- |
| Image generator, prompt lock | 1 image, 1K, quality medium, one call at a time | 2026-10..11 [5 repos] |
| Image generator, final concept or seed | 2K, aspect 1:1 or 4:5; references uploaded first (1-3); structure image + style reference both passed | 2026-10..11 [4 repos] |
| Image generator, UV repaint | 1 image, 1K, 1:1, opaque background, the UV guide as reference | 2026-11 [1 repo] |
| Image generator, alpha (leaves, cut-outs) | transparent background, quality medium, 1K | 2026-11 [1 repo] |
| Image-to-3D, every game asset (prop, decor, hero, character) | Smart Mesh, Quad, face target per asset (a few hundred for a small item), Private, newest model, 4 samples; then Smart UV, then texture. Never HD Model, and never HD Model → retopo. [owner rule] | 2026-10..11 [6 repos] |
| Image-to-3D, creature or character | Smart Mesh, Quad, 4 samples, about 8,000 faces | 2026-10 [1 repo] |
| Image-to-3D, texture | size from the on-screen size (`SKILL.md` lens 3; 4K or 2K: §Allowed choices); 8K off; Remove Lighting on; PBR only when the shader uses it | 2026-10..11 |
| Smart UV | paid run + three free retries; keep the highest utilization (64-79% seen); reopen and confirm it saved | 2026-11 [2 repos] |
| Web tiers (one web game) | small decor 500-1.5k tris, 512 texture (max 1K); medium 2-5k (max 6k), 1K; hero 10-20k (max 30k), 2K | 2026-11 [1 repo] |
| UV repaint apply | colour lock 0.45; 0.6 plain cartoon; 0.2 realistic albedo; 0.3 panel boxes; 0.6-0.8 when seams show | 2026-11 [1 repo] |
| Texture clean, 2D | edge-preserving mean shift, Lab k-means (k about 16), majority filter about 4 px at 2048, drop blobs under 300 px, per-region recolour that keeps per-pixel lightness, bleed 16 px past islands | 2026-10..11 [2 repos] |
| Texture clean, 3D | compute each texel's 3D position from UV; repaint by mesh plane or relief, or project the sharp front onto the blurry back | 2026-11 [1 repo] |
| Seams at island borders | blend about 10 px (repaint route) or an offset blend over a 28 px band at 1024 with a 3 px mirrored cross-fade; keep the fix as a layer in the artist's file | 2026-10..11 [2 repos] |
| Shared atlas | 4096 px, 4x4 cells of 1024, 12 px padding, the tool's islands scaled into the cell | 2026-11 [1 repo] |
| Ground tiles | top-down, shadow-free, low-contrast; check by 2x2 tiling; ship 1024; shade in the game shader | 2026-10 [1 repo] |

## Prompt templates (generic)

Concept or seed for image-to-3D, one object:
> One [object], [style matching the attached game captures], [condition, e.g. "normal working condition, not new, not worn"], three-quarter view from slightly above, centred, whole object in frame. Plain flat light grey background, soft even light, no cast shadow, no text or logos. Clear simple shapes, no small repeated detail, crisp edges.

Flat style lock (add to any concept for a flat-shaded game):
> flat solid colours, no texture, no grain, no noise, same detail level as the reference captures, no black outline.

Part kit sheet:
> Game asset kit sheet of [object]. Left: the plain base body only, no parts, no cut lines. Right: each part ([part list]) shown apart, not touching, same scale. Plain light grey background, even light, no shadow, three-quarter view.

Character sheet for image-to-3D:
> [Rest pose the rig expects: T-pose, arms straight out at shoulder height | A-pose, arms down at the rig's angle], fists closed, one figure per cell, wide spacing between fists, plain light grey background, full body, nothing cropped, same clothing set. [Cape or skirt hanging straight.]

Clothes only, on the base body:
> Only the outfit, fitted on the attached base body in its rest pose: no head, hands or legs, fists left empty. Transparent background, square, 8% margin, same scale as the base.

Multi-view input, one view per image:
> [object], [front | left | back | right] view, the subject's own [left | right] side faces the camera, one closed solid object, no glass, no holes, no glow or effects, no text, white background, no shadow, even bright light, same scale and camera height as the other views.

Strict orthographic view (when "front view" comes back as 3/4):
> STRICT orthographic FRONT VIEW, camera straight on, NOT three-quarter, [symmetric parts] symmetric. / Strict 90° side profile, only ONE eye visible.

Turnaround from one view:
> Image 1: the same object in four views (front, left, back, top) on flat grey, same scale, orthographic look. Image 2 (image 1 as second reference): the hardest part alone in top, side and front views.

Edit, one change only:
> Reproduce this image EXACTLY: same body, same proportions, same colours (#RRGGBB, #RRGGBB). Change ONLY: [one change]. White background, no shadow, no effects, no text.

Redesign with the masses named:
> [object class], NOT [wrong class]. Keep the same height, thickness and [key part] size. Change only [what]. Match the style of the reference.

Prop sheet for hand modelling:
> Isometric 3/4 view, white background, one item per cell, clear spacing, same scale for every item. Low-poly, chunky volumes, flat colours matching the reference. Items: [list].

Skin or variant over an existing model (attach only the pose reference; style in words):
> Same pose and camera angle as the reference image. Restyle as [theme]. Keep the silhouette simple and readable at small size. Change only colours and one accessory. Plain background.

UV texture repaint (attach the UV guide):
> This image is a UV texture atlas of a low-poly 3D game asset: [asset, colour of each part]. Repaint it as a polished hand-painted [style] game texture. STRICT RULES: keep exactly the same layout; every coloured shape stays at the same position, size, outline and base colour. Only add painted detail INSIDE each shape: [soft gradients, top-light highlights, slightly darker edges, material detail at real size, e.g. "nails 6 mm"]. No text, logos, outlines, new shapes or shadows across shapes. The flat grey background stays plain flat grey. Flat orthographic texture map, no perspective, no 3D render.
Add for plain cartoon: "smooth flat colour, soft gradient, NO bricks, planks, cracks or patterns". Add for seams: "no dark or bright borders along shape edges".

Realistic albedo:
> PHOTOREALISTIC PBR ALBEDO of [material] for the UV islands shown; no lighting, no shadows, no highlights, no AO; grain runs along the long side of each island; [detail] at real size [n mm]; keep every island in place.

Retexture from renders (attach 4 orthographic renders as the structure image, the concept crop as reference):
> Paint these four orthographic views of the same object in the style of the reference. Keep every silhouette, edge and part boundary exactly; flat even light, no shadows, no highlights.

Seamless ground tile:
> Top-down [material] tile, seamless, shadow-free, low contrast, even light, no objects, no perspective.

2D fake for a layout test:
> One [item] that looks like a 3D render from the game camera ([angle]° look-down), [game style], isolated on a plain background for cutting out, soft contact shadow only.

Theme redraw or relight of a game capture:
> Redraw this exact screenshot in a [theme] theme. Keep the camera, layout, characters and render quality; change only materials, colours and decor. / Relight this exact screenshot; keep camera, layout and geometry; change only the light: [mood].

## Failure modes and fixes

| Failure | Fix |
| --- | --- |
| Concept richer, glossier or cuter than the game | game captures as reference, flat style lock in the prompt, crop one concept item next to an equal game item before sending [4 repos] |
| Options are near-copies | one image per call, a different structure per option [2 repos] |
| "Front view" comes back three-quarter; perspective wrong for the game camera | strict orthographic wording; check each item's angle against the game camera; regenerate [3 repos] |
| A reference image pulls realism, colour or pose toward itself (a style ref overrides the pose; an icon ref pulls to cartoon; a render ref copies its dull light) | drop the reference that pulls; give only the pose or structure image and write the style in words; measure colours against the sheet and recolour with sheet swatches [3 repos] |
| An edit pass keeps wrong proportions; edits pile up speckle | proportion or design error → regenerate from the reference; local fix → edit "change ONLY"; after several edits, re-render the chosen image clean [3 repos] |
| A "change the shape" prompt turns the object into another class | name the class, what it is NOT, and the masses to keep [1 repo] |
| Weapon words blocked by the generator's filter | neutral words ("steel cone tip", "toy top piece") [2 repos] |
| A skin or variant comes back as a different object | start from a render of the object's own model at the same camera, pose and FOV; change material only [3 repos] |
| Merged limbs, fan-blade wings, spikes, lumpy detail | clean seed: limbs and wings apart, no shading, no small repeated detail [3 repos] |
| Touching items merge; colours bleed between parts | clear gaps; kit sheet with parts apart [3 repos] |
| A whole concept sheet as input → one flat relief, no UVs | one object or one column of 3-5 objects per run [2 repos] |
| Left and right inputs swapped | label by the subject's own side; check every crop by eye [1 repo] |
| Settings reset, wrong mode, credits gone | read back every option before each paid click; log mode, model, face target, texture, privacy, cost [7 repos] |
| UV or texture paid before the mesh was approved | stop after the mesh; pick from the samples first [5 repos] |
| Import at the wrong size, lying Z-up, floating, merged items, unreadable names | the cleanup steps above, in order [8 repos] |
| Seam-split verts tear on decimate or skin; streaks at seams | weld before decimate and before skinning [4 repos] |
| Custom normals break shading (28 of 30 props once); black streaks after decimate | clear custom normals, then smooth by angle [3 repos] |
| Retopo plus bake loses texture detail (4K to 2K on about 8.8k tris came out mushy, 54% of the image used) | keep the tool's quad output, or unwrap clean UVs and bake from the original at the cell size the screen needs [2 repos] |
| Decimated character with collapsed UVs (red gloves turned brown-black) | new UVs, bake colour from the original; never reuse the AI UVs after a heavy decimate [2 repos] |
| Character pieces split, arms short, weights broken by holes | scale to the rig height, copy weights from a rigged mesh, fit step for split pieces [2 repos] |
| Texture already lit: glossy in game | spec 0, low rim [1 repo] |
| Baked dark patches on bright colours; halos at colour borders; blurry back side | 2D clean or 3D repaint (settings above) before atlasing [3 repos] |
| Hero texture packed into a small atlas cell is blurry | own texture, or a cell that covers the on-screen size [2 repos] |
| AI texture breaks the UV layout | code-made UV guide, colour lock, a stronger model when there are many small islands [2 repos] |
| Giant detail on small islands | real sizes in the prompt [1 repo] |
| Automatic seam repair makes it worse each round | repaint keeping the exact layout, blend about 10 px at borders, the artist hand-fixes the rest [1 repo] |
| Regeneration overwrote the artist's hand edits (mesh, UV, PSD texture) | the artist's edited file is the source: the next step re-applies from it, a guard or keep list stops the generator writing over it, or the edit is folded back into the generator's numbers [owner rule · 8 repos] |
| Generated tiles do not tile; tone bands | offset the image, repaint only the central cross band, cut at real mortar or plank lines by code, even out tone [3 repos] |
| Leaf mesh dense with no UV; cards float off the branch | trunk and branches decimated, leaf cards on an atlas, delete the AI custom normals, 2 materials, LODs as card subsets, cards pulled to the nearest branch with a floating-card limit (IoU 0.81-0.84 over 8 views; 3,138 / 1,566 / 758 tris seen) [2 repos] |
| Image tool down or out of credit | read the error; 402 = out of credit: switch model family, do not retry the same one; when no tool works, say so and mark the deliverable "not made with the image tool" [4 repos] |

## When to model by hand or by script instead

- Simple hard-surface and kit props, tiers, boxes, crops, lathes, planks: script in quads on palette cells. [6 repos]
- Parts that must fit an existing rig, UV or clip set exactly (skins on a shared body, room props): script. [1 repo]
- Cars, buildings, roads: script from measured sections and kits (car body as a loft of 14-20 sections, 24-32 points per half, parts for panels and lights, paint by region). [2 repos]
- The second and later members of a family, variants of an approved mesh, a size problem: build or scale in Blender. [4 repos]
- A deforming character body: a hand base mesh or retopo; the AI copies it to every variant. [3 repos]
- An outfit layer that keeps failing on a shared body: a full-body generated mesh with its own texture, the body hidden. [1 repo]
- Trees: a scan or a generated tree turned into leaf cards; procedural trees did not reach the bar. [2 repos]
- A look test before 3D: paint over a clean game capture with the image generator, or composite a 2D fake at the game camera onto a real capture; no image-to-3D, no import. Build the chosen look with real geometry and materials, never a tint or fake-light quads. [4 repos]

## Allowed choices

Each topic below has more than one right answer. Every side is allowed; pick the side whose case fits the game, the stage or the asset. The repo brief may lock one side for its game. [owner rule]

### Mesh check report (after the mesh step, before UV)

- Wireframe shots from a few angles, then wait for approval  case: the agent drives the generator end to end and the artist does not open the tool's viewer  benefit: the mesh is checked before UV is paid; an unwrap once cost 20 credits on an unchecked mesh  [when art-pipeline=ai-gen · 1 repo]
- A table of numbers (topology, faces, UV utilization) plus links, no screenshots  case: the artist reviews the samples in the tool's own viewer and stars the ones to keep  benefit: no time lost on screenshots; the numbers the viewer does not show are in one place  [when art-pipeline=ai-gen/mixed · 2 repos]

The repo brief may lock one side.

### Multi-view concept

- One turnaround sheet in a single image call, each view cropped by its own mask onto a square canvas and upscaled to 2K (halves of 680×768 seen)  case: an object or character whose details must sit in the same place in every view  benefit: consistent detail across views; separately generated views put details in different places  [2 repos]
- Separate large images, one view per image, one subject, white background  case: the sheet's crops come out too small for the 3D tool (several items per batch, fine detail)  benefit: every view at full resolution; views cut from a sheet were too small  [1 repo]

The repo brief may lock one side.

### Character rest pose

- T-pose, arms straight out at shoulder height, fists closed and apart  case: a Humanoid avatar, a motion library or retarget onto a T-pose rig  benefit: retargeted clips keep the arm angle (an A-pose rest left every clip with the arms about 64° down); separable fists, no merged figures  [when art-pipeline=ai-gen/mixed · 2 repos]
- A-pose at 39–46°  case: the repo's auto-skinner or rig normaliser measures an A-pose  benefit: the mesh passes the rig pipeline as it is, with no rest-pose fix  [1 repo]

The repo brief may lock one side.

### Reduce a generated mesh

- Budgeted decimate with a deviation gate, after the weld; new UVs and a colour bake after a heavy decimate  case: the shipped copy of a raw generated static prop or a unit seen small (crowd), triangle soup with no loops to keep  benefit: a unit 3k → 1.5k tris; props 309k → 125k tris per frame  [2 repos]
- Never decimate: retopologise by hand or with the tool's quad mode  case: a deforming character body handed back to the artist or rigged  benefit: clean joint loops; a decimate or auto-remesh broke feet, teeth and eyes and was rejected at once; a hand base mesh was accepted for 21 units  [2 repos]

The repo brief may lock one side.

### Generator texture size

- 4K (about 20 credits)  case: heroes, skins and props cut into atlas cells that must still cover the on-screen size; a hero keeps its own 2048 texture  benefit: the source resolution never limits the cell; palette-packed outfits from smaller sources came out blurry  [when art-pipeline=ai-gen/mixed · 2 repos]
- 2K (about 10 credits), or tiers below it (web: small decor 512, medium 1K, hero 2K)  case: small items, creatures with Remove Lighting on, web games; the export ceiling seen is 2K  benefit: half the credits and less memory; 2K on small decor wasted memory  [3 repos]

The repo brief may lock one side.

### Generator retexture

- Avoid it: fix in Blender or repaint  case: a generated asset whose first texture is approved or close  benefit: saves about 15 credits per asset; the retexture was not better than the original  [when art-pipeline=ai-gen · 1 repo]
- Upload the own mesh → Smart UV (best of four) → texture, with the cropped concept as the texture reference  case: an approved or rigged mesh that needs clean UVs and new paint  benefit: the approved shape and rig fit stay, only UV and paint change (10 models in one session). The tool returns the mesh rotated upright, scaled about 0.35×, with new UVs: replace the game mesh with it (old one kept as backup) or transfer by 3D match; never paste the texture onto the old UVs  [when art-pipeline=ai-gen/mixed · 2 repos]

The repo brief may lock one side.

### Library or self-made

- Search the studio 3D library first  case: a production game with a studio library and a family style to match  benefit: no generation cost; a shipped asset already fits the family  [2 repos]
- Every asset self-made (image generator from the mood image, image-to-3D for loose props, Blender script and generated tileable textures for architecture); mocap stays the source for human motion  case: an AI-workflow prototype with its own mood image, where library assets read off-style  benefit: one consistent style; library textures were off-style  [when platform=web · 1 repo]

The repo brief may lock one side.
