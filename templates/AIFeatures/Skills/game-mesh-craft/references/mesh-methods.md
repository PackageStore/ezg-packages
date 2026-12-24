# Mesh methods

Methods, numbers, QA steps and family recipes behind lenses 1 to 5 of `SKILL.md`; the three-d-artist reads it when it builds, reduces, paints or checks a mesh.

The lenses hold the rules; this file holds how. Numbers are studio defaults proven in the counted games; the repo brief overrides them, and a new game measures its own. Tags: `game-profile` §Rule tags; a `maybe` tag or a `[1 repo]` line is a method seen in one game only (`PROPOSAL`, never `BLOCK`).

## Read

- When the camera frames a whole island or set, scaling everything up does not grow it on screen: remove outer items first, then scale the main piece (cap about 1.3x). [1 repo]
- A painted backdrop covers the widest frame the player can reach (render its source wider than the game FOV, e.g. 70 for 60) and matches the playfield's realism. [1 repo]
- Portrait camera: check where each key part lands (about 34 degrees wide at FOV 68, aspect 0.45) and render checks at the real game-view aspect. [1 repo]
- Size floors held: particles and debris under 4-5 cm vanish at 1-1.6 cm per px; small decor under about 1.2 units vanished at a 95-unit camera; an emblem at 96 px kept 2 of 5 concepts readable; read a crowd tier at about 25 px per unit. [maybe platform=mobile]
- Check a mesh image on a plain neutral background for defects; the look is approved only in the game frame. [1 repo]

## Form

- Blockout gates: silhouette IoU ≥ 0.85, each of 10 horizontal bands within 0.05, ratios within 5 %; form stage IoU ≥ 0.90, bands within 0.03, ratios within 2 %. Write faults as numbers ("band 4 +0.06"). Use a world-registered ortho camera and a red/blue diff, never a bounding-box crop; mask alpha cards before IoU. A hole moved IoU only 0.855 → 0.849: run a clay diff of two builds and a floating-part check beside it. [2 repos]
- Measure on the reference: px to metres on a 2x zoom with a 25 px grid; zoom a small reference about 6x to read each part's cross-section. Take proportions only from an orthographic sheet: a perspective view or an AI turnaround gives silhouette and detail only (of a turnaround, only the top view is measurable). [maybe art-pipeline=ai-gen/mixed]
- An auto-rebuild tests for lathe and sphere shapes before box fitting: a box only with 6 clear flat sides, a good rounded-box fit and fewer faces than before; keep a backup and render each changed object. [1 repo]
- Decor concepts are staggered (no mirrored pairs, no even columns) and buildable from the game's kit of primitives; no statues, cloth or organic faces. [when art-pipeline=ai-gen/mixed · 1 repo]
- Shrinking one source into a smaller variant: scale thickness by s^0.35, small parts by s^0.5, large parts by s^0.75, and thin small parts to about 65 %. [1 repo]
- Vary the head or the build across crowd people; one mesh repeated 12 times reads as clones. [when density=crowd · 1 repo]

## Topology

