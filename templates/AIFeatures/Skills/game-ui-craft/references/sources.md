# Sources

Sources of the outside facts this craft states in `SKILL.md`, `platform.md`, `games.md` and `ux.md`. Research done in a repo session stays in that repo, in the brief's `references/sources.md`. This file takes nothing from a repo session (the `craft-lesson-gate` hook blocks the write) and changes only in a session opened in `~/.claude`. Rule: `director-review` §Lessons.

Each line: fact — source — verified (Y = read on the cited page, N = snippet or blocked page only).

## Platform

### Xbox Accessibility Guidelines

- Console default text ≥ 26 px at 1080p (52 at 4K); PC ≥ 18 px (36 at 4K); mobile 18 px at 100 DPI, linear (36 at 200, 72 at 400 DPI; a 5.5-inch 1080p screen is about 400 DPI). — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/101 — Y
- Text size = rendered body height, ascender top to descender bottom; an edge pixel counts only above 2:1 contrast. — same — Y
- Glyph text meets the text floor and fits the line box. — same — Y
- Full character sets per language. — same — Y
- Blocks over 2 lines: ≤ 80 chars (40 CJK), line spacing ≥ 1.5, paragraph gap ≥ 2× line, letter spacing ≥ 0.12 em, word ≥ 0.16 em, aligned by language. — same — Y
- Contrast 4.5:1 text and key visuals, 3:1 large (52 px console, 36 px PC at 1080p). — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/102 — Y
- Inactive or locked text 3:1; input text 4.5:1. — same — Y
- Non-solid background: measure the lowest-contrast area. No text baked into images but logos. — same — Y
- A grayed control gets a lock icon or text. — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/103 — Y
- Critical audio has a visual cue with direction; haptics never the only channel. — same — Y
- UI works with single digital presses; sliders on the D-pad with no held button. — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/107 — Y
- Avoid long holds and chords or give an alternative. — same — Y
- Pointer activation on release, moving off cancels; essential exceptions such as shooting. — same — Y
- Touch targets: phone 15 mm (59 / 118 / 236 px at 100 / 200 / 400 DPI), tablet 24 mm. — same — Y
- Keyboard alone can start, play and quit. — same — Y
- Linear menus wrap last to first; free grids need not. — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/112 — Y
- Same mapping everywhere (A select, B back, LB/RB tabs, LT/RT pages); prompts in the same place; B backs from any submenu. — same — Y
- Focus order follows the layout and updates on scale or resolution change. — same — Y
- Same icon or label for the same function everywhere; one locked look; settings preview their effect. — https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/114 — Y

### Game Accessibility Guidelines

- Readable default font size; cites Amazon's 10-foot minimum of 28 px at 1080p as a floor. — https://gameaccessibilityguidelines.com/use-an-easily-readable-default-font-size/ — Y
- Text vs background ≥ 4.5:1 via a plate or a strong outline or shadow. — https://gameaccessibilityguidelines.com/provide-high-contrast-between-text-and-background/ — Y
- Touch elements large and spaced: 2.4 cm ideal, 0.96 cm phone minimum. — https://gameaccessibilityguidelines.com/ensure-interactive-elements-virtual-controls-are-large-and-well-spaced-particularly-on-small-or-touch-screens/ — Y
- Avoid holds or offer hold, toggle or auto. — https://gameaccessibilityguidelines.com/avoid-provide-alternatives-to-requiring-buttons-to-be-held-down/ — Y
- Every key action possible with digital inputs. — https://gameaccessibilityguidelines.com/ensure-that-all-key-actions-can-be-carried-out-by-digital-controls-pad-keys-presses-with-more-complex-input-eg-analogue-speech-gesture-not-required-and-included-only-as-supplementary-al/ — Y

### WCAG 2.2

- 1.4.3: 4.5:1, large 3:1 (18 pt ≈ 24 px, 14 pt bold ≈ 18.7 px); inactive UI exempt. — https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html — Y
- 1.4.11: 3:1 for component boundaries and states, focus indicator included. — https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html — Y
- 2.5.8: targets ≥ 24×24 CSS px or spaced. — https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html — Y
- 2.5.5: targets ≥ 44×44 CSS px. — https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html — Y
- 2.4.7: focus visible. — https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html — Y
- 2.4.11: focus not fully hidden by author content. — https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html — Y
- 2.4.13: focus indicator ≥ 2 px perimeter, 3:1 change between the focused and unfocused state of the same pixels (not against neighbours). — https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html — Y

### Steam Deck and Steam Input

