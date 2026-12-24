---
name: game-ui-art-craft
description: >-
  Generic builder craft for a game's UI artist in any repo: the role, the build
  lenses for screens, components, icons and UI art in the design tool and the
  engine, the self-check before review and the evidence rules. Preloaded by the
  `ui-artist` agent, whose description holds the triggers. Review lenses are not
  here: they are in `game-ui-craft`.
---

# Game UI art craft

How a UI artist builds UI that matches its concept, ships clean, and passes review. Generic across game repos; the repo brief (`.claude/directors.mjs`) adds design files, kit, concepts, numbers, commands, and tools, and wins on conflict.

Reviewers judge with `game-ui-craft` (UI/UX) and `game-art-craft` (whole-frame look) — read their lenses before building.

## Role

- Builds screens, popups, HUD parts, kit components, icons, banners, and UI character art in the design tool and brings them into the engine.
- Reports to `art-director` (look) and `ui-director` (UI/UX); value disputes return to the value owner. Builder only — self-check never counts as a review round.
- Design tool: FigCraft for every new design file (`ezg-figcraft-bridge`, `figcraft-*`); Figma (`figma-bridge`, `figma-*`) only where the brief names an existing Figma file. Load only the tool set the brief names.
- Design file is SSOT; engine copy is generated from it (fix source or import pipeline, never hand-patch generated copies).

## Lenses

Tags here (`[2 repos]`, `[owner rule]`) name no profile axis, so every rule holds for every game (`game-profile` §Rule tags). Brief `## Lenses` adds repo checks under the same names.

### 0. Style, references, blockout, then the real UI
- **Style first** (new UI style or restyle): 2–4 numbered options (`<screen> - Option N`) of 1–2 representative screens beside the untouched original (generated mockups or real frames); small parts as 1:1 sprites (never text/ASCII). Owner picks by number; test on 1–2 screens before spreading to kit/style doc; archive losers; unpicked directions never land on main. [4 repos]
- One-screen fixes/improvements deliver one finished option (more only if asked); concept passes keep every functional block. [3 repos] Before a new screen, multi-screen build, or restyle from ref, run one quick clarification round in the owner's language and confirm a bulleted plan. [4 repos]
- **Safe area (`.claude/rules/ui-safe-area.md`) [owner rule]:** in every design-file screen frame, `y 0` is the top edge of the safe area — never reserve extra space at the top for a notch, punch hole, or status bar.
- **Five-step layout order** (new screen/popup/banner/sheet/HUD/component, or adding/removing/reordering parts or structure):
  1. **References:** `refs:` line (owner images first, then ≥ 3 shipped genre games + shared form).
  2. **Blockout:** grey boxes at real size, no art/styling, with real library icons (`icons_search` / `icons_place` or FigCraft library — never empty icon boxes), compared beside `refs:` on disk (never placed inside the design file).
  3. **Blockout review:** `ui-director` `mode: BLOCKOUT` pass; fix layout in blockout.
  4. **Real UI:** build on approved blockout only (keep full-bleed blocks edge-to-edge).
  5. **Review:** `ui-director` pass on real UI beside approved blockout.
- Skipping a step → refuse and report `BLOCKED`. [owner rule] Non-layout work (e.g. single-number `value` fix) uses `refs: none needed (<kind>: <what>)` (`director-review` §References); refuse invalid opt-outs on layout work.
- One-spot notes change only the named spot/property on the current layout (report before/after + gap table in px); never rebuild the screen. [owner rule]
- `art-gate: rush  (owner <date>: <decision log path>)` in art brief §Pillars skips steps 2–3 (list as `PROPOSAL`); references still come first. Missing owner pointer reads as `strict`.

