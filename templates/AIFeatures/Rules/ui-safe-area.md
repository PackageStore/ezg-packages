---
description: UI frames start at safe-area top edge (y = 0); never reserve manual top spacing for notches or status bars.
---

# UI frames: y 0 is the top edge of the safe area

Applies to every screen/page/HUD frame in Figma, FigCraft, or any design tool (`ui-artist`, `ui-director`, `art-director`, main loop).

- `y 0` = safe-area top edge (the engine's SafeArea already clears notch, punch-hole, and status bar). Never reserve extra top spacing for them; start top HUD/header at `y 0` + normal grid margin only.
- Full-screen backgrounds sit on an engine-stretched layer and never push frame content down.
