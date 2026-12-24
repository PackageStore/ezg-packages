# Easing in FigCraft prototype transitions

Easing is set per interaction: `easing` on `proto.interaction.add` / `proto.interaction.set`. It shapes the whole transition from the start state to the end state. There is no per-keyframe easing because there are no keyframes.

## Values

| FigCraft | Meaning | Figma public name |
| --- | --- | --- |
| `linear` | constant speed | `LINEAR` |
| `easeIn` | slow start | `EASE_IN` |
| `easeOut` | slow end; the default choice for UI that enters or responds | `EASE_OUT` |
| `easeInOut` | slow start and end; things that move from one place to another | `EASE_IN_AND_OUT` |
| `easeInBack` / `easeOutBack` / `easeInOutBack` | with a small overshoot | `EASE_IN_BACK` ... |
| `gentle`, `quick`, `bouncy`, `slow` | spring presets | `GENTLE`, `QUICK`, `BOUNCY`, `SLOW` |
| `{customBezier: {x1, y1, x2, y2}}` | any cubic bezier | `CUSTOM_CUBIC_BEZIER` |
| `{customSpring: {mass, stiffness, damping}}` | any spring | `CUSTOM_SPRING` |

There is no `HOLD` (step) easing: for a jump, use `transition: {type: "instant"}`.

FigCraft does not report the curve behind a named preset (`easeOut`, `gentle`, ...). When the exact curve matters (handing motion to code, matching a spec), set `customBezier` or `customSpring` with the exact numbers instead of a name.

## Examples (tested)

```json
{"command": "proto.interaction.add", "params": {"id": 3, "trigger": {"type": "onClick"},
  "action": {"type": "navigate", "dest": 4}, "transition": {"type": "smartAnimate"},
  "durationMs": 400, "easing": {"customSpring": {"mass": 1, "stiffness": 300, "damping": 20}}}}
```

```json
{"command": "proto.interaction.add", "params": {"id": 4, "trigger": {"type": "afterDelay", "ms": 800},
  "action": {"type": "navigate", "dest": 2}, "transition": {"type": "moveIn", "direction": "left"},
  "durationMs": 300, "easing": "easeOutBack"}}
```

```json
{"command": "proto.interaction.add", "params": {"id": 2, "trigger": {"type": "onPress"},
  "action": {"type": "changeTo", "dest": 4}, "transition": {"type": "smartAnimate"},
  "durationMs": 120, "easing": {"customBezier": {"x1": 0.34, "y1": 1.56, "x2": 0.64, "y2": 1}}}}
```

Change easing later: `proto.interaction.set {id, index, easing}`.

## Choosing

- Entering, responding, settling: `easeOut` or a spring with little bounce.
- Leaving: `easeIn`, shorter than the entrance.
- Moving across the screen: `easeInOut`.
- Playful pop: `easeOutBack` or `bouncy`; keep it for rare, important moments.
- Durations: 100 to 200 ms for press feedback, 200 to 350 ms for UI transitions, 400 to 600 ms for big scene changes.
