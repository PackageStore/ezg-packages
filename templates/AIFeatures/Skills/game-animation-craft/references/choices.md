# Allowed choices

Each topic below has more than one right answer. Every side is allowed; pick the side whose case fits the game, the engine, the clip or the stage. The repo brief may lock one side for its game; then that side holds and the others are out for that repo. [owner rule]

## Heavy hit anticipation

- Deep wind-up: pull back and down, coil before a spin, draw back before a thrust, at least 0.12 s with a short hold at the extreme  case: every strike that must read as a telegraph at game size, a strike that fits a sim wind-up window, most units in a hit game  benefit: the intent reads before the hit; the artist asked for a deeper wind-up 4+ times in one day across three games  [when feel-core=hit · 4 repos]
- A 4–8 step dwell, then stop in one step and start in one step, no wind-up  case: a heavy hit by a big, heavy body (a large creature) where a wind-up reads light  benefit: weight reads from the still beat; the wind-up version of the same hit was called weightless and stiff  [when feel-core=hit · 1 repo]

The repo brief may lock one side.

## Slash swing spacing

- Linear swing into a hard stop: hit 7–13 frames after move start (60 fps), linear swing of at least 3 frames, hard stop at impact, about a 6-frame hold, next move about 4 frames later, the body glides 0.3–0.6 m mostly during the swing, tip speed cap about 95 m/s; the tip path still draws one smooth arc  case: a fast hack-and-slash strike chain  benefit: reads fast and hard; the real-time reference pace read slow and floaty, and a 72 m/s tip cap read too slow  [when feel-core=hit · 1 repo]
- Spline in-betweens: one spline per channel (Hermite or monotone cubic), end tangents matched to the neighbouring motion  case: locomotion, swing limbs, a weapon arc judged for smoothness, every in-between outside a linear strike  benefit: no stop-go; per-key smoothstep gave toe speeds of 10, 2.6, 9 and 3.5 m/s ("stiff legs"); report tip-path kinks over 60° per 1/60 s  [2 repos]

The repo brief may lock one side.

## Guard hit footwork

- Feet planted, the body shoves (about 6.6 cm back, 3.8 cm down) and springs back  case: a guard hit taken in place, a unit that holds its spot (a cell, a lane, a formation)  benefit: the shove reads on the body and the unit keeps its position; a version with skidding feet was corrected twice by the artist  [when render=3d · 1 repo]
- Feet slide back 0.14–0.30 m on purpose  case: duel block clips, where the push between two fighters is part of the exchange  benefit: the block shows the force taken and resets the duel spacing  [when feel-core=hit · 1 repo]

A sliding foot here is keyed travel, not a planted foot: the planted-foot slip check (lens 4) skips the slide frames only. The repo brief may lock one side.

## Retarget time

- At author time onto the project bone tree, saved as Generic clips (headless Blender, or Humanoid recording in the engine), then in place, foot slide fixed, loop closed, renamed; Generic at run time  case: a crowd, a mobile CPU budget, a project rig that is not a standard humanoid, clips that must pass the retarget gates before the engine  benefit: run-time Humanoid costs about 30–50 % more CPU; every clip is checked before it ships  [when render=3d · 1 repo]
- A Humanoid avatar, retargeted at run time (Unity)  case: human-shaped characters on different bodies that share one large clip library (mocap or a motion library)  benefit: one clip set plays on every humanoid body with no per-model bake. Set the rest to a T-pose before building the avatar from an AI A-pose mesh (an A-pose rest left every retargeted clip with the arms about 64° down), and read the bone map (a "valid" avatar can map Head onto a neck bone)  [when render=3d · 1 repo]

The repo brief may lock one side.

## Run-time foot lock

- None over hand-keyed clips  case: clips whose contacts are keyed (legs on IK over planted feet, baked to FK, slip measured under 1 cm)  benefit: the approved keys play as keyed; the artist asked to remove the lock from every move  [1 repo]
- Foot lock on contact, leg phase driven by body distance  case: speed-blended walk and run whose body speed ramps; keep the stance foot speed equal to the body speed when legs are re-solved, end clips on run phase 0  benefit: no stance-foot slide while speed changes; stance feet slid as the speed ramped without it  [when control=realtime · 1 repo]

The repo brief may lock one side.

## Skeletal FBX scale

- `apply_scale_options="FBX_SCALE_ALL"`, deform bones only, no leaf bones, `bake_space_transform=False`, with the engine's Scale Factor 1, Use File Scale on, Bake Axis Conversion on (contract A in `.claude/skills/game-mesh-craft/references/unity.md` §Import contract)  case: a project on contract A  benefit: Unity 6000.3 read file scale 1 and root scale 1 (without it: 0.01 and 100); the deformed volume matched the source (0.981 = 0.981)  [when render=3d · 1 repo]
- "FBX Units Scale" (`FBX_SCALE_UNITS`), `use_space_transform=True`, `bake_space_transform=False`, one clip per export, Bake Axis Conversion off (contract B)  case: a project on contract B, or one that follows the studio animation standard  benefit: shipped in one game; the default "All Local" makes the model 100× too big  [when render=3d · 1 repo]

Test a sample rig through the round trip (lens 9) before a batch. Pick one per project, never both. The repo brief may lock one side.

## Bake Axis Conversion for animated FBX

- On  case: contract A; the prefab's model child stays at rotation 0  benefit: no −90° X compensation on child models; held across 5 games  [when render=3d · 5 repos]
- Off  case: contract B, or a project where clips stopped playing with it on; accept −90° X on child objects  benefit: the clips play (it fixed stopped clips in one game) and contract B shipped in another  [when render=3d · 2 repos]

Toggling it on a model that prefabs use moves their children: re-set child rotations in every prefab and render each before and after. Engine detail: `.claude/skills/game-mesh-craft/references/unity.md` §Import contract. The repo brief may lock one side.
