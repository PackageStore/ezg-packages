# Clip checks and studio defaults

Read when a lens line of `game-animation-craft` points here. Numbers are studio defaults proven in the games counted on the lens line; the repo brief overrides them and a new game measures its own (`game-profile` §Rule tags). Lines tagged `maybe` are unproven: a finding from one is a `PROPOSAL` only.

## Check table

The build prints one row per check, with frame and value for every fault left. A clean table is not a pass.

| check | measure | default limit |
| --- | --- | --- |
| foot slip | world travel of a planted foot | < 1 cm |
| leg stretch | IK target distance ÷ leg length | ≤ 1.0 (1.03 on single push-off frames) |
| arm reach | IK target distance ÷ arm length | ≤ 0.95 |
| arm twist | forearm vs upper arm twist; upper arm vs shoulder (swing-twist split) | 0°; ≤ 75° |
| pole | elbow pole side; pole step per frame | never in front of a hanging or back-reaching arm; ≤ 20°/frame |
| pops | bone rotation jump | < 12° in 1–2 frames |
| quaternion sign | dot(previous, current) | ≥ 0 (else negate current) |
| body cut | blade (≈ 40 points along it) and weapon forearm against the deformed body mesh, on frames and subframes | no hit; arm gap < 2 cm fails |
| floor and head | prop tip height; tip distance from head centre | above floor unless a planned stab; clear of the head (brief sets the distance) |
| rigid parts | weapon, shield, hat under the floor | ≤ 2 % of character height, height from an explicit number `[maybe render=3d]` |
| ground gap | lowest point of the deformed skin per frame (median toe height, not minimum) | 0.000 m at rest, death and sit |
| hand contact | hand skin into the held object | ≤ 2 mm |
| leg contact | leg penetration into ground or prop | ≤ 4 cm |
| hand tear | edge length vs rest at finger creases | ≤ 6 fine, > 8 a tear |
| deformation | new self-intersecting face pairs per 1,000 tris; stretch; squeeze | no rise from rest; stretch ≤ 1.6×; squeeze ≥ 0.5× |
| tip path | weapon tip direction change | ≤ 60° per 1/60 s |
| tip speed | tip speed curve per strike | one bell, no hitch |
| centre line | tip lateral offset at hit keys | ≤ 0.2 m `[maybe feel-core=hit]` |
| loop seam | every curve at frame 0 vs last frame; seam speed | equal; no speed jump |
| hub pose | first and last frame vs hub pose | ≤ 0.1° per bone; join gap ≤ 7 mm; fail at mean > 20° or any bone > 90° |
| artist keys | artist keys vs last backup | diff 0 |
| content | sample frames vs source clips | the clip moves |
| export | re-import vs source | drift ≤ 2 mm, take count, names, lengths, events identical |

## Scripts

In `references/scripts/`, Blender 5.x, each run headless on a copy of the clip source (`game-mesh-craft` §Blender 5.2 LTS, with its watchdog). Set the names at the top of each script for your rig.
- `audit_clip_contacts.py`: one row per action on a multi-leg IK rig (IK influence, IK follow error, planted-foot slide, leg stretch, held prop lowest point, head lowest point). Reads only.
- `fix_shared_channels.py`: gives every action a constant rest key for each scale and IK-influence channel another action keys (lens 9, key every channel), then saves the copy.

## Studio defaults by lens

### 1. Keys first
- Main keys stay sparse: 47 keys on a 155-frame combo was too many. `[1 repo]`

### 2. Pose test
- Weapon spin (hit games): taut level arm, level blade, tall on one pivot leg, the other tucked, free arm flung opposite, chest about 43° ahead of the hips; each spin travels forward; an air spin copies the ground spin's upper body. `[when feel-core=hit · 1 repo]`
- Thrust: spine, chest and clavicles twist into it (about 62° over three spine bones), free arm straight back on one line through the shoulders. Chest vs hips at keys about ×1.5 of a first pass. `[when feel-core=hit · 1 repo]`
- Long pole: elbow poles point outward, design the weapon path first, both hands slide along the shaft. `[when feel-core=hit · 1 repo]`
- Walk stance on the widest-hip model: feet 15–17 cm apart and 8° toe-out under 27 cm hips (23–25 cm and 14° read wide). `[maybe render=3d · 1 repo]`
- A weapon mesh that changes size re-checks every clip that holds it (tip vs floor, blade vs body).

