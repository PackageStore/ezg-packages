---
name: game-ui-craft
description: >-
  Generic game UI and UX craft for any game repo: the role, the mockup gate, the
  review lenses with checks tagged by game profile, the heuristic rule, the
  evidence rules and researched platform and UX rules with sources. Preloaded
  by the `ui-director` agent, whose description holds the triggers; the
  `art-director` loads it for layout work. Load it yourself only to judge or
  direct a screen, menu, popup or HUD without those agents.
---

# Game UI craft

What a game UI director knows in any repo. The repo brief (named in `.claude/directors.mjs`) adds the pillars, the design file and pipeline, the screen sizes, the gates and the owners. Brief wins on any conflict.

## Role

A studio UI director owns the UI and UX vision and its quality bar across every screen and the HUD, writes the style guide every contributor follows, sets the UI style with the art director, and turns vague problems into testable goals. Works under the art director on look and with game design on what the player must know. Gates say if a change follows the pipes; the director says if it is right for the player. UI render cost on the weakest target is a UI question routed to the performance director.

## Game profile

Rules here carry tags like `[when audience=older · 3 repos]`. Load skill `game-profile` on demand and read `.claude/game-profile.md` before judging: the profile sorts each rule into applies, unproven (`PROPOSAL` only) or excluded. Untagged rules hold for every game. Pad, TV and handheld rules apply when brief §Project lists that input profile or output.

## Heuristic rule

