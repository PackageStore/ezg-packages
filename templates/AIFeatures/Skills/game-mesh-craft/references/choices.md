# Allowed choices

Where shipped games did a thing two ways, both ways are allowed. Each side states the case it fits and the benefit it brought. Pick the side whose case matches the game (profile axes, engine, camera, family, stage) and say in the report which side and why. No side is banned. The repo brief may lock one side for its game, and then that side wins. [owner rule]

Tags: `game-profile` §Rule tags; a `[1 repo]` side is seen in one game only (`PROPOSAL`, never `BLOCK`). Unity choices: `unity.md` §Allowed choices. Parallel Blender jobs: `blender-5.2.md` §Running many jobs.

## Style source of a new model

- The approved concept  case: a new family, a hero or unit with an approved concept sheet, a brief that says concept first  benefit: the build matches what the owner approved; every part is measured as a ratio on the concept (§Parts first)  [house rule]
- The pack or kit the scene already uses  case: a prop or decor piece added to a scene built from an asset pack, a kit or a shared `.blend`  benefit: it sits with its neighbours; script-built gates drawn to the concept read off-style beside the pack's walls, and walls that already existed were rebuilt  [2 repos]

The repo brief may lock one side.

## Review depth for one simple prop

- One light pass  case: one simple prop, decor or kit piece in a family whose style is approved  benefit: a mobile prop builds in about 10-15 min; several agents, spec files, per-round evidence renders and a 36-pass bake for one prop cost more than the prop and still failed  [1 repo]
- The full staged chain (concept, parts, assembly, player-view review)  case: a hero, the first asset of a family, a new style, an asset many frames show  benefit: each stage passes its gate before the next one spends, and look, read and cost faults are caught before siblings copy them  [house system]

The repo brief may lock one side.

## Round part side count

- At least 24 sides  case: a round part that shows as a silhouette at the game camera with a glossy or highlighted rim, a near camera  benefit: 20 sides showed polygon edges on a shiny rim  [1 repo]
- The radius table (`mesh-methods.md` §Topology: 0.3 m = 10, 0.5 m = 12, 1 m = 16) and 16-20-side revolved bodies  case: matte or flat-shaded parts, small on screen, mobile budgets  benefit: arc sag stays under 2 cm with the fewest sides  [5 repos]

The repo brief may lock one side.

## Hidden-face cull on an outline mesh

- Cull nothing, keep it closed (boundary edges 0)  case: a mesh drawn with an inverted-hull outline that other views show (a moving camera, icons, close-ups)  benefit: the outline closes; a cull opened holes seen from other views  [1 repo]
- Strict hidden-face cull (`mesh-methods.md` §Topology)  case: a fixed game camera, faces covered by a closed part, no other view of the mesh  benefit: fewer tris; the strict test keeps bands that a centre-only cull hollowed while QA said 0 FAIL  [2 repos]

The repo brief may lock one side.

## Snow on roofs and trees

- Mesh caps on the object  case: an object that scales, bounces or animates (a build pop, an upgrade tween), a camera close or tilted enough to see thickness  benefit: the cap moves with the object and shows thickness, where a world-space mask slid off a scaling roof; a few large patches with smooth borders, a round full-thickness edge, about half the roof (0.48 held); 7 building types cost about 10-11.5k tris in all after an even-triangle pass (first try about 20k)  [1 repo]
- A world-up material mask from vertex colour  case: static objects, many props across a map, a tight tri budget; on an object that scales, sample the mask in object space, never world space  benefit: 0 extra tris and no repeated cap mesh; mask the surfaces that must stay clear; cones read blotchy without a per-face cap, and a mesh with no vertex colour reads alpha 1 and turns fully white  [1 repo]

The repo brief may lock one side.

## Character budgets

- Measured numbers (the default)  case: a mobile hero or squad unit about 100-170 px tall and crowd units at their measured sizes (lens 3 rows)  benefit: held in shipped games: hero 3,000-4,500 tris; crowd unit 1,500-2,000 near, about 900 far  [3 repos]
- The written studio numbers  case: a close-up or hero showcase (a menu, shop or reward pose, a chase camera, a cutscene)  benefit: room for close-up detail: hero 8,000-20,000 tris and 45-75 deform bones (face at most 15), NPC 3,000-8,000 and 25-45 bones, crowd at most 2,000 and 25 bones with 1-2 influences; a web chase-camera hero held 29.6k-32k tris and 51 deform bones  [1 repo]

Both are defaults that warn (`SKILL.md` §Role). The repo brief may lock one side.

## Transform convention in a shared file

- Rotation and scale applied (studio default)  case: a new file or family, any file with no convention of its own  benefit: one contract per family: metres, Z up, front −Y, origin at bottom centre (lens 4)  [10 repos]
- Keep the file's own convention (objects turned 90° on X with baked verts, as asset-pack models ship)  case: a shared file whose neighbour assets already store it, often for a Unity Bake Axis import  benefit: new objects match their neighbours and stand up with no prefab rotation; applying all transforms laid the mesh flat; build a new object through the inverse of a neighbour's matrix and write the convention in the brief  [2 repos]

The repo brief may lock one side.

## Unit-ground contrast

- A measured 2:1 linear luminance gate  case: a unit against the ground right behind it on a game capture, re-measured after any ground, fog or light change  benefit: a pass or fail number; fixes reached 2.4:1  [4 repos]
- The grey picture and the eye, a contrast score only as a hint  case: a frame where the score and the grey picture disagree, a textured or mixed ground  benefit: a score failed a frame whose grey picture read clearly  [1 repo]

The repo brief may lock one side.

## Matte by default

Matte by default (lens 5) is the default look for meshes; the owner's look decision in the repo brief may change it for the game. [6 repos]

## Weights near a joint

- Bone chain or zone-confined bone heat, never coordinate thresholds  case: building a weight set for any body  benefit: coordinate thresholds gave striped folds, breaks at bends, 202 tiny weights and an arm that pulled the mouth; the chain method took one character from 55 weight errors to 0  [3 repos]
- A height band measured from the joint, on top of bone heat  case: one joint where heat pinches (the thigh at the belt), as a fix after the heat pass, the band set from the joint, never from a world height  benefit: thigh weight stops at the hip over a 4-5 cm band; waist width in attack poses went from 67 % to 97 %  [1 repo]

The repo brief may lock one side.

## Bone influences per vertex

- 4  case: the default; the engine's standard skinning path (Unity Skin Weights 4, GPU-batched crowd skinning)  benefit: smoothing keeps the top 4 so neighbours share one bone set  [5 repos]
- 3  case: a chunky body where heat spreads limb weights into belly and back  benefit: with each limb confined, the belly kept its shape with both paws lifted  [1 repo]
- 6  case: a rig imported with 6, where the engine sets Skin Weights to match on every quality level  benefit: the verts that carry 5 influences keep them (103 in one rig), no weight cut at import; more skinning cost  [1 repo]
- 2  case: a far camera on weak phones, tested against 4  benefit: kept volume, but stretched webbing up to 6× seen near  [1 repo]

The repo brief may lock one side.

## Bone scale in deforms

- Rotate only  case: creature and character bodies, corpses, soft parts  benefit: a soft deform through bone scale distorted the mesh and a round of 10 clips was discarded  [1 repo]
- Bone scale with compensation  case: a stylized chibi whose arms or hands scale (stretch, squash), with rigid pieces bound to bones that never stretch and hands rigid with their scale compensated  benefit: stretch and squash on the rig while hats, helmets and hands keep their shape  [1 repo]

The repo brief may lock one side.
