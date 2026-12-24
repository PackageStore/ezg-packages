---
name: figcraft-use-motion
description: "Motion and animation in FigCraft: smart animate between frames or variants, prototype transitions (dissolve, move, push, slide), easing curves and springs, after-delay sequences and loops, hover and press micro-interactions, interactive components (changeTo), with the FigCraft `proto.*` commands. Use with figcraft-use when the user wants something animated, a transition, an easing or a micro-interaction in FigCraft or a `.figcraft` file: 'animate this in FigCraft', 'FigCraft smart animate', 'add a press animation to the FigCraft button'. FigCraft counterpart of figma-use-motion; for Figma keyframes and animation styles use figma-use-motion."
disable-model-invocation: false
---

# figcraft-use-motion: motion in FigCraft

FigCraft has **no keyframe timeline**. There are no manual keyframe tracks, no animation styles or custom animation styles, no timeline duration, no text stagger (per character, word or line), no path trim animation, no animated 3D, and no video or GIF export of motion. Say so plainly when a request needs one of these.

FigCraft's motion is **prototype motion**: a layer's look in one state, its look in another, and an interaction that moves between them with a transition, a duration and an easing. **Smart animate** tweens every layer whose name matches between the two states, which covers most of what keyframes were used for (moves, scales, fades, rotations, colour changes). Load `ezg-figcraft-bridge` and `figcraft-use` first. All commands below ran on FigCraft 0.18.1 headless.

## Map from Figma motion to FigCraft

| Figma motion | FigCraft route |
| --- | --- |
| Manual keyframes on one node (move, scale, fade, rotate, colour) | Two (or more) frames or variants that differ in that property, joined by `smartAnimate` interactions |
| A multi-step timeline | A chain of states joined by `afterDelay` triggers; each step's `durationMs` and `easing` is one segment |
| A loop / boomerang | The last state's `afterDelay` interaction navigates (or `changeTo`) back to the first |
| Animation style (preset entrance, pop, fade) | A start state and an end state with `smartAnimate`, or a `dissolve` / `moveIn` / `slideIn` / `push` transition |
| Text stagger (typewriter, word reveal) | Not available. Closest: split the words into named layers and add one `afterDelay` state per group (heavy; offer it, don't do it unasked) |
| Path trim, animated masks, 3D keyframes | Not available |
| `export_video` to check | Not available: check the states and the interaction data (see Verify) |

## Commands

- `proto.interaction.add {id, trigger, action, transition?, durationMs?, easing?, delayMs?}` returns `{index}`.
  - `trigger.type`: `onClick`, `onHover`, `onPress`, `onDrag`, `mouseEnter`, `mouseLeave`, `mouseDown`, `mouseUp`, `afterDelay {ms}`, `keyPress {key}`.
  - `action.type`: `navigate {dest}`, `changeTo {dest}` (swap a variant inside an interactive component), `back`, `scrollTo`, `openOverlay`, `swapOverlay`, `closeOverlay`, `openUrl`, `setVariable`, `setVariableMode`, `conditional`. **`dest` goes inside `action`.** Shortcut: `{id, dest}` alone is a click-navigate.
  - `transition.type`: `instant`, `dissolve`, `smartAnimate`, `moveIn`, `moveOut`, `push`, `slideIn`, `slideOut`, with `direction: left|right|top|bottom` for the moving ones.
  - `easing`: `linear`, `easeIn`, `easeOut`, `easeInOut`, `easeInBack`, `easeOutBack`, `easeInOutBack`, spring presets `gentle`, `quick`, `bouncy`, `slow`, or `{customBezier: {x1, y1, x2, y2}}`, or `{customSpring: {mass, stiffness, damping}}`. Details: [references/motion-easing.md](references/motion-easing.md).
- `proto.interaction.set {id, index, ...}` patches one; `proto.interaction.remove {id, index}`; `proto.interaction.clear {ids}`.
- `proto.action.add|set|remove|move` edit the actions inside an interaction.
- `proto.flow.add {start, name}` marks where a prototype starts; `proto.settings {device}` sets the device frame.
- Read back: `get_node {id, fields: ["interactions"]}` returns `interactions: [{trigger, actions, transition, duration_ms, easing}]`.

## Recipes

Tested patterns: [references/motion-patterns.md](references/motion-patterns.md) (state-to-state smart animate, press micro-interaction on a component, after-delay sequence, loop, entrance with a dissolve or slide, scroll-to).

## Rules

1. **Name matching drives smart animate.** A layer tweens only when the same name sits at the same path in both states. Duplicate the first state (`edit.duplicate {ids, map: true}` returns the copy's ids) and change properties on the copy; don't rebuild it.
2. **Change only what should move** between two states. Everything else stays equal, or it animates too.
3. **One interaction per trigger per layer.** To run several steps, chain states with `afterDelay`; don't stack interactions with the same trigger.
4. **Durations are milliseconds** (`durationMs`), unlike Figma's seconds.
5. **Easing:** use the public names above. `easeInOut` (not `easeInAndOut`). Springs ignore `durationMs` in feel; give one anyway.
6. **Interactive components:** variants of one component set, `changeTo` between them. Every instance of the set gets the motion. Use this for buttons, toggles, cards, anything reused.
7. **Feel values are data.** When the motion is for a game or an app with a motion spec, take durations and curves from that spec, not from taste, and report the values you used.
8. **Report what is not possible** (text stagger, path trim, timeline loops inside one frame, video export) as a fact, with the closest route, and let the user choose.

## Verify

FigCraft renders no motion headless and exports no video.

1. **Data:** `get_node {id, fields: ["interactions"]}` on every layer you touched; check trigger, action, dest, transition, `duration_ms`, easing.
2. **States:** `screenshot {ids: [<state A>, <state B>, ...]}` (or `export` to webp). Check that only the intended properties differ and the layer names match.
3. **Playback (owner's app only):** on the attached server `proto.preview {start}` opens a live preview pane, `proto.present {start}` the presenter. The owner watches it; `screenshot {window: true}` captures the window, but a still frame proves little about motion.

Skip verification for trivial, self-evident changes.
