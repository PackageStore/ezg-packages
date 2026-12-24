---
name: figcraft-implement-motion
description: "Turn the motion in a FigCraft design (prototype transitions, smart animate between frames or variants, easing, springs, after-delay sequences, interactive components) into production code: motion.dev, CSS, SwiftUI, Compose or Unity tweens. Use when implementing animation from a FigCraft file (`.figcraft`): 'implement this FigCraft motion', 'code the FigCraft transition', 'animate this component like the FigCraft prototype'. FigCraft counterpart of figma-implement-motion; for Figma motion (`get_motion_context`) use figma-implement-motion."
disable-model-invocation: false
---

# figcraft-implement-motion

FigCraft has no `get_motion_context` and emits no motion code: `inspect.code` gives the static structure only (tested: no transitions or keyframes in its CSS or React output). FigCraft motion is prototype motion (see `figcraft-use-motion`): states, and interactions between them with a transition, a duration and an easing. This skill reads that data with a script and turns it into code.

Use this skill when the deliverable is motion code in the user's repository. To make or change motion inside FigCraft, use `figcraft-use-motion`. For the static screen, use `figcraft-design-to-code` first.

## Prerequisites

- The design as a saved `.figcraft` file (the user's path, or `save_file {path}` from an MCP session first: the script reads the file on disk).
- The frame or component the user means: its id from `get_node` / `node.find`, or its name.
- The target codebase, to match its stack.

## Workflow

### Step 1: structure

Run the `figcraft-design-to-code` workflow for the frame (`inspect.code {id, language}`, `inspect.properties`, `inspect.assets`), or reuse its output. Keep each layer's name and id: they are the anchors for the motion.

### Step 2: motion data

```bash
python3 .claude/skills/figcraft-implement-motion/scripts/motion_context.py <abs>/file.figcraft [--root <frame id>] > motion.json
```

It runs `figcraft-cli run` read only. For every layer with an interaction it reports:

- `trigger` (`onClick`, `onPress`, `onHover`, `mouseEnter`, `afterDelay {ms}`, `keyPress`...), `actions`, `transition`, `duration_ms`, `delay_ms`;
- `easing` as stored, plus `css` (a `cubic-bezier(...)` or keyword) and `motion` (a motion.dev transition: `ease` array or `{type: "spring", mass, stiffness, damping}`); `exact: false` with a `note` when FigCraft stored a named preset whose curve it does not report;
- `states`: for `navigate`, `changeTo` and `swapOverlay`, the from-state and to-state (top-level frame or variant), every matched layer that changes with `[from, to]` values (x, y, width, height, rotation, opacity, cornerRadius, fills, strokes, effects, text), and the layers that `enters` or `exits`.

**This output is the source of truth for motion values.** The MCP route gives the same data by hand: `get_node {id, fields: ["interactions"]}` on the layers, then `get_node` on both states.

### Step 3: merge

- Start from `motion.json`, not from guesses. Every reported change is animated; nothing else is.
- Match each changed `path` to the element from Step 1 by layer name; the ids help when names repeat.
- **Smart animate** = animate the listed properties of matched elements from the from-values to the to-values, with the interaction's duration and easing. In React with motion.dev: shared layout (`layout` / `layoutId`) when x, y, width, height change between screens; `animate` with the target values for opacity, rotation, colour, radius. In CSS: a class or state change with `transition` on exactly those properties.
- **`enters` / `exits`**: elements that appear or disappear; under smart animate they fade (motion.dev `AnimatePresence` with opacity; CSS opacity transition).
- **`dissolve`** = cross-fade between screens; **`moveIn` / `moveOut` / `push` / `slideIn` / `slideOut`** with a direction = the new screen (and, for push, the old one too) translating by the screen width or height. Page-transition code in the user's router, not per element.
- **`changeTo`** in a component = a state of that component (pressed, hovered, toggled), driven by the component's own state or pointer events, applied to every instance.
- **`afterDelay`** chains = a sequence (keyframes, `delay` per step, or a timeline); a chain that returns to its first state = a loop (`repeat: Infinity`).
- Overlays (`openOverlay`) = a modal or sheet entering with its transition; backdrop as the overlay's `background`.

### Step 4: write the code

- Easing: use `css` / `motion` from the script verbatim. With `exact: false`, use the standard keyword for `easeIn` / `easeOut` / `easeInOut` / `linear`, and for back or spring presets tell the user the values are an approximation and ask the designer for `customBezier` / `customSpring` if it must match.
- Springs: keep them springs (`{type: "spring", mass, stiffness, damping}` in motion.dev, `.interpolatingSpring(mass:stiffness:damping:)` in SwiftUI). Never flatten a spring to a bezier.
- Durations are milliseconds in FigCraft: convert to seconds where the library wants seconds.
- Stack and libraries: [references/framework-recommendations.md](references/framework-recommendations.md).

### Step 5: validate

Run the app and watch one interaction end to end (each property moves, at the right time, with the right curve) before you do the rest. "Renders without error" is not "moves correctly".

## Critical rules

1. **Respect the values.** Durations, curves, spring constants and from/to values come from `motion.json`, unchanged.
2. **Match the user's motion stack.** Read imports and sibling animations first; adapt to Framer Motion, React Spring, GSAP, anime.js, DOTween or whatever is there instead of adding motion.dev.
3. **Honour reduced motion.** Under `prefers-reduced-motion: reduce` (or the platform's setting) skip or shorten the motion and show the end state.
4. **One animation end to end before batching.**
5. **Don't invent motion.** A layer with no change in `motion.json` stays static; don't borrow durations or curves from elsewhere.
6. **Download assets** with `figcraft-design-to-code` (`file.exportLayers {assets: true, dir}`) and reference local files.
7. **Factor repeated motion.** Many elements with the same transition = one shared component, variant set or constant, mapped over the items; never the same block pasted per element.

## What FigCraft does not give you

No keyframe tracks, timelines or loop modes inside one frame; no text stagger; no path trim; no 3D motion; no generated motion code or snippets; no video or Lottie export; named easing presets without their numbers. When the design needs one of these, say so and ask for the closest route (states plus smart animate, or a spec from the designer).
