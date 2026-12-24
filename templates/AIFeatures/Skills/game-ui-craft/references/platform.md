# Platform rules

The numbers a UI review checks against. Facts, URLs and verified flags: `sources.md` (§Platform). Each number is a source fact. It never raises a finding against a floor the brief locked: the brief's number wins.

## Text and contrast

- XAG measures text as rendered body height (ascender top to descender bottom), only pixels with > 2:1 contrast count. → Measure glyph px in the frame at each screen size, not the style's font size.
- XAG 101: default text ≥ 26 px at 1080p on console, ≥ 18 px on PC; on mobile 18 px at 100 DPI, linear with DPI (72 px at about 400 DPI, a 5.5-inch 1080p phone).
- XAG 101: glyph text (the letter in a prompt icon) meets the text floor and fits the line box.
- XAG 101: blocks over 2 lines: ≤ 80 chars per line (40 CJK), line spacing ≥ 1.5, aligned by language, not centered or justified. → Item blurbs, tooltips, buff text.
- XAG 101: full character sets for every shipped language. → Fallback fonts cover every shipped language.
- XAG 102: 4.5:1 for text and key visuals, 3:1 for large (36 px PC, 52 px console). Disabled and locked text still 3:1. Measure against the lowest-contrast patch of a busy background. No words baked into images.
- XAG 103: a dimmed control also gets a lock icon or text.
- WCAG 1.4.3: 4.5:1, large (≈ 24 px, ≈ 18.7 px bold) 3:1. Use the stricter of XAG and WCAG.
- WCAG 1.4.11: focus ring, slider track, toggle state ≥ 3:1 against neighbors.
- GAG: text over gameplay gets a plate or a strong outline.

## Input and navigation

- XAG 112 + Windows gamepad guide: one focus visual always on screen, always something to focus, default focus on the likely first action. A = select, B = back from any level, LB/RB = tabs, LT/RT = pages, prompts in one fixed place.
- XAG 112: linear lists wrap last → first; free grids need not wrap. Focus order follows the layout and is re-checked after a UI scale or resolution change.
- Windows gamepad guide: avoid focus traps (a slider eating left/right); put actions above long lists; modals dim the rest.
- WCAG 2.4.7, 2.4.11, 2.4.13: focus visible, never fully hidden by a toast or bar, ring ≥ 2 px with a 3:1 change.
- XAG 107: menus work with single digital presses; sliders move on the D-pad without a held button. Pointer buttons fire on release, moving off cancels (fire button exempt).
- XAG 107, GAG: every long hold has a toggle.
- Steam Input: prompts follow the actual device; pads often report as Xbox, so offer a glyph style pick. Mixed input never locks out the other device.
- Apple game controls: A confirms, B backs, Menu pauses, Home is the system's. Use the connected pad's own labels.

## Steam Deck

- Valve: the default controller config reaches all content, no keyboard or mouse glyphs while on pad, text entry opens the on-screen keyboard or an in-game pad keyboard, 1280×800 preferred.
- Valve: smallest character never under 9 px at 1280×800, 12 px recommended, readable at about 30 cm. → A 1080p UI scaled by height to 800 shrinks every glyph by 0.74; measure in the Deck frame.
- Valve: launcher and splash usable by pad. → Desktop wrapper windows too.

## TV and safe areas

- Xbox 1080p: title safe 1720×1000 (40 px top and bottom; the source also says 96 px sides, which gives 1728 wide), action safe 1792×1016. Important HUD inside title safe.
- Windows TV guide: keep essential UI out of the outer 5 %; controls ≥ 64 px tall and body text ≥ 30 px at 1080p; no hover-only info; strong state color differences.
- tvOS: text 29 pt default, 23 pt min; controls 66 pt default, 56 pt min. TV needs roughly 1.5–2× PC sizes.
- PlayStation and Nintendo safe-area rules are not public; use the Xbox numbers.

## Touch

- Apple: iOS targets 44×44 pt default, 28×28 pt min; frequent game controls ≥ 44 pt, menus ≥ 28 pt; text ≥ 11 pt.
- Android: targets ≥ 48×48 dp, 8 dp apart. WCAG 2.5.8: ≥ 24×24 CSS px or spaced; 2.5.5: 44×44.
- XAG 107: phone targets 15 mm, tablet 24 mm. GAG: 0.96 cm phone minimum, 2.4 cm ideal.
- Apple games: move left, aim right; stick appears where the thumb lands, fades at rest; buttons near the thumb but off the stick zones; menu top; off the Home bar and island; press state shows around the thumb; action icons, never pad letters.
- Apple games: lay out for 16:10, 19.5:9 and 4:3. → Shoot a phone and a tablet frame, not just 16:9.
