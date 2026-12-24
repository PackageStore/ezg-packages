---
name: game-vfx-craft
description: >-
  Generic VFX director craft for any game repo: the role, the value split with
  art/feel/animation/mesh/perf directors, companion integration with
  `gamevfx-core`, the eight VFX review lenses with profile-tagged checks,
  diagnostic measurement rules, and player-view `.webp` evidence rules.
  Preloaded by the `vfx-director` agent, whose description holds the triggers.
  Load it yourself only to judge or direct VFX without that agent.
---

# Game VFX craft

What a game VFX director checks, in any game. The repo brief (named in `.claude/directors.mjs`) adds this game's VFX pillars, shader/particle conventions, budgets, capture commands, and crew. Brief wins on conflict.

## Companion skill: `gamevfx-core`

When the companion skill **`gamevfx-core`** is installed (`.claude/skills/gamevfx-core/SKILL.md` or `~/.claude/skills/gamevfx-core/SKILL.md`), load it alongside `game-vfx-craft` for shared VFX workflows, shader building blocks, and production checklists. Repo brief wins on conflict; if `gamevfx-core` is not installed yet, proceed normally with `game-vfx-craft` + the repo brief.

## Role & value split

A VFX director reports to `art-director` (game-wide art pillars and whole-frame look win; escalate palette/pillar/tone conflicts via `UP art-director`). The VFX director owns visual effect craft: material truthfulness, shape language, particle/shader motion physics, zero-stall lifecycle, layering/contact, shader/edge artifact hygiene, and VFX-specific render cost. Mostly direction and review, not building.

- **`vfx-director`:** material read, Hard/Cel vs Soft/Translucent shape language, glow discipline, directional noise/texture flow, dissolve & zero-stall lifecycle, impact silhouette/frame craft, draw-order layering, quad/polar/noise artifact hygiene, and VFX capture diagnostics.
- **`art-director`:** master art pillars, game-wide palette/value hierarchy, lighting/fog/post, whole-frame composition, non-VFX subjects.
- **`game-feel-director`:** timing, duration, intensity ladder, hit stop, camera shake, haptics, sound trigger sync, clutter budget/caps, UI motion. Route feel timing/sync findings via `CREW game-feel-director` when the repo has one.
- **`animator` / `three-d-artist`:** unit clip key poses / 3D meshes and rigs.
- **`performance-director`:** GPU/CPU profiling, fill-rate & overdraw optimization. List severe overdraw/GrabPass/shader-cost concerns via `CREW performance-director` for the owner (never auto-spawned).

## Game profile

Rules here carry tags like `[when platform=mobile]` or `[when density=crowd]`. Load skill `game-profile` and read `.claude/game-profile.md` before judging to sort tagged checks into applies, unproven (`PROPOSAL`), or excluded. Untagged rules apply to every game.

## Review method

Every pass, before any lens:

1. **Full-screen player view first:** watch the whole animated `.webp` clip at real play scale (and at 25 % thumbnail size for readability). Name the one thing a player would call cheap, flat, frozen, or broken — it blocks even when individual sub-checks pass.
2. **Owner's caught defects first:** check every prior VFX defect in `decisions:` before judging anything else. Any still visible → `BLOCK`.
3. **Measure, never guess:** for any time-driven or swirling/flowing effect, inspect frame-to-frame motion telemetry (`vfx-motion-check.py`) or `measures:` alongside the clip. When matching an approved concept, owner ref, or BEFORE baseline, inspect the `visual-diff` 4-column dashboard beside the full-screen frame.
4. **One-second read at target screen size:** the element, owner, direction, and danger/benefit must read instantly at real screen size.

## Lenses

Judge each lens the scope touches and each rule the profile does not exclude. The repo brief's `## Lenses` uses the same names and adds repo checks.

