# Rigging and weights

Rest pose, joint topology, weights, cloth, spring chains, rig builds and deform checks behind lens 6 of `SKILL.md`; the three-d-artist reads it when it rigs, weights or fixes a deforming mesh.

Numbers are studio defaults; the brief wins. Tags: `game-profile` §Rule tags; a `[1 repo]` line is seen in one game only (`PROPOSAL`, never `BLOCK`).

## Rest pose and topology

- Rest pose: arms down-out or T, sitting animals standing, wings spread, tail straight back; keep the concept body. On a round body with short arms, splay the arms in the frontal plane until no triangles cross (about 39° in one test). [2 repos]
- Joint loops: hinge 3 rings about 0.45 × limb radius apart (3 outer, 2 inner), ball joint 2 concentric rings, dense at joints, sparse between, no pole on a fold, enough rings on forearm and neck for twist. Apply any subdivision before skinning. [2 repos]
- Cap fold angles on low-poly limbs (about 20° front feet, 10° hind feet). [1 repo]

## Fault triage

| Symptom | Cause |
| --- | --- |
| fold in the wrong place | joint placement |
| diagonal bend | bone roll |
| crease or blotch | weights |
| collapse with clean weights | topology |
| volume loss past about 90° of twist | needs a twist bone or a corrective |

[3 repos]

- Twist bones on forearm and neck: copy rotation 50 %. Half-angle helpers at knee, hip and shoulder when skin collapses. Do not stack per-joint corrective keys for combined poses. [2 repos]
- A tail or neck that bends in segments: blend each vertex over neighbouring bones (about 0.5 own, 0.25 previous, 0.25 next), never 100 % on one bone. [1 repo]
- Blend band at a joint: about 1.9 r on the compressed side, 0.55 r on the stretched side, 0.8 r at an elbow (r = limb radius). [1 repo]

## Garments and cloth

- Cloth that hangs from the belt (skirt, coat tail, apron): 100 % hips at the belt, blending to the same-side thigh toward the hem; no shin weight on the hem. [2 repos]
- Pant leg: the whole band, hem up to near the waistband, follows the thigh under it; never split a hem between thigh, hip and shin. [1 repo]
- Belts, sashes, thigh plates: no chest or shoulder weight; bind to hips and thighs. Fur collars and shoulder fluff: back and shoulders, never upper arm or head. Head weight only next to the neck. [1 repo]
- Transfer: surface-nearest from the body plus topology smoothing (reach = smoothing passes), never bone heat or radius averaging on cloth. After a transfer check the crotch, the band under the belt (the nearest skin may be the back or armpit) and the collar. [2 repos]
- Fringe strands take the weight of their root vertex and hang from a solid band. [1 repo]
- Flags and banners are their own object and material; after an edit, check the runtime vertex count is not 0. [1 repo]

## Spring chains

- Narrow cape: 1 chain of 3–4 bones. Wide cape: 3 chains of 3. Under the chest bone; body weight above the shoulder blades, blending into the chains below. [1 repo]
- Long hair: a bone chain under the head bone. Scarves: deform bones, unkeyed; a Blender bake on its own NLA track is preview only. [2 repos]
- Front skirt flaps stay on the leg bones; springs go only on back and side flaps. [1 repo]

## Sockets and worn items

- Shape a worn item to its wearer. Declare an off-hand grip and check that the pose reaches it before sizing the item. [1 repo]

## Rig builds and edits

- After each artist save on a rigged mesh: list new or moved vertices with their main bone, and check that each vertex's main bone mirrors its mirror vertex's. Never rerun automatic weights over a checked skin. [1 repo]
- Classify separate generated pieces (rigid, soft, worn) before any automatic weight rule runs on them. [1 repo]
- Split a part off a rigged mesh keeping its armature, parent and vertex groups; bridge the hole with nearby weights. [1 repo]
- Rebuild a broken source rig by script with automatic weights, merging small weights into their parents. [1 repo]
- Never round-trip a shared rig that keyed clips use through import and export: rest orientations change and clips break (about ten in one case). [1 repo]
- Rig and clip contract that held: root bone on the ground, quaternion rotation on every bone, a weapon bone with socket switches, IK/FK as float switches read by drivers. [1 repo]
- Store an artist's hand pose as one driver slider plus the rig build script, so a rebuild keeps it. [1 repo]
- Rename library bone prefixes to the standard names at export, on the in-memory copy; delete orphan vertex groups first. [1 repo]
- Hit-zone meshes get their own weights; measure their folds as dihedral change over all clips. [when feel-core=hit · 1 repo]

## Deform checks

- Max edge-length stretch against rest, per clip, over every game clip. One approved body: run 2.2, punch 2.6, win 4.1, knockout 4.4; a bad generated mesh hit 10–13. Hand and glove creases: up to about 6 holds, over 8 is a tear. [2 repos]
- Penetration: triangle overlap (BVH) in both directions, compared by area (cm²). Vertex-inside tests and ray parity on non-manifold meshes miss real overlaps; for thin open shells use hull planes. [2 repos]
- Render the worst spot headless over 8–16 frames, zoomed in on it, before calling it fixed. [1 repo]
- See weight bleed on a copy coloured by one bone's weight (blue 0, red 1), posed in the hardest clip and rendered headless from below. [1 repo]