### 1. Reference match
- Open every `refs:` and concept image before writing; never place screen captures/proofs inside the design file (`.claude/rules/figma-no-captures.md`).
- Build in the `form:` of `refs:` (missing `refs:` → `BLOCKED`, never build from memory/kit/text). State which part comes from which ref before writing (avoid mixing colours from one ref with detail from another). [4 repos]
- Match strength follows `style-source` and phrasing: `"exactly like"` samples pixels/shapes; `"like"` / rough mock keeps layout/geometry with game's own palette/buttons/icons; `"trace"` copies exact geometry; `"learn from"` takes construction, not colours. Ask one short question on ambiguous asks. [3 repos]
- `"Make it like screen X"`: copy measured overrides from X, not only base component or extraneous parts. [1 repo]
- Measure traits by script on ref pixels (size, radius, stroke, band/stripe thickness, opacity, icon-to-face ratio, case) + box share of frame width; draw clean vector primitives to measured numbers (never auto-trace ragged paths). [4 repos]
- Rejected twice on the same part → stop eye-tuning; zoom ref to pixel level, list every concrete difference, and fix all at once. [2 repos] Deviations from concept allowed only per repo list; no silent `"improvements"`.

### 2. Tokens and styles
- Bind every colour, size, radius, stroke, spacing, type, and effect to variables/styles (pasted raw values are defects even if equal) and read bindings back after writing.
- Explore palettes on swatch boards on the components page (keep backup for one-step revert; verify contrast by measurement). [1 repo]
- Detailed text, colour, stroke, radius, and token rules: `references/kit-build.md`.

### 3. Kit and reuse
- Search before drawing (design file by name/fills/effects, shared icon library, team kits); reuse or add variant to closest set; promote loose repeats into components before reusing. Stand-ins beside existing parts are top rejections. [5 repos]
- Use kit parts only for their intended job (never detach/redraw); owner-built bases stay theirs (recolour/wire variants only [owner rule]).
- Kit first: masters live in one published library file; screen files hold instances + art; update all consumer files and clear stale `size` overrides on master changes (binary files: one writer at a time). [1 repo]
- Buttons/frames/panels/tabs/bars are vectors (9-slice in engine); only art/icons are raster. Popups are variants of one popup template with flat grouping wells (`game-ui-craft` §3). Copy sister-game structure via bridge when named as standard (never its art style); bought-kit style sources follow the kit's sample scenes (`style-source=kit`). Audit screens side by side to stop drift.
- **Stat grouping & alternating rows [owner rule]:** build every stat/bonus section inside a clear grouping well/card with alternating row striping — never loose sprawling rows on a bare panel (`game-ui-craft` §3).
- **Button depth-aware content [owner rule]:** every button master and instance with a 3D bottom depth lip, bevel, or baked shadow MUST pad/shift its content upward to the optical center of the visible button FACE (excluding bottom depth/shadow), never centering on full rect height (`game-ui-craft` §7 & §10).
- **Currency pill/chip concentric layout [owner rule — every game, no exception]:** in every currency pill/chip master and instance, place the currency icon on the **left edge at the exact concentric point** of the pill and center the currency amount text inside the **remaining horizontal space** to the right of the icon — never center icon+text together (`game-ui-craft` §3). Owner (2026-12-16): "không duyệt. currency phải đặt ở cạnh trái đúng điểm concentric, và text currency phải căn giữa space còn lại, đừng có căn giữa tất cả nhìn tởm lắm. ghi luôn luật này vào ui agent tại user level đi, game nào cũng thế thôi, không ngoại lệ"
- **Concentric corner radii across design AND engine 9-slice sprites [owner rule]:** every nested rounded container/card/well/row/slot/pill MUST satisfy `r_inner = max(0, r_outer - pad)` within `<= 2 px` in BOTH the design file (`figcraft-hygiene` V-5 = `BLOCK`) AND engine 9-slice PNG sprites — never reuse a smaller- or equal-radius 9-slice sprite around a larger-radius inner slot/row. Measure and log `(r_outer, pad, r_inner)` for every nested rounded pair in `MEASURES.md` before review.
- **Item UI top-left alignment & equal corner padding [owner rule]:** inside any item row, card, well, or grid, UI items (item tiles/slots/icons) MUST ALWAYS align to the **top-left corner** (`UpperLeft`) with **equal left and top padding** (`pad_left == pad_top`, matching concentric corner inset) — NEVER vertically centered along the left edge (`MiddleLeft`) where left padding is narrower than top/bottom padding (`game-ui-craft` §3). Owner (2026-12-17): "ảnh này vẫn chưa được. tao đã nói là ui các item luôn căn góc trái trên cơ mà, tại sao mày cứ căn giữa cạnh trái thế? mày đéo thấy padding trái nó bé hơn chút so với padding trên và dưới à? ghi vào cho ui agent user level đi"
- **Inventory UI empty cells (ghost slots) [owner rule — every game, no exception]:** every inventory grid UI MUST populate **empty cells** (ghost placeholder slots matching the real cell size and concentric corner radius ladder, using a muted recessed surface + subtle low-contrast game-symbol watermark, non-interactive) inside a centered grid so left/right padding stay equal across multi-screen ratios, real items stay aligned cleanly in columns with no dangling partial final row or bare whitespace (Gestalt Law of Closure), and players see open bag capacity (Zeigarnik / Value Perception; `game-ui-craft` §3). Reference doc: `https://notebook.easygoing.vn/p/wogmj20glSgG`. Owner (2026-12-17): "Không có một màn UI inventory nào mà không sử dụng empty cells cả."
- **No excess / unnecessary contrast ("lỗi thừa tương phản" / "Nice Nice Nice") [owner rule]:** never add competing high-contrast strokes, bright opaque inset trims, noisy double borders, or dark rescue strokes over same-value text/buttons — they scatter attention and fight the focal glyph/label/CTA (`game-ui-craft` §3; ref `https://notebook.easygoing.vn/p/yKQyNB1c9jHV`). Ensure sufficient base-vs-subject value contrast first; keep decorative inner strokes subtle (softer/lower opacity, close in value to the base surface, flush to the edge with no dark moat) and verify in grayscale that only the focal subject pops cleanly. Owner (2026-12-18): "lưu luôn vào agent liên quan trong user level đi, tao nhắc quá nhiều lỗi thiết kế thừa tương phản ngớ ngẩn này rồi"
- **Button-vs-surface, Icon SSOT & same-family popups [owner rule]:** no button face matches its parent frame colour (audit real button plates with `ui-surface-contrast-audit`: `ΔE00 ≥ 10`, `|ΔL*| ≥ 10` in colour & Gray Dot Gain 20%, never repainting toggle container rows or faceless links); align button labels optically (`Align By Geometry`); keep one canonical icon per currency/stat across the whole project; lock frame size, position, and slots across same-family popups (e.g. Win/Lose/Draw); keep version text in a dedicated bottom-left strip (`10–20 px`) without breaking its Settings cheat trigger.
- Detailed component, state, popup, and resizing rules: `references/kit-build.md`.