### 3. Intention and timing
- Hack-and-slash strike at 60 fps: hit 7–13 frames after the move starts, swing at least 3 frames, a hold of about 6 frames, the next move about 4 frames later, body glide 0.3–0.6 m mostly during the swing, tip speed cap about 95 m/s. `[when feel-core=hit · 1 repo]`
- Rest after a strike by chaining: chained about 0.015 s, normal 0.025–0.07 s, finisher about 0.15 s; a hold drifts at about 6 % speed. `[when feel-core=hit · 1 repo]`
- Strike length: a light sword hero 0.07–0.13 s; a creature sword strike about 10 frames at 60 fps. `[when feel-core=hit · 2 repos]`
- Heavy weapon: wind-up and follow-through ×1.2–2.0, a hit-stop key 3–5 frames after impact with the hips sunk about 3 cm. Heavy swinging part: period 0.28 → 0.40 s, residual after one cycle 12 % → 0.4 %. Rigid prop squash 4–7 % (18–22 % read as rubber). `[5 repos]`
- Fall weight by size: log scale between a small and a large size, fall acceleration 0.3 → 0.75, at least 0.45 s on screen after ground contact. `[when feel-core=hit · 1 repo]`
- Recoil reference at 30 fps: 10-frame wind-up, fire over 3 frames, settle by frame 36–45, feet planted; barrel 0.14 → 0.26 back and 11 → 22° up after exaggeration. `[3 repos]`
- Hit reaction: visible in 1–2 frames, recovery 0.3–0.5 s, starts 1–2 frames after impact. `[when feel-core=hit · 2 repos]`
- Secondary springs: one spring per carried object at 2.8 Hz, damping ratio 0.3, soft cap 30–40°; antennae period about 16 frames at damping ratio 0.42 (period 10 at 0.16 jittered); a head follow-through at damping ratio ≥ 0.6. Simulate three cycles and keep the last; fade the spring to 0 before the last frame. `[when render=3d · 6 repos]`
- Head on the body: low-pass about one third of the chest bob, about 2 frames lag; look yaw 8–25° over 0.6–1.2 s. Long neck: base lags the trunk about 22 % of the cycle, head bob about 1.6× the base lagging 12 %, lateral motion on the first harmonic only. `[when render=3d · 2 repos]`
- Turn: fast turn about 720°/s above 60° off target, 10° dead zone. `[3 repos]`
- Jump onto a platform: one curve (constant horizontal acceleration), apex 1.3 m over the higher surface. Landing plays the tail of the same jump clip from its land marker (control back within 0.45 s), a hard-land clip at fall speed ≥ 11 m/s, the fall loop only when the fall lasts ≥ 0.75 s. Jumps crouch to gather. `[1 repo]`
- Air moves: the legs change pose against the hips at each air key, out of phase; interpolate air feet in the hips frame, never in world space; take-off feet go up, landing feet go down and absorb. `[1 repo]`
- Life floor: idle ≥ 8° mean upper-body rotation, attack ≥ 20°. `[2 repos]`

### 4. Contact sync
- Hip drop ≤ 2.5 cm on a short (chibi) leg; bounce by setting hip height per frame and solving the legs; scale pulses pivot at the feet, not the hip. `[2 repos]`
- A heavy walk keeps ground contact 65–75 % of the cycle with foot lift about 8 % of leg length (21–33 % contact read like a cat). `[maybe render=3d · 1 repo]`
- Spin: the feet step first, the body follows 2–3 frames later; rotate each IK target with the turn.
- A prop caught in the mouth or hand: reach toward it open, meet it open, then snap shut; jaws holding a prop tilt toward the grip and re-tilt when it changes side. `[maybe render=3d · 1 repo]`

### 6. Character
- Heavy creature death: head drops first in 0.1–0.15 s, the torso pitches about the hip, chest down in 0.5–0.6 s, hip height only goes down, rotation ≤ 15° per frame. A front hit: take only the buckle of a stun clip, crossfade 0.25–0.3 s into a forward collapse. Corpse limbs are posed after the roll (past about 86° of roll the side axis is vertical). A dead flyer's wings sweep up, never flap. `[when feel-core=hit · 1 repo]`
- Ragdoll only on death: a living unit plays hit clips chosen by force and direction. On death play the death clip to about 75 %, then ragdoll with the clip's velocity, joint limits around the pose (head 25°, shoulder 75°, elbow 60°, hip 55°, knee 50°), angular damping 2.5, kept at least 1.5 s. Set joint limits, self-collision and the physics layer at spawn, never at death. The held weapon splits off as its own body on death and hides on the corpse; the corpse uses the living model. `[when feel-core=hit · 1 repo]`
- Run secondary layer after the gait is right: spine arch about ±4°, chest counter-yaw, footfall dips, head lag about 0.08 cycle, tail wave with lag growing to the tip, heel-to-toe roll; smaller on rigid-backed animals (damp spine ×0.1–0.3, tail base ×0.5–0.6, neck ×0.4, root ×0.3 about the clip mean). `[maybe render=3d · 1 repo]`

