---
name: figcraft-code-workflows
description: "Bring local HTML, a running app or project files into FigCraft (a `.figcraft` file): choose the output (editable design layers, an imported SVG, a clickable prototype) and route to the right FigCraft workflow, and say plainly what FigCraft cannot import. Use only when the user explicitly asks to import, upload or put code, HTML or an app into FigCraft, or gives a `.figcraft` file as the destination. FigCraft counterpart of figma-code-workflows; for Figma Code Layers or Make use figma-code-workflows."
disable-model-invocation: false
---

# Bring a project into FigCraft

Use this workflow only when the user asked for a FigCraft output, or named a `.figcraft` file as the destination. A generic "make a code project" or "create a code component" request does not ask for FigCraft. If the output is unclear, ask whether the user wants local code or a FigCraft file, then wait.

Preserve the user's project: read it, never change it for the import.

Keep the user posted at the main stages: preparing the source, importing or building in FigCraft, saving. Report blockers as they happen. Never call a stage done before its result confirms it.

Load `ezg-figcraft-bridge` first (connect, save, the missing-MCP rule).

## What FigCraft can and cannot import (facts, 0.18.1)

| Source | In FigCraft |
|---|---|
| SVG file | `file.import {path}` → an editable frame of shapes, text, gradients, masks and effects, with `warnings` for what it left out |
| PNG, JPG, WebP image | `file.import {path}` or `image.place {path}` → an image layer |
| Design files: `.fig` (best effort), Figma REST file JSON, `.penpot`, `.sketch` (48+), `.figcraft` | `open_file {path}` opens it; `file.import {path}` appends its pages, variables and flows |
| Layers copied from another design app | `edit.pasteDesignLayers {html}` (clipboard HTML with a `.fig` canvas) |
| HTML page or a running web app | **no importer.** FigCraft cannot render HTML or capture a web page into layers |
| Runnable code (Figma Code Layer, Figma Make) | **does not exist in FigCraft.** No code layers, no runnable code in the file, no standalone code files |

The nearest FigCraft feature to "runnable" is a **clickable prototype**: frames joined by `proto.*` interactions and presented with `proto.present`. It runs screens, not code.

## 1. Choose the output

| Source | Requested output | Next action |
|---|---|---|
| Running app or static HTML | Unspecified, "just put it in FigCraft" | Ask **"Editable design layers, or something else?"** and end your turn. Wait for the answer. |
| Running app or static HTML | Editable design layers | Load `figcraft-generate-design` and rebuild the view from components and tokens. |
| Static HTML that is mostly vector art (an illustration, an icon sheet, an SVG-based page) | Editable layers | Use its SVG source with `file.import {path}`, then inspect the result (step 2). |
| Running app or static HTML | Runnable code layer, standalone code file | Say plainly that FigCraft has no code layers or runnable code. Offer editable layers (`figcraft-generate-design`) and, when the user wants clicking, a prototype on top. Wait for the choice. |
| Screens already designed in Figma, Penpot or Sketch | The same screens in FigCraft | `open_file {path}` or `file.import {path}` (`ezg-figcraft-bridge` § Move Figma work into FigCraft). |

A page with working buttons is still ambiguous until the user picks the output. A `.figcraft` path only picks the destination, not the output.

Keep the chosen output fixed; do not ask again after the file is made.

Destination: use the file the user named (`open_file {path}`). No file yet: `figcraft-create-new-file`.

Never import a screenshot of the whole page as the deliverable. It is a reference only; keep it on disk (`figcraft-generate-design` § Hard deliverable gate).

## 2. Check the result

- After `file.import` or `open_file`, read `warnings` and `summary` (`{name, pages, layers, images}`). Report every warning; never call a skipped part imported.
- Inspect the layers: `get_node {id, depth: 2, fields: ["name","type"]}`. Text must be text layers, not outlines, where the source had text.
- Look once: `screenshot {ids: [id]}`, compared with the source.
- For a prototype: `proto.flow.add {start}` on the first frame, then check it with `proto.present {start}` in the attached app.
- Save with `save_file {path}` and give the user the file path.

Finish with the file path and only the outcomes the results confirm.