- Round sides by radius, arc sag r(1 − cos(π/n)) ≤ 2 cm: r 0.1 m = 6, 0.3 m = 10, 0.5 m = 12, 1 m = 16, 2 m = 24, max 32. Small props by diameter: ≥ 8 cm 16, 5-8 cm 12, 2-5 cm 8, under 2 cm 6. Multiples of 4. [2 repos]
- Revolved body: 16 sides (20 rounder), all quads except the two pole fans, about 9-22 rings for a 0.35-unit object, each ring one shape idea; a crisp ridge is two rings 1-5 mm apart. Keep step and zig-zag amplitude below the ring spacing, then run a self-intersection check. [1 repo]
- A thin tube frame may drop from 8 to 4 sides when its radius grows ×1.41 to keep the cross-section area. [maybe platform=mobile]
- Chamfer box rebuild: 1 bevel segment (26 faces) for thin planks and big flat blocks, 2 (54) for small thick blocks, 3 (98) only for big round bevels; at most 5 loops on big blocks, 3 under about 6 cm; bevel radius fitted from the old mesh and capped (0.03 m held). To widen a bevelled box, move its halves apart. [1 repo]
- A straight flat one-colour strip is one quad; cuts only where it bends or animates. Small round blobs stay triangle spheres. A low-poly rock is a box cut by 7-9 planes with a 1-segment chamfer, about 43-59 faces. [maybe density=few]
- Low / Mid / High differ only in sides on big round masses and bevel steps: Low 8 sides no bevel, Mid 16 + 1 step, High 32 + 3 steps; triangles go to big round masses first, never to spikes or studs. Mid and High round small edges at about 1/5 of the plate thickness, keep the Low silhouette and keep holes off the outer edge. [maybe platform=web/mobile]
- A Low mesh baked from a High gets a one-step chamfer about the High's round-over width on every edge steeper than 50 degrees. A realistic Low box (crate, cabinet, wall) is a panel box: only parts that change silhouette or shadow are geometry; boards, gaps and nails come from normal and AO baked from the Mid. [maybe platform=web/mobile]
- Character tris go to face, hands, joints, clothing silhouette, then the rest; hand level by camera (crowd mitten, main mobile character split fingers, hero close-up knuckle loops); body under clothes is deleted. [maybe platform=mobile]
- Small attached parts are capped by size relative to the main object (small 40, medium 72, large 120 tris) and cast no shadow. An item every crowd unit carries is one shared tiny mesh with a texture region swapped per source. [maybe density=crowd]
- Reduction steps that held: lock form edges (bevel weight, sharp, UV seam, material border), merge coplanar faces, drop collinear vertices, cut concave n-gons along a fixed axis; on a lathe prop dissolve every second lengthwise column along the part's own axis, keeping rings and seam columns. Unsubdivide per island and keep the old island when the BVH distance exceeds min(4 mm, 2 % of size) or a face spans two colour cells. Lower segments while the silhouette error stays ≤ 1.5 px. [6 repos]
- A generated round part with irregular rings is rebuilt as a revolved measured profile (20-24 sides; slices through the axis, radius smoothed), UV copied per original island; first check that the source UV is a few large islands. [maybe art-pipeline=ai-gen/mixed]
- Strict hidden-face cull: a face goes only when its centre and every vertex (shrunk 10 %) lie inside a closed part (touching within 1.5 mm counts); of two back-to-back faces only the covered one; glass and parts seen through holes stay out of the cull. A centre-only cull hollowed a band while QA said 0 FAIL. [2 repos]
- A hole cut is valid when triangles = n − 2 of the bridged polygon, area = outer minus holes, and no bridge self-crosses; a partial ear-clip is refused. [1 repo]
- Merged tile meshes: weld vertices, keep covered tile tops under the surface as crack back-fill, fix zero normals on tiny skirt faces. A crack is an edge path cut into the existing topology and bevelled (offset 0.014-0.02), its faces' UVs in an accent cell; no floating planes. [1 repo]
- A mesh built by a tool or script puts few verts on straight runs and caps every loop count. [1 repo]

## QA

Run after every build.

- Signed volume per island, back-to-back duplicates, zero-area triangles (remove or mark sharp before custom normals or export). Recalculate normals per connected island and flip a whole island by signed volume (closed) or one reference face (open); never flip single faces by an object axis. [3 repos]
- Buried surface from the play angle: 2-6 % of area is normal; box-stacked meshes reached 22-27 %. Count coplanar overlaps. Flag interpenetration only for unrelated pairs (a tree through a roof, not a wall into its roof). [3 repos]
- Render the black silhouette plus front, side, back, three-quarter and top after each stage, and close-ups under a specular light (a corner, the main detail, every key pose) for ripples, tears and holes. [2 repos]
- Export round trip: re-import into an empty scene and compare tris, UV, bounds, height within 1 %, nothing under the floor by more than 2 cm, armature scale 1. Object names SM_ (static), SK_ (skinned), COL_ (collider), ASCII, no spaces, under one root. [maybe platform=web/mobile]
- Run mesh QA (z-fight, floaters of 2-5 mm, hidden faces, UV overlap, texel density, split ratio) before any texture generation. [1 repo]
- A before and after compare uses the same import settings on both sides. [1 repo]
- Compare against a control (the same check on an untouched asset or the last approved build) before naming a fault's cause. [1 repo]