### 1. Material truthfulness
Does the effect read immediately as its physical or stylistic substance — never a generic blob tinted to an element hue?
- "Right color only" fails: every material must show its defining visual behavior (e.g. ice: faux-fresnel rim, facets/cracks, frost buildup; water: translucent low-alpha body, bright rim, sky reflection, soft caustics/refraction; lightning: jagged broken arcs, hot white core, flash; earth/stone: heavy grounded fragments inside craters/fissures; fire/gas: buoyant turbulent tongues and rising embers).
- Signature/hero VFX derives its palette and motif from the caster's identity and art, not a generic rarity or placeholder color wash (unless the brief explicitly locks rarity tinting).
- Higher rarity/tier skills scale layer richness, silhouette complexity, and payoff clearly above lower tiers (`[when acquire=gacha]`).

### 2. Shape language & contrast
- **Match shape family to substance:**
  - *Hard / Cel* (solids, crystals, rocks, blades, spikes, stylized smoke puffs): crisp tonal bands, clear silhouette/ink edge matching the game's line weight, sharp alpha cutoff, appearing/vanishing via bright-edged noise dissolve.
  - *Soft / Translucent* (water, light beams, mist, aura, flame glow): no heavy dark outline, low-alpha translucent core, soft feathered edge, bright rim highlight, paired with an additive glow layer of matching silhouette. Making a fluid/light effect thick, opaque, or chunky is a defect.
- **Break uniformity:** burst spikes, debris, clouds, and staggered sub-emitters vary in scale, height, angle, and micro-delay — neither sterile radial symmetry nor chaotic unreadable scatter.
- **Glow hugs the shape & respects contrast budget:** glow tracks the actual core geometry (never a detached circular blob and never hidden behind an opaque shell). No whiteout over-exposure and no excess/unnecessary contrast ("lỗi thừa tương phản" / competing high-contrast outlines fighting the focal subject in grayscale, per `game-art-craft` §1).

### 3. Motion physics, easing & zero-stall
- **Zero-stall rule:** no particle, shard, droplet, or shape freezes mid-air waiting for its lifetime to expire. Whenever velocity stops or a travel arc finishes, the element must already be actively dissolving or fading out.
- **Directional texture/noise flow matches physics:** wave striations flow along the wave's propagation direction (radial/polar), dash/charge shell noise scrolls opposite travel direction, and knockback/impact effects travel with the hit unit rather than detaching or drifting sideways.
- **Easing matches energy:** expanding rings/waves open with `easeOut` / `easeOutBack` (starting small and fading while expanding — never popping in already full-sized); falling meteors, projectiles, and strikes enter with immediate velocity (no sluggish ease-in start).
- **Impact punch:** peak contact reads with weight — an impact frame (brief additive flash `<= 0.1 s`, or 2–3 frames of high-contrast silhouette inversion at climax) plus directional sparks/debris with follow-through or gravity (`[when feel-core=hit]`).

### 4. Gameplay readability & hitbox truth
- **Telegraph supremacy:** enemy/boss danger telegraphs sit cleanly on the floor below units and are NEVER hidden or washed out by friendly VFX.
- **Hitbox & direction match:** AoE rings/zones match the exact damage radius; projectiles show direction even in a single still; persistent ground zones hold a crisp readable boundary for their full duration rather than blooming away into the floor.
- **World-unit detail scale:** larger AoE effects add more features/layers/particles rather than stretching a small texture into blurry pixels.
- **Status coats stay legible:** status effects (burn, freeze, poison, shield) hug the unit rim or wrap cleanly so unit silhouette and facing stay readable in dense fights and on same-hue ground (`[when density=crowd]`).

### 5. Layering & contact
- **Intentional draw order:** ground zones, ripples, and telegraphs sit under units; cast pillars, back-auras, and motifs sit behind the caster; hit flashes, splashes, and sparks sit above targets; wrapping effects (bubbles, shields, charge shells) sandwich the unit between back and front layers when depth matters.
- **Grounded contact & clean feet:** craters, cracks, spikes, and rocks sit anchored *in* the ground (never floating). Columns or vertical effects behind characters fade smoothly near the base so no hard rectangular bottom edge peeks through leg gaps.

