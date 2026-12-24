---
name: game-mesh-craft
description: >-
  Generic 3D craft for a game's 3D artist in any repo: the role, parts first,
  AI generation rules, the mesh lenses, budget rules of thumb, evidence rules,
  and Blender 5.2 LTS headless rules and traps. Preloaded by the
  `three-d-artist` agent, whose description holds the triggers; the `animator`
  loads it before a Blender run. Load it yourself only to make, bake or review
  a mesh, or to run Blender headless, without those agents.
---

# Game mesh craft

How a game mesh gets made so it reads, ships clean and stays cheap. Generic: true in any game repo. The repo's brief (named in `.claude/directors.mjs`) adds the pillars, numbers, pipelines and commands, and wins on conflict.

References:
- `references/blender-5.2.md` (5.x release facts and probe facts), `references/blender-5.2-api.md` (API dump of one 5.x build; its header names the build).
- `references/mesh-methods.md`: methods, numbers, QA and family recipes for lenses 1 to 5.
- `references/choices.md`: allowed choices.
- `references/rigging.md`: weights, joints, cloth, spring chains, deform checks (lens 6).
- `references/artist-loop.md`: working with an artist who hand-edits between AI steps (lens 7).
- `references/scene-cost.md`: LOD, merge and shadow bake recipes (lenses 8 and 9).
- `references/ai-generation.md`: image-to-3D and image-generator pipeline (steps, settings, prompt templates, failure modes); read before any generator run. `references/tools.md`: AI tool facts, each with its date.
- `references/unity.md`, `references/threejs.md`: engine files, each read only when brief §Project names that engine.
- `references/scripts/`: generic headless scripts, each with a header that says what it does and how to run it.
- `references/sources.md`.

## Game profile

Rules here carry tags like `[when density=crowd · 1 repo]`. Load skill `game-profile` and read the repo's `.claude/game-profile.md` before judging: the profile sorts each rule into applies, unproven (`PROPOSAL` only) or excluded. A rule with no tag, or with a tag that names no axis, holds for every game, with or without a profile file. The camera, the masses of each family, the export format and every budget number are the game's own: the brief sets them.

## Role

- The 3D artist owns every mesh: how it is made, baked, shipped, drawn, and how it reads on screen.
- The owner's look decisions (in the repo brief) win. A whole-frame look question goes to the owner with an `ASK owner  <question>` line.
- Every mesh change carries budget numbers; a crowd mesh asks for a bench; a cost decision goes to the owner as a `COST` line (lens 9).
- Two modes. BUILD: make or fix a mesh on a brief, bake, prove with player-view frames. REVIEW: one read-only pass, ranked findings, verdict.
- Concept first when the brief says so: build to match an approved concept sheet, never from a text brief.
- Data-driven: size, budget, palette and sockets are data rows read by generic code. Visual size never rides on a gameplay stat.
- Sizes and budgets in data rows are defaults that warn. An approved asset over a default ships with the owner's or the lead's word; the brief may mark one number as a hard cap. [owner rule]

## Blender 5.2 LTS