### 7. Crowd and loops
- Crowd clip lengths at 30 fps: idle loop about 72 frames, move loop about 16, attack 27–36 with the hit at 0.28–0.44 of the clip, die about 36, idle breaks every 6–10 s. `[maybe density=crowd · 1 repo]`
- Crowd variation for 30–40 px units: pace ±15 %, a real 0.45 s stop to greet (±7 % and a 0.55 s head turn went unseen). Desynced ambient loops: for example 13 / 17 / 23 s loops with 1 / 5.5 / 9 s delays. `[when density=crowd · 2 repos]`
- Blends: idle → run 0.12 s, → idle 0.2 s, win 0.25 s, die 0.15 s, attack entry 0.08 s; combo crossfades 8–26 frames; inertial blend half-life 0.035–0.13 s. Pick start, stop and skid clips from the move command, not from speed. `[4 repos]`
- A loop with a 30-frame period: layered oscillations at 5, 3, 2 or 1 cycles.

### 8. Staging and bounds
- Screen size: ±8 px of motion went unseen, about 22 px was accepted. At a 55–75° camera, 7 cm of vertical travel is about 2 px: lift held items above shelf height and at least 0.4 m in front, keep torso twist ≤ ~8°. `[when render=3d · 1 repo]`

## Reference study

For lens 1. `[1 repo]`
1. Ask what the reference is for and what exactly felt wrong; a file name is only a label.
2. Use the exact video the owner sent. Get frames silently: download the video stream only and extract frames; never play a reference with sound, and put this rule in every subagent brief.
3. Check the file: true fps and size (a slow-motion reference gives ratios, not timing); a file with no video stream is reported as such.
4. Track every part over 2+ cycles per frame (height, angle, phase against footfalls, lag in frames). Measure with numbers: template or block matching, dense optical flow normalised by frame height, a motion-energy curve per 33 ms step to find dead zones. Compare rotation paths (arc vs line) and whether a point returns before calling a move a bounce.
5. Write the motion table, show it, agree the reference, then build. When told to stop following the reference for one beat, find a new reference for that beat only.
6. Copy the motion, not the reference camera's angles: move an object only as far as the game frame needs.

## Key-first with an artist

For lens 1 and lens 9. `[when art-pipeline=mixed · 2 repos]`
1. Write the move list as text (name, frames, pose); the artist fixes it.
2. Key only the main poses, sparse, at those frames.
3. The artist poses them in the saved source file; every AI read and write of that file runs headless. Back up the action (`<name>.user`, `<name>.pre`) before every rebuild; a new idea gets a new clip name; an approved clip is never overwritten.
4. Build the in-betweens as breakdown keys. An artist edit on a generated in-between makes that key source: detect it by a per-bone diff against the last build cache, and the next build keeps it or folds it into the generator, never writes over it. Report faults inside artist keys, never fix them.
5. Fold a fixed key back into the generator as a pose rule for every move of its type; re-bake; print the check table.

## Retarget and mirror

For lens 9. `[when render=3d · 5 repos]`
1. Map bones explicitly; fill the pairs an auto map misses (root, tail, head, jaw, neck); re-anchor IK ankles.
2. Measure rest-pose mismatch: above about 2 % of skeleton size, retarget by world-space delta from rest (delta = pose_src · rest_src⁻¹, then apply on the target rest); below it, copy directly.
3. A new body shape on old clips: library clips key position on every bone, so delete the position curves of every bone but root and hips, and scale the hips curves to the new hip height; otherwise the engine pulls the bones back to the old proportions. Check an action's location units (cm vs m) before reusing it by name. `[2 repos]`
4. Legs of other length: solve 2-bone leg IK to the source ankle plus the rig's rest ankle height; scale stride by leg length.
5. Test one clip; skip any clip whose name already exists on the target; then batch.
6. Gate: foot height per frame (toe ≥ 0), knee direction in every clip (fix by a two-bone swivel re-solve), stretch within the source set's own, quaternion sign pass, slip < 1 cm.
7. Mirror on a rig whose rest pose is not symmetric by mirroring the deform matrix (D = P·R⁻¹, then P_b = Mx·D·Mx·R_b), not the pose matrix; check by counting distorted edges. Mirror by cloning the action and flipping in place, so object-level channels stay. Check which local axes the rig mirrors before copying values left to right. `[maybe render=3d]`

