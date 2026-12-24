# three.js (web)

glTF import contract, compression, materials, light, LOD and measuring for web games; the three-d-artist reads it only when the repo brief §Project names three.js as the engine.

Every line held in one game on three.js 0.186 with Vite, glTF 2.0 with meshopt, phones through the browser, built from headless Blender 5.x (2026-11): each is `[1 repo]` (`PROPOSAL`, never `BLOCK`) until a second web game proves it. Blender glTF export axes and flags: `blender-5.2.md` §3 and §9. Tags: `game-profile` §Rule tags.

## Import contract

- Gate every glb before the web build with a glTF inspector: every texture source present, AO or lightmap not black, props seated at ground height. Put a 1.7 m human dummy beside props in review renders. [when platform=web · 1 repo]
- A quantised glTF carries a node scale (about 200×) that undoes the integer positions: a vertex shader that moves vertices reads the node scale first. [when platform=web · 1 repo]
- glTF export carries every bone in every clip: filter the tracks each clip needs in the player. [when platform=web · 1 repo]

## Compression and files

- Compress after the bake with glTF-Transform meshopt (position 16 bits, texcoord 14), outside Blender: compression inside the export failed silently and left a 96 MB file. Split a scene glb by zone; keep the full original outside the dist folder. [when platform=web · 1 repo]
- Position quantisation rounds small offsets: a ground 3 cm under the road rounded up onto it. Keep layers at least 0.25 m apart, or raise the position bits. [when platform=web · 1 repo]
- Ground decals share one atlas and sit at least 7 mm above the surface under position compression (about 3.5 mm steps), never 0. [when platform=web · 1 repo]
- On phones texture memory is the limit, not download: only KTX2 cuts GPU memory (4-8×); WebP and PNG shrink only the download. [when platform=web · 1 repo]

## Materials and light

- Light a static scene with MeshBasicMaterial + a baked lightmap; light probes for moving objects; realtime shadow only for vehicles and characters; all lightmaps in one texture array so one albedo is one draw; instance props; the low preset skips post effects. [when platform=web · 1 repo]
- Lightmap density on the main play path 30-40 px per m (14 px per m gave blurry stripes); lay it along the path, not over the whole area. Weld vertices before UV2. Transparent texels bake black. [when platform=web · 1 repo]
- Thin decals 4-7 mm above ground get no lightmap islands of their own: map their UV2 as an affine copy of the surface below, and sink them 0.6 m while baking. [when platform=web · 1 repo]
- Patch normals and sun specular only on materials that have a normal map, so every other material stays pixel-identical. [when platform=web · 1 repo]

## LOD, cull, colliders

- LOD only for assets placed many times; a cull distance for small detail; instance props. Far-LOD distances that held per city cell: 55 / 130 m low, 75 / 160 m mid, 100 / 200 m high. [when platform=web · 1 repo]
- Colliders of rotated buildings: axis-aligned slices of 0.6 m; map colliders in one JSON read once; ramps get an analytic height. [when platform=web · 1 repo]

## Build and measure

- Test builds go to a tagged output folder, never over the main model; at most 2 GPU bakes at once (claim a slot with a lock folder; test bakes 16 samples, the main bake 256); every change behind an on/off flag; compare 5 fixed angles against the best approved build, not only the last, and revert at once when worse. [when platform=web · 1 repo]
- Desktop GPU numbers are not phone numbers: test on a real phone over the LAN with other editors closed. [when platform=web · 1 repo]
- Low preset: pixel ratio min(DPR, 1.5), dropping to 0.75 under 50 fps; a URL flag turns it off for fixed measuring. [when platform=web · 1 repo]
- Never set a draw-call or tri cap the artist did not set; measure and report draw calls, tris and fps. [when platform=web · 1 repo]
- Far scenery is about 1% of pixels from a street camera: gaussian splats there looked the same as mesh and cost more. [when platform=web · 1 repo]

## Budget table

One game, measured. [1 repo] Every number is a default that warns: an approved asset over it ships with the owner's or the lead's word, and the brief may mark one number as a hard cap. [owner rule]

| family | on-screen size | tris | texture | materials | draws | LOD |
|---|---|---|---|---|---|---|
| small decor | camera 1.7 m high, 3.5-4 m away | 500-1.5k | 512 (max 1K) | 1 | merged by atlas | - |
| medium prop (cart, box) | same | 2k-6k | 1K | 1 | merged by atlas | - |
| hero vehicle | chase camera | 10k-30k (one at 40k) | 2K | few | - | LOD1 about 1.5k parked |
| hero character | chase camera | 29.6k-32k, 51 deform bones, 4 influences | 2K PBR | - | - | - |
| crowd person | near the street camera | 3.4k near / 0.9k far (far judged too poor) | one 512 cell each (about 300 px per m, face 40 px) | shared atlas | 1 | 2 levels |
| city cell | game camera | LOD0 up to 39.5k, LOD1 up to 7.6k | - | - | 53-85 per view, low | far LOD above |
| whole street scene | 1280×720 | 468k low / 937k high | meshopt + WebP; 7 lightmaps of 2048; about 442 MB GPU estimate | - | 126 low / 149 high | zone cull 30 m |