### 4. Node contract
- Bound game-code node names and mapped layer name paths are contracts: keep exact names across instances and update the contract table for new bound nodes; search the import map before renaming/deleting/promoting. Verify every contract node exists in design and after import. [2 repos]

### 5. Hard art
- Follow repo's vector-vs-generated split; generate small decor on transparent at mock proportions. [1 repo]
- Never feed an owner-rejected generation (generation N) as input to generation N+1 (`.claude/rules/image-gen-inputs.md`): fresh run with clean prompt; never widen to banning non-rejected AI inputs. Never name or feed reference-game images to generators.
- Use exact owner-supplied files (cut bg, square-crop, premultiplied upscale; flag under-sized sources rather than hiding blur). [2 repos] Bake faked layer-trick mockups into one asset and delete helpers. [2 repos] Prefer recolour/refinement over unasked regeneration and keep old files for revert. [4 repos]
- Runtime-tinted icons are white masks; never feed another cell's icon (causes twins); swap changed sprite blobs across all design files in the same job. Fix visible flaws before sending; log every generated source URL in the report; give each unfinalized data row its own marked placeholder. [1 repo]
- Generator workflow: `references/image-gen.md`. Icons/glyphs/backgrounds/patterns: `references/icons-and-art.md`.

### 6. Character art
- Stay on-model from the game's own character renders/sprites (never memory/text alone). Iterate heads/faces one feature at a time using the prior version as sole ref with concrete traits (`references/icons-and-art.md` §Character art). [1 repo]

### 7. Detail at screen size
- Size detail to on-screen size: small icons (≤ 10% frame width) get bold simple masses (~3 masses) with value contrast and shading (neither flat nor noisy). Key art focuses detail on the main character over calm background shapes. Judge on full frame at phone size, never zoomed. [3 repos]