## Export round trip

For lens 9. `[when render=3d · 4 repos]`
1. Set scene fps and frame range before keying and before export; one take per clip, named after the action.
2. Re-import into a clean scene and compare with the source: drift ≤ 2 mm, take count and clip names, clip lengths, events identical; prove motion by summing per-part deltas in the object-root frame.
3. In the engine, log root and hips world positions per frame (and grip and tip for a thrown item, about 200 frames) and compare with the same frames in the source.
4. Re-set hand-set data values (stride speed) after every re-export.

## Baked procedural clips

For lens 9. `[1 repo]`
- Resample by move progress, drop 1-frame spikes, apply a [1 4 6 4 1] filter (body 2 passes, limbs 1), then the quaternion sign pass. Never hand-edit the baked file.
- Split one long baked action into clips by pose jumps between consecutive frames, one action per clip.

## Unproven lines

Seen in one game only. A finding from one is a `PROPOSAL` with the words "unproven for this profile".
- Tilt the body only while a foot is on the ground; in the air stay upright. `[maybe control=auto · 1 repo]`
- A lean from inertia lowers the body so no leg passes about 96 % reach; soft-limit the lean (tanh above 60 % of max). `[maybe render=3d · 1 repo]`
- On a rig with near-straight legs and no IK, sway the idle by yaw instead of bobbing, and pin the feet by a numeric IK solve. `[maybe render=3d · 1 repo]`
- Do not drive a procedural swagger from foot positions; drive it from a smooth oscillator phase-locked to the gait. `[maybe render=3d · 1 repo]`
- A one-shot 360° spin takes at least about 40 frames at 30 fps with ease in and out. `[maybe render=3d · 1 repo]`
- A mechanical action (bolt, latch, lever) is built beat by beat: slow start, a hitch, one sharp finish, the return slightly slower than the pull; plain piecewise timing. `[maybe control=realtime · 1 repo]`
- A flight tuned by a curve: the curve is speed over time, position its integral, speed clamped at 0; arc shape kept apart; apex from max(start, end) plus arc height. `[maybe render=3d · 1 repo]`
- A removal or discard is a decisive throw released at peak hand speed (about 2.5 m/s). `[maybe control=realtime · 1 repo]`
- A hit with no pain gets a face cue (jaw gape about 30°) on top of the body push. `[maybe feel-core=hit · 1 repo]`
- A first-person held idle that must not sway is one static frame. `[maybe control=realtime · 1 repo]`
- A pedal cycle: clip time equals crank angle. `[maybe render=3d · 1 repo]`
- Contact refinement keeps two per-frame tables (skin penetration, finger or wrist change > 3°/frame); ramp contact windows over 0.08 s, smooth finger tracks over ±5 frames. `[maybe render=3d · 1 repo]`
- When a part "sways", measure every segment of the chain from the front, not one point. `[1 repo]`
- Compare rig or weight variants only at the same clip frame. `[1 repo]`
- Render every foot from both sides and the flank before integrating a gait (build-stage check). `[maybe render=3d · 1 repo]`
- Bought attack clips: measure time to the hit frame before use for the player (one pack took 314–506 ms against a 100 ms budget). `[maybe feel-core=hit]`
- A shared idle's torso twist on bare or patterned torsos: about ±4–6° per vertebra, ~±10° total. `[maybe render=3d · 1 repo]`
- When the game framing differs from the reference, ask whether the held object may change pose during the beat, then repose it. `[maybe control=realtime · 1 repo]`
- A new runtime motion system (ragdoll, alert reaction) that breaks existing clips is switched off, its code kept. `[1 repo]`
- A rider-only state (capture, win) also drives the mount. `[maybe render=3d · 1 repo]`
- Active ragdoll: pin weight (pull to the animated world pose) and muscle drive (hold the joint angle) are separate knobs; "flowing but not collapsing" is low pin plus strong muscle; the legs lead (pin about 1.0), hips, spine, head and arms trail. `[maybe feel-core=hit · 1 repo]`
- Animation rig contract: a root bone on the ground (parent of hips, IK controls and weapon), quaternion rotation on every bone, a weapon bone with socket switches, IK/FK as float switches read by drivers; never key constraint influence directly. `[maybe render=3d · 1 repo]`
- Report the check table after each bake; render review videos (headless) only when asked, then side, front and top with a follow camera in one video. `[1 repo]`