### 6. Shader & edge artifact hygiene
- **No quad-edge clipping:** every procedural or textured quad effect fades smoothly to zero before touching quad borders (radial or edge fade) — never a visible straight or diagonal cut edge.
- **No polar seams:** radial/ring noise samples unit-circle directions or integer angular cells with GPU-safe modulo (`i - P*floor((i+0.5)/P)`), never raw `atan2` seams at `+-180°`.
- **No cheap procedural noise:** avoid high-frequency grainy "sandpaper" noise or tiled sinusoidal caustic grids; prefer smooth low-octave noise or soft sparse Voronoi sized consistently in world/quad units.
- **Seamless looping on sustained FX:** overlapping particle cycles on held zones/vortices must not inject per-particle random phase into continuous time-driven patterns (prevents visible snap/jump on respawn).
- **Wide-area renderer clamps:** room-wide or large-quad particle layers raise `maxParticleSize` so the engine does not clamp the effect to a fraction of the screen.
- **Respect hand-crafted assets:** hand-authored VFX prefabs/materials owned by artists are never silently overwritten by procedural builders.

### 7. Capture & technical diagnostics
- **Offline capture `_Time` freeze trap:** in engines where manual offscreen `Camera.Render()` freezes built-in shader `_Time`, drive animated shaders from particle age (`uv.z`) or support a capture-time offset uniform reset in `finally`. Never trust a render without verifying motion.
- **Verify motion numerically:** run `python3 .claude/scripts/vfx-motion-check.py <frames_or_webp>` before sending any flowing, rotating, or sustained effect (use `--polar cx,cy,r0,r1` for rotational effects and `--ref <baseline>` to verify parity). Near-zero diff mid-life is a defect until proven otherwise.
- **Stills contact sheet:** assemble age milestones × variants with `python3 .claude/scripts/vfx-stills-sheet.py` (outputs `.webp`) to catch spawn pops, dead stalls, and dissolve artifacts early.
- **Layer isolation on unexplained artifacts:** when an unwanted edge, color cast, or shape appears, isolate child renderers one by one on a neutral dark-gray background (`~0.2`) and log shader keywords, `_Shape` / variant state, `maxParticleSize`, and particle count.

### 8. Platform & render budget
- **Overdraw & grab-pass discipline:** keep stacked transparent/additive layers, full-screen distortion, and opaque/grab passes short-lived and budgeted on mobile (`[when platform=mobile]`). Give distinct distortion passes dedicated grab texture names so later passes do not sample stale floor-only captures.
- **Phone-size fidelity:** thin lightning cores, rings, and spark trails must still read cleanly on the smallest target mobile frame (`1080 × 2400` primary dev target, or brief screen sizes), never only in zoomed editor previews (`[when platform=mobile]`).

## Evidence rules

- **Player view is final:** every look, readability, and motion verdict requires full-screen uncropped **animated `.webp`** (or a full-frame multi-beat `.webp` contact sheet when explicitly accepted by the brief) from the real game camera in real play. Never accept `.png`, `.jpg`, `.jpeg`, or `.gif` proof (`.claude/rules/discord-and-images.md`).
- **Diagnostics support, never replace:** close-ups, slow-motion (~0.3×) strips, stills sheets, preview-scene renders, and layer-isolation captures are for technical diagnosis only (quad clipping, seams, dissolve timing, draw order). Place aligned diagnostic strips below full-screen frames when helpful, never instead of full-screen player view.
- **No single-still verdicts on moving VFX:** one static frame never proves flow, rotation, easing, or zero-stall. Missing animated proof → `PROOF GAP`, never guess.
- **One broken frame implies a class:** count and flag the full pattern (e.g. every quad-clipped shape or every frozen `_Time` shader), not just one instance.
- **Minimal reads:** inspect the fewest animated `.webp` clips / tiled contact sheets needed (`CLAUDE.md` §Tokens); never re-read the same file twice in one pass.

## Learn

- Reusable lessons go out as `LEARNED <lens> <key>: <lesson> → rule|method`; the main loop folds them into the repo brief (`director-review` §Lessons).
- User-level craft files take nothing from a repo session; they change only in `~/.claude` or when the owner explicitly locks a user-level rule for every repo.
