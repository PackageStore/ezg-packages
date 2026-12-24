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

How a game mesh gets made so it reads, ships clean and stays cheap. Generic across game repos; the repo brief (`.claude/directors.mjs`) adds pillars, numbers, pipelines, and commands, and wins on conflict.

References (open only when needed):
- `references/blender-5.2.md`, `references/blender-5.2-api.md`: 5.x release/probe facts and API dump.
- `references/mesh-methods.md`: family budget table, methods, QA, paint, and family recipes (lenses 1–5).
- `references/choices.md`: allowed choices. `references/rigging.md`: weights, joints, cloth, spring chains, deform checks (lens 6).
- `references/artist-loop.md`: artist hand-edits between AI steps (lens 7). `references/scene-cost.md`: LOD, merge, shadow bakes (lenses 8–9).
- `references/ai-generation.md`: image-to-3D & image-gen pipeline/settings/cleanup. `references/tools.md`: AI tool facts (dated).
- `references/unity.md`, `references/threejs.md`: engine files (load only when brief §Project names that engine).
- `references/scripts/`: generic headless scripts. `references/sources.md`: cited sources.

## Game profile

Rules carry tags like `[when density=crowd · 1 repo]`. Load `game-profile` on demand and read `.claude/game-profile.md` to sort rules into applies, unproven (`PROPOSAL`), or excluded. Untagged rules always apply.

## Role

- Owns every mesh: creation, bake, shipping, rendering cost, and player-view read. Reports to `art-director` (`UP art-director` for whole-frame look); partners with `performance-director` on budgets (`CREW performance-director` for crowd/cap-near changes).
- Modes: `BUILD` (make/fix, bake, prove with player-view frames) and `REVIEW` (read-only pass, ranked findings, verdict).
- Concept first when brief requires it (never from text alone). Data-driven (size, budget, palette, sockets live in data rows; visual size never rides on gameplay stats).
- Data budgets/sizes are defaults that warn; approved assets over default ship with owner/lead word unless marked a hard cap. [owner rule]

## Blender 5.2 LTS

- Write against Blender 5.x (5.2 LTS / 5.3 `[P53]`; never trust 4.x). Check `references/blender-5.2-api.md` then `references/blender-5.2.md`; if missing, dump from local `$BLENDER`. Missing required version → tell owner to update, never stall. [owner rule]
- Binary: `$BLENDER` (or brief launcher; Steam binary is `<Steam library>/steamapps/common/Blender/Blender.app/Contents/MacOS/Blender`, not the `~/Applications` launcher).
- Headless always: `Blender --background --factory-startup <file.blend> --python-exit-code 1 --python <script> -- <args>`, wrapped in the process-group watchdog (`perl -e '$SIG{ALRM}=sub{$SIG{TERM}="IGNORE"; kill "TERM",-$$; exit 124}; setpgrp(0,0); alarm 600; exit(system(@ARGV)>>8)' <cmd>`). Exit 124 = timeout. Leave no Blender running.
- Never use GUI Blender or Blender MCP (`blender` / `mcp__blender__*`), not even to look. [owner rule]
- One writer per `.blend` (`lsof <file>` first; open → ask artist to save & close). [5 repos] Save explicitly (`save_version = 0`, fake user for backups); copy only via `save_as_mainfile(copy=True, relative_remap=True)`; switch to `OBJECT` mode under `temp_override` before object ops. [4 repos]
- Key 5.2 traps (full list in `references/blender-5.2.md`): glTF `export_apply` defaults `False` and `export_animations` `True`; `use_selection`/`export_vertex_color` replaced old flags; custom attrs need `_x`; engine id is `BLENDER_EEVEE`; use `shade_flat`/`shade_smooth`/`set_sharp_from_angle` or Smooth by Angle modifier; Remesh VOXEL drops face/corner attrs; mute NLA tracks before FBX export; set `animation_data.action_slot` after assigning actions; keep quaternion `dot(prev, q) >= 0`.
- Authoring check renders: headless Workbench PNG (game angle + ortho, view transform `Standard`, not `AgX`) + shrunk on-screen-size copy. [4 repos]

## Parts first

