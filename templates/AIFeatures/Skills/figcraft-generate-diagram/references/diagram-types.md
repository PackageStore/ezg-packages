# Diagram types on a FigCraft board

Rules per diagram type, ported from the Figma diagram guides. Mermaid syntax rules are gone (FigCraft reads no Mermaid); the content rules stay. Each type names the spec fields of `scripts/diagram.py`.

## Flowchart

- **Direction once, up front.** `LR` for sequences, pipelines, dependency chains and shallow decision trees. `TD` for hierarchies, taxonomies, deep narrow trees, or many siblings at one level.
- **Shapes carry meaning.** All rectangles is often correct; shape soup is worse.

| Meaning | `shape` |
| --- | --- |
| Step / process (default) | `rectangle` |
| Softer or grouped step | `roundedRectangle` |
| Start / end | `roundedRectangle` or `ellipse` |
| Decision | `diamond` |
| Preparation, setup, hand-off | `hexagon` |
| Sub-procedure | `predefinedProcess` |
| Datastore | `database` |
| Input / output | `parallelogramRight` / `parallelogramLeft` |
| Manual operation | `trapezoid`, `manualInput` |
| File, report | `document` |
| Milestone, status | `pentagon` |
| Annotation | `speechBubble` |
| Tag, marker | `chevron` |

- Don't repeat the shape's meaning in its text: `PostgreSQL` in a database shape, not `Database: PostgreSQL`.
- **Edges:** solid = normal flow; `line: "dashed"` = async, optional, later; `line: "thick"` = critical path. `endCap` changes the arrow; `startCap` adds one at the start for both-way edges.
- **Labels** on decision branches (`Yes` / `No`), short; put the condition in the diamond, the outcome on the edge.
- **Back edges** (a loop back to an earlier step) are found by the script and routed over the top (LR) or along the left (TD).
- **Groups** (`groups` + `group` on nodes) become sections, as bands across the flow. Use them for real ownership (team, system, phase), not for decoration. Avoid groups of one node.
- **Fan-in:** when many edges land on one node and cross, duplicate the shared target (two "Done" nodes) instead of a knot.
- **Density:** above about 25 nodes, split into two diagrams (overview plus detail).

## Architecture

- `direction: "LR"`; tiers as columns with `layer`: client 0, gateway 1, services 2 (more columns for service chains), datastores last.
- One node = one independently deployable unit. Don't split a service into its modules.
- Allowed edges: client to gateway; gateway to service; service to service; service to datastore; service to async (queue, topic); async to service; service to external. Anything else needs a service between (no client straight to a database, no datastore to datastore).
- Every edge that touches an async or external node is `line: "dashed"`.
- Group async (queues, topics) and external (third-party APIs) nodes as bands: `groups: [{"id": "async", "label": "Async"}, {"id": "external", "label": "External"}]`.
- Label edges with the protocol or purpose: `HTTPS`, `gRPC`, `Stripe: charge`. One edge per pair of nodes; merge labels instead of two edges.
- Shapes: `database` for stores, `rectangle` for services, `parallelogramRight` or `chevron` for queues if you want them to stand out; colour by tier, one colour per tier.

## Sequence

- `participants` in the order they first act, left to right. Name them as the reader knows them (`App`, `API`, `DB`).
- One message per call; `reply: true` for returns (dashed). A call to itself draws a loop.
- Labels: the call (`POST /login`) and the return value (`token`), short.
- Notes and activation boxes: not in the script. Add a `board.sticky` beside the message, or a narrow `rectangle` on the lifeline for an activation, after the build.
- More than about 8 participants or 20 messages: split into two diagrams.

## State

- `kind: "flow"`. States are `roundedRectangle` nodes; start is a small filled `ellipse` (`w: 40, h: 40`, empty text), end the same with a darker colour.
- Edge labels are the events or conditions (`tap`, `timeout`, `hp <= 0`).
- A choice point is a small `diamond`. Parallel regions: one group (section) per region.
- Keep nested states shallow: a composite state is a group around its sub-states.

## ER diagram

- `kind: "flow"`, `direction: "LR"`. Each entity is a node with `rows`: `[["id", "PK"], ["player_id", "FK"], ["level", "int"]]`; the node `text` is the header row.
- Edges are relationships; the label holds the cardinality (`1 to many`, `0..1 to 1`) and, if useful, the verb. `style: "straight"` reads best between tables.
- Tables cannot sit inside sections (`board.table` takes no parent): colour-code domains with a tinted section drawn behind them by hand, or a coloured header row (`set_properties` on the header cells' parent).
- Show keys and the columns that matter for the question; a 40-column table belongs in the schema, not the diagram.

## Gantt

- `kind: "gantt"`. Sections are work streams; tasks have `start` and `end` (inclusive ISO dates); milestones have `start` and `milestone: true`.
- `pxPerDay`: 40 to 60 for a few weeks, 10 to 20 for months; `tickDays` sets the date labels (7 by default above 4 weeks).
- Colour per section (`color` on the section) or per task to show status. Unlike Figma's gantt, colours are kept.
- Dependencies between tasks: add `board.connector` between the bars after the build.

## Annotations and colour coding

After the base diagram exists, extend it with more board commands in the same file:

- **Annotations:** `board.sticky {x, y, text, color: "yellow", author: false}` beside the node it explains, plus a short `board.connector` with `endCap: "none"` if the link is not obvious. One legend section that says what each colour means when colour carries meaning.
- **Colour coding:** `board.setColor {ids, color}` on the shapes of one domain or status. Keep 3 to 5 colours at most.
- **Data on nodes:** a small `text.create` under the node (metrics, owner), font 14 to 16.
- When an extension step fails, the base diagram stays (a failed `batch` rolls back only itself). Fix the step and run it again; don't rebuild the diagram.