## AI-made characters and props

- Fit a generated whole-body mesh to the reference body before binding: vertical offset, arms and shins onto the bone axes, wrist on the rig wrist, fist scaled (~86 % held). Fit a generated hat to the head by the front silhouette in the base frame, keeping the hat's own height; never press it onto the skull. [when art-pipeline=ai-gen · 1 repo]
- Measure left-right deviation (p90) of a generated outfit before mirroring; mirror the symmetric parts, taking hats and intended asymmetric pieces off first. [maybe art-pipeline=ai-gen]
- Seam islands the artist marks become flat colour zones instead of samples of a noisy generated texture. [maybe art-pipeline=mixed]
- Place props from a concept by fitting a pinhole camera to known landmarks (RMS ~12 px held) and a ground homography, then render from the fitted camera and crop to the concept to compare. [maybe art-pipeline=ai-gen/mixed]

## Paint

- A colour border that must stay sharp is a real edge: a seam with each side's UVs in a flat cell, or a separate thin piece (0.5-1 mm); never two colours on one bevelled face, never a split layer left coplanar with the body. [4 repos]
- Paint a region from the mesh itself (UV triangles rasterized into the cell, world position, distance to edges, projection through the surface), never guessed from texture colour, as its own layer. A feature across a seam, a mirrored UV or a compressed area (an eye, a centred emblem), and a cut face with the wall behind it, is painted in 3D or world space. Find hidden faces by ray occlusion, never by radius. [4 repos]
- Fix a seam, stain or baked-in artifact locally on the texture source as its own layer: mask only the artifact, join colours across UV cuts, pad islands for mips, never paint flat colour over it; rerun after any regenerate. One seam method held at 1024: Poisson offset over a 28 px band, 3 px mirrored cross-fade, mirrored islands merged first. [4 repos]
- Recolour: one uniform hue, saturation and value transform over the region asked, never per-region gains; back up each pass. A recolour by UV moves every face of the part, thin strips included. After any rebuild, compare colour area per palette cell against the backup and pick each new face's UV from the nearest point on the old surface. A material mock is fine for options; the result is baked into the texture source (in Gamma space: HueShift(image × tint)) and the material reset. [3 repos]
- UV layout: turned parts in hand-laid strips (u = angle × radius, v = profile arc), round supports seamless cylindrical, repeats overlapped in one cell, hidden faces in one tiny cell, texel weighted by visibility (lit top ×1.3, hidden 0.25-0.5, floor-touching 0.3); top faces planar, sides one strip with v by height. Coverage ≥ 55 % on many-piece meshes, ≥ 70 % on panel boxes; ordinary shapes keep the auto unwrap. [3 repos]
- Check texture in an unlit texture-only view on four sides plus top, stretch with a checker, islands one colour each; confirm a UV-overlap alarm there before fixing (shared panel cells are on purpose). [maybe platform=web/mobile]
- Palette atlas: a gradient strip is 1 column × 8 px, dark to light, in one reserved corner; read a mesh's cell from its UV, never a stored stamp; an unpainted cell is transparent and alpha-cut hides the whole mesh. Bring a pack into the palette by sampling each face's old colour and snapping its UV to the nearest cell, then delete the old UVs and materials. Small parts of crowd units may take vertex colour on the shared material when its shader reads it. One atlas per set is generated once, after shape and UV are locked. [7 repos]
- Faces a colour variant recolours sit in the cells the variant material changes: count faces per cell and render every colour variant with the real shader. [1 repo]
- Reuse decor from another map by appending it, moving its tile into the new atlas and remapping its UV rectangle. [1 repo]
- Each outfit or skin gets its own atlas cell, never a shared one. [maybe density=crowd]
- A family that needs rim or spec gets its own material set before the change, so the shared material keeps serving the rest; tier recolours touch the metal slot only, never a palette position; a material-only tier needs a ladder per rarity. [maybe density=crowd]
- Polished metal on one toon prop: highlight bands painted into that prop's own UV island as a separate layer, the shared material untouched. [maybe structure=continuous]
- AO of a swappable part is baked alone: orig + max(0, AO_alone − AO_with_body). [1 repo]
- Budget tables are defaults that warn. An approved texture or mesh is never shrunk or cut to meet one: report a WARN; it ships over the default with the owner's or the lead's word. The brief may mark one number as a hard cap. [owner rule]

