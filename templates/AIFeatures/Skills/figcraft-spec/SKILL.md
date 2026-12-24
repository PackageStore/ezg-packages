---
name: figcraft-spec
description: "Work on a PRD, brief, RFC or other product spec that belongs to a FigCraft design (`.figcraft` file): FigCraft has no spec documents, so this skill keeps the spec as Markdown outside FigCraft and ties it to the design with dev resource links, annotations and comment threads. Use when the user asks to create, read, edit, review or comment on a spec, PRD, brief or RFC for a FigCraft file, or asks for a 'FigCraft spec'. FigCraft counterpart of figma-spec; for Figma Specs (figma.com/spec or spec blocks) use figma-spec."
disable-model-invocation: false
---

# Specs for FigCraft designs

## What FigCraft has (facts, 0.18.1)

FigCraft has **no spec documents**: no standalone spec file kind, no embedded spec blocks, no Markdown content API (Figma's `SPEC_BLOCK`, `figma.spec.getContent` / `setContent` / `editContent`, `figma.spec.comments.*`). File kinds are design files and boards only (`file.new`, `file.newBoard`).

What FigCraft does have, and this skill uses:

| Need | FigCraft |
|---|---|
| Link a layer to its spec | dev resources: `devResource.add {id, url, name}`, `devResource.list {id}`, `devResource.edit`, `devResource.remove`. The URL must start with `https://` or `http://`; a file path or `file://` is refused. An instance also shows its main component's links. |
| A note pinned to a layer, with its live values | annotations: `annotation.add {id, text, properties?, category?}`, `annotation.list`, `annotation.edit`, `annotation.remove` |
| A discussion thread | comments: `comment.add {x, y, text, anchor}`, `comment.reply {id, text}`, `comment.resolve {id}`, `comment.list {filter, query}`, `wait_for_changes` for new ones (attached app) |
| Handoff state | `node.set {devStatus: "readyForDev" \| "completed"}`, `inspect.readyForDev`, `dev.compare` |

A spec opened from a `.fig` file: FigCraft's `.fig` import is best effort and has no spec layer to put it in. Read the `warnings` from `open_file`; get the spec's text from Figma itself (read-only, with `figma-spec`) and keep it as Markdown.

Load `ezg-figcraft-bridge` first (connect, save, the missing-MCP rule).

## Where the spec lives

The spec is a **GitHub-Flavored Markdown file** in the project's repo (or the team's doc tool), not in the `.figcraft` file. Ask the user where it goes if no place is set; propose `docs/specs/<feature>.md` next to the code.

Never fake a spec document with canvas text layers in a design file. A spec drawn as text frames cannot be edited as a document, diffed or linked. Only when the user asks for the spec **on a board** (a workshop, a review wall) use a board (`figcraft-use-figjam`).

## Create a spec

1. Write the Markdown file. Keep the title block first as an H1, even if empty; never put blocks before it.
2. Link it from the design: `devResource.add {id: <frame or component id>, url: "<https link to the file>", name: "Spec: <feature>"}`. Use a portable link (a GitHub permalink, the doc tool's URL), never a machine path or `localhost`.
3. Link back from the spec to the design: the `.figcraft` file's repo path and the frame names (layer ids change between files; names are stable).
4. Pin key requirements to their layers where it helps a developer: `annotation.add {id, text, category: "Development"}` (categories in every file: Development, Interaction, Accessibility, Content).
5. Save the design file (`save_file`).

## Read a spec

1. `devResource.list {id}` on the frame (and on its main components) → the spec links.
2. Read the Markdown from the repo (or fetch the URL).
3. Read the annotations on that frame: `annotation.list {ids: [frameId]}`, and the open threads: `comment.list {filter: "open", frame: frameId}`.

## Edit a spec

- Read the current file before you edit, and read it again after, to verify. Do not rely on a screenshot.
- Default to small, exact edits (one `Edit` per change, each old text matching exactly once). Replace the whole file only for an empty first draft or when the user asks for a full rewrite.
- Keep Markdown as plain text. Base64 only for an image data URL inside the Markdown.
- If the spec's requirement and the design disagree, do not silently change either. Comment on the design (below) and tell the user.

## Style

- Title block first, as H1.
- Bold text in table header rows.
- Underline with `<ins>`: `<ins>**bold and underlined**</ins>`. Not `<u>`.
- Images with GFM syntax: `![alt](https://host/img.png)`, or `![alt](data:image/png;base64,…)`. Design images come from `export {ids, format: "png", path}`; keep the file next to the spec and link it relatively, or upload it where the spec lives.

## Comments

Use comments for review questions instead of silent edits when you are unsure.

- On the design: `comment.add {x, y, text, anchor: <layer id>}` pins a thread to a layer (`anchor: true` pins to the innermost frame under the point) → `{id, link}`. Reply with `comment.reply {id, text}`; resolve with `comment.resolve {id}`. A reply reopens a resolved thread.
- Fix open threads in a loop: `comment.list {filter: "open"}` (each thread has its text, anchor layer, frame and page), fix the design, `comment.reply {id, text: "<what changed>"}`, then `comment.resolve {id}`. In the attached app, `wait_for_changes {after, timeoutMs}` returns new comment events; pass its `cursor` back to keep watching.
- On the spec text itself: FigCraft has no anchored comments on Markdown. Use the review tool where the spec lives (a pull request review, the doc tool's comments).

## Critical rules

1. **No spec API in FigCraft.** Never invent `figma.spec`-style calls for FigCraft, and never write the spec into canvas text as a stand-in.
2. **Portable links only.** Dev resources take `https://` / `http://` only; specs shared with others never point at machine paths or `localhost`.
3. **One home.** The Markdown file is the spec. The design links to it; it does not copy it.
