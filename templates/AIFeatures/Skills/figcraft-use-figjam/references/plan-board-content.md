# Plan content for FigCraft boards

Ported from the FigJam board guide (`figma-use-figjam`): the design rules are the same; every API detail is FigCraft's.

## Part 1: Design Principles

### Reading direction and grouping

Left-to-right, top-to-bottom. Context on the left, evidence in the middle, proposal/asks on the right. Supporting detail and appendix below.

**Tight clustering** (60-92px) = same thought. **Loose spacing** (200-400px) = different topics. **Zone breaks** (1000px+) = different part of the board.

### Type scale

Use **Inter** exclusively. Subtitles should be 40-50% the size of their parent heading.

| Role             | Size    | Weight         |
| ---------------- | ------- | -------------- |
| Board title      | 60-96px | Bold           |
| Board subtitle   | 36-40px | Regular        |
| Section heading  | 48px    | Bold           |
| Section subtitle | 24-28px | Regular        |
| Card title       | 28-32px | Semi Bold      |
| Body text        | 20-24px | Regular        |
| Metadata         | 16px    | Regular/Medium |

### Color semantics

**White cards inside colorful containers.** Section backgrounds alternate warm/cool for rhythm: peach, lavender, soft blue, light gray.

| Signal                      | Color                             | Use                                    |
| --------------------------- | --------------------------------- | -------------------------------------- |
| Attention ("look here")     | Gold `#D9A61A`    | Neutral urgency. Not negative.         |
| Problem / regression        | Orange `#B86114` | Something trending wrong               |
| Critical / blocked          | Red `#BF2E2E`    | Something actually broken              |
| Healthy / shipped           | Green `#1F804D`    | Small indicators only, not backgrounds |
| Informational / in-progress | Blue `#3866BF`    | Neutral                                |
| Decision needed             | Pink `#B33373`     | Action required                        |
| Exploration                 | Purple `#734DA6`  | Ideation                               |

**Key rule:** Gold = "look here." Red = "this is bad." Don't use red for attention.

### Proportion and alignment

- Size sections to fit content, not the other way around
- Center elements in rows on the same y-axis
- Center content in portrait/vertical cards
- Position badges relative to text, not section edges
- At least 12-16px breathing room between title and body

### Every board needs an entry point

Board title (60-96px) at top-left, clearly visible at overview zoom. For templates, add a meta/instructions section. For meetings, a colored agenda sticky.

---

## Part 2: Construction Rules

### Board structure

One wrapper section holds the whole board, so it moves as one unit. Zone sections sit inside it, card sections inside zones. Sections nest (tested): create the child with `parent: <section id>`; its x/y are then relative to that section.

### Spacing grid

All spacing in multiples of 4 px.

| Spacing | px |
| --- | --- |
| Section padding (top, right, bottom, left) | 68, 60, 100, 80 |
| Between cards or columns | 60 |
| Between stacked elements | 64 |
| Between sibling sections | 92 |
| Between section rows | 120 |
| Inside cards | 24 |

**Lay out inside the inset, not from one edge.** Compute the usable area first (container size minus padding on all sides), then fit items in it.

### Colour palette

