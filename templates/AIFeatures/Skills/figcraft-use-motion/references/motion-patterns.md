# Motion patterns in FigCraft (tested on 0.18.1)

Ids below are examples; use the ids your commands return.

## State to state with smart animate (a "keyframe" move)

1. Build state A as a top-level frame with named children (`frame.create` or `node.create {type: "frame"}`).
2. Copy it: `edit.duplicate {ids: [A], map: true}` returns `{ids: [B], map: {A_child: B_child, ...}}`. Rename B (`set_properties {ids: [B], props: {name: "B"}}`).
3. Change the moving layer in B only: `set_properties {ids: [B_child], props: {x, y, rotation, opacity, width, fill}}`.
4. Join them: `proto.interaction.add {id: A, trigger: {type: "onClick"}, action: {type: "navigate", dest: B}, transition: {type: "smartAnimate"}, durationMs: 400, easing: "easeOut"}`.

Smart animate tweens the layers that have the same name and path in both states. Which properties it interpolates cannot be checked headless (no playback): after a new kind of change, have the owner watch it once in `proto.preview` on the attached app.

## Press micro-interaction on a component (interactive component)

```json
[{"command": "node.create", "params": {"type": "frame", "x": 0, "y": 0, "width": 160, "height": 56, "name": "State=Default", "props": {"fill": "#F26B5B", "cornerRadius": 28}}, "as": "a"},
 {"command": "component.create", "params": {"ids": [{"$ref": "a"}]}, "as": "ca"},
 {"command": "component.addVariant", "params": {"id": {"$ref": "ca"}, "property": "State", "value": "Pressed"}, "as": "pressed"}]
```

`component.addVariant` makes a set of `State=Default` and `State=Pressed`. Change the pressed variant (`set_properties {props: {fill, width}}`), then:

- On Default: `trigger: {type: "onPress"}`, `action: {type: "changeTo", dest: <Pressed>}`, `smartAnimate`, 120 ms, `easeOut`.
- On Pressed: `trigger: {type: "afterDelay", ms: 150}`, `action: {type: "changeTo", dest: <Default>}`, `smartAnimate`, 200 ms, a spring.

Every instance of the set now animates on press. Hover: `mouseEnter` to Hover, `mouseLeave` back (or `onHover`, which returns by itself).

## Sequence (a timeline in steps)

States S1, S2, S3 as frames. On S1: `afterDelay {ms: 0}` to S2 with `smartAnimate` and the first segment's duration and easing. On S2: `afterDelay {ms: <hold>}` to S3 with the second segment's. The prototype plays the chain when S1 opens.

## Loop or boomerang

Add on the last state an `afterDelay` interaction back to the first (`navigate`, or `changeTo` inside a component). A component loop runs on every instance in a presented prototype.

## Entrance without a second state

`navigate` to the screen with `transition: {type: "dissolve"}` (fade) or `{type: "slideIn", direction: "bottom"}` / `moveIn` / `push`. Use this when a whole screen enters; use smart animate when parts move inside it.

## Overlay (modal, sheet, toast)

`action: {type: "openOverlay", dest: <overlay frame>, position?, anchor?, background?}` (position presets: see `commands.txt`, `proto.interaction.add`) with `transition: {type: "moveIn", direction: "bottom"}`, 250 ms, `easeOut`; close with `closeOverlay`.

## Scroll to a layer

`action: {type: "scrollTo", dest: <layer>, offset?: [x, y]}` with `smartAnimate` and `easeInOut`.

## Variables and conditions

`setVariable {variable, value | expression}` and `conditional {blocks}` make state machines (a counter, a toggle) without extra frames; `proto.evaluate {expression}` tests an expression without changing anything.
