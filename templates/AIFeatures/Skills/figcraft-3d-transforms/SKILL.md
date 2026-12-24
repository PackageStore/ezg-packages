---
name: figcraft-3d-transforms
disable-model-invocation: false
description: 'Fake depth, perspective, tilt, isometric, cube, card-flip and parallax looks in FigCraft, which has no 3D transforms, by projecting posed faces to flat vector shapes with a script. Use when a FigCraft (`.figcraft`) request reaches into the third dimension: "make it 3D in FigCraft", "isometric in FigCraft", "tilt it back in FigCraft", "FigCraft cube", "perspective card in FigCraft". FigCraft counterpart of figma-3d-transforms; for Figma `transform3d` / `scene3d` use figma-3d-transforms.'
---

# figcraft-3d-transforms

**FigCraft has no 3D.** Checked on 0.18.1: no `transform3d`, no `scene3d` (container perspective), no `preserve3d`, no saved `transformOrigin` (only `transform.setRotationOrigin`, which lasts while the selection does and is not saved), no backface setting, no 3D keyframes, and no perspective warp of images or text. A layer has a 2D `rotation`, a flip (`object.flipH` / `object.flipV`) and a size, nothing more.

The closest FigCraft route is **projection**: compute where each corner of a posed face lands on screen and draw that face as a flat vector quad. The script in this skill does the maths with CSS transform semantics, perspective or orthographic, back-face removal and painter's order, and emits FigCraft `vector.create` steps. The result looks 3D in a still image and stays editable as vectors, but it is a drawing: changing the angle means running the script again.

Not this skill: a flat in-plane rotation is `set_properties {props: {rotation}}` (degrees, counter-clockwise positive).

Load `ezg-figcraft-bridge` and `figcraft-use` first.

## User-facing language

Speak plainly: "adding perspective", "tilting it back", "giving the scene depth". Tell the user once, briefly, that FigCraft draws the 3D look as flat shapes, so text and images on a tilted face stay flat (see Limits). Short progress lines ("Projecting the faces...", "Checking the result...").

## Script

```bash
python3 .claude/skills/figcraft-3d-transforms/scripts/project.py scene.json > steps.json
```

```json
{"center": [400, 300], "perspective": 800, "camera": "rotateX(-30) rotateY(45)",
 "parent": 12, "group": "Cube",
 "faces": [{"name": "Front", "w": 200, "h": 200, "x": 0, "y": 0,
            "transform": "translateZ(100)", "fill": "#E8A33D", "stroke": "#00000022", "backface": false}]}
```

- `center`: the page point (or point in `parent`) the scene is built around; it is also the vanishing point.
- `perspective`: camera distance in px; `-1` or left out = orthographic (isometric, "no perspective").
- `camera`: a CSS-style transform for the whole scene (choose the view of a cube here).
- Each face: a `w` x `h` rectangle centred at (`x`, `y`) from `center`, posed by `transform` (`rotateX`, `rotateY`, `rotateZ` in degrees, `translateX`/`Y`/`Z` in px, `scale`), listed outermost first like CSS, so `rotateY(90) translateZ(100)` pushes the face out along its own turned normal. `backface: true` keeps a face that turns away.
- Output: `vector.create` steps (absolute points, `x: 0, y: 0`), back to front, and an `object.group` step when `group` is set. Run them with `batch {commands}` or `figcraft-cli run`.

## Setting perspective

Decide before posing, in this order:

1. An explicit choice wins: perspective, a positive distance; orthographic / isometric / "no perspective", `-1`.
2. Language about physical space, real depth, going into or popping out of the screen: add perspective without asking.
3. A single element turned only about X or Y: add perspective (orthographic only squashes it, and the tilt direction is unreadable).
4. Other new 3D requests: ask once; until answered, use no perspective. "Make it 3D" or "make a cube" alone does not mean perspective. Keep an existing scene's projection when editing it.

Distance: start at about 80 % of the longest scene dimension or more; larger is subtler. Small distances blow geometry toward the camera (the script refuses a face that reaches it).

