# Game UI theory

What the research says about each UI problem → the review takeaway. Facts, URLs and verified flags: `sources.md` (§Games, §UX). A line from an `N` source is a lead, never a cited fact in a finding.

## HUD theory

- Four kinds (Fagerholt and Lorentzon via Andrews): diegetic (in the world, the character sees it), non-diegetic (only the player), spatial (in 3D, not part of the world), meta (fiction, not placed in space). → Judge each HUD element by its kind.
- Keep function first ("functionality preservation"); players often value performing over immersion. → Never trade readability for style.
- Only about 2° of the visual field is sharp. → Edge text is read only when the eye goes there; critical state lives near the player character.
- Peripheral vision catches motion, contrast change and sudden appearance, not detail. → Edge HUD stays still; motion only for urgent change (low HP, downed, objective change).

## Banners, numbers, markers

- One banner at a time, timed; a big notice enters in about 240–400 ms (Carbon). → Notice and buff banners queue by priority, enter in that range.
- Damage numbers earn their space: priority by size and crit tier, an outline over VFX, an off switch. → Review damage numbers in a busy fight frame.
- Pair a hit mark with an enemy reaction, never the mark alone. → Hit feedback is a triad, not a cross on screen.
- Objective markers: the same marker in the world and on the radar, edge-clamped when off screen into a HUD-free panel (rect or oval), an arrow toward the target while clamped, fading near the target, gone when done. → Clamp inside the area the HUD groups leave free; the radar shows the same glyph.
- Off-screen markers clamp to an inset rectangle or oval that leaves the HUD out, with an arrow that turns toward the target (engine widget practice, unverified). → A clamp area beats pulling the glyph along the ray; the arrow keeps the direction once the glyph moves off the edge.
- Players staring at the radar mean the world cues are too weak. → Judge world cues before adding radar layers.

## Motion and response

- About 100 ms for simple feedback, 200–300 ms for big screen changes, most motion 100–400 ms, around 500 ms tires; entrances a little longer than exits; ease-out on enter, never linear; the more frequent, the shorter and subtler. (NN/g) → Flag UI motion ≥ 500 ms; frequent HUD ticks get tiny motion.
- 0.1 s feels instant, 1 s keeps flow, 10 s loses attention. (NN/g) → A press shows a change within 100 ms; a load over 1 s shows progress.
- Carbon motion steps: 70 ms button, 110 ms fade, 150 ms small move, 240 ms toast, 400 ms large notice, 700 ms background dim. → A ready model for motion tokens.
- New screens take input at once; transitions never block update or input; serial fade out, wait, fade in costs repeat players time. (Hargreaves) → No menu animation blocks pad or mouse; overlap transitions.

## Game UI Database

- gameuidatabase.com by Edd Coates (UI artist): 55,000+ screenshots and videos from 1,000+ games (v2.0, 2024), filters by screen type, HUD element, controls, color. Reference only; check rights, never ship copied art. → Pull filtered sets (HUD element = minimap, screen type = inventory) as the bar before a design pass.
- Coates: tight milestones leave no research time, so UX mistakes happen early. → Reference research comes before the design pass, not after.