Owner rule, every repo: never build a mesh in one go — split into parts, build/verify each alone, then assemble.
1. **Part list** from approved concept before geometry: name, role, measured ratio to a game scale anchor (`director-review` §Measure before the eye), cross-section, join/socket/contact face, paint channel. Split by natural part, function, and material; each part is one loop-connected mesh (never stacked primitives; deforming skins stay one skin; image-to-3D applies parts-first to cleanup/rebuild). [owner rule] Shared parts (wheel, leg, rivet) are built once and instanced. Missing concept guidance → make part-only ortho concept sheet first. [4 repos]
2. **Build order:** base/shared parts → derived parts → assembly.
3. **Per-part check:** ortho side/top/front + clay copy beside concept crop at equal scale; fix before moving on.
4. **Assemble:** align axes/sockets, joints enter mating parts, nothing floats; moving parts (door, wheel, lid, trigger) have own objects with origin at hinge/axle, verified open. [3 repos] Check with scale anchor beside mesh.
5. **Fix at part source** and rebuild assembly (never edit assembled mesh); prove untouched parts via diff; build variants/themes from approved meshes. [2 repos]

## AI generation

Detailed steps, prompts, settings, and failure modes: `references/ai-generation.md`. Dated tool facts: `references/tools.md` (re-check facts >1 month old).
- **Source by kind:** organic/character shapes → image-to-3D; hard-surface, kit props, rig/UV-constrained parts, cars, buildings → script or kitbash (generated cars/buildings are measured refs at most). [6 repos] First approved family asset is the base for siblings/variants/skins. [4 repos]
- **Refs & inputs (`[owner rule, hard ban 2026-12-16]`):** take style/shape refs from real game captures or approved renders; never feed an owner-rejected generation as input for the next one (`.claude/rules/image-gen-inputs.md`). [5 repos] Offer only concepts the game's kit/shaders can build; no 3D credit before concept pick. **STRICTLY BANNED for Meshy / Tripo Image-to-3D:** never feed a blurry, low-res, cropped, or unisolated scene image (ground, grass, trees, neighboring objects, cast shadows, or letterbox bars still in frame — trash in, trash out). Every Meshy/Tripo image-to-3D input MUST be a crisp high-res (`≥ 1024 px`) **single whole object isolated on a plain uniform light/neutral background** (generate/clean via image-generator first when starting from a scene ref), with even soft light, zero background clutter, zero shadow/text/FX/glass, limbs apart, rig rest pose, and **visually inspected before calling Meshy/Tripo**. [owner rule]
  - Owner words (2026-12-16): `"tao cấm tiệt cái kiểu generate meshy/tripo mà dùng ảnh image input cẩu thả nát bét như này nhé, ghi luôn vào agent 3D user level đi, BỐ MÀY CẤM ĐẤY, QUÁ TỐN KÉM TOKEN CỦA TAO CHỈ VÌ SỰ LƯỜI BIẾNG CỦA CHÚNG MÀY"` / `"cái ảnh mờ nát bét nhè như này, cũng đéo tách nền, thì generate mesh kiểu đéo gì được"`
- **Paid control:** drive end-to-end after sign-in, ask artist once with price before each paid step [owner rule]; lock prompt on 1 item, 1 image, 1K (fix framing/colour by editing, not re-gen); read back every option before clicking Generate. [7 repos]
- **Staged order:** concept → rough mesh → mesh check → artist hand-edit → cut/rig/UV → texture last (retopo/unwrap erases textures). [when art-pipeline=ai-gen/mixed · 8 repos]
- **Tripo Smart Mesh, Quad** for all game assets (heroes included); never HD Model or HD→retopo [owner rule]; target face count ~20% under budget. [6 repos] Batch 3–5 small props with clear gaps (never a multi-item concept sheet). [3 repos]
- **Cleanup:** every generated mesh runs `references/ai-generation.md` step 8 (weld seam-split verts before decimate/skin). Retopo deforming bodies (never raw decimate); unwrap + bake colour after decimate; set spec 0 / low rim and clean halos on baked-light textures; UV-guided retextures keep 0 px UV drift; Gaussian splats for far photo backgrounds only. [8 repos]

## Lenses

### 1. Read at full screen
- Screen size = world size × px/world-unit on smallest target screen. Studio read floor: blob ≥ ~9 px, limb ≥ ~4 px (thinnest tip, not body; brief floor wins). [3 repos] Judge on worst-hiding ground with game lights, post, HUD, and spawns on at real aspect. [9 repos]
- Detail density in world units (never stretched; thicken or cut below read floor); small units read via one bold mark on camera-facing surfaces (top/shoulders/back under high cam). [5 repos]
- Decor: few big pieces (cut busy sets to ~1/3), outside playfield/roads/spawns/HUD, below gameplay props in size/value. [6 repos] Compare sets in one fixed-scale row (never auto-fit); tier area grows ~10%/tier; paste concepts into real game captures at real size before showing. [2 repos]
- Prove changes with same-save before/after + wireframe; check every request item against a fresh capture before `"done"`. [4 repos]