- Default controller config reaches all content; no keyboard or mouse glyphs on Deck; on-screen keyboard API or own pad text entry; 1280×800 preferred, 1280×720 allowed. — https://partner.steamgames.com/doc/steamdeck/compat?l=romanian (served in English) — Y
- Smallest character never below 9 px at 1280×800, 12 px recommended, readable at ~30 cm. — same — Y
- Public criteria: full controller support, right controller icons, pad-usable launcher, legible text. — https://www.steamdeck.com/en/verified — Y
- GetGlyphForActionOrigin returns the real device's glyph; pads often report as Xbox, use GetInputTypeForHandle or a glyph style pick; pad and mouse can both work. — https://partner.steamgames.com/doc/features/steam_controller/getting_started_for_devs?l=romanian — Y

### TV, safe areas, consoles

- Xbox 1080p title safe 1720×1000 (the page also says 96 px sides, which gives 1728 wide; 40 px top/bottom), action safe 1792×1016; 4K action 95 %, title 90 %. — https://devdocs.xbox.com/build/core-features/graphics/overviews/screen-areas — Y
- TV: essential UI out of the outer 5 %; ~10 ft away, phone-like density; ≤ 6 clicks across the screen; controls ≥ 32 epx (64 px at 1080p); text ≥ 15 epx (30 px), minor ≥ 12 epx; no tooltips; strong color differences. — https://learn.microsoft.com/en-us/windows/apps/design/devices/designing-for-tv — Y
- Broadcast safe action 90 %, safe title 80 %. — https://help.autodesk.com/cloudhelp/2017/ENU/Maya/files/GUID-13D613FF-994F-480A-AF0E-DFE06418A351.htm — Y
- PlayStation and Nintendo safe-area and TRC numbers not public. — search only — N
- tvOS text 29 pt default, 23 pt min; controls 66×66 pt default, 56×56 min. — https://developer.apple.com/tutorials/data/design/human-interface-guidelines/designing-for-games.json — Y

### Touch

- Apple control sizes: iOS 44 / 28 pt, macOS 28 / 20, tvOS 66 / 56; ~12 pt padding bezeled, ~24 pt unbezeled. — https://developer.apple.com/tutorials/data/design/human-interface-guidelines/accessibility.json — Y
- Apple games: frequent controls ≥ 44 pt, menus ≥ 28 pt; off Home indicator and island; move left, camera right; stick where the thumb lands, fades at rest; visible press state; action icons, not pad letters. — https://developer.apple.com/tutorials/data/design/human-interface-guidelines/game-controls.json — Y
- Apple games: iOS text ≥ 11 pt (17 default), macOS ≥ 10 pt; support 16:10, 19.5:9, 4:3. — https://developer.apple.com/tutorials/data/design/human-interface-guidelines/designing-for-games.json — Y
- Android targets ≥ 48×48 dp, 8 dp apart. — https://support.google.com/accessibility/android/answer/7101858 — Y
- Android contrast 4.5:1 under 18 sp, 3:1 otherwise. — https://developer.android.com/guide/topics/ui/accessibility/apps — Y
- Landscape thumb reach study (DOI 10.1177/0018720812470689) seen in search only. — search only — N

### Gamepad focus

- One focus visual always on screen, always something focusable; initial focus on the likely first action (the element the user acts on first, top-left); the focus visual shows by default on gamepad, not on keyboard; B backs; modals dim the rest; avoid focus traps; actions above long lists. — https://learn.microsoft.com/en-us/windows/apps/design/input/gamepad-and-remote-interactions — Y
- A activates, B cancels, Menu pauses, Home reserved; use the pad's own labels; match glyphs to the pad in use. — https://developer.apple.com/tutorials/data/design/human-interface-guidelines/game-controls.json — Y

## Games

### HUD theory

- "Beyond the HUD", Fagerholt and Lorentzon, Chalmers 2009 with EA DICE: know the design space, know the game, player agency, strengthen the player-avatar link. — https://odr.chalmers.se/handle/20.500.12380/111921 — Y
- Kenny et al. 2005 FPS eye gaze: only 2° of 140° of vision has high detail. — https://mural.maynoothuniversity.ie/id/eprint/282/ — Y
- Players look at screen center most of the time (citing that study). — https://core.ac.uk/works/57280098 — N
- Peripheral vision reacts to motion, contrast change, sudden appearance, not detail. — https://www.uxmatters.com/mt/archives/2026/03/designing-with-peripheral-vision-in-mind.php — Y
- GAG basic: readable font size, simple text, contrast, big spaced controls, UI usable with the gameplay input. — https://gameaccessibilityguidelines.com/basic/ — Y
- XAG 101 and 102 deep dives (same numbers as §Platform), backplates, covers reticles, damage indicators, health, minimap, quest markers. — https://devdocs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-102-contrast.md — Y