## Interpreting the ask

- "Tilt it back" (top edge recedes) = **positive** `rotateX`; "tilt forward / toward me" = negative `rotateX`.
- "Turn it to the side", "swivel" = `rotateY`. Positive `rotateY` turns the right edge away.
- "Parallax", "layered depth" = several faces at different `translateZ` in one scene, with perspective.
- Hinged motion ("open like a door", "like a book") = rotate about an edge: pose the face with `translateX(-w/2) rotateY(a) translateX(w/2)` to hinge on its left edge (`translateX(w/2) rotateY(a) translateX(-w/2)` for the right edge; `translateY` with `rotateX` for top and bottom).
- Isometric = `perspective: -1`, `camera: "rotateX(-35.264) rotateY(45)"`.

## Recipes (tested on 0.18.1)

**Tilted card** (one face): `{"perspective": 500, "faces": [{"w": 200, "h": 280, "transform": "rotateY(35)", "fill": "#4FA3E0"}]}`.

**Cube** (six faces; the script drops the hidden three):

```json
[{"name": "Front",  "w": 160, "h": 160, "transform": "translateZ(80)"},
 {"name": "Back",   "w": 160, "h": 160, "transform": "rotateY(180) translateZ(80)"},
 {"name": "Right",  "w": 160, "h": 160, "transform": "rotateY(90) translateZ(80)"},
 {"name": "Left",   "w": 160, "h": 160, "transform": "rotateY(-90) translateZ(80)"},
 {"name": "Top",    "w": 160, "h": 160, "transform": "rotateX(90) translateZ(80)"},
 {"name": "Bottom", "w": 160, "h": 160, "transform": "rotateX(-90) translateZ(80)"}]
```

With `camera: "rotateX(-25) rotateY(35)"` and `perspective: 600` for a perspective cube, or the isometric camera above with `perspective: -1`. Shade the faces: top lightest, the side facing the light mid, the other side darkest.

**Fan or stack of cards:** one face per card with `rotateY(25 * i) translateZ(10 * i)` and a shared perspective.

**Ring carousel:** card `i` of `n` gets `rotateY(360 * i / n) translateZ(r)`; `camera` tilts the ring; back faces drop out unless `backface: true`.

**Card flip (two-sided):** front face `rotateY(a)`, back face `rotateY(a + 180)`, both `backface: false`: whichever faces the viewer is drawn.

**Skew or isometric on an existing vector:** `vector.edit.begin {id}`, `vector.edit.selectAll`, `vector.edit.transform {matrix: [a, b, c, d, e, f]}`, `vector.edit.end`. The matrix acts in page space about page (0, 0), so put the translation back in `e, f` (for a point `p`, add `p - M p`). A rectangle turns into a vector.

## Motion

A 3D-looking animation is a chain of states: run the script for each pose, put each projection in its own state frame with the **same face names**, and join the states with smart animate (`figcraft-use-motion`). Smart animate between vector shapes moves their bounds, not their corner points, so check the in-between frames in the app; for a convincing turn use several close poses with short `afterDelay` steps. A card flip is the classic: scale the card's width to near 0, swap front for back, scale back up.

## Workflow

1. Static changes first; create or delete nodes only as asked.
2. Decide the projection (Setting perspective).
3. Write the scene JSON, run the script, run the steps (`batch`).
4. Check: `export {ids: [<group>], format: "webp", path}` and look at it. A wrong rotation sign reads fine in JSON and renders backwards: always look.
5. To change the angle, delete the group and run again with the new pose; don't hand-edit points.

## Limits (facts)

- Text, images, gradients and effects on a face are not projected. Put flat colours on faces; place text upright beside the object, or flatten text to outlines first and project the outline points yourself (not in the script).
- No depth sorting between separate script runs: run all faces that overlap in one scene.
- Faces are planar quads only: no curved surfaces, no intersections between faces (the painter's order assumes faces do not cut through each other).
- No live 3D editing; every new view is a new projection.
