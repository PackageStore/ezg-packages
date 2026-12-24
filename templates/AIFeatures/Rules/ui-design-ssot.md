---
description: UI Design SSOT: design file (FigCraft/Figma) owns visuals; code only wires refs and behavior.
---

# UI Design SSOT — code only wires, design file owns visuals

Applies to every UI build, import, skin pass, and post-pass in repos backed by a design file (FigCraft / Figma).

Flow is strictly one-way: **edit design file → bridge import/skin → code post-pass wires refs & behavior only**. Editing visual sizes, colors, or layout only in engine code causes silent drift and blank gaps on future imports.

## 4 categories for code-side UI

1. **Behavior (code):** clicks, hit areas, state selection, list cloning, tweens. Every visual state toggled by code must exist as a variant/state in the design file — never repaint or resize imported nodes with hardcoded constants.
2. **Game-only visual nodes (still in design file):** draw the layer on the screen frame (hidden if single-state) and tag it for the skin bridge; code only toggles/moves it. Reserve `unityKeep` strictly for runtime backdrops, procedural overlays, or cheat menus — never to dodge drawing a visual node. If temporarily added in code, mark `// GAME-ONLY: <reason>` and log it in the repo's `UI-CODE-ONLY.md` table in the same commit.
3. **Procedural runtime graphics (vectors/meshes/FX):** read colors and stroke widths from a single token map matching the design file's token names — never scatter raw hex literals.
4. **Bridge workarounds (temporary):** mark `// BRIDGE-XX (<version>): <why>`, log in `UI-CODE-ONLY.md`, and remove once the bridge fixes it.

## Forbidden

- Copying design numbers (colors, heights, gaps, radii, font sizes) into code to overwrite imported layout instead of fixing the design file.
- Adding `Graft*` / `Ensure*` / `Rebuild*` post-pass code that mutates imported geometry/layout on an already-skinned prefab.
- Untracked code-only visual nodes: when touching a screen, check its `UI-CODE-ONLY.md` rows and migrate any fixed items back to the design file.