### Numbers, banners, markers

- Hit markers called an FPS crutch. — https://www.pcgamer.com/games/fps/hit-markers-are-an-fps-crutch/ — N
- Material snackbar one at a time, 4–10 s. — https://material.io/components/snackbars — N
- Radar in the Corner: players watch the minimap instead of the world (book blurb). — https://www.schweitzer-online.de/ebook/Walton/Radar-Corner/9783565314171/A76560855/ — N
- PlayMaker offscreen indicator: clamp area is a chosen panel, rect or oval; can hide while the target is in view (search snippet, page 403). — https://docs.hutonggames.com/guides/ui-widgets/target-managers/offscreen-indicator/ — N

### Motion

- NN/g: ~100 ms simple feedback, 200–300 ms big changes, most 100–400 ms, ~500 ms tires, entrances longer than exits, ease-out, frequent = subtler. — https://www.nngroup.com/articles/animation-duration/ — Y
- NN/g: 0.1 s instant, 1 s flow, 10 s attention lost. — https://www.nngroup.com/articles/response-times-3-important-limits/ — Y
- Carbon: 70 / 110 / 150 / 240 / 400 / 700 ms steps, standard, entrance, exit curves. — https://carbondesignsystem.com/elements/motion/overview/ — Y
- Hargreaves: transitions never affect update or input; serial fades cost repeat players. — https://www.shawnhargreaves.com/blog/transitions-concluded-there-is-no-spoon.html — Y

### Game UI Database

- Edd Coates (Double Eleven UI artist); 2021: 340+ games, 12,000+ shots, for research and mock-up reference; check rights. — https://digitalproduction.com/2021/02/22/spielemenue-bibliothek-gaming/ — Y
- v2.0 Aug 2024: 55,000+ shots and videos, 1,000+ games, filters by screen type, controls, HUD element, color. — https://80.lv/articles/game-ui-database-2-0-has-been-released — Y
- Searchable health bars, maps, objective markers; submissions; ~3 years of work. — https://aftermath.site/game-ui-database — Y
- Free resource for UI/UX designers. — https://www.gameuidatabase.com/about.php — N

## UX

### Heuristics

- Hodent engage-ability: motivation, emotion, game flow. — https://celiahodent.com/gamers-brain-part-3-ux-engagement-immersion-retention-gdc17-talk/ — Y
- Hodent Epic deck: clarity, consistency, workload as presses, be generous on errors, paper prototype and test, feedback through a UX lens not opinion. — https://celiahodent.com/ux-practices-epic-games/ — Y
- Nielsen's 10 heuristics. — https://www.nngroup.com/articles/ten-usability-heuristics/ — Y
- NN/g modes: mode = same input, different results; mode slips from unclear mode state; show the mode with strong, redundant cues; risky actions as separate controls. — https://www.nngroup.com/articles/modes/ — Y
- Pinelle, Wong, Stach CHI 2008: 10 heuristics from 12 problem categories over 108 games; item names unverified. — https://course.ccs.neu.edu/is4300f15/ssl/pinelle-chi08.pdf — N
- Networked multiplayer heuristics from 382 reviews (2009). — https://www.researchgate.net/publication/220729019_Usability_Heuristics_for_Networked_Multiplayer_Games — N
- HEP 43 heuristics in 4 groups; PLAY 50. — https://www.scitepress.org/PublishedPapers/2020/93813/pdf/index.html — Y
- Big heuristic sets too large for quick reviews. — https://scitepress.org/PublishedPapers/2018/66956/pdf/index.html — N
- Federoff 2002 game heuristics thesis. — https://hci.rwth-aachen.de/materials/conferences/CHI2004/2p1509.pdf — N

### Laws

- Fitts. — https://lawsofux.com/fittss-law/ — Y
- Hick. — https://lawsofux.com/hicks-law/ — Y
- Working memory 4–7 chunks, 20–30 s. — https://lawsofux.com/working-memory/ — Y
- Cowan 2010: 3 to 5 meaningful items. — https://pmc.ncbi.nlm.nih.gov/articles/PMC2864034 — Y
- Proximity. — https://lawsofux.com/law-of-proximity/ — Y
- Common region. — https://lawsofux.com/law-of-common-region/ — Y
- Von Restorff. — https://lawsofux.com/von-restorff-effect/ — Y
- Visual hierarchy: ≤ 3 sizes, ≤ 2 large, ≤ 3 contrast levels, blur test. — https://www.nngroup.com/articles/visual-hierarchy-ux-definition/ — Y
- Preattentive under 500 ms; color, form, movement, position. — https://ixdf.org/literature/article/preattentive-visual-properties-and-how-to-use-them-in-information-visualization — Y
- F-pattern. — https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/ — Y
- Pie menus ~15 % faster than linear (Callahan 1988). — https://sites.umiacs.umd.edu/node/16962 — N