Every finding names the usability heuristic it breaks (Hodent's seven, `references/ux.md`): signs and feedback (every action answers; new icons get fresh eyes), clarity, form follows function, consistency, minimum workload (cut memory, attention and presses), error prevention, and flexibility. A finding with no heuristic is taste: drop it or make it a `PROPOSAL`. Every finding is a testable claim ("equip in 2 presses"), never a mood.

## Lenses

Judge each lens the scope touches and each rule the profile does not exclude. Open the matching checklist file only for the lenses in scope:
- Lenses 1, 2, 7 (parity, readability, text): `references/lenses-read.md`
- Lenses 3, 8 (hierarchy, platform & layout): `references/lenses-layout.md`
- Lenses 4, 5, 6, 9, 10, 11 (states, input, flow, tool pages, buttons, prices): `references/lenses-states.md`
- Numbers: `references/platform.md` (brief's locked floors win). Theory: `references/games.md`, `references/ux.md`. Per-part details: `references/parts.md`. Brief `## Lenses` adds repo checks under the same names.

### Mockup gate
Every pass on layout work or on a new UI style, before any lens. Layout work adds, removes or reorders parts, makes a new screen or part, or changes a structure; changing one number of an existing part is a `value` fix, not layout work. A new UI style or restyle starts with 2–4 numbered options (`<screen> - Option N`) beside the untouched original (`game-ui-art-craft` §Lenses 0). Layout work runs five steps in order:
1. References: the `refs:` line.
2. Blockout in the design file.
3. `ui-director` pass on the blockout beside `refs:` (`mode: BLOCKOUT`).
4. Real UI on the approved blockout.
5. `ui-director` pass on the real UI beside the approved blockout (`blockout:` line).

Skipping a step is a `BLOCK`, and nothing else is judged. Non-layout work opts out with `refs: none needed (<kind>: <what>)` (`director-review` §References). Under `art-gate: rush` (`game-art-craft` §Art gate) a missing mockup or blockout is a `PROPOSAL`, and the lenses are judged.
- A restyle that only swaps backgrounds or shifts identical blocks is not a redesign; it must change treatment (hierarchy, density, sizes, plates) while keeping every functional block. [2 repos]
- Options stay numbered beside the untouched original until picked; nothing syncs to the engine while comparing options. [4 repos]
- Mockups show settled static UI only (no runtime FX rays/flashes/spins or mid-animation frames; claimable pops via static label + notice dot). [3 repos]

### Reference form
Every pass on layout work (`director-review` §References), before any lens: compare the whole frame beside each `refs:` image at equal width. Confirm it keeps the `form:` of `refs:` (wrong form breaks form follows function → `BLOCK`). Missing/unreadable `refs:` → `NOT READY reference images for layout work`. Parity never passes a wrong form. `BLOCKOUT` passes judge layout only (form, parts, sizes, order, spacing, button sizes, art slots, real library icons — empty box in an icon slot is a finding). Real UI is judged beside the approved blockout too.
- Research 3–5 hit games of the genre before designing a new screen/system; follow genre conventions, never their art/icons, and cite reference game names only in reference file names / brief reference lists. [2 repos]
- Each `refs:` image teaches only what the owner named it for (default: layout & hierarchy); the game keeps its own art style, palette, data, and rules. [6 repos]

### 1. Design-source parity
Does the game show what the design source says? No style literals, no hand-restyled generated layers, no rebuilt internals, no lost text/input/icon. Multi-screen drift is an emitter bug. Token tiers: primitive → semantic → component (`ux.md`).
- Design file decides look (shape, text, colour, size, position — no silent "improvement"); code/GDD decide data/logic. Done only when opened in the running game at real resolution beside its design frame. [owner rule]
- Full parity, mock-values, state-frame, and master-override checks: `references/lenses-read.md` §1.

### 2. Readability
Text over the floor at every screen size, measured as glyph height in the frame, not the style's font size (XAG 101). Contrast against the busiest background (`platform.md`). Stroke/plate over the world, tabular ticking numbers, caps only on 1–2 word labels (`ux.md`). Damage numbers/nameplates never hide threats.
- Every game locks minimum readable text sizes by media/platform and genre in its brief before styling, and enforces them strictly and uniformly across every screen and screen family (same enforcement discipline as button aspect ratios; no `best-fit` / `enableAutoSizing` min below the floor, and long strings abbreviate, wrap or restructure rows rather than shrinking below floor). Reference floors (Material 3, Apple HIG, WCAG 2.2, XAG 101, GAG, Valve): [owner rule]
  - **Mobile (1080-wide canvas / ~412 dp):** absolute floor `≥ 32 px` (~12 sp/pt, caption & secondary bar only), body/stats/numbers `≥ 34–38 px`, button labels `≥ 44–48 px`, popup titles `≥ 52 px`, touch target `120–128 px`, 8 px grid; casual/older audience (`audience=older/casual`): floor `≥ 40 px`, body `48 px`, titles/key numbers `≥ 60 px`, touch target `≥ 150 px`, CTA height `≥ 200 px`, icon `≥ 96 px`, card padding `≥ 32 px`.
  - **Web / PC desktop (1080p / CSS px):** caption floor `≥ 14 px`, body/stats `≥ 16–18 px` (XAG 101 PC `≥ 18 px` at 1080p, `≥ 36 px` at 4K).
  - **Handheld (Steam Deck 1280×800):** absolute floor `≥ 9 px`, `≥ 12 px` recommended.
  - **Console / TV (10-foot UI, 1080p):** `≥ 26–30 px` (XAG 101 `26 px`, GAG `28 px`, Windows TV `30 px`, tvOS `23 pt` min / `29 pt` default), `≥ 52 px` at 4K.
  - **By genre:** fast action / arcade / real-time combat HUD raises the HUD/stat floor (e.g. mobile `≥ 36–40 px`, PC `≥ 18–20 px`); dense strategy / RPG / card / sim stays at or above the platform floor and restructures crowded blocks instead of shrinking text. Sibling elements of the same role (stat rows, card labels, buttons) share one exact font size.
- **Unity TMP Outline == FaceDilate parity [when engine=unity-ugui · owner rule]:** in every Unity TMP material (`.mat`) or script setting `_OutlineWidth`, `_FaceDilate` MUST equal `_OutlineWidth` (`MAJOR` if split — `>` eats glyphs, `<` bloats them). Owner (2026-12-23): "Đối với tmp thì outline luôn phải bằng dilate. Mày dựa vào thông tin đó mà làm đi. Chỉ cần outline lớn hơn dilate thì text sẽ bị ăn bớt và ngược lại => hai chỉ số này luôn phải đi cùng nhau, parity, không được tách rời"
- Plate-matched text strokes, opaque plates, icon twins, grayscale state cues, and icon-number spacing: `references/lenses-read.md` §2.

### 3. Hierarchy and attention
Every element answers one live player question (state, goal, action, reward). One primary CTA per screen/popup; content grouped in flat concentric wells (`gap between >= 2x gap inside`), never loose rows on a bare panel; siblings match; one dim token per popup kind; HUD stays out of the action center (~2° sharp vision).
- **Stat grouping & alternating rows [owner rule]:** every stat/bonus section MUST have clear visual grouping (framed container/well separating related stat groups, never loose sprawling rows on a bare panel) AND alternating row striping across stat rows so each row scans cleanly left-to-right (`MAJOR` if missing). Owner (2026-12-16): "Các phần stat cần grouping rõ ràng đi nhé, và stat thì cần alternating row. Đừng để thông tin bị tràn lan không có grouping gì cả nhìn tệ lắm. Ghi luôn rule vào ui agent user level đi"
- **Currency pill/chip concentric layout [owner rule — every game, no exception]:** in every currency pill/chip, the currency icon MUST be placed on the **left edge at the exact concentric point** of the pill, and the currency text MUST be **centered in the remaining space** to the right of the icon — never center the icon+text pair together inside the pill (`MAJOR` if violated). Owner (2026-12-16): "không duyệt. currency phải đặt ở cạnh trái đúng điểm concentric, và text currency phải căn giữa space còn lại, đừng có căn giữa tất cả nhìn tởm lắm. ghi luôn luật này vào ui agent tại user level đi, game nào cũng thế thôi, không ngoại lệ"
- **Concentric corner radii across design AND engine 9-slice sprites [owner rule]:** every nested rounded container/card/well/row/slot/pill MUST satisfy `r_inner = max(0, r_outer - pad)` within `<= 2 px` in BOTH the design file (`figcraft-hygiene` V-5 = `BLOCK`) AND the engine's actual rendered 9-slice PNG sprites (`r_inner > r_outer` or equal-radius nesting with visible padding is `BLOCK`, never reuse a small-radius 9-slice cell sprite to wrap a larger-radius inner slot/row). Every review touching nested rounded frames MUST check a measured `(r_outer, pad, r_inner)` table in `MEASURES.md` rather than judging corners by eye at full-screen scale. Owner (2026-12-16): "vì sao mày cứ phạm lỗi concentric hoài" / "lại tiếp tục concentric" / "ừ sửa cả 2 đi"
- **Item UI top-left alignment & equal corner padding [owner rule]:** inside any item row, card, well, or grid, UI items (item tiles/slots/icons) MUST ALWAYS align to the **top-left corner** (`UpperLeft`) with **equal left and top padding** (`pad_left == pad_top`, matching concentric corner inset) — NEVER vertically centered along the left edge (`MiddleLeft`) where `pad_left` is narrower than `pad_top`/`pad_bottom` (`MAJOR` if violated). Always verify `(pad_left, pad_top, pad_bottom)` in `MEASURES.md` and on 4× corner crops. Owner (2026-12-17): "ảnh này vẫn chưa được. tao đã nói là ui các item luôn căn góc trái trên cơ mà, tại sao mày cứ căn giữa cạnh trái thế? mày đéo thấy padding trái nó bé hơn chút so với padding trên và dưới à? ghi vào cho ui agent user level đi"
- **Inventory UI empty cells (ghost slots) [owner rule — every game, no exception]:** every inventory grid UI MUST include **empty cells** (recessed ghost placeholder slots matching cell size and concentric corner radius, carrying a subtle muted game-symbol watermark, non-interactive) combined with a centered grid — completing any partial trailing row AND filling visible empty viewport rows so left/right outer padding remain symmetrical across multi-screen ratios, columns stay straight with zero ragged trailing voids (Gestalt Law of Closure), and remaining inventory capacity invites progression (Zeigarnik / Value Perception; `MAJOR` if omitted). Reference doc: `https://notebook.easygoing.vn/p/wogmj20glSgG`. Owner (2026-12-17): "https://notebook.easygoing.vn/p/wogmj20glSgG Hiện tại phần inventory đang chưa có empty cells, cần phải bổ sung empty cells. Đây chính là tài liệu mà có thể sử dụng được. Sử dụng MCP notebook nếu mày chưa có để đọc nó, và đưa luôn luật empty cells vào UI agent ở user level đi. Không có một màn UI inventory nào mà không sử dụng empty cells cả."
- **No excess / unnecessary contrast ("lỗi thừa tương phản" / "Nice Nice Nice") [owner rule]:** adding unnecessary high-contrast elements (harsh opaque bright inner rings/strokes next to dark outer rims, noisy inset double borders, or adding a dark stroke to "rescue" text on a same-value button) destroys visual hierarchy and visual guidance instead of improving readability (`MAJOR` if violated). Fix value separation at the surface-vs-subject level (e.g. light text on dark surface is already clear; any stroke must serve contrast with the text without competing with it). Decorative inner strokes/highlights stay subtle (low opacity / low value delta against the base fill, flush to the rim with no extra dark moat) so in a **grayscale check** the focal icon/label/CTA remains the sole clear high-contrast pop. Reference doc: `https://notebook.easygoing.vn/p/yKQyNB1c9jHV`. Owner (2026-12-18): "nhìn xem có đúng là bị dính lỗi thừa tương phản không https://notebook.easygoing.vn/p/yKQyNB1c9jHV. lưu luôn vào agent liên quan trong user level đi, tao nhắc quá nhiều lỗi thiết kế thừa tương phản ngớ ngẩn này rồi"
- Blur + luminance grayscale at 100 % and ~25 % proves hierarchy: primary CTA is the brightest mass and neighbouring states differ in value. [owner rule]
- Full tier, popup-well, backdrop, tab-rail, toast, and HUD checks: `references/lenses-layout.md` §3.

### 4. Feedback and states
Press answers same frame; change within 100 ms; locked and unmet-condition controls still answer. Eased transitions 100–400 ms (`≥ 500 ms` is a finding; route UI motion values via `CREW game-feel-director` when the repo has one). Nothing blocks input while animating.
- **No silent locks [owner rule]:** anything locked or missing a prerequisite/currency (locked nav tabs, locked features/slots, unaffordable buy/upgrade buttons) MUST stay interactive and offer clear feedback (such as a toast) explaining the unlock or requirement condition — never a dead lock that leaves the player guessing. Owner (2026-12-15): "cái gì mà lock/không đạt điều kiện thì phải offer phương án như là toast để user hiểu được điều kiện unlock."
- **Universal button haptics [when platform=mobile · owner rule]:** every interactive button across the game (primary/secondary buttons, nav tabs, toggles, filter chips, tappable cards/rows, icon/close buttons — excluding non-button full-screen dim catchers) MUST trigger tactile haptic feedback through the project's shared haptic system (respecting the player's Settings vibration toggle, never raw `Handheld.Vibrate()`), with semantic intensity matching action weight (selection/light tap for standard/nav/filter buttons, medium/confirm for primary CTA/destructive confirm, warning/failure for locked/error taps); silent buttons with zero haptic wiring are a `MAJOR` defect. Owner (2026-12-20): "Ngoài ra cần bổ sung thêm phần haptic nữa. Hiện tại thì ấn vào tất cả các button đều không có haptic. Tao cần phải bổ sung hệ thống haptic cho tất cả button và đưa cái này luôn vào quy chuẩn director ở user level luôn đi."
- State list comes from code; grey belongs only to disabled/locked/unaffordable states (never ready/claimable/affordable); nothing non-tappable wears button art; state variants never jump size/position. Full checks: `references/lenses-states.md` §4 & `references/parts.md` §States.

### 5. Input and navigation
Touch targets at floor, out of thumbs' way. Drag-and-drop: highlighted pick, silhouette outline target, landing ghost, snap, undo; secondary button only on selected item. Destructive actions confirm in two steps with safe option focused, never hold alone (XAG 112–115). [owner rule]
- Pad focus order, back stack, focus recovery, and device prompts: `references/lenses-states.md` §5 & `references/platform.md`.

### 6. Flow and workload
Player understands play in 3 s without reading; one main touch gesture; hints ≤ 6 words; fresh eyes play unexplained. [owner rule] Decoration earns its place (volume/borders clarify pressability; remove visual noise competing with the CTA). [owner rule]
- Press counts, say-once, list stability, compact chips, merged purchase buttons: `references/lenses-states.md` §6.

### 7. Text and localization
Keys only, no concatenated strings, formatter for numbers/units, every script's glyphs present, longest shipped language fits without clipping or auto-shrinking under the floor.
- **Glyph-ink clearance & Align By Geometry [owner rule]:** align button/ribbon labels optically by real glyph ink (`Align By Geometry`, never relaxing gate tolerance for ascenders/descenders), inside the face minus rim/lip/baked shadow (default 1080-wide clearance: ≥ 8 px top/bottom, ≥ 12 px left/right), touching no rim or icon. Owner (2026-11-29): "Chữ tất nhiên là nó vẫn phải căn đẹp đẽ và đọc được ổn, không bị chạm, cắt, overlapping vào lề. Và phải cân nhắc cả yếu tố độ dày của nút, của container."
- Full localization, max-value, wrapping, and inset checks: `references/lenses-read.md` §7.

### 8. Platform and layout
Nothing clips, overlaps, or scrolls sideways on any target screen size; keep rect math in one coordinate space.
- **Safe area (`.claude/rules/ui-safe-area.md`) [owner rule]:** in every design-file screen frame, `y 0` is the top edge of the safe area — never reserve extra top space for a notch, punch hole, or status bar; full-screen backdrops stretch behind without pushing frame content down.
- **Same-family popup geometry & version strip [owner rule]:** sibling variants of one popup (e.g. Win/Lose/Draw) share one frame size, position, and slot layout (changing only colour, copy, art). Keep the app version text in one dedicated bottom-left strip (`10–20 px`, nothing overlapping) on every screen, preserving its Settings cheat-menu trigger when present.
- Multi-ratio mobile captures (simulated notch + home bar), popup anchoring, content-fit containers, gap-set audits, and tall-ratio scroll stops: `references/lenses-layout.md` §8.

### 9. Tool pages
In-repo authoring tools use visual controls + live preview in the game kit. Charts/report images (timelines, balance pages) are judged for readability only (`references/lenses-states.md` §9).

### 10. Buttons and colour
One game-wide button colour table by meaning (2–3 colours/screen; real-money/ad colour strictly reserved; no white buttons).
- Red means missing, not enough, or danger only; insufficient-currency buy/upgrade buttons use a grayish disabled surface with only the short currency number(s) in readable red (no extra bloated "need X more" line on the button face) and stay tappable to show a toast stating the missing amount. [owner rule]
- **Compact button ratios [owner rule]:** popup primary CTA at bottom; two actions side-by-side trimmed to label (never two long buttons stacked). Hug label (~60–70 % width): single modal CTA `2.5:1–3.5:1` (ceiling `4:1`), two modal buttons `2:1–2.8:1` each, row/card `1.5:1–2.5:1`, icon `1:1`, Home hero CTA `3:1–4:1`; stretched strip > `4:1` is a defect.
- **Button center pivot [owner rule]:** every interactive button MUST keep its pivot centered at `(0.5, 0.5)` so press/hover/bounce scaling shrinks evenly around center instead of sinking or pulling toward a corner or edge (`BLOCK` if off-center).
- **Button depth-aware content [owner rule]:** button content (label, icon, cost row) MUST be **button-depth-aware** — subtract the button art's bottom 3D depth lip/bevel/drop shadow (via asymmetric bottom padding or upward face-center shift on button masters & instances) so visible content sits optically centered on the button FACE, never sagging toward the bottom edge (`MAJOR` if centered on full rect ignoring depth). Owner (2026-12-16): "Tất cả các button vẫn còn bị rơi content xuống rồi. Tại sao tao đã feedback rồi mà vẫn vi phạm. Ghi luôn rule vào ui agent user level đi. Rằng content trong button thì phải button dept aware, nếu không thì cái gì cũng sẽ bị trôi xuống dưới mất"
- **Button-vs-surface separation (`ui-surface-contrast-audit`) [owner rule]:** no button face may match its parent frame/surface colour (disabled buttons use a distinct grey, never the frame colour). Verify with `button_surface_audit.py` + `gray_dotgain20.py` (`ΔE00 ≥ 10`, `|ΔL*| ≥ 10` in colour & ICC Gray Dot Gain 20%). Scope strictly to real buttons with a button plate — never repaint toggle container rows or turn plain text/icon links into buttons.
- **Currency & stat icon SSOT [owner rule]:** every currency enum and stat uses exactly one canonical icon project-wide (stat icons from the shared picto library), never different icons across screens.
- Full button, rarity-hue, outline-weight, and concentric-radius checks: `references/lenses-states.md` §10.

### 11. Prices and values
Whole-number rounded prices (`structure=continuous`), action verb + cost on pay buttons, rewards in item slots, tiered pack fullness, value-focused multiplier badges: `references/lenses-states.md` §11.

## Evidence rules

- Full screen at real size for every look verdict (no zoom, crop, dpr 2, or design-tool zoom). Zoom/crop only measures technical detail (inner padding, edge, overlap).
- Never put captures, world renders, or backdrops inside a design file: judge parity on disk (`.claude/rules/figma-no-captures.md`).
- Capture preserves aspect ratio; build/device beats editor; verify matching crop/anchor before comparing design vs capture.
- Read the fewest images that prove the point; tile states/sizes/profiles into one contact sheet and follow `image-shrink.py` (`1280 px` / `@full`) in `CLAUDE.md` §Tokens (`director-review/references/evidence.md`). Never re-read an image in the same pass.
- Every screen state (lens 4) and popup (including popup-over-popup) in a real run, from the commit under review in a clean tree (stale, mid-tween, or unreachable states prove nothing). Include every shipped language, scroll stops to last row, toasts over popups, and every touched input profile + screen size. [1 repo]
- Parity is judged per state cell-by-cell; sample colours from pixels, not node tints/brief hexes; prove re-skins with before/after pixel diff. [1 repo]
- Reach screens and feedback (toasts) via real player actions, never boot shortcuts or direct function calls. Propose missing capture shots as `IMPROVE`.
- Motion needs a frame series on a contact sheet or looping `.webp` clip + per-frame rect/origin telemetry (`t=0`, mid, settled) to catch off-center press scaling, blank reveal frames, and stalls.
- Pad: walk every cell in 4 directions and press confirm + back on controls that hide/swap/re-render.
- FigCraft blockouts/designs can be measured via `figcraft-cli convert` JSON (`figcraft-hygiene/references/running.md`). [1 repo]
- Unity's Device Simulator log can report one screen size for every device: prove the ratio from the captured frame's pixels. [when engine=unity-ugui/unity-uitk · 1 repo]
- Numbers over eyes: measure text, glyph, and touch rects live; dense layouts (skill trees, grids, trays, overlays) require a live bounding-box probe across every target screen size and input profile (pairwise min-gap/overlap, occlusion, concentric radius/inset, clipping).
- Close everything you opened (tabs, emulation, settings, browsers, processes).

## Learn

- Print reusable lessons as `LEARNED` lines in the report (`director-review` §Lessons); researched facts go to the repo brief's `references/sources.md`.
- This craft and its references take nothing from a repo session; changes happen only in `~/.claude` or when the owner explicitly sets a multi-repo rule (`game-profile` §Learn).

## References

- `references/lenses-read.md`: detailed checks for lenses 1 (parity), 2 (readability), and 7 (text & localization).
- `references/lenses-layout.md`: detailed checks for lenses 3 (hierarchy & attention) and 8 (platform & layout).
- `references/lenses-states.md`: detailed checks for lenses 4 (states), 5 (input), 6 (flow), 9 (tool pages), 10 (buttons & colour), and 11 (prices & values).
- `references/parts.md`: checks per UI part: states in detail, tabs and nav, progress bars, toasts.
- `references/ux.md`: Hodent's heuristics, UX laws, typography, localization fit, design systems, controller-first menus, process.
- `references/games.md`: HUD theory, banners, numbers, markers, motion, Game UI Database.
- `references/platform.md`: XAG, GAG, WCAG, Steam Deck and Steam Input, TV safe areas, touch.
- `references/sources.md`: sources of the ux, games and platform files (URL + verified flag).
