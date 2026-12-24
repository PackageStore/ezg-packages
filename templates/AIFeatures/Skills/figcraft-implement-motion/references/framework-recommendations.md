# Framework recommendations

Which motion library to use, and when a specialised library beats hand-written keyframes. Recommendations, not mandates: defer to the user's stack. Ported from `figma-implement-motion`; the input here is `scripts/motion_context.py` output, since FigCraft emits no motion code.

## Default motion frameworks

| Target | Default | From FigCraft motion data |
| --- | --- | --- |
| React | [motion.dev](https://motion.dev) (`motion` package) | `motion` field is a motion.dev transition; layout changes map to `layout` / `layoutId`, enters and exits to `AnimatePresence`. |
| Vanilla web | CSS `transition` on the changed properties (or `@keyframes` for `afterDelay` chains) | `css` field is the timing function. |
| SwiftUI | `.animation(...)`, `withAnimation`, `matchedGeometryEffect` | Map easing per the table below; real SwiftUI APIs only. |
| Android Compose | `animate*AsState`, `Animatable`, `updateTransition`, `AnimatedContent` | `tween(durationMillis, easing = CubicBezierEasing(x1, y1, x2, y2))`; `spring(dampingRatio, stiffness)` from the constants. |
| Unity UGUI | DOTween (`DOAnchorPos`, `DOScale`, `DOFade`, `DOColor`, `Sequence`) or the project's tween system | `SetEase(AnimationCurve)` built from the bezier, or the matching `Ease` enum for keyword easings; `SetUpdate(true)` for UI that must run while paused. |

If the codebase already uses Framer Motion, React Spring, GSAP, anime.js, DOTween or similar, **adapt to that library**. Check imports first.

## Easing map

| FigCraft easing | CSS | SwiftUI | Notes |
| --- | --- | --- | --- |
| `linear` | `linear` | `.linear(duration: d)` | exact |
| `easeIn` / `easeOut` / `easeInOut` | `ease-in` / `ease-out` / `ease-in-out` | `.easeIn` / `.easeOut` / `.easeInOut(duration: d)` | FigCraft's preset curve is not reported; the keyword is the standard equivalent, not proven equal |
| `{customBezier: {x1, y1, x2, y2}}` | `cubic-bezier(x1, y1, x2, y2)` | `.timingCurve(x1, y1, x2, y2, duration: d)` | exact; overshoot (values outside 0..1) passes through |
| `{customSpring: {mass, stiffness, damping}}` | none (use a JS spring) | `.interpolatingSpring(mass: m, stiffness: k, damping: c)` | exact physical constants; motion.dev `{type: "spring", mass, stiffness, damping}` |
| `easeInBack` etc., `gentle`, `quick`, `bouncy`, `slow` | approximate only | approximate only | ask for custom values when it must match |
| `instant` transition | no transition | `.animation(nil)` | a jump |

Durations: FigCraft stores milliseconds (`duration_ms`); motion.dev, SwiftUI and DOTween take seconds.

## Library by effect class

| Effect | Preferred | Notes |
| --- | --- | --- |
| Glass / frosted panels (FigCraft `glass`, `backgroundBlur` effects) | CSS `backdrop-filter`; a WebGL library only for refractive glass | Simple glass is a few CSS properties. |
| Confetti, particle bursts | `canvas-confetti`, `party-js`; a particle system in engines | Not keyframes. |
| Persistent particles | `tsParticles`, `three.js` / `react-three-fiber` | |
| Scroll-linked motion | motion.dev `useScroll` + `useTransform`; GSAP `ScrollTrigger` | |
| Text reveal, typewriter | `splitting.js`, motion.dev per-character patterns | FigCraft cannot author these; build from the spec. |
| SVG path morph | GSAP `MorphSVGPlugin`, `flubber` | |
| SVG stroke drawing | motion.dev `motion.path` + `pathLength`; CSS `stroke-dashoffset` | |
| Drag and gestures | motion.dev `drag`; `@use-gesture/react` | FigCraft `onDrag` triggers map here. |
| Springs | the stack's spring primitive | Never a bezier stand-in. |

## Anti-patterns

- Recreating `backdrop-filter` with nested filters or canvases where the browser supports it.
- 50+ chained `@keyframes` to fake particles.
- A spring approximated as a cubic-bezier, unless the user asks.
- `will-change: transform` on everything; only on elements that animate, removed after.