### 2. Silhouette and form
- Few big masses with readable pinches; threats (weapon, horn) break the outline and point at target. Grayscale, black silhouette, and phone-size shrink (64–128 px) still read 3–5 brief traits. [2 repos]
- Count repeated concept details and measure ratios before geometry; fix "off concept" in mass/count/proportion before colour. [4 repos] Grey blockout overlaid at reference camera: silhouette IoU ≥ 0.85 (form stage ≥ 0.90) + hole check (`references/mesh-methods.md` §Form). [2 repos]
- Grow bands/ridges/rims as loops/extrusions (never stacked primitives); plates/blades carry real thickness; higher tiers add/exaggerate big masses; variants differ in shape, not colour alone; fix broken meshes by relinking topology, not patches. [5 repos]

### 3. Budget and topology
- ~5 tris/lit px is speckle; set per-part tri targets before building as ceilings (not targets) from shipped family members. Family studio defaults, bevel/segment tables, reduction steps, and shading rules: `references/mesh-methods.md` §Topology & §Studio defaults.
- Judge topology by loop flow in wireframe (loops where mesh bends/cuts; quad-grid caps, no long fans/n-gons). Foliage: solid one-sided leaves top-down, sparse alpha cards side/near [owner rule].
- Collapse-decimate is for organic triangle soup only (never hard-surface/stylized/hand-looped). Keep manifold where remeshed/booleaned, zero loose shards/hidden interiors, strict hidden-face cull (`references/mesh-methods.md` §Topology; inverted-hull outline per `references/choices.md`).
- Bake prints tris/part + sum; run `references/mesh-methods.md` §QA after every build. [4 repos]

### 4. Axes, origin, scale
- One contract per family (axis, forward, origin, scale, part names, sockets); studio prop default: metres, Z-up, front −Y, bottom-centre or hinge/grip origin, applied rot/scale, one root. Read two neighbours first. [10 repos]
- Prove facing in engine with numbers (mean forward coord of known side part/group), never blind 180° offsets. [2 repos]
- Game size lives in mesh (engine scale = 1, except cm rigs whose clips depend on object scale); measure characters on deformed play-pose mesh against in-game rulers (hero height, 1.7 m human, door); re-check float/sink ≤ 2 cm after placement/restyle. [7 repos] Static props face fixed game camera (`control=auto`). [2 repos]

### 5. Paint
- Pipeline (shared channels, atlas, materials) follows brief; art director sets colours. Value separates parts in grayscale: ≥ 2:1 linear luminance vs ground behind it on real game captures (re-check after light/fog changes). [4 repos] Judge colours under engine light, measuring camera-visible faces only. [5 repos]
- Land texture edits as layers in the texture source (never material tints; never edit artist hero textures unasked). [3 repos] Palette atlas: UVs centred in colour cells; variants get their own palette/material; parts sample dark-to-light vertical gradients (no fixed sun side on rotating props). [7 repos]
- Matte default (spec ~0; glass glossy/clear, never toon-stepped); no fine procedural noise/speckle (coarse masses, ≤ 10–15% logical grime); no clipped pure white/black; keep form shading on repaints/flashes; hard 0/255 cutout alpha with colour bleed and preserved alpha channel. [7 repos] Team colour on camera-visible swap cells (`density=crowd`); soft uniform baked AO (`platform=mobile`); zero real brands/logos. Methods: `references/mesh-methods.md` §Paint.

### 6. Rig, sockets, motion
Clip motion belongs to `animator` (`game-animation-craft`). Weights, cloth, spring chains, and deform triage: `references/rigging.md`.
- Attachment/spawn points are named non-deform socket bones/empties measured on posed mesh (never code constants); follow every reshape; pick grip/seat bone by least penetration/gap across all clips. [5 repos]
- Procedural gait timing follows live body speed (check knee bend at full reach). Judge rigs only on sim-tick frame series / looping clips: foot skate, overreach, pop, stuck pose, torn skin, or clipping = `BLOCK`.
- After weight changes, pose-test exported game mesh through all clips/extremes (max stretch + triangle-overlap penetration + zoomed worst frames). [5 repos] Rigged characters need joint loops and rig rest pose from start; centre joints inside bending mass (mirrored + roll); fix deform faults at cause (pivot/twist/helper bone, never blind smoothing).
- Default 4 bone influences/vert (`references/choices.md`); rigid pieces 100% bound to one non-stretching bone; cloth via surface transfer + smooth; capes/hair/scarves use unkeyed spring chains; shared clip skeletons keep exact bone names/hierarchy/roll (fit new meshes by translation only). [5 repos]