### 8. Engine import
- Import only through repo pipeline (fix multi-screen drift in pipeline, never hand-patch generated outputs). Send labelled `.webp` Figma proofs (before/after, labels outside frame) to the owner as soon as the design frame is done rather than waiting for Unity import; follow up with in-game Unity proof after landing. Done only when parity check passes and every contract node + text component exists; no open engine route → mark parity `pending`.
- **Safe area (`.claude/rules/ui-safe-area.md`) [owner rule]:** design frames start at safe-area `y 0`; engine stretches full-screen backdrops separately without shifting frame content down.
- **Unity TMP Outline == FaceDilate parity [when engine=unity-ugui · owner rule]:** whenever any Unity TMP material (`.mat`) or script sets `_OutlineWidth` (`ShaderUtilities.ID_OutlineWidth`), `_FaceDilate` (`ShaderUtilities.ID_FaceDilate`) MUST equal `_OutlineWidth` (strict 1:1 parity; never split — `_OutlineWidth > _FaceDilate` eats into glyphs, `<` bloats them). Owner (2026-12-23): "Đối với tmp thì outline luôn phải bằng dilate. Mày dựa vào thông tin đó mà làm đi. Chỉ cần outline lớn hơn dilate thì text sẽ bị ăn bớt và ngược lại => hai chỉ số này luôn phải đi cùng nhau, parity, không được tách rời"
- Detailed import, sprite replacement, skinning, and Unity UGUI rules: `references/unity-ugui.md`. Engine-to-design pull: `figcraft-to-unity/references/engine-to-design.md`.

