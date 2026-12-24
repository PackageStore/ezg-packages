---
name: figcraft-generate-diagram
description: "Draw a diagram on a FigCraft board: flowchart, decision tree, process or pipeline, architecture diagram, sequence diagram, state diagram, ER diagram, gantt chart or timeline, built from FigCraft board shapes and connectors with a layout script. Use when the user asks for a diagram in FigCraft or in a `.figcraft` file: 'FigCraft flowchart', 'draw the architecture in FigCraft', 'sequence diagram on the FigCraft board', 'turn this Mermaid into FigCraft'. FigCraft counterpart of figma-generate-diagram; for FigJam `generate_diagram` use figma-generate-diagram."
---

# figcraft-generate-diagram

FigCraft has **no diagram tool and no Mermaid import**: no counterpart of Figma's `generate_diagram`. A diagram is built from board items (`board.shape`, `board.connector`, sections, `board.table`, text) placed by a layout script in this skill, then run as one `batch`. The result is a normal editable board: every shape and connector can be moved and restyled afterwards, which `generate_diagram` output could not.

Load `ezg-figcraft-bridge` and `figcraft-use` first, and `figcraft-use-figjam` for the board items.

## Step 1: Is a diagram the right output?

Supported by the script: **flowchart, decision tree, pipeline, dependency graph, state diagram, architecture diagram, ER diagram** (kind `flow`), **sequence diagram** (kind `sequence`), **gantt chart / timeline** (kind `gantt`).

Not in the script: pie chart, venn, quadrant, git graph, class diagram, C4, journey. Say so plainly. A mind map is a board command, not a diagram: `board.mindMap` (skill `figcraft-use-figjam`). A pie or bar chart can be drawn by hand with shapes and vectors (`figcraft-use`), not by this skill.

## Step 2: Pick the type

| User wants | Kind | Reference section |
| --- | --- | --- |
| Services, datastores, queues, integrations | `flow`, tiers as layers | [Architecture](references/diagram-types.md#architecture) |
| Decision tree, process, pipeline, dependency graph, user journey | `flow` | [Flowchart](references/diagram-types.md#flowchart) |
| Calls between parties over time (API, auth, messaging) | `sequence` | [Sequence](references/diagram-types.md#sequence) |
| Data model, tables, keys, cardinality | `flow` with table nodes | [ER](references/diagram-types.md#er-diagram) |
| Named states and transitions | `flow` | [State](references/diagram-types.md#state) |
| Schedule with dates and milestones | `gantt` | [Gantt](references/diagram-types.md#gantt) |

A flowchart that describes software infrastructure goes to Architecture. When in doubt, ask.

## Step 3: Garbage in, garbage out

The diagram is only as good as what you know. Before writing the spec, gather the real names and edges:

- **Source code:** read the routes, handlers, consumers and stores, so the diagram has real service names, real edge labels and real entry points.
- **User documents:** PRD, spec, meeting notes, a Mermaid file; ask the user to attach one if the subject is not code.
- **Existing FigCraft or Figma files:** read them (`figcraft-use`, or `figma-bridge` for Figma, read only).
- **Other connected tools:** issue trackers, docs, database schemas.
- **The user:** one or two focused questions beat a wasted diagram ("What are the 3 to 5 main steps?", "What triggers the next step?").

Never invent nodes, edges or labels to round out a diagram. Leave a gap and tell the user.

## Step 4: Write the spec

One JSON file. Node ids are short camelCase words.

```json
{"kind": "flow", "direction": "LR", "title": "Checkout flow",
 "groups": [{"id": "client", "label": "Client", "color": "#F5FBFF"}],
 "nodes": [{"id": "cart", "text": "Cart", "shape": "roundedRectangle", "color": "green", "group": "client"},
           {"id": "ok", "text": "Card valid?", "shape": "diamond", "color": "yellow"}],
 "edges": [{"from": "cart", "to": "ok"}, {"from": "ok", "to": "cart", "label": "No", "line": "dotted"}]}
```

- `flow`: `direction` `LR` (default) or `TD`. Nodes: `text`, `shape` (any `board.shape` kind), `color`, `group`, optional `w`/`h`, optional `layer` (pin the column or row), optional `rows` (makes a table node, for ER). Edges: `from`, `to`, `label`, `line` (`dashed`, `dotted`, `thick`), `style` (`elbow` default, `straight`, `curved`), `startCap`, `endCap`, `fromSide`, `toSide`. Groups become sections laid out as bands across the flow.
- `sequence`: `participants: [{id, text, color?}]`, `messages: [{from, to, text, reply?, line?}]`. `reply: true` draws a dashed return. A message to itself draws a loop.
- `gantt`: `start` (ISO date), `pxPerDay`, `tickDays?`, `sections: [{label, color?, tasks: [{text, start, end} | {text, start, milestone: true}]}]`.

The script lays out: flow nodes by layers (longest path, back edges found and looped over the top so they never cut through a node), groups as sections, sequence lifelines and messages, gantt bars on a date axis.

## Step 5: Build

```bash
python3 .claude/skills/figcraft-generate-diagram/scripts/diagram.py spec.json > steps.json
```

- **MCP:** open or create the board (`run_command file.newBoard {name}`, or `open_file` for an existing one), then `batch {commands: <steps.json>, label: "<title>"}`. Place it beside existing content: the script draws from (0, 0); move the result after with `transform.move {ids, dx, dy}` on the created ids, or shift the spec's numbers.
- **Offline (no MCP needed):** `--new-board` adds the `file.newBoard` step, then `perl -e 'alarm 60; exec @ARGV' ~/.local/bin/figcraft-cli run steps.json --out <abs>/diagram.figcraft`.

## Step 6: Check and fix

- Look at it: `export {ids: [<sections>, <shapes>, <connectors>, <labels>], format: "webp", path}`, or offline `figcraft-cli render file.figcraft -o out.png` and convert to webp. Connector labels are separate page-level layers; include them.
- Fix with commands, not by regenerating: move a node (`set_properties {props: {x, y}}`), move a connector end (`board.reattach`), bend an elbow (`board.reshape`), recolour (`board.setColor`), bigger text (`board.setStyle {fontSize}`).
- The layered layout is simple. Edges that merge at a shared elbow, or a wide fan-out, may need one manual move.
- If the user is unhappy after two attempts at the same diagram, stop regenerating: ask what is wrong.
- `save_file {path}` (headless) so the board is kept.

## Universal rules

1. No emojis in node text.
2. One idea per node; the shape carries the meaning ("Signed in?" in a diamond, not "Decision: signed in?").
3. Colours sparingly and with meaning (status, domain), the same meaning in one diagram.
4. Long labels: keep them under about 30 characters; widen the node (`w`) rather than writing paragraphs.
5. Annotations, legends, sticky notes on nodes: add them after the build with `board.sticky` and `text.create` (this is what the Figma skill called the hybrid workflow; here it is just more board commands in the same file). Read [references/diagram-types.md](references/diagram-types.md#annotations-and-colour-coding).

## Iterating

Every build adds to the open board. To replace a diagram, delete its layers first (`edit.delete {ids}`; `node.find` finds them, or delete the wrapping sections plus connectors), then run the new steps. Ask once whether the user wants the old version replaced or kept beside the new one.