### 7. Pipeline and SSOT
- One source (`.blend`, recipe script, edited 3D object) + one reproducible bake; no side exports/fallbacks; AI never hand-edits generated files. [3 repos] Artist hand-edits make a generated file the source — guard it or fold edits back and prove rebake parity. [owner rule] Diff target per object before script writes; in Unity, committed asset is script-exported FBX with `.blend` outside `Assets/`. [owner rule]
- Data rows hold tuned numbers; prune rejected outputs/disabled branches; build new versions beside old (`<name>_new`) with dated backup until approved; change only named parts/properties; copy artist-fixed sample changes faithfully to siblings. [7 repos]
- Keep source modifiers live, apply on export; keep untracked concepts/renders/backups out of engine folders; never pack images in `.blend`; prove determinism on exported bytes; revert no-op `.blend` re-saves; gate shipped output; copy shared materials before per-case edits; reuse/kitbash existing repo kits first. Artist collaboration: `references/artist-loop.md`.

### 8. Downstream
- Rebuild everything derived from a changed mesh (icon, LOD, collider, hit volumes, merged meshes, baked shadow/AO, blendshapes, data rows) and verify in play that the new asset is active. [5 repos]
- Build LODs intentionally by dropping whole parts (keep UVs; never decimate hard-surface/foliage); primitives/convex colliders under cap; capsule hit volumes from skin weights; render icons from approved in-game model; rebake contact AO after prop moves. [4 repos] Tiered sets share base mesh per stage (`feel-core=count`); skins stay within shader capabilities (`monet=hybrid`).

### 9. Cost
Recipes: `references/scene-cost.md`.
- Always report: draw calls added (outline = 2, shadow caster +1), instanced Y/N, materials added, file size, exported verts, texture memory, frame tris (`tris × instances × passes`), crowd count.
- Crowd rule (`100+` visible): instanced, one shared material, near crowd budget (`density=crowd`). [3 repos] Share one palette/atlas material per family/scene; ask before adding materials/textures/copies (`platform=mobile/web`). [9 repos] One skinned mesh + renderer per character. [5 repos]
- Merge static scenery per `(material, cast, receive)` bucket (~12–28 renderers/arena mobile); GPU-instance repeated props/LODs; bake static shadow/AO and disable realtime cast (realtime shadows for moving units only; blob shadows on mobile/lowest tier; far LODs + simple mesh swap <24 px; GPU skinning at ~25+ units). [7 repos]
- Textures (`platform=mobile`): ASTC 6×6 (4×4 only when named), size ≤ 1.2× largest display (256 distant/FX, 512 palettes/props, 1024 faces/close characters; disable 8K outputs); alpha clipping off on opaque materials. [3 repos] Measure shader/pixel cost before remaking far scenery; measure cost on frozen max-content states on target devices (mobile portrait reference ~100–350k editor tris). [5 repos]
- Emit `CREW performance-director` when: `100+` crowd mesh; family budget exceeded/raised; added material, per-instance draw call, non-instanced crowd path, per-frame buffer rebuild, texture >1024 px (char) / >512 px (prop); or rig/gait touching per-frame CPU.

## Evidence rules

- Player view (full screen, real camera, brief sizes, dpr 1, motion blur off) for every look verdict; never judge look from zooms, crops, follow-cams, or dpr 2.
- Zoom/crops/probes hunt technical defects (tears, seams, contact, foot slide, penetration, wireframe); defects found count, but close-ups never pass a look. [owner rule]
- Part views, clay copies, and 3D renders pass/fail build stages (§Parts first), never final look.
- Numbers (facing, role share, sockets, tris, islands) come from probes/bake lines. Motion/rigs need frame series or looping clips. Confirm QA alarms visually before auto-fixes; review only after bake lands. No frame → `"unverified, needs a look"`. Owner's eye is final.

## Learn

- Reusable repo lessons → `LEARNED` report lines (`director-review` §Lessons); new sources → repo brief `references/sources.md`.
- Verified Blender 5.x facts → `references/blender-5.2.md` or `blender-5.2-api.md` (with source/date, no repo names, never 4.x).
- Verified AI tool facts → `references/tools.md` (with version/date, no repo names; replace stale lines).
- Other craft edits happen only in `~/.claude` or when the owner sets a multi-repo rule (`game-profile` §Learn).
