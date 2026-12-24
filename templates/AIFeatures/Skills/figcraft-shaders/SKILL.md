---
name: figcraft-shaders
description: "Shader-like looks in FigCraft, which has no shaders: procedural fills and post effects built from FigCraft's effects (glass, noise, texture, blurs, shadows), gradients (linear, radial, angular, diamond), pattern fills, blend modes, image filters, and procedural textures baked to an image and placed as a fill. Use when the user asks for a shader, shader fill, custom effect, procedural texture, noise, grain, glass, glow or generated background in FigCraft or a `.figcraft` file: 'FigCraft shader', 'procedural fill in FigCraft', 'make a glass effect in FigCraft'. FigCraft counterpart of figma-shaders; for Figma `create_shader` / `update_shader` use figma-shaders."
disable-model-invocation: false
---

# figcraft-shaders

**FigCraft has no shaders.** Checked on 0.18.1: no shader tool or command, no WGSL or GLSL, no custom fill or custom effect code, no shader library, no per-layer shader controls, no time or mouse input, no animated procedural fills. Tell the user so plainly, then offer the closest route below. Don't invent a shader API.

Figma's two shader kinds map to two FigCraft routes:

| Figma shader kind | What it did | Closest FigCraft route |
| --- | --- | --- |
| `fill` (generates pixels) | gradients, patterns, noise, textures, procedural backgrounds | **Native paints** (gradients, pattern fill, stacked fills with blend modes), or a **baked texture**: generate the image with code, place it as an image fill |
| `effect` (transforms what is under the layer) | blur, distortion, glow, colour grading, pixelation, halftone | **Native effects** (`glass`, `noise`, `texture`, `layerBlur`, `backgroundBlur`, `dropShadow`, `innerShadow`), blend modes, **image filters** on image fills; anything else, a **baked** pass: export, process with code, place back (not live) |

A FigCraft **plugin** (skill `figcraft-generative-plugins`) can compute a texture inside FigCraft and place it with `image.place {data}`, with panel controls for its parameters: the nearest thing to a shader with exposed controls. It needs the Rust toolchain to build.

Load `ezg-figcraft-bridge` and `figcraft-use` first. Everything below ran on FigCraft 0.18.1 headless.

## Workflow

1. **Fill or effect?** Decide from the visual intent, as with Figma shaders. Ask only when the intent does not settle it.
2. **Native first.** Most requests ("grainy gradient", "frosted glass card", "soft glow", "dot pattern") are native paints and effects. Build them with the recipes below; they stay live and editable.
3. **Bake only what native cannot do** (domain-warped noise, Voronoi, halftone of a photo, a specific procedural pattern). Bake at 2x the layer's size, place as a fill, keep the generator script beside the design (the owner's repo or the scratchpad), and say that changing it means running the script again.
4. **Check** with `export {ids, format: "webp", path}` and look at it.
5. **Report** what was used (effect values, gradient stops, the bake script path) and what is not live.

## Native recipes

**Gradients:** `set_properties {ids, props: {fills: [{type: "linearGradient" | "radialGradient" | "angularGradient" | "diamondGradient", stops: ["#hex", ...] | [{position, color}], from?, to?}]}}`.

**Stacked fills:** `fill.add {ids, paint | color}` adds a fill on top; `fill.set {ids, index, paint, opacity?, blend?}` sets one with its own blend mode (`multiply` tested; the other names follow the usual design-tool set, so read one back with `get_node` after setting it); `fill.move` reorders. Layer blend: `set_properties {props: {blend}}`.

**Effects:** `effect.add {ids, type}`, then tune with `effect.set {ids, index, effect}`; `effect.remove`, `effect.move`. Read back with `get_node {fields: ["effects"]}`. Defaults FigCraft writes (useful starting values):

| type | fields (default) |
| --- | --- |
| `glass` | `depth` 20, `dispersion` 0.5, `frost` 4, `lightAngle` -45, `lightIntensity` 0.8, `refraction` 0.8, `splay` 0 |
| `noise` | `mode` mono, `density` 0.5, `size` 0.5, `opacity` 0.25, `color`, `secondary`, `blend` normal |
| `texture` | `radius` 4, `size` 0.5, `clipToShape` false |
| `dropShadow` / `innerShadow` | `color` "#RRGGBBAA", `offset` [x, y], `radius`, `spread` |
| `layerBlur` / `backgroundBlur` | `radius` |

Glow: a `dropShadow` with offset [0, 0], a large radius and the glow colour (stack two for a hot core). Frosted glass: `backgroundBlur` plus a semi-transparent white fill, or the `glass` effect.

**Pattern fill:** `fill.pattern {source: <tile layer id>, ids, tile?: grid|horizontalHex|verticalHex, scale?, spacing?: [x, y]}` tiles a layer and updates when the source changes. It replaces the top fill: `fill.add` a background first if one must stay under it.

**Image filters:** an image fill carries `filters` (exposure, contrast and more); set them with `fill.set` on that fill (read the current paint with `get_node {fields: ["fills"]}` first).

## Baked texture (fill)

```python
# python3 bake.py  ->  writes texture.png (here: soft sine interference in the brand coral)
from PIL import Image
import math
W = H = 512
im = Image.new("RGB", (W, H)); px = im.load()
for y in range(H):
    for x in range(W):
        v = (math.sin(x * 0.04) + math.sin(y * 0.025) + math.sin((x + y) * 0.02)) / 3
        px[x, y] = (int(242 + 13 * v), int(107 + 60 * v), int(91 + 40 * v))
im.save("texture.png")
```

Place it as the layer's fill: `run_command image.place {path: "<abs>/texture.png", target: <layer id>, mode: "fill"}` (`mode`: `fill`, `fit`, `crop`, `tile`). It is added on top of the layer's fills; remove the old ones with `fill.remove` if needed. Without `target`, `image.place` makes a new image layer.

## Baked effect (not live)

`export {ids: [<layer>], format: "png", scale: 2, path}`, process the PNG with code (pixelate, halftone, grade), then `image.place {path, target: <layer>, mode: "fill"}` or a new layer above. Name the layer so it is clear it is baked (`Hero (halftone, baked)`).

## Animation

No time input exists. A look that changes over time is a set of states with different paints or effect values, joined by smart animate (`figcraft-use-motion`). Whether FigCraft interpolates a given paint or effect value cannot be checked headless; have the owner watch it once in `proto.preview` on the attached app.

## Completion

Report the layer ids, the route (native or baked), the exact values (stops, effect fields, blend modes), the bake script path when there is one, and what the user cannot tune live in FigCraft. There is no shader id and no "try it" link: the result is in the `.figcraft` file (`save_file {path}`).
