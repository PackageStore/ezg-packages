---
name: figcraft-use-slides
description: "Build or edit a slide deck in FigCraft: a page of 1920 x 1080 slide frames (the 'Presentation slides' starter or 'Slide 16:9' frames), slide design, deck planning, notes, keyboard navigation, presenting and PDF export, with the FigCraft MCP tools. Use with figcraft-use when the user wants a presentation, deck, pitch, keynote or slides in FigCraft or a `.figcraft` file: 'make a deck in FigCraft', 'FigCraft slides', 'redesign this FigCraft presentation'. FigCraft counterpart of figma-use-slides; for Figma Slides (figma.com/slides) use figma-use-slides."
disable-model-invocation: false
---

# figcraft-use-slides: decks in FigCraft

FigCraft has **no Slides file kind**: no slide grid, no `SLIDE` / `SLIDE_ROW` nodes, no slide themes, no speaker notes field, no skipped slides and no presenter view with notes. A FigCraft deck is a **design file whose page holds one top-level frame per slide**. FigCraft supports this route directly:

- `file.newFromTemplate {template: "slides"}` opens the "Presentation slides" starter: five 1920 x 1080 frames (title, agenda, big figure, chart, closing) and paint and text styles (`Brand/Primary`, `Brand/Accent`, `Text/Primary`, `Surface/Page`, ...).
- `frame.create {preset: "Slide 16:9"}` (1920 x 1080) or `"Slide 4:3"` makes a blank slide frame.
- `file.exportFramesPdf {path}` writes every top-level frame of the page, in reading order, as one PDF page each.
- Prototype key presses and `proto.present` play the deck in the app.

Load `ezg-figcraft-bridge` and `figcraft-use` first. All commands here were run on FigCraft 0.18.1 headless.

## Critical rules

