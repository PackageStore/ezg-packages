# Scene cost recipes

LOD, merge, shadow and ground recipes behind lenses 8 and 9 of `SKILL.md`; the three-d-artist reads it when it builds LODs, merges scenery or bakes shadows. Engine-specific calls live in the engine file (`unity.md`, `threejs.md`).

Tags: `game-profile` §Rule tags; a `[1 repo]` line is seen in one game only (`PROPOSAL`, never `BLOCK`).

## Foliage

Card foliage (side or near camera; `mesh-methods.md` §Family recipes):

- Trees: keep trunk density; keep a spatially even subset of canopy cards, outer shell first, removed from the top down by height band; enlarge survivors and pull them toward branches; thicken thin branches by offset along the normal. Export `_LOD0/_LOD1/_LOD2` children under one empty. [1 repo]
- Ferns and leaf clusters: drop whole fronds or cards chosen by farthest-point sampling; never decimate or cut inside a frond. [1 repo]
- Farthest tree LOD: a 4-tri baked billboard card. [1 repo]
- Trunk and leaves share one atlas and one material. [1 repo]
- A grass field: fix draw calls and overdraw before building LODs. [1 repo]

## Merging

- Bucket key: material × casts shadow × receives shadow. Transparent pieces go in one mesh sorted far to near. [2 repos]
- Grass: one mesh per area with each bush's root in UV2; keep generic static batching off shader-anchored grass. [1 repo]
- Before merging into an atlas, check every mesh's UV stays inside 0–1, then remap into its cell. [1 repo]
- A static background crowd: one mesh per material, culled to the frame plus 5–10 %, bob in the vertex shader. [1 repo]
- A breakable object: merge its pieces into one mesh (piece index in UV2, piece centre in UV3) and erode it in the vertex shader. [when platform=mobile · 1 repo]

## Shadows

- Static bake: one texture (a world-XZ mask per light preset, AO packed into a free channel); turn realtime cast off on the baked objects from the list the bake recorded; keep the list of disabled casters in a data file so a rebake restores them. [2 repos]
- Small decor casts no shadow under a 0.20 m bounding-box diagonal; a 0.30 m cut removed too much. [1 repo]
- Moving decor past the shadow distance: baked shadow quads per sun direction. [1 repo]
- An object with upgrade levels: one baked shadow quad per level, all in one atlas. [1 repo]

## Outline and ground

- An outline pass only on gameplay objects, never on decor. [when density=crowd · 1 repo]
- Cut ground holes as real geometry with an editor tool, not as a stencil pass. [1 repo]