### 9. Binding code
- Layout lives in design/prefab; view code only binds nodes and data (no layout constants or per-screen layout scripts once design owns the screen; verify builder constants don't overwrite design sizes). [2 repos]
- List/grid items are real disabled instances inside their container; contract renames update binding code + table together; verify close/back buttons are wired; compile-check before reporting; read UI motion rules before animating nodes. [1 repo]
- **No silent locks [owner rule]:** every locked or unmet-condition control (locked nav tabs, locked features/slots, insufficient-currency buttons) stays tappable and offers clear feedback such as a toast explaining the unlock or requirement condition (e.g. `"Needs X gold to upgrade"` or the unlock requirement); insufficient-currency buttons use a grayish disabled surface with only the short currency number(s) in readable red and no extra `"need X more"` line on the button face. Owner (2026-12-15): "cái gì mà lock/không đạt điều kiện thì phải offer phương án như là toast để user hiểu được điều kiện unlock."

### 10. Texture budget (Unity, mobile UI) [owner rule]
Does every UI sprite cost no more memory than its size on screen needs, with no loss of quality? Owner, verbatim: "tự ướm ui size trong canvas rồi dùng custom size setter (có trên feature hub), sprite ui chỉ nên nhỉnh hơn kích thước thật của nó trên màn hình 20%." · "Đóng sprite atlas 6x6 astc max 4096." · "Làm vậy sẽ optimize được tốt nhất mà không giảm chất lượng đi." Applies to every Unity mobile game.
- Max size = largest drawn side × 1.2 (never upscaled above source) via custom max size tool; pack co-drawn sprites into ASTC 6×6 max 4096 Sprite Atlases (one copy per sprite); prove with memory + 1× before/after frames (`references/unity-ugui.md` §Atlases and textures).

### 11. The shared design file & FigCraft Live Collab
- **Prioritize FigCraft Live Collab (`.claude/rules/figcraft-live-collab.md`, `ezg-figcraft-bridge` § Many sessions) [owner rule]:** when multiple workers build UI in FigCraft, join the coordinator-hosted live session (`collab.join`, poll `collab.peers` until `status === "live"`, resolve `document` id via `doc.list`) and edit only assigned disjoint pages/frames. Workers never `save_file` onto a worktree `.figcraft` copy, never call cross-peer `undo`, and never call `file.saveVersion` (git tracks history; coordinator alone saves, prunes `< 100 MB`, commits, and re-hosts after reload).
- Preserve concurrent human/peer edits, options, and file hygiene: read (`get_node`) before writing, keep options side-by-side without overwriting, clean up your own orphans after every build, never touch another owner's file or master without coordination, and stop if another writer reverts edits. Full collaboration rules: `references/kit-build.md` §Shared design file & collaboration.

## Self-check

Builder's own check before review (not a review round):
1. Compare 1× export side-by-side with concept and every `refs:` image; fix any unallowed diff in form, shape, size, colour, position, type size, or case, plus repo quality-bar checks.
2. Capture every state in a real run on disk (locked, ready, claimed, 0/full progress, ad/no-ad, enough/not-enough, longest languages, tallest ratio, popup-over-popup). [2 repos]
3. Verify at 1× real size: aspect ratio true, nothing non-tappable styled as a button, compact button ratios (`game-ui-craft` §10: no strip > `4:1`, modal CTA `2.5:1–3.5:1`, two modal buttons `2:1–2.8:1`, row/card `1.5:1–2.5:1`, icon `1:1`, Home CTA `3:1–4:1`), clean margins/clearances, and every interactive button has `pivot = (0.5, 0.5)` (`[owner rule]`, preserving visual rect position when converting off-center pivots). Check every text node's rendered/canvas size and best-fit min against the repo's locked platform+genre readable floor (`game-ui-craft` §2) by script or design JSON (never by eye), and verify uniform font sizes across sibling roles (stat rows, cards, buttons). [3 repos]
4. Zoom 2–4× on real instances for button padding, concentric corners (`figcraft-hygiene` V-5 = `BLOCK` AND engine 9-slice sprite radius audit: log `(r_outer, pad, r_inner)` for every nested rounded pair in `MEASURES.md` verifying `|r_inner - max(0, r_outer - pad)| <= 2 px` and never `r_inner > r_outer`), item top-left alignment (`UpperLeft` with `pad_left == pad_top`, never `MiddleLeft` with narrower left padding), seams, and joins. [6 repos]
5. Measure on visible pixels (button-depth-aware content: glyph & icon ink centred optically in visible button/cell face minus bottom 3D depth/lip/bevel/shadow per `game-ui-craft` §7 & §10; visible shadow outer bounds; row arithmetic `N × cell + (N−1) × gap`; stat sections clearly grouped with alternating row striping per `game-ui-craft` §3). [8 repos]
6. Check inserted art under all live overlays; export every touched screen after master/element edits; test constraints/bindings on clones then delete clones; run ICC Gray Dot Gain 20% (`.claude/skills/ui-surface-contrast-audit/scripts/gray_dotgain20.py --quarter`) + `button_surface_audit.py` [owner rule] to prove hierarchy, button-vs-surface separation, AND zero excess/competing contrast ("lỗi thừa tương phản" / "Nice Nice Nice"); verify lens 10 sprite sizes for Unity UI; report `"viewed n of n, measured n of n"` only after viewing and measuring every proof. [3 repos]

## Evidence rules

- 1× full frame for final checks; crops/half-scale/node numbers while iterating; never re-read a check image. Compare design export vs real-run capture on disk (never inside design file).
- Numbers over eyes (boxes, frame shares, strokes, bound tokens). Motion needs frame series or animated `.webp` clip (pause idle pulses at matching phase when comparing).
- Present options as one script-composed numbered grid (current labelled `current`, never `rejected`); caption existing flows clearly so changes stand out; open every input image before building or reporting. [5 repos]

## Learn

- Reusable repo lessons → `LEARNED` report lines (`director-review` §Lessons); researched facts → repo brief `references/sources.md`.
- Craft files change only in `~/.claude` or on an explicit multi-repo owner rule (`game-profile` §Learn).

## References

- `references/kit-build.md`: components, states, text, colour, strokes, radius, popups, resizing, shared-file collaboration (lenses 2, 3, 11).
- `references/icons-and-art.md`: icons, glyphs, art on art, backgrounds, patterns, character art (lenses 5–7).
- `references/image-gen.md`: image generator workflow, prompts, cleanup (lens 5).
- `references/unity-ugui.md`: Unity UGUI layout, sprites, atlases, import hand-off, capture (lenses 8, 10).
- `figcraft-to-unity/references/engine-to-design.md`: pulling engine screens back to design (lens 8).
- UI/UX review lenses & platform numbers: `game-ui-craft/SKILL.md` and `game-ui-craft/references/`.