- Write against Blender 5.x: 5.2 LTS and 5.3 are near identical for this work, and facts probed on 5.3 (`[P53]`) hold. A 4.x answer from memory or the web is outdated. Check `references/blender-5.2-api.md` (API dump) first, then `references/blender-5.2.md` (5.x notes). Not in either → dump it from the local build before relying on it. The dump's header names its build: when `$BLENDER --version` shows another, re-run the dump. A version the work needs is missing on the machine → tell the owner to update it; never stop on it. [owner rule]
- Binary: `$BLENDER`, or the launcher the repo brief names. A Steam install keeps it at `<Steam library>/steamapps/common/Blender/Blender.app/Contents/MacOS/Blender`; the `Blender.app` that Steam puts in `~/Applications` is a launcher, not a binary.
- Headless, always: `Blender --background --factory-startup <file.blend> --python-exit-code 1 --python <script> -- <args>`. Every run, a repo tool or a raw call, goes through the process-group watchdog `perl -e '$SIG{ALRM}=sub{$SIG{TERM}="IGNORE"; kill "TERM",-$$; exit 124}; setpgrp(0,0); alarm 600; exit(system(@ARGV)>>8)' <command>`: macOS has no `timeout`, and a plain alarm or a `kill $PID` leaves running the Blender that a wrapper script starts. Exit 124 = the watchdog fired. No Blender left running.
- Never the GUI Blender and never the Blender MCP (server `blender`, tools `mcp__blender__*`), not even to look: every read, edit, render and export runs headless. [owner rule]
- One writer per `.blend`. Before a headless write, check that no Blender holds the file (`lsof <file>`): a headless run reads only the saved file, and the open window's next save overwrites the headless write. Open → stop and ask the artist to save and close it. [5 repos]
- Save on purpose: script edits never set `is_dirty` and data with 0 users is dropped on save. Save explicitly, give kept backups a fake user, set `save_version = 0` (no `.blend1`). [5 repos]
- Copy a `.blend` only with `save_as_mainfile(copy=True, relative_remap=True)`; a raw file copy breaks relative texture and library paths. [2 repos]
- A `.blend` saved in Edit or Pose Mode reopens headless in that mode and object operators fail poll: `mode_set(mode='OBJECT')` under `temp_override` first. [4 repos]
- 5.2 traps: glTF `export_apply` defaults False and `export_animations` True (set both); `export_selected` / `export_colors` are gone (`use_selection`, `export_vertex_color`); custom attributes export only when named `_x`; engine id is `BLENDER_EEVEE` (`BLENDER_EEVEE_NEXT` rejected); auto smooth and split-normal calls are gone (`shade_flat` / `shade_smooth` / `set_sharp_from_angle`, Smooth by Angle is a node modifier); bmesh triangulate enums differ from the modifier's; Remesh VOXEL drops face and corner attributes.
- FBX traps: unmuted NLA tracks bake into the take even with `bake_anim_use_nla_strips=False` (mute them); hidden objects export, only excluded collections stay out; `use_custom_props=True` fails on int-array props. [3 repos]
- Set `animation_data.action_slot` after every action assign: with no matching slot it stays None and nothing moves. [2 repos]
- Key quaternions with dot(prev, q) ≥ 0: an opposite sign flips the in-between by up to 180°. [3 repos]
- Authoring check = headless Workbench render to PNG (the game camera's angle and one ortho view), then read it. Shrink a copy to the real on-screen size before judging read.
- Check renders use view transform `Standard` (the AgX default washes flat colours out); Workbench `TEXTURE` ignores Mapping and UV Map nodes; armatures never render. [4 repos]

## Parts first

Owner rule, every repo: a mesh brief is never built in one go. The 3D artist splits it into parts itself, builds each part alone, then assembles.

1. Part list from the approved concept, before any geometry: each part's name, role, size and ratio measured on the concept, its cross-section (box, round, rounded square, flat), where it joins (axis, socket, contact face) or stands apart, its paint channel. Split by function and by material as well as by natural part. [4 repos] A part is a natural part: a piece with a visible gap to its neighbour is its own part, and each part is one loop-connected mesh, never stacked primitives. A deforming body (skin that bends with a rig) stays one skin. An image-to-3D mesh comes whole: parts first applies to its cleanup and rebuild. [owner rule] Every size is anchored: measured as a ratio to a thing already in the game (the player unit, a door, an approved unit of the family), never a free number (`director-review` §Measure before the eye). A part used several times (a leg, a wheel, a rivet) is built once and placed.
   - When the whole concept does not guide a part, make a concept sheet of that part alone (front, true side, back at one scale and baseline) and agree its grey block before building. For image-to-3D input, one kit sheet: the plain body on one side, each part apart. [4 repos]
2. Build order: base shapes and shared parts first, then the parts made from them, then the assembly.
3. Each part alone: ortho side, top and front, plus a clay copy, beside the concept crop of that part at the same scale. Fix it until it matches, before the next part.
4. Assemble: every part on its axis and socket, every joint enters the part it meets, nothing floats. Then the full checks (lenses below), with the scale anchor standing beside the mesh in every frame.
   - Every moving part (door, lid, wheel, trigger, magazine) is its own object with its origin at its hinge or axle; check it at the open frame. [3 repos]
5. A fix lands in the part's own source and the assembly is rebuilt from it; never edit the assembled mesh. A note on one part changes that part only, and the rest is shown untouched by a diff against the last approved build.
   - Build variants and theme sets from approved meshes (a solved roof, a gate, a wall module, the unit's own prop), not from scratch. [2 repos]

## AI generation

Image-to-3D, image generators for concepts and textures, and the cleanup after them. Steps, settings, prompt templates and failure modes: `references/ai-generation.md`. Tool facts: `references/tools.md`; tools change fast, so re-check a fact older than a month on the live tool.
- Pick the source by kind: organic and character shapes go to image-to-3D; simple hard-surface and kit props, tiers, parts that must fit an existing rig or UV, cars and buildings are built by script (from measured sections) or kitbashed. A generated car or building is a measured reference at most. [6 repos]
- The first approved generated asset of a family is its base: build its siblings, variants and skins from it; never replace it unless the owner names it. [4 repos]
- Style and shape references come from the game: a capture of the running game or a render of the approved in-game model; a variant or skin starts from a render of that object's own model. [5 repos]
- Offer only concepts the game's kit, shaders and generator can build. No image-to-3D credit before the owner picks the concept. [5 repos]
- Image-to-3D input: one object whole in frame on a plain light background, no shadow, text, effects, glass or small repeated detail; limbs and held props apart; a character in its rig's rest pose (full list: `references/ai-generation.md` step 4). Fix every concept defect before the 3D step. [4 repos]
- After one sign-in the agent drives the generator end to end, and asks the artist once, with the price, before each paid step. [owner rule]
- Every generation costs money: lock the prompt on one item, one image, 1K; no spare, test or parallel runs; a size, framing or colour problem is fixed by editing, never by a new generation. [5 repos]
- Before every paid click, set and read back every option (mode, topology, face target, texture size, privacy): a reload or an upload resets them. [7 repos]
- An AI-built asset runs in stages with a stop at each: concept approved per part, rough mesh, mesh check shown (`ai-generation.md` §Allowed choices), artist hand-edit, then cut, rig, UV, texture, export. No later stage spends on a mesh that is not approved. Paid steps keep that order, texture last: retopo and re-unwrap erase a texture. [when art-pipeline=ai-gen/mixed · 8 repos]
- Image-to-3D for game work runs in Tripo Smart Mesh, Quad, for every asset, heroes included; never HD Model, and never the HD Model → retopo route. [owner rule] Write the face target per asset (lens 3) before Generate, about 20 % under the budget: the result can land that far over. [6 repos]
- Batch 3-5 small props per run, stacked with clear gaps; never a whole multi-item concept sheet as one input (it comes back as one flat relief). [3 repos]
- Every generated mesh is raw: run the headless cleanup of `references/ai-generation.md` step 8, in order, before any other use. Weld seam-split verts before any decimate or skin. [8 repos]
- A deforming character body is retopologised (by hand, or the tool's quad mode), never handed back decimated or auto-remeshed; after any decimate, unwrap new UVs and bake colour from the original. Rig steps: `references/ai-generation.md` step 10. [4 repos]
- A generated texture carries baked light: spec 0 and low rim in the game shader; lift baked dark patches on bright colours and clean colour-border halos before atlasing. [5 repos]
- An AI texture for an existing mesh takes that mesh's UV guide or ortho renders as the structure image and the concept as the style, and keeps the exact UV layout (0 px drift). [4 repos]
- Gaussian splats only for a far background built from real photos, with a proxy mesh for collision. Near, animated or rotating content is a mesh. [2 repos]

## Lenses

Judge each lens the scope touches. The brief's `## Lenses` uses the same names and adds repo checks.

### 1. Read at full screen
Does the mesh read as the player sees it, at real size, with no zoom?
- Size on screen = world size × px per world unit at the smallest target screen (brief §Project). A blob feature under ~9 px or a limb under ~4 px does not read on its own (studio default; the brief's read floor wins). Size the thinnest segment (the tip of a limb), not the body. [3 repos]
- Judge on the ground that hides it most and on a real level.
- Judge with the game's lights, post effects, HUD and runtime spawns on, at the real game-view aspect; a studio-lit sheet or a preview without them misleads. [9 repos]
- A detail that needs a close-up is noise. Detail density is in world units: a bigger asset gets more features of the same size, never stretched ones. Under the read floor a detail is made thicker or removed, never shrunk. [5 repos]
- A unit that is small on screen reads through one bold feature, not through many small ones. [3 repos]
- Put the identity mark on the faces the game camera sees (top of head, shoulders and back under a high camera); a front-only feature turns into a line. [3 repos]
- Decor is a few big pieces, never scattered bits; a set that reads busy is cut to about a third. [6 repos]
- Decor stays out of the playfield, roads and spawn zones (keep-out from the spawn code), inside the view at the narrowest aspect, clear of HUD zones, below gameplay props in size and value. [4 repos]
- Compare a set in one row at one fixed scale and the game camera pitch, beside approved members; never auto-fit each item to its frame. [2 repos]
- In a tier set, on-screen area grows about 10 % per tier at the game camera. [1 repo]
- Paste a concept into a real game capture at real size before showing it; a concept richer than the game is redrawn. [when art-pipeline=ai-gen/mixed · 2 repos]
- Prove a change with a before and after pair from the same save and camera, plus a wireframe render for a mesh change. Never compare against memory. [4 repos]
- Before "done", tick every item of the request against a fresh capture and name what is not done. [4 repos]

### 2. Silhouette and form
Do the big masses read, and is facing obvious?
- Few big masses with readable pinches between them; the brief names the masses of each family. What threatens (a weapon, a horn) breaks the outline and points where it threatens.
- A grayscale copy, a black silhouette and a copy shrunk to its real phone size (often 64-128 px tall) still read the 3-5 traits the brief names. [2 repos]
- Check what the outline reads as from the game camera: a long thin body with a bright tip reads as a projectile, a flat disc facing the camera as a pickup. Fix by mass layout, not color.
- Before any geometry, count every repeated detail of the concept at full resolution and measure its ratios and thicknesses. "Not like the concept" is fixed in mass, count and proportion first, never in colour. [4 repos]
- Grey blockout first, overlaid at the reference camera, passing by numbers before any detail (silhouette IoU ≥ 0.85, then ≥ 0.90 at the form stage; `references/mesh-methods.md` §Form). IoU is blind to holes: a hole check runs beside it. [2 repos]
- Grow a part's details from its body: bands, ridges, rims and hems are loops or extrusions, never stacked primitives. [5 repos]
- Plates, blades and edges have real thickness from the reference; single-layer sheets only for alpha cards and glass. [5 repos]
- A higher tier keeps every feature of the tier below and adds one big mass or exaggerates a shape it has; never small trims or a colour change alone. [3 repos]
- A variant differs in shape (twist, height, slimness), not only in colour. [1 repo]
- A cleanup keeps shape, position, size and colour. A broken mesh is fixed by relinking its topology, never covered by a patch or an extra part. [3 repos]

### 3. Budget and topology
Is every tri buying read?
- About 5 tris per lit pixel is speckle: the budget follows the size on screen, and the brief sets the number per family. Unique hero meshes may spend more.
- Before building, write the tri target per part from its role and screen area, taken from a shipped member of the family. The budget is a ceiling, not a target. [7 repos]
- Studio defaults by family, on-screen size and platform; sizes are px tall on a 1080×2400 portrait screen. The brief's numbers win, and a row whose size or platform differs from the game's is not a default.
  - Static prop up to about 150 px: 200-2,000 tris, one shared palette or atlas material. [when platform=mobile · 5 repos]
  - Held item (weapon, tool) on a hero about 100-170 px tall: 250-1,000 tris, top tier up to about 1,200; one atlas cell. [when platform=mobile · 3 repos]
  - Hero or squad unit about 100-170 px tall: 3,000-4,500 tris, one shared palette texture. [when platform=mobile · 3 repos]
  - Crowd unit about 35-70 px tall: 1,500-2,000 tris near, about 900 far (one un-subdivide), 1-2 materials. [when density=crowd, platform=mobile · 2 repos]
  - Stylized map tree on a tilted overview camera: 350-1,300 tris, one shared material. [when platform=mobile · 2 repos]
  - Small humanoid or chibi rig: about 20 bones. [when platform=mobile · 2 repos]
- Flat shading splits verts per face: about 3 verts per tri in the exported file. Count verts and file size from that, not from the tri count. [3 repos]
- Judge topology by loop flow in a wireframe, not by tri count: loops only where the mesh bends, deforms or is cut; caps closed by a quad grid, never a fan or an n-gon; no long fan triangles on a smooth surface. Low poly means enough mesh to show the form, not the fewest tris. [6 repos]
- Round parts: the side count follows the radius and the screen size (table in `references/mesh-methods.md`); a revolved body is one quad mesh of about 16 sides (20 to look rounder) with fans only at the poles. [5 repos]
- Bevel only edges that catch light or make the outline: 1 segment by default, 2 at most (3 only on a big round edge), radius from the reference. [3 repos]
- Repeated parts get fewer and bigger, never lower-res: drop a count before a segment; build one branch and rotate-copy it. [3 repos]
- Foliage by camera: under a top-down camera, solid one-sided leaves; under a side or near camera, sparse alpha cards, never leaf-mesh clusters. [owner rule]
- Reduce by structure (whole edge loops, coplanar merges, fewer sides; steps in `references/mesh-methods.md` §Topology). Collapse-decimate never touches a hard-surface, stylized or hand-looped mesh; it is for organic triangle soup only. [6 repos]
- Prove a reduction with numbers: tris before and after (after modifiers), two-way surface deviation, silhouette error at the game camera (≤ 1.5 px held). Never dissolve an edge on a UV island border or a loop across a joint. [5 repos]
- Shading: one welded mesh. Clear stale custom normals after import, merge or generation, then Smooth by Angle at the source's own break angle (30-50 degrees held). Never split the mesh at hard edges or fake a rounded edge by bending normals. [6 repos]
- Manifold where a remesh or boolean touches it. No loose shards, no hidden interior faces. Detail under the read floor is cut, not decimated into shards. [2 repos]
- Cut what the game camera never sees (undersides, insides, bottoms on the floor), by the strict cull of `references/mesh-methods.md` §Topology. An inverted-hull outline mesh: cull or stay closed by `references/choices.md`. [5 repos]
- Organic topology (heads, faces, creature bodies) is never invented or patched by script: the AI copies the artist's base mesh or its approved parts. [2 repos]
- The bake prints tris per part and the sum; a budget check needs the sum.
- After every build, run the mesh QA in `references/mesh-methods.md` §QA. [4 repos]

### 4. Axes, origin, scale
Does the mesh face, sit and size per its family contract?
- One contract per family: axis, forward, origin, scale, part names, sockets. Studio default for props and buildings: metres, Z up, front −Y, origin at bottom centre (min Z = 0) or at the hinge, snap or grip point the code uses; rotation and scale applied, one root. Read two neighbour assets in the same file before setting a new one. Floor-anchored families sit on the ground plane. [10 repos]
- Blender is Z-up, and each export format and engine loader maps axes its own way; an object-level turn at export can land on the node, not in the verts (glTF: `references/blender-5.2.md`, sections 3 and 9). Prove the final facing in the engine.
- Prove facing with numbers (mean forward coordinate of a known side part or vertex group), never by bone positions or by eye; never add a 180-degree offset blind. [2 repos]
- Game size lives in the mesh and engine scale stays 1: resize the mesh by one uniform factor and apply it; bake a size tuned in the engine back into the mesh. A rig whose clips or prefab depend on its object scale (a cm rig at 0.01) never gets scale applied. [3 repos]
- Size against a ruler measured in the game: the hero height in game, a 1.7 m human, door and storey, approved members of the family. Size with every runtime scale applied (random range, stage scale). [7 repos]
- Measure a character's height, span and ground offset on the deformed mesh in its play pose, never on bind-pose bounds or bones; scale mesh and rig together. [3 repos]
- After any place, replace or restyle, re-check size and contact: nothing floats, sinks more than 2 cm or pokes through. [4 repos]
- A static prop's main face points at the fixed game camera, even when its concept was drawn at an angle; turn the instance to its in-game facing before rendering a check. [when control=auto · 2 repos]

### 5. Paint
Does the paint read at the game camera, in the way the game paints its meshes?
- How a family is painted (shared paint channels or roles, an atlas, materials per part) is the game's pipeline: the brief names it. The colours are the owner's look decisions (repo brief).
- The contrast between painted parts reads in grayscale.
- Separate by value, not hue: a unit holds at least 2:1 linear luminance against the ground right behind it on a game capture, re-measured after any ground, fog or light change. [4 repos]
- Set and check colour on the shipped texture in an engine render under the game light; a Blender or procedural preview misleads. [2 repos]
- Measure a colour's on-screen share and lightness from the real frame or the faces the game camera sees, not whole-mesh area. [5 repos]
- Glow needs area and a darker surround to read; a few tiny dots do not.
- A thin part needs a value gap against the ground it stands on: as dark as the ground, it vanishes.
- A colour or texture change lands in the texture source as its own layer, never as a material tint. An artist-made hero texture is never changed unasked. [3 repos]
- Palette atlas: each face's UV sits in the centre of one colour cell (a UV across cells streaks). The shared palette is never edited for a variant: the variant gets its own palette on its own material. A hero shown large gets its own texture. [7 repos]
- Flat cells read flat in game: every part samples a dark-to-light gradient (dark at the base, light at the top). A prop that gets rotated bakes no fixed sun side. [5 repos]
- Matte by default: spec 0 or very low, eyes keep a dot. A held prop uses its owner's shader and palette. Glass reads glossy and clear; a large glossy body takes one smooth low highlight, never toon-stepped bands. [6 repos]
- No fine procedural noise, grain, cracks or speckle: noise is coarse and in large masses, grime darkens at most 10-15 % and only where logical, surface detail stays sparse and off the playfield. [7 repos]
- No pure white or pure black: count clipped pixels under the game light and post. [3 repos]
- A repainted or flat region keeps form shading: recesses darker, raised layers with a bright lip. A hit or upgrade flash is a glow that keeps the shading, never a flat overlay. [5 repos]
- Cutout alpha is hard 0 or 255 with colour bled into transparent texels. Every image step keeps the alpha channel (it may carry smoothness or glow). [5 repos]
- Team colour sits on faces the game camera sees, inside the cells the team swap changes, at the screen share approved units hold. [when density=crowd · 2 repos]
- Baked ground and decor shadow and AO is soft, every shadow source at one darkness; never brighten a bake by gain (cost: lens 9). [when platform=mobile · 3 repos]
- No real brand name or logo on any texture or mesh; check generated references for it. [2 repos]
- Paint methods (sharp colour borders, painting from the mesh, local fixes, recolour passes, UV layout): `references/mesh-methods.md` §Paint. [4 repos]

### 6. Rig, sockets, motion
Do sockets follow the shape, and does a rig hold up in a frame series? Motion inside a clip is the animator's (`game-animation-craft`). Weights, cloth, chains and deform numbers: `references/rigging.md`.
- Every point code attaches or spawns at (grip, muzzle, rider seat, entrance) is a named non-deform socket bone or empty, measured on the posed mesh, kept in data or as an object, never a code constant. Sockets follow every reshape. [5 repos]
- Pick a grip or a rider's seat bone by the least penetration or gap swing over every game clip. [1 repo]
- Procedural gait: step timing follows live body speed, not walk speed; a fixed step at top speed overreaches, and legs lock straight and skate. Measure stride room under full reach so knees stay bent.
- Judge a rig, procedural or skinned, only from a frame series at sim tick rate or a looping clip. Foot skate, overreach, popping, stuck poses, torn skin and parts through the body are BLOCK.
- After every weight change, pose-test the exported game mesh (subdivision applied, accessories on) through every game clip and at the motion extremes: max edge stretch against rest and triangle-overlap penetration (`references/rigging.md` §Deform checks), then the worst spot over a frame series, zoomed in. A better number alone is not a fix. [5 repos]
- A character that may be rigged gets joint loops from the start (decimate cannot add them) and is made in a rig rest pose that keeps its concept body (`references/rigging.md` §Rest pose). [2 repos]
- Put each joint inside the mesh at the middle of the bending mass, found from cross-sections, mirrored left to right with roll. Re-measure after every mesh change; old landmarks do not carry over. [4 repos]
- Fix a deform fault at its cause (triage table in `references/rigging.md`). Never smooth a big joint's weights to hide a stretch: move the pivot toward the fold, or add a twist or half-angle helper bone. [3 repos]
- Weight by bone chain or zone-confined bone heat, then smooth, drop weights under 0.02, normalise; blend two different weight sets over about 3 edge rings. [3 repos]
- Bone influences per vertex: 4 by default; other counts: `references/choices.md`. [5 repos]
- Bind each rigid piece (hat, helmet, plate, a hard creature segment) 100 % to one bone that never stretches, pivot at its joint; only soft pieces take body weights. [5 repos]
- Weight cloth by the garment rules in `references/rigging.md` (surface transfer plus smoothing, checks after every transfer). [3 repos]
- Swinging capes, hair and scarves get spring bone chains that deform but stay unkeyed, so the engine simulates them. [2 repos]
- A skeleton that keyed clips share is a contract: keep bone names, hierarchy, direction, roll and count. A new mesh fits it by joint translation only; the shared rig only gains leaf or twist bones; a model with its own needs gets its own rig. [5 repos]

### 7. Pipeline and SSOT
Is the mesh reproducible from one source with one command?
- Every mesh has a source (`.blend`, recipe script, or edited image-to-3D object) and one reproducible bake. The engine takes mesh and rig only through that bake: no side export, no fallback; a missing source fails the build. The AI never hand-edits a generated file; it reruns the bake. [3 repos]
- An artist's hand edit on a generated file makes that file the source. No bake writes over it: guard it (a keep list, or a check that fails when the file changed since the last bake), or fold the edit back into the generator's numbers and prove the rebake matches it. [owner rule]
- Before any script writes, diff the target per object (verts, UV, colour) against the last commit to find the artist's hand edits. Change only the named part, in place. [8 repos]
- In Unity the committed game file is the script-exported FBX; the `.blend` source lives outside `Assets/`. [owner rule]
- A data row is the only place a number lives. Bakes print tris and sockets; gates fail loud. Old outputs pruned, no orphans: after a pick, the unchosen versions, unused textures and disabled model branches are deleted, not hidden (a disabled branch still ships).
- A value the artist tunes (colour, scale ratio, AO strength) lives in a data row or an editable material, never only in generator code. A value tuned in the engine is copied back to the source in the same turn. [5 repos]
- Change only the part and property the request names: a mesh task never touches game logic, config, design data, VFX, light or another asset unnamed. List any extra idea and ask; "continue" after an offer is not a yes. [7 repos]
- Build a new version beside the old (`<name>_new`) and keep a dated backup of every file you touch until the artist approves; swap only when told. A part that got worse is reverted at once, judged against the best approved version. [7 repos]
- One source `.blend` per asset (one writer: §Blender 5.2 LTS). Merge into a shared file only after approval, by script, with a backup. Read a shared atlas or PSD from disk right before writing it. [6 repos]
- When the artist fixes one sample and says "do the others like this", copy that exact change to each target, keeping its position, size and colour cell; never rebuild your own version. [3 repos]
- Keep the source live (modifiers, boolean cutters) and apply only at export into a separate game file; measure and QA the game file. [3 repos]
- Only shipped files live where the engine loads or git tracks: concepts, renders, captures and backups go to an untracked folder. Never pack images into a project `.blend`. [4 repos]
- Each asset's build script lives in the repo, rebuilds from zero and asserts its inputs and targets before it writes. [4 repos]
- Prove determinism on the exported file's bytes, not the `.blend` (headless saves are not byte-stable).
- Before committing a re-export or a re-saved `.blend`, diff its content against the repo; revert files that were only re-saved. [3 repos]
- Generalize a bake by data and prove old rows byte-same before shipping.
- A gate only in one entry script guards only that route: gate the shipped output too.
- Name objects, meshes, materials and textures by what they are, the same in Blender and the engine. [3 repos]
- Never edit a material or asset that others share for one case: copy it for that case. [2 repos]
- One base mesh and prefab per family, shared across levels; size, cut and level variants are overrides or importer outputs of it, never baked copies. [3 repos]
- Before modelling a new prop, search the repo's files, kits and packs; reuse, recolour or kitbash first. [2 repos]
- Working with an artist who hand-edits between AI steps: `references/artist-loop.md`.

### 8. Downstream
Did everything built from this mesh follow?
- Mesh change → list and rebuild everything built from it (icon, LOD, collider and hit volumes, merged runtime meshes, baked shadow and AO, blendshape bakes, data rows; the brief lists what) and say which outputs do not follow by themselves. After a source swap, confirm in play that the game uses the new asset (no flag or fallback hides it). Icons rebake and get judged. [5 repos]
- Build each LOD on purpose by dropping whole parts (bevels, subdivision, cards, fronds) with UVs kept; never decimate a hard surface or foliage. LODs only for assets placed many times; the switch never shows at the near play distance. [4 repos]
- Colliders are primitives or a convex mesh under the engine's cap, never the render mesh. Hit volumes come from skin weights (a capsule per dominant bone) and rebake after a weight change. [3 repos]
- Render icons from the approved in-game model, never cut out of concept art, at the angle and size of the existing icons. [3 repos]
- Ground props with a baked contact AO (a decal or a floor bake); rebake after any prop move. [2 repos]
- A tiered item set shares one base mesh per shape stage, recolours by atlas cell, and gives each item line its own top-tier silhouette. [when feel-core=count · maybe monet=iap-first · 1 repo]
- A skin offers only looks the existing shader can build. [when monet=hybrid · 1 repo]

### 9. Cost
What does it cost at the crowd count it must survive? Recipes: `references/scene-cost.md`.
- State: draw calls added (an outlined submesh counts two; each shadow caster one more), instanced Y/N, materials added, file size, engine verts (after seam splits), texture memory, frame tris as tris × instances × passes, crowd count.
- Crowd rule: a mesh seen 100+ at once is instanced, shares one material, and stays near the crowd budget. [when density=crowd · 3 repos]
- A prop family, a scene or a unit shares one material on one palette or atlas texture; recolour by moving UVs to another cell. Never add a material, texture or mesh copy without asking; say how many a change adds. [when platform=mobile/web · 9 repos]
- One skinned mesh and one skinned renderer per character: body, weapon and cloth joined, one material slot per part in a fixed order the code reads. Plan a crowd unit so from day one. [5 repos]
- Merge static scenery into one renderer per (material, casts shadow, receives shadow) bucket per zone; leave out anything that animates, tweens or unlocks. About 12-28 renderers per island or arena held on mobile. Measure batches in the real game scene. [when platform=mobile/web · 7 repos]
- Draw repeated props (trees, road pieces, stacks) GPU-instanced, LOD props too. [4 repos]
- Bake shadow and AO of what never moves into one texture and turn realtime cast off on the baked objects (`references/scene-cost.md` §Shadows); realtime shadows only for moving units; rebake after any ground or decor change. [when render=3d · 5 repos]
- Small decor casts no realtime shadow. [4 repos]
- Use blob or plane shadows for characters and props instead of realtime shadows where the look allows. [when platform=mobile · 4 repos]
- In a crowd only units cast realtime shadows, from their far LOD mesh; props cast none; the lowest quality tier uses blob shadows. [when density=crowd, platform=mobile · 2 repos]
- Give a crowd unit a far LOD (un-subdivided mesh), and below about 24 px on screen swap the skinned renderers for one simple mesh. [when density=crowd · 2 repos]
- Skinned units: from about 25 on screen, skin on the GPU. [when density=crowd · 4 repos]
- Textures: ASTC 6×6, 4×4 only where the artist names it. Size at most about 1.2× the largest displayed size: distant small props and FX 256, palettes, props and creature cells 512, faces and close-up characters 1024; turn a generator's 8K output off. [when platform=mobile · 3 repos]
- Alpha clipping off on every opaque material whose UVs touch no transparent texel (clip costs early-Z). [when platform=mobile · 2 repos]
- Before re-making far scenery, measure its pixel share and shader cost; geometry is rarely the cost. [2 repos]
- Measure cost at a frozen max-content state from fixed camera poses, one change per A/B, every number labelled with its source. An editor number is never a device number: measure frame time on a target device before calling a mobile budget met. [5 repos]
- A frame accepted on a mobile portrait screen sat at about 100-350k tris (editor numbers). [when platform=mobile · 3 repos]
- Raise a `COST` line in the report, for the owner to decide, when any is true: a mesh can appear 100+ at once; a family budget is exceeded or raised; a change adds a material, a draw call per instance, a non-instanced crowd path, a per-frame buffer rebuild, or a texture over 1024 px on a face or character or over 512 px on a prop (the brief may set another cap); a rig or gait change touches per-frame CPU (IK, matrices, LOD rate).

## Evidence rules

- Every look verdict comes from the player view: real game camera, full screen, the screen sizes in brief §Project, dpr 1, motion blur off. The player cannot zoom: a look is judged only at full screen. Too small or too busy at full screen IS the finding.
- Never judge a look from a zoomed, cropped, close-up, follow-cam or dpr 2 image. A follow-cam close-up can look fine while the bug is a 30 px smudge in game.
- Zoom to hunt defects: close-ups, crops and probes find tears, seams, contact and foot slide, penetration and a dirty wireframe that full screen hides. A defect found that way is a finding; a close-up never passes a look. [owner rule]
- A view of one part, a clay copy, a 3D app render or a tool preview is a technical check: assembly, alignment, joints and match to the concept (§Parts first). It passes or fails a build stage, never a look. A stage that has no assembled unit in the game yet is reviewed on these views; the look verdict waits for the assembled unit in player view.
- Numbers over eyes: facing, role share, socket count, tris, island count come from probes and bake lines.
- Motion and rigs need a frame series or looping clip. Done is a capture at the game camera or numbers taken on the imported asset in play, never "compiles" or "reimported with 0 errors". Confirm a QA alarm by image before an automatic fix, and look again after it. [7 repos]
- Review only after the bake lands; a review of the old output is wasted.
- No frame → "unverified, needs a look". The user's eye is final.

## Learn

- A lesson from review or build work → a `LEARNED` line in the report; the main loop gives it its home in the repo brief (`director-review` §Lessons), even when it reads generic. It stays in its repo.
- A new source → the repo brief's `references/sources.md` (URL, verified Y/N).
- A Blender fact not in the 5.2 references is a tool fact: dump it from the local build or verify it in the 5.x docs, then add it to `references/blender-5.2.md` or `references/blender-5.2-api.md` with source and date, naming no game. Never write a 4.x fact.
- An AI tool fact (a setting, a price, a limit, a model name, a browser-driving trick) is a tool fact too: it goes to `references/tools.md` under its tool, with the tool version or the date it was seen, naming no game. A newer fact replaces the old line.
- Apart from tool facts, this craft takes nothing from a repo session. It changes only in a session opened in `~/.claude`, or when the owner says in that message that a rule is for every repo; the rule then goes into its lens here, into an agent or into `director-review`. How a tag changes: `game-profile` §Learn.
