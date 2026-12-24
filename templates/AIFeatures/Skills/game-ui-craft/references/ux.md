# UX science and studio practice

How studios run game UI, and the laws a reviewer can cite → the review takeaway. Facts, URLs and verified flags: `sources.md` (§UX). A line from an `N` source is a lead, never a cited fact in a finding.

## Hodent's usability heuristics (the finding vocabulary)

Every finding names the one it breaks.

1. **Signs and feedback**: every action answers; icons read as intended. → New icons get fresh eyes; no agent approves its own icon.
2. **Clarity**: everything perceived as intended, text legible.
3. **Form follows function**: what you see is how it works (affordance).
4. **Consistency**: controls, UI, signs and feedback the same everywhere.
5. **Minimum workload**: cut memory, attention and presses. → Count presses per common task on pad and mouse.
6. **Error prevention and recovery**: be generous; easy undo.
7. **Flexibility**: new and expert players both get through; a fast path for experts never hides the plain one.

- Engage-ability (motivation, emotion, flow) is her second pillar; it belongs to game design, the UI serves it.
- Icon tests: about 43 people give good insight, 96–100 ideal. Don't take players' own explanations at face value.
- Modes: same input, different result = a mode; a mode the player cannot see causes mode slips. Show the active mode with two redundant cues; risky actions get their own control (NN/g). → On pick-then-place screens an armed target looks different from a default or focused one, and the action button's target is marked.

Other sets: Nielsen's 10 heuristics (system status, real-world match, control and freedom, consistency, error prevention, recognition over recall, flexibility, minimal design, error recovery, help). HEP has 43 and PLAY 50 items, too many for a quick review. Pinelle 2008 item names are unverified, never quote them.

## Laws and limits

- Fitts: time to hit a target grows with distance and shrinks with size. → Big, near, spaced targets; screen edges and corners for pointer, not for touch thumbs.
- Hick: decision time grows with the number of choices. → Timed picks (upgrades, rewards) short, a highlighted default when time matters.
- Working memory holds about 3–5 meaningful items (Cowan), each fades in 20–30 s. → Plan about 4 groups on the HUD; carry key info across screens.
- Proximity and common region: near or shared-background items read as one group. → Group by plate, not by hairline borders.
- Von Restorff: the different item is remembered; use emphasis sparingly.
- Visual hierarchy (NN/g): at most 3 sizes, 2 large elements, 3 contrast levels; blur or squint test with real content. → Blur the full-screen frame: the order the blobs read in is the hierarchy.
- Preattentive channels (color, form, motion, position) read in under 500 ms; motion distracts fast. → A critical alert differs in one channel, not a mix.
- F-pattern: unguided eyes scan top, a shorter line, then down the left (mirrored right-to-left). → Key word first in labels and blurbs.

## Typography

- XAG measures body height (descender to ascender) in rendered px, and wants letter spacing ≥ 0.12 em, line height ≥ 1.5, ≤ 80 chars (40 CJK), full character sets.
- Taller x-height buys pixels; TVs want bigger type; HUD text suits outline or shadow. (Monotype)
- Long all-caps text reads slower; caps only for 1–2 word labels.
- `font-variant-numeric: tabular-nums` keeps ticking numbers from jittering. → Timers, ammo, damage, currency.
- A black stroke is the minimum on text over the world; a drop shadow alone is not enough; a ~50 % plate is a good default. (Hamilton, GAG)

## Localization fit

- English grows most when short: ≤ 10 chars 200–300 %, 11–20 chars 180–200 %, > 70 chars 130 % (W3C citing IBM). German compounds may not wrap.
- By character count: French and Spanish +20 %, Italian and German +17 %, Polish and Russian +9 %; Chinese about −62 %, Korean −44 %, Japanese −40 %.
- Netflix games rules: plan ~40 % growth (more for short text), fields grow or wrap, pseudo-localize to find breaks, no concatenated strings, no text in images, CJK on the system sans.
- Korean needs > 10,000 glyphs, ~4 MB per font; slice by `unicode-range`. → A web build ships sliced CJK fonts.

## Design systems

- Figma tokens: primitive → semantic → component; name by role, not look; aliases pass a change through; modes switch contexts. → Flag a token named by hue where a role name fits.
- Unreal CommonUI: style assets apart from widgets, input routing per layer, console glyphs, cardinal pad nav. → A kit + tokens is the same split; input routing per layer is the part to keep honest.
- tvOS focusable states: unfocused, focused, highlighted, selected, unavailable; leave room for the larger focused size. → Each component set carries its state ladder.
- XAG 114: same function, same icon and label; labels next to their element; locked = icon plus "Not available" text.

## Controller-first menus

- XAG 113: a focus indicator that never disappears; opening a dialog moves focus to its first control; focus stays inside the dialog; never on offscreen elements.
- XAG 115: review, correct or reverse before anything that changes stored data; confirm sales, purchases, overwrites; warn before leaving unapplied changes; never a button hold as the only confirm for a destructive action. → Two-step confirm, safe option focused.
- GAG: start the game without wading through menu levels (quick start).
- Apple: A activates, B backs, shoulders switch sections, sticks and D-pad move, Menu pauses; don't move focus without user action unless the focused item vanishes; on TV, focus model over a free pointer in menus. → Pad menus are focus-driven; a virtual cursor is for aiming, not menus.
- Radial menus (vendor blog, low authority): 6–10 options at equal distance, fixed positions, short labels.

## Process

- NN/g: 5 users find about 85 % of problems, 1 user about 31 %; test small and often. Tree tests: success, directness, time, first click; median success 62 %, mission-critical > 90 %. → Menu tasks ("find the upgrade screen") measured, not guessed.