Accent and section tint hex values: [board-reference.md](board-reference.md#colours). FigCraft colours are hex strings.

### Commands

**Board items:** `board.sticky`, `board.shape`, `board.connector`, `board.table`, `board.mindMap`, `board.stamp`, `board.ink`, `board.template`.

**Design primitives also work on a board:** `node.create` with `section`, `frame`, `rectangle`, `ellipse`, `polygon`, `star`, `line`, `arrow`, `vector`, `text`; `text.create`; `image.place`; `bool.*` for unions and subtractions. Auto layout frames work too (`set_properties {props: {layout, padding, mainAlign, crossAlign}}`).

### Choosing the right node type

| Need | Use | Why |
| --- | --- | --- |
| Flowchart node with label | `board.shape` | Centred text, connector ends attach to it |
| Card | `node.create {type: "section"}` nested in a zone section | Grouping with a fill, moves as a unit |
| Badge / pill | `frame` with auto layout + `text.create` inside | Exact padding, radius, centred text |
| Emphasis marker with text | auto layout frame holding a shape and a text | The layout centres the text |
| Emphasis marker (no text) | `polygon`, `star`, `ellipse` | Triangle, starburst, dot |
| Top-level zone | section | Grouping, zoom to fit |
| Divider | `rectangle` 1 to 2 px high | Simple |

### Sections as cards

Cards are nested sections with a white fill: `node.create {type: "section", parent: <zone>, x, y, width, height, name: ""}` then `set_properties {props: {fill: "#FFFFFF"}}`. Sections have no auto layout: position children with x/y inside the card, minding your padding.

### Text

Inter, styles `Regular`, `Medium`, `Bold`. No font loading step exists in FigCraft. Body text max width 440 to 520 px: pass `width` to `text.create` so it wraps.

### Emphasis markers

Use sparingly: one or two per section at most. They work by breaking the visual pattern at overview zoom.

**Card level:** gold border with a warm tint = "pay attention" (neutral); red border with a red tint = "off track" (negative status only); a warning triangle (`polygon`, `props: {pointCount: 3}`) pinned to the top-right corner; a notification dot (`ellipse`) with a count inside.

**Section level:** a starburst (`star`, `props: {pointCount: 8, innerRadius: 0.65}`) with a gold fill and text ("NEW", "UPDATED"); a bullseye (concentric rings with falling opacity).

**Centring text over a shape:** put both in a frame with auto layout (`layout: "horizontal", mainAlign: "center", crossAlign: "center"`) or use `board.shape`. Never place text over a shape with hand-computed x/y.

**Flowchart emphasis:** green Yes / red No labels; octagon for hard blockers; diamond for decisions.

### Tables

Header row bold with a tinted fill. Size the table to the section width minus padding. Don't leave tables floating in whitespace. `board.table` takes no `parent`: place it at page coordinates inside the section's area.

### Stickies

For discussion, not editorial content. Colour meaning: blue = discussion, yellow = question, green = positive, pink = concern, red = blocker, violet = ideation (FigCraft has no teal sticky name; pass a hex such as `#5AC8C8` for "decision").

**Always lay out stickies in a grid:** rows and columns, a 64 px gap, aligned to the top-left of the usable inset. A FigCraft sticky is 200 x 200 by default; a wide one is 416 x 240 (`set_properties {props: {width: 416, height: 240}}`; minimum height 200). Never stagger, overlap, or let stickies touch section edges.

---

## Part 3: Workflow

### 0. Understand the ask

What's the purpose? Who's the audience? Once or recurring? Match to an archetype if possible.

### 1. Plan the narrative

Outline beats/sections in plain text before writing code.

### 2. Build incrementally

**First call:** Create the white wrapper section at a rough estimated size (you'll resize it in the reflow pass).

Then for each sub-section:

1. Create cards and content first — size cards to fit their text
2. Create the container section sized to wrap those cards (card count × card width + gaps + padding)
3. Validate with `screenshot {ids}` (or `export` to webp). Fix before moving on.

### 3. Reflow pass

- Body text gets a fixed `width` on create, so it wraps and its height grows (`textAutoResize: "height"`)
- Resize cards to fit content
- Equalize card heights within rows where cards share a content pattern
- Resize each section to hug its children (measure rightmost/bottommost content edge + padding)
- Resize the board wrapper to hug all sections

### 4. Audit pass

- No overflow (child exceeds parent bounds)
- No overlap (consecutive text nodes collide)
- Section names cleared
- Spacing grid compliance
- Type scale compliance
- Color consistency

---

## Part 4: Archetypes

Use these when the prompt matches a known board type.

### Vision Board

3-5 narrative sections left-to-right. Optional working canvas below. Feedback capture at bottom. Mix text with stickies and screenshots.

### Exec Review / Decision Board

Linear left-to-right story. 5-8 sections alternating warm/cool tints. Pink/magenta for decisions. Appendix below.

### Area Review (Template)

Grid of identical team panels. Each team gets the same sub-section structure (discussion, KRs, project updates, references).

### Pillar Check-in / Monthly Cadence

Time x teams grid. Columns = months, rows = teams. Board grows rightward.

### Competitive Research

Freeform spatial map. Screenshot-dominant. Column sub-sections. Data tables for evidence.

### Workshop / Brainstorm

Two zones: pre-filled analysis + live brainstorm stickies. Meta section with instructions at top-left. Participatory zones should be sized for the expected activity (how many people, how many stickies per person), not the pre-filled content. Pre-seed each zone with a few example stickies to set the tone and show participants what's expected.

### Status Card Grid

Uniform cards with consistent layout. Progress bars and RAG status badges. Category labels on left edge.

### Context | Options | Decision

Three zones side-by-side: Context (lavender, constraints), Options (2-3 white cards with upside/downside, rectangle dividers), Decision (pink, recommendation).

### Vertical Metric Cards

Portrait cards (400-500px wide) with centered content. Tinted backgrounds per card.

### Top-to-Bottom Flow

Vertical flowchart. Green Yes / Red No pills on connector paths. Distinct fills per node type. `board.shape` for all nodes.

---

## Anti-patterns

- Don't use stickies for editorial content. Text for narrative, stickies for discussion.
- Don't use shapes as decoration. Every shape communicates: flowchart node, data viz, or emphasis.
- Don't over-emphasize. One or two markers per section max.
- Don't use red for attention. Gold draws the eye without implying failure.
- Don't use em dashes. Periods, commas, or restructure.
- Don't build the entire board in one `batch`. One batch per part, check, then the next.
- Don't guess text height. Give body text a width, then read heights back with `get_node` and reflow.
- Don't use body text below 20px or metadata below 16px.
- Don't skip the wrapper section. Every board is one movable unit.
- Don't skip the entry point. Every board needs a visible title.
- Don't leave section names on. Clear them unless there's no title text inside.
- Don't make text-only boards. Mix text with visual evidence (screenshots, diagrams, stickies).
- Don't left-align vertical cards. Center hero numbers and text.
- Don't use green for large backgrounds. Reserve for small status indicators.
- Don't let text overlap. Reflow after setting content. This is a critical bug.
- Don't manually position text over shapes. Use a frame container for centering.
- Don't stretch cards to fill their parent. Width should serve readability.
- Don't size participatory zones to their pre-filled content. Size for expected activity.
- Don't scatter or stagger stickies. Always a grid with consistent gap.
- Don't split a bulleted list across multiple text nodes — one node per bullet. Put the whole list in a single multi-line text node (`\n`-separated, then `text.listStyle {style: "bulleted"}`) so line spacing, alignment, and reflow are handled by the text engine. Separate nodes drift, mis-space, and force you to position each one manually.