### Typography and localization

- tvOS text 29 pt default, 23 min; test legibility per platform; bigger sizes for thin weights. — https://developer.apple.com/design/human-interface-guidelines/typography.md — Y
- Taller x-height, bigger TV type, outline or shadow on HUD text, full character sets. — https://www.monotype.com/fonts/fonts-for-games/ — Y
- Long all-caps reads slower, fine for short headlines. — https://www.myfonts.com/pages/fontscom-learning-fyti-situational-typography-all-caps — Y
- tabular-nums. — https://developer.mozilla.org/docs/Web/CSS/font-variant-numeric — Y
- GAG subtitles ≥ 46 px at 1080p, plate or outline; art direction never over readability. — https://gameaccessibilityguidelines.com/if-any-subtitles-captions-are-used-present-them-in-a-clear-easy-to-read-way/ — Y
- Hamilton: black stroke minimum, shadow alone not enough, ~50 % letterbox. — https://www.gamedeveloper.com/audio/how-to-do-subtitles-well-basics-and-good-practices — Y
- W3C citing IBM text expansion by length. — https://www.w3.org/International/articles/article-text-size — Y
- Alconost expansion by language pair. — https://gameworldobserver.com/2016/06/20/localization_guidelines — Y
- Netflix games i18n requirements. — https://partnerhelp.netflixstudios.com/hc/en-us/articles/4411631891859-Netflix-Games-Internationalization-Requirements — Y
- Korean > 10,000 chars, ~4 MB, unicode-range slicing. — https://developers.googleblog.com/en/google-fonts-launches-korean-support/ — Y

### Process

- Ahmed Salama: UI generalist, stakeholder workshops; talk on pacing HUD information. — https://interfaceingame.com/articles/interview-with-ahmed-salama/ — Y
- 5 users find ~85 % of problems. — https://nngroup.com/articles/why-you-only-need-to-test-with-5-users/ — Y
- Tree tests: success, directness, time, first click; median 62 %, critical > 90 %. — https://nngroup.com/articles/interpreting-tree-test-results/ — Y

### Design systems and menus

- Material 3: filled buttons "have the most visual impact after the FAB", for important final actions (Save, Confirm); outlined = medium emphasis, not the primary action. — https://material-web.dev/components/button — Y
- Figma tokens: three tiers, role names, Dev Mode, REST API, Code Connect. — https://www.figma.com/resource-library/design-tokens/ — Y
- Figma: primitive vs semantic, aliasing, modes, gradients stay styles. — https://help.figma.com/hc/en-us/articles/18490793776023-Update-1-Tokens-variables-and-styles — Y
- Unreal CommonUI: style assets, input routing per layer, console glyphs, cardinal nav. — https://dev.epicgames.com/documentation/en-us/unreal-engine/common-ui-plugin-for-advanced-user-interfaces-in-unreal-engine — Y
- GDC 2024 Mei Cheng, prototyping games in Figma with variables. — https://gdcvault.com/play/1034241/Prototyping-Games-in-Figma-Leveraging — Y
- tvOS five focus states, leave room for focused size; don't move focus unasked unless the item vanishes; focus model over pointer on TV. — https://developer.apple.com/design/human-interface-guidelines/focus-and-selection.md — Y
- XAG 113 focus never disappears, dialog takes and keeps focus, never offscreen. — https://devdocs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling.md — Y
- XAG 114 same function same icon and label, locked = icon + text. — https://devdocs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-114-ui-context.md — Y
- XAG 115 review before commit, confirm purchases and overwrites, warn on unapplied changes, no hold-only destructive confirm. — https://devdocs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-115-error-messages.md — Y
- GAG quick start without menu levels. — https://gameaccessibilityguidelines.com/allow-the-game-to-be-started-without-the-need-to-navigate-through-multiple-levels-of-menus/ — Y
- Apple pad UI mapping and own glyphs. — https://developer.apple.com/design/human-interface-guidelines/game-controls.md — Y
- Radial menus 6–10 options (vendor blog, low authority). — https://300mind.studio/blog/radial-menus-in-game-design/ — Y
