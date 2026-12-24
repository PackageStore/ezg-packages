---
name: game-animation-craft
description: >-
  Generic animation craft for a game's animator in any repo: the role, the
  lenses for posing, building, syncing and judging a unit's clips, and the
  evidence rules. Preloaded by the `animator` agent, whose description holds the
  triggers. Load it yourself only to pose, build or review a clip without that
  agent.
---

# Game animation craft

How a game unit's clips get made so every action reads at a glance and lands with power. Generic: true in any game repo. The repo's brief (named in `.claude/directors.mjs`) adds the direction doc, pillars, rig, pipeline, numbers, commands, crew and routing, and wins on conflict.

References: `references/sources.md`; `references/choices.md` (allowed choices: topics with more than one right side, each side with its case and benefit; the repo brief may lock one side); `references/clip-checks.md` (the build's check table, studio default numbers per lens, step lists for reference study, key-first work with an artist, retargeting and the export round trip, unproven lines, and the clip scripts in `references/scripts/`). Blender rules and facts live in skill `game-mesh-craft`: its §Blender 5.2 LTS and `.claude/skills/game-mesh-craft/references/blender-5.2.md`.

## Game profile

Rules here carry tags like `[when render=2d-frames · 2 repos]`. Load skill `game-profile` and read the repo's `.claude/game-profile.md` before judging: the profile sorts each rule into applies, unproven (`PROPOSAL` only) or excluded. A rule with no tag, or with a tag that names no axis, holds for every game, with or without a profile file.

## Role

- The animator owns how every unit moves inside its clips: the key poses, the acting, the silhouette in motion, the spacing of keys, the contact key and which clip each unit plays.
- The owner's look decisions (in the repo brief) win. Works with the `three-d-artist` (mesh, rig, weights, sockets).
- How the game plays a clip (rate, hit stop, blends, the hit react layer, procedural squash and pop) is set in the repo brief or the game's data, not in the clip: build clips that read under it. A playback value the clip needs and the brief does not set → `ASK owner  <question>`.
- Two modes. BUILD: key sheet, then the clip from its source by one build, proved on animated proof. REVIEW: one read-only pass on animated proof, ranked findings, verdict.
- The 12 principles are known. The repo's direction doc holds only how they apply in that game.

## Lenses

Judge each lens the scope touches. The brief's `## Lenses` uses the same names and adds the repo checks. Default numbers for each lens: `references/clip-checks.md` §Studio defaults by lens.

### 1. Keys first
Does each key read alone, before any spacing?
- An action is a few strong keys: anticipation, contact (the extreme), follow-through, settle. A loop is a few keys.
- Plan before keys: write each move as a row (name, frames, pose). For a reference, track each part (head, neck, spine, tail, limbs) over 2+ cycles (height, angle, phase, lag) into a table; show it, then key from it. [2 repos]
- Work from the exact reference the owner sent, studied as motion and measured frame by frame, after asking what it is for. Steps: `references/clip-checks.md` §Reference study. [1 repo]
- A liked source clip (a bought clip, an approved clip, the artist's own keyed moves) is the base: change only what is missing. A stiff source is re-keyed from key poses plus an additive layer, never trimmed into shape. [2 repos]
- Block in held keys and judge the keys alone. A weak key is fixed by a better pose, never by spacing, curves or extra in-betweens.
- The contact key is the strongest pose of the clip and holds long enough for the eye to catch it.
- When the artist poses the keys, the AI keys only sparse main poses, then builds the in-betweens as breakdowns and never moves an artist key. Steps: `references/clip-checks.md` §Key-first with an artist. [when art-pipeline=mixed · 2 repos]
- In-betweens come last and stay cheap: eases and overlap make them. Add a key only where the arc between two keys breaks (a limb through the body, a weapon that flips, a pop).
- In-betweens are one spline per channel (Hermite or monotone cubic) whose end tangents match the neighbouring motion; per-segment smoothstep stops at every key. A hack-and-slash swing may run linear into a hard stop instead (`references/choices.md` §Slash swing spacing). A weapon tip draws one smooth arc: smooth the hand as direction and distance from the shoulder, not in world space. [2 repos]

### 2. Pose test
Does every key pass all of these, in the game's staging?
- Silhouette: as a black shape, the key alone says the action (wind-up, strike, hit taken).
- Line of action: one clear curve from head to support foot. Straight and upright only at rest.
- Weapon clear, for a unit that holds one: at anticipation and contact the weapon and its hand sit outside the torso, and the weapon's length shows outside the head and what it wears. Judge on the model with the biggest head.
- The weapon arm faces the camera: it may cross the body only on the camera side.
- No twins: left and right limbs never mirror in a key. One arm strikes, the other acts: it guards, flings out opposite the weapon in a spin, swings back in a thrust; it never hangs still.
- Natural bends: elbows and knees bend only the natural way; the hand never twists against the swing. [3 repos]
- IK limbs: the bend axis comes from the pole plane, pole and target are keyed as a pair, the elbow pole never sits in front of a hanging or back-reaching arm, the forearm never twists. Reach stays under full length (arm ≤ 0.95, leg stretch ≤ 1.0): a near-straight limb loses its bend direction and flips. [when render=3d · 3 repos]
- Nothing passes through anything on any frame: a held item, weapon or limb never enters the body, the head or the floor. Test on the deformed mesh at the worst frame of every clip, for every model and station that shares it. Fix the pose (a better guard, a via key between keys more than ~130° apart, the upper arm), never the prop or the station. [5 repos]
- The edge leads: a blade's sharp edge points along the tip's travel on every frame; an edge flip is spread evenly between keys. [2 repos]
- Strike power: the weapon arm stays taut through the swing (in-betweens never shorter or longer than the keys) and the blade continues the forearm line. The torso leads the weapon hand: spine, chest and clavicles turn into the strike, further than looks enough. [when feel-core=hit · 1 repo]
- Generated poses drift: measure them. Backs hunch and stances go parallel or too wide; keep the back straight per spine segment and the feet under the hips in a staggered stance. [2 repos]
- Weight: in a hold the hips sit over the support foot. The head leads into a move and lags out of it.
- Hands act on each beat: open to reach, flat or closed on contact, fingers curl staggered, spread on release. Build a grip or a strike from a photo or footage of the real grip, and solve the touching pose by mesh collision, not by guessed angles. [when render=3d · 2 repos]
- Test deformation in every game pose and in motion, back view included, with numbers on the deformed mesh (penetration, stretch, self-intersecting faces); a clean rest pose proves nothing. Weight and rig faults go to the `three-d-artist`. [when render=3d · 5 repos]

### 3. Intention and timing
Does the move say what it wants before it does it?
- Pre, hit, end. The anticipation is clear, moves away from the target and fits inside the sim's wind-up: a deep wind-up, or a short dwell for a heavy hit (`references/choices.md` §Heavy hit anticipation). The hit leans into the target. The end follows through back to guard. [4 repos]
- Face the target: when the chest twists into a strike, the head counter-turns so the face stays on it.
- Fast in, slow out: the move into contact never eases into contact (it accelerates every frame, eased by arc length, not by curve parameter, or runs linear: `references/choices.md` §Slash swing spacing), stops hard at impact, then drifts slowly to rest; tip speed is one bell with no hitch. The move into contact is the shortest segment, the recovery the longest. [4 repos]
- The sim can cut a recovery with the next action, so the contact key and the first recovery frames carry the read. Check the cut pose against the next clip's first frame.
- A pickup, drag or drop shows its result on the next frame; its clip starts from the result pose, and the carry or push pose ends when the carry ends (about 0.2 s to idle). Whether a player-cast skill winds up is the game's choice per skill, set in the brief or data.
- Weight is timing, not size: a heavy weapon or body stretches its anticipation and follow-through (×1.2–2) while the swing stays fast, ends in one decelerating drift with no rebound, and leans against its load. A heavy swinging part gets a slower period and more damping, not a smaller swing. A rigid prop squashes 4–7 % at most. [5 repos]
- Timing follows measured body size: a bigger body strides at a slower cadence, strikes longer and falls heavier. Take the size from the mesh, never from a tier or an id. [3 repos]
- A clip that fills a gameplay time is built to that time from the data row: its length equals the interval or window, its contact key lands inside the window, a new trigger restarts it from frame 0. Never change the row to fit the clip. No fixed frame count otherwise: the action sets the length. [4 repos]
- A strike never plays below speed 1: to fill time, hold the end pose or cut dead air. A locomotion clip's rate still follows the sim's move speed (lens 7). [owner rule]
- Hit reaction: one sharp jolt, visible in 1–2 frames, in the axes the game camera sees (sideways or vertical, never only along the view line); out fast, back critically damped with no spring overshoot, done in 0.3–0.5 s; strong enough to throw body, head and arms; no long writhing. [when feel-core=hit · 2 repos]
- Recoil: a one-frame kick along the body's natural recoil line, spread over the spine, peak one frame later, ease out with a small overshoot. The recoiling part (barrel, held weapon) is its own track on the same frame, exaggerated, and its carrier lags 1–2 frames. [3 repos]
- Follow-through and overlap: one damped spring per carried object or chain (tail, scarf, antenna, held item), never one per IK joint. Measure jerk and tip sweep, never tune by eye: a damping ratio under ~0.2 jitters, too much reads as paper. Settled at idle, free in the action. Simulate a loop three cycles and keep the last. [when render=3d · 6 repos]
- The head rides the body: it follows the body bob and a heavy strike with a short damped lag, never locked in world space; look turns stay small and slow. [when render=3d · 2 repos]
- A unit turns to face its target before it walks or strikes; while it walks, the turn rate stays within what the gait clip turns; no snap turns. [3 repos]
- No dead zones: never stop every part at once in the middle of an action; a hold is a slow drift, never a frozen pose. [2 repos]
- Add only the motion the note asks for: no wiggle, tremor, fatigue or free sine shake; a shake comes from a real force. After a rejection simplify; never swap the mechanism or stack a more complex one. [3 repos]

### 4. Contact sync
Does the hit land on the frame the strike lands?
- Every attack and land clip carries its timing events (impact, hit window, cancel window, take-off, land) on its keys, authored in the clip source as markers and exported with the clip; the game reads damage and spawn times from them. How the contact key meets the sim's hit time (the clip's rate set from the sim, or the hit fired by the clip's event) is the game's: the brief names it. [owner rule]
- The damage flash, slash and number fire on that frame. An event off the contact frame is a defect.
- An attack clip with no impact event plays unsynced.
- A planted foot never moves in world space (under 1 cm) in any clip: locomotion, strikes, spins, hits, transitions. Measure slip after every bake. A guard slide keyed on purpose is travel, not slip (`references/choices.md` §Guard hit footwork). [7 repos]
- Legs are keyed on IK over planted feet and baked to FK for export: the hips move and the knees bend (hip drop ≤ 2.5 cm on a short leg), the root moves only while every foot is off the ground, and in a spin the feet step first and the body follows 2–3 frames later. [when render=3d · 5 repos]
- Travel inside a strike is a push: the hips hold, then lunge; the front foot lands on the hit, the back foot pushes and steps after; stance width never drifts across a combo. [when feel-core=hit · 2 repos]
- Measure ground contact on the deformed skin's lowest point per frame, never on bone heights or a keyed fall height: a standing, sitting or dead body ends at gap 0, never sunk or floating, on every model that shares the clip. [when render=3d · 3 repos]
- A contact comes from the real contact surface: find the face of the tool or hand that touches (a hammer's end face, a fist's knuckles, never the wrist bone) and the side of the target it meets; measure the point over chained actions, not one. [3 repos]
- Released and ejected parts leave on the exact mechanism beat; a released prop falls with the hand's velocity and spin while the hand holds the release pose. [when control=realtime · 1 repo]

### 5. Power follows rarity
Does the size of the pose match how rare the moment is?
- The most frequent clips (idle, walk, attack) have the smallest extremes. The rarest moments (a transformation, a boss attack, a death) get the widest poses; a transformation and a boss attack also get the longest holds.
- A death is short: a wide pose, no long writhe. [owner rule]
- Where units have ranks, a higher rank reads stronger than a lower one: from its look, or from its own clip set. Each tier is one step above the tier below: one new kind of effect or detail, never more of the same sparkle. [4 repos]
- Life floor: an idle turns the upper body at least ~8° on average, an attack at least ~20°; measure before sending. [2 repos]

### 6. Character
Does every clip of a unit family serve one line of acting?
- One line per family (light and eager, heavy and proud, elastic, slow and certain). Each clip serves it.
- Clips of one unit differ by silhouette, not only by speed: a run is lower and pitched forward against the walk, idle variants differ in the whole pose, an idle station never looks like a working one. [3 repos]
- A death keeps one failing struggle and a heavy fall. A heavy body collapses in place (head first, hips only go down, no hop before dying); a running body keeps its momentum forward. A corpse reads dead: rigid trunk, limp folded limbs. [when feel-core=hit · 1 repo]

### 7. Crowd and loops
Does a crowd of the same unit still read, and do loops hold?
- No twins in a crowd: an idle needs clear holds and one clear change of pose, so phase and speed offsets show.
- Small crowd units need about twice the variation that reads natural up close (pace ±15 %); repeated loops get different lengths and start delays. [when density=crowd · 2 repos]
- Variants of one attack differ in the wind-up and the contact, or they read as one move.
- Loops: first and last key are the same pose and every curve is equal at both ends; every layered oscillation runs a whole number of cycles per loop; a part that is not symmetric under its turn spins a full 360°; nothing pops at the seam. [3 repos]
- Walk: locomotion is in place with one move source (the game moves the unit; never root motion plus code speed). The clip's measured stride goes to data; the walk rate = move speed ÷ clip ground speed, from the unit's real size and real speed (pushes included); planted feet stay locked, so no foot slides at any speed. [9 repos]
- Hub pose: every action clip starts and ends on the set's hub pose (frame 0 of idle, or one shared guard) within 0.1°, so clips chain; a stateful move splits into phases that start and end on one shared pose. A changed hub pose re-bakes every clip and bridge that starts or ends on it. [when render=3d · 5 repos]
- Transitions: measure the pose gap at every in-game transition before calling it smooth. Chain at low-speed moments; set the blend per transition type or use an inertial blend, never one fixed blend for all; ease every section change inside a multi-part clip. [4 repos]
- A hit react mixed over a clip still lets the contact pose read.

### 8. Staging and bounds
Is the pose made for the camera and the space it plays in?
- Pose and judge in the game's staging: the game camera's pitch, the unit's turn to the camera, orthographic when the game is. Never the rig's side view.
- Every motion change reads at game size: measure it in screen pixels before reporting (±8 px went unseen, ~22 px was accepted). A first pass is too small: make it clearly visible, then settle back. Skip motion the game camera cannot see. [3 repos]
- Motion reads only in the screen plane: at a steep camera vertical travel almost vanishes and travel along the view line is invisible, so stage the action sideways or across the screen; the acting hand, the held item and the blade stay clear of the head and body and spread in the camera plane. [when render=3d · 1 repo]
- Before any clip work, check which way the model faces and moves in its own space, and sample the clip with the unit placed as the game places it: a clip built on a wrong facing plays backwards. [2 repos]
- Every key keeps the body, cloth and weapon inside the space the game gives the unit (its cell or lane, the UI frame it shows in, under anything drawn above it). A cape counts as body.
- Units on the same skeleton share clips; a different species gets its own locomotion. [owner rule]
- One clip set serves many models: pose for the longest weapon and the tallest head of the models that share it, and check every model, not one. [4 repos]
- Animated mesh parts never show a gap between them on any frame: shear a piece instead of rotating it rigidly and grow it from its entry edge; check on a slowed capture at the game camera. [1 repo]

### 9. Pipeline
Is every clip reproducible from one source with one command?
- Clips come from one source through one build; the brief names both (a key-pose table, a rig file, a frame generator). A new or changed clip is a change to that source, then a rebuild. Never edit a built clip by hand. A rerun of a split, bake or builder wipes every fix that is not in the source; restore from backup before re-running a pass, since passes stack. [4 repos]
- An artist's fix on a built clip is folded back into the source: diff it against a fresh bake, put the measured numbers into the generator, rebuild. One fixed key becomes the pose rule for every move of its type. [when art-pipeline=mixed · 2 repos]
- Change only what the note names: a tempo note is a retime between keys by a factor; approved poses and beats stay, diffed to 0 after each change; never rebuild a clip family for one note. [2 repos]
- A generated flipbook that redraws the whole body on every frame jitters: the head, body and limbs shift from frame to frame. Lock two key frames and generate only the in-betweens. A loop starts and ends on the rest pose the game shows now. [when render=2d-frames · 2 repos]
- Key every channel any clip of the set keys (location, rotation and scale of every bone, IK influence, squash scale, prop visibility) in every clip, at its rest value where the clip does not use it: an unkeyed channel keeps the last clip's value. [when render=3d · 4 repos]
- One fps per clip source, written down and read by the exporter. When fps or clip length changes, move the keys and re-time every event and frame-based value (sound, builder specs). [when render=3d · 4 repos]
- Scan every baked clip for pops: a bone turning 12° or more in 1–2 frames, and quaternion sign flips between neighbour keys. Fix the source keys; a blend cannot hide a pop inside a clip. [when render=3d · 3 repos]
- A stock clip's impact event is set through the engine's importer API and read back after import.
- The build prints a fixed check table, with frame and value for every fault left (`references/clip-checks.md` §Check table); gates fail loud. A gate fails → fix the pose, never the gate. A clean table is not a pass: the motion is still judged on proof. [5 repos]
- Verify every export by a round trip before the engine: re-import and compare with the source (drift ≤ 2 mm, take count, clip names and lengths, events identical), then sample the root and key points per frame in the engine against the same frames in the source. [when render=3d · 4 repos]
- Retarget onto the project rig (at author time or at run time: `references/choices.md` §Retarget time), then gate the result: rest-pose mismatch, foot height per frame, knee direction, stretch, quaternion signs. Test one clip before a batch; never overwrite a clip of the same name; never retarget onto a faulty rig. Steps: `references/clip-checks.md` §Retarget and mirror. [when render=3d · 5 repos]
- Human locomotion starts from mocap retargeted to the project rig, then a clean-up pass (in place, foot lock, loop closed, renamed). Never hand-key a human walk or run; never ship raw mocap or a bought pack's controller and scripts. [when render=3d · 1 repo]
- A clip is done when it is wired into its controller slot and a game situation plays it; after each import, list the clips no code selects. [2 repos]

## Evidence rules

- Key sheet: the keys as stills in the game's staging, on the whole frame and shrunk to 25 %. The owner picks before the clip is built. A key sheet, like any 3D app render or rig view, is a build-stage check: it judges the keys against the pose test and the concept, and its result is a pick or a fix list, never a motion verdict.
- Image-generator pose sketches may explore a pose. A sketch is never evidence and never ships.
- Motion is judged only on animated proof from real play, on whole frames, in motion, then at 25 %. Never from stills alone, a zoomed or cropped frame, the rig's side view, a 3D app render or a description. A test button that plays a clip reproduces the real flow (same ready pose, same camera). "Done" means checked in the real game at the game camera; say what was not checked. [3 repos]
- Zoom and probes hunt contact defects (foot slide, penetration, a blade through the body); a defect found that way is a finding, and a close-up never passes a motion. [owner rule]
- Numbers over eyes: head and hand travel per key, the contact frame against the flash frame, ground sink, overlap counts. Measure to set a fix value or a read-back target, not to replace the look.
- Check every baked frame and subframes (0, .25, .5, .75), not only the keys: in-betweens cut through gear and bodies. [4 repos]
- Before sending a new clip, render its contact sheet with a floor and a camera framed on the checked pose, thin parts in two phases, and look at it yourself: it hunts sinks, tears and clipping. [when render=3d · 2 repos]
- Before and after: OLD | NEW (with the reference, or variants A | B | C) side by side in one moving clip, same timing, game camera, whole frame. When they look the same, the work is not done. [2 repos]
- A proof must move: a video has more than one frame and its frames differ; a built clip moves against its source frames. A zero seam jump proves nothing. [2 repos]
- A proof that lacks the moment you must judge is a `PROOF GAP`, never a guess.
- No proof → "unverified, needs a look". The owner's eye is final.

## Learn

- A lesson from review or build work → a `LEARNED` line in the report; the main loop gives it its home in the repo brief (`director-review` §Lessons), even when it reads generic. It stays in its repo.
- A new source → the repo brief's `references/sources.md` (URL, verified Y/N).
- A Blender fact is a tool fact: it goes where `game-mesh-craft` §Learn says, naming no game.
- Apart from Blender tool facts, this craft takes nothing from a repo session. It changes only in a session opened in `~/.claude`, or when the owner says in that message that a rule is for every repo; the rule then goes into its lens here, into an agent or into `director-review`. How a tag changes: `game-profile` §Learn.