1. **One slide = one top-level frame** on the deck page, 1920 x 1080 (or the deck's size). Never nest slides in a section or group: `file.exportFramesPdf` takes top-level frames only.
2. **Reading order is position:** rows top to bottom, left to right in a row. Keep slides on a grid (the starter uses rows of three, 160 px apart, rows 160 px apart). Name each frame `<n> <title>` (`3 Figure`) so order and purpose read in the layer list.
3. **x/y are relative to the parent.** A child of a slide frame uses slide coordinates; there is no hidden offset (the Figma Slides `appendChild`-before-`x/y` bug does not exist here). Pass `parent` on create.
4. **The starter's theme is scaffolding.** For a new deck, restyle its paint and text styles (`style.update`) or make your own; do not let the starter's colours decide the look.
5. **Never delete slides to rebuild them.** Improve, redesign or restyle in place. Delete only when the user says start over.
6. **Inspect before you add.** `inspect_document {depth: 1, fields: ["name","type","x","y","width","height"]}` lists the slides; `style.list` and `variable.list` give the design language.

## Design thinking

Pick the gear first:

- **Content or property edits** (text, a colour, a number, alignment): no design thinking; match what is there.
- **Structural additions** (new slides, a reworked section, a new palette, "improve / redesign / restyle"): inherit mode. Read the deck (inspect and `screenshot` a few slides), then extend its palette, type, spacing habits and motifs.
- **A new deck:** full design thinking.

New deck process:

1. **Read the brief.** What does the deck say, to whom? A pitch, a retro, a launch and a deep dive need different treatments.
2. **Check for a design language.** Brand guidelines, a reference file (FigCraft: `open_file` and inspect; Figma: read only, through `figma-bridge`), a reference deck. The more the user gave, the less you invent: you interpret, not design.
3. **Take a position on what is left:** a colour story, a type treatment, a way of using space. Follow it on every slide.
4. **Give it a signature:** one element you would recognise out of context (a palette, a layout rhythm, a shape language), drawn from the brand when there is one.

Colour, type, density, layout variety, composition and anti-patterns: [references/slide-design.md](references/slide-design.md). With a brand or reference, its rules are defaults only for what the user did not decide.

## Deck-building workflow (5 or more slides)

### Phase 1: design and plan (no commands yet)

1. **Slide-by-slide plan:** purpose, content, layout in words ("title upper left, spec card filling the right third, a circle bleeding off the top right"), background. No pixel maths yet.
2. **Shared constants:** font families and styles; colours as named roles (primary, accent, bgDark, surface, textPrimary, textMuted); the signature motif. Make them paint and text styles (`style.create`) or variables, so every slide binds to them.
3. **Layout variety check:** read the plans in order. "Two-column, two-column, grid, two-column" means rearrange now.

### Phase 2: build

- **3 to 5 slides per `batch`**, each slide a `frame.create {preset: "Slide 16:9", x, y, name}` step with `as`, its content as `node.create` / `text.create` steps with `parent: {"$ref": ...}`. Slides are separate subtrees, so big batches are safe; a failed batch rolls back whole.
- **Don't re-plan between batches.** Re-plan only when a batch fails or looks wrong.
- **Validate every batch:** `get_node {id: <slide>, depth: 2, fields: ["name","x","y","width","height"]}` and check that no child crosses the slide edge (unless it bleeds on purpose) and no text boxes overlap. Text with a fixed width grows downward: read its height back.
- **Screenshot at checkpoints only:** after the first batch (it proves the visual system) and after the last, 1 or 2 representative slides with `screenshot {ids, maxSize}`.
- Return or note the created ids from every batch.

## Sections

A deck section is a run of slides, usually one row. FigCraft has no slide-row node to name. Mark sections with the frame names (`4 Demo: setup`), or a section divider slide. A `section` node around a row would hide those frames from PDF export, so don't use one for this.

"Organize this deck": read it, propose a grouping from its cues (title, numbered parts, before / after pairs, transition slides, thank you) in one message. Ask only when there are no cues. Names: 1 to 3 words, concrete, 2 to 5 sections.

## Notes for the presenter

FigCraft has no speaker notes. Closest routes, in order:

1. **Annotations on the slide frame:** `annotation.add {id: <slide>, label: "- point one\n- **key phrase**"}`; `annotation.list` reads them back. They show in Dev Mode, not to the audience, and stay out of the PDF.
2. **A notes document** beside the deck (Markdown) when the presenter needs them on screen while presenting.

Write notes only when asked, or for a deck the user wants ready to present. Good notes complement the slide (why, takeaway, transition, source, timing cue, likely question), are short bullets, and match the deck's register. No full script unless asked.

## Present and export

- **Keyboard navigation:** on each slide, `proto.interaction.add {id: <slide>, trigger: {type: "keyPress", key: "Right"}, action: {type: "navigate", dest: <next slide>}, transition: {type: "push", direction: "left"}, durationMs: 300, easing: "easeInOut"}` and a `Left` key with `action: {type: "back"}`. Then `proto.flow.add {start: <first slide>, name: "Deck"}` and `proto.settings {device: "None"}`.
- **Present:** `proto.present {start}` or `proto.preview` opens the presenter in the app (attached server only); `proto.presentOptions {scale: "fit", hideUi: true}`.
- **PDF:** `file.exportFramesPdf {path: "<abs>/deck.pdf"}` (one page per top-level frame, in reading order; optional `bleed`, `cropMarks`, `cmyk`).
- **Images per slide:** `file.exportLayers {ids, dir}` after `export.add {ids, setting: {format: "webp"}}`, or `export {ids: [<one slide>], format: "webp", path}` per slide.
- `save_file {path}` keeps the `.figcraft` deck.

## What FigCraft lacks for decks

No slide file kind or slide grid; no speaker notes field or presenter view with notes; no skip-slide flag; no slide themes or theme variables tied to a deck; no interactive slide elements (polls, live embeds); no slide-level transitions other than prototype transitions; no `.pptx` export (PDF and images only).