## Family recipes

- Foliage by camera: under a top-down camera, solid leaves (thick at the root, one-sided); under a side or near camera, alpha cards. Card LOD and merge recipes: `scene-cost.md` §Foliage. [owner rule]
- Roof: one thick slab, thick enough that its bevel never cuts through (0.26-0.38 m on 7-9 unit buildings); the tile pattern lives in the texture or as ridge-to-eave strips, one face each; never loose tiles or tile cells. [2 repos]
- Vehicle: the cabin is one extruded side-profile shell (hood, cab, raked windshield) with glass as thin plates on it, plus the parts that define its class (grille, lights, bumper, fender arches, wheels); each wheel sits in a pivot at its own centre. [3 repos]
- House gable: a 5-sided prism, or a triangle prism with its ends inside the wall; never a diamond prism half sunk in the wall. [1 repo]
- Building from parts: hidden part objects (each with its own modifiers) joined by one Geometry Nodes Join on an empty main object; the prefab points only at the joined mesh. [maybe control=auto]
- Natural decor scatters in clusters with empty space between them, never an even spread. [maybe structure=level]

## Studio defaults (family budgets)

On-screen sizes are px tall on a 1080×2400 portrait screen; brief numbers win, and a row whose size or platform differs is not a default:
- Static prop up to ~150 px: 200–2,000 tris, one shared palette or atlas material. [when platform=mobile · 5 repos]
- Held item (weapon, tool) on a hero ~100–170 px tall: 250–1,000 tris (top tier up to ~1,200), one atlas cell. [when platform=mobile · 3 repos]
- Hero or squad unit ~100–170 px tall: 3,000–4,500 tris, one shared palette texture. [when platform=mobile · 3 repos]
- Crowd unit ~35–70 px tall: 1,500–2,000 tris near, ~900 far (one un-subdivide), 1–2 materials. [when density=crowd, platform=mobile · 2 repos]
- Stylized map tree on a tilted overview camera: 350–1,300 tris, one shared material. [when platform=mobile · 2 repos]
- Small humanoid or chibi rig: ~20 bones. [when platform=mobile · 2 repos]
- Flat shading splits verts per face (~3 verts/tri exported); count exported verts and file size, not tri count alone. [3 repos]
- Bevel only light-catching or silhouette edges: 1 segment default, 2 max (3 only on big round edges), radius from reference. [3 repos]
- Repeated parts get fewer and bigger, never lower-res (drop count before segment; build one branch and rotate-copy). [3 repos]
- Prove reductions with numbers: tris before/after modifiers, two-way surface deviation, game-camera silhouette error ≤ 1.5 px; never dissolve UV island borders or joint loops. [5 repos]
- Shading: one welded mesh; clear stale custom normals after import/merge/generation, then Smooth by Angle at source break angle (30–50°); never split hard edges or bend normals to fake rounds. [6 repos]
- Organic topology (heads, faces, creature bodies) is never invented or patched by script: copy artist's base mesh or approved parts. [2 repos]
