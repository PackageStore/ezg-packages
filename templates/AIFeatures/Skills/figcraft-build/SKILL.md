---
name: figcraft-build
description: >-
  Build a FigCraft frame from a build plan JSON — containers, image rects,
  9-slice frames, component instances and ink-positioned text — with one tested
  runner that turns the plan into FigCraft commands, runs them headless on a
  .figcraft file, corrects text to its ink box and returns the node id map.
  Source-agnostic: the plan is the whole input; PSD, code, Figma or hand-written
  producers all use it. Use when asked to "build this screen in FigCraft from a
  plan", "figcraft build", "generate the FigCraft batch for this plan", "run the
  figcraft-build self-test", or when another figcraft-* skill needs a frame
  created from an op list. Does NOT parse PSDs, does NOT create variables (use
  figcraft-tokens), does NOT run the hygiene gate (use figcraft-hygiene). Figma
  builds use figma-build.
---

# FigCraft build

Creates one frame in a `.figcraft` file from a build plan
(`reference/build-plan.md`). Nothing project- or source-specific lives here:
page, frame, font, images, component ids and style ids arrive inside the plan
or as flags. The FigCraft counterpart of `figma-build`; same plan, same result
contract.

A screen or component built here needs its references and an approved blockout
first, or the work is refused (`game-ui-art-craft` §0 References, blockout,
then the real UI).

Load `ezg-figcraft-bridge` (servers, files, `batch`, CLI) and `figcraft-use`
(command rules) first. `<scripts>` is this skill's `scripts/` dir. The runner
uses the Python standard library and `~/.local/bin/figcraft-cli` (override with
`FIGCRAFT_CLI`).

## Files

| File | Role |
|---|---|
| `scripts/figcraft_build.py` | Validates the plan, turns it into FigCraft commands, runs them with `figcraft-cli run` on the file, runs the text ink pass, prints the result. Also `--selftest` and `--emit-batch`. |
| `reference/build-plan.md` | The plan and result contract. |
| `reference/figcraft-ops.md` | How each op maps to FigCraft commands and the trap each step guards. |

## Commands

```bash
# self-test, once per session: builds every op kind in a scratch file, checks it, deletes it
python3 <scripts>/figcraft_build.py --selftest            # prints {"pass": true, ...}

# build a frame into a file on disk (the file is created when missing)
python3 <scripts>/figcraft_build.py --plan <plan.json> --file <doc.figcraft> [--font Family/Style] [--at X,Y] [--result <result.json>]

# commands for the MCP `batch` tool (a file open in the app or in the MCP engine)
python3 <scripts>/figcraft_build.py --plan <plan.json> --emit-batch --page-id <id> [--at X,Y] > batch.json
```

Wrap runs: `perl -e 'alarm 120; exec @ARGV' python3 ...`. The self-test must
pass before a real build. Save the build's result; it maps op ids and
`layerKey`s to node ids.

### Which route

- **File on disk (default).** `--file` builds headless and saves the file. It
  is the only route with the text ink pass, the hash check and the
  component-type check. If the file is open in the app, save it there first,
  build, then reopen it there with `open_file {path, reload: true}`.
- **Live document.** `--emit-batch` prints a command array; send it as
  `batch {commands}` to `figcraft-app` (`mcp__figcraft-app__*` in Claude Code,
  `claude-ssot_figcraft-app` via `call_mcp_tool` in `agy`). It needs
  the page id (`page.list`) and a frame position. No ink pass runs, so text
  sits at its layout box: run the file route when text must sit on its ink box.
  The result is the batch's step array; `as: "o:<op id>"` names each op's step.

## Rules

- **Generated commands, never hand-written.** A change goes into the plan or
  into the runner, then build again.
- **One build, one frame.** The main build is one `figcraft-cli run`, one undo
  step: a failure rolls back every write of it. Fix the plan and run again
  rather than patching the file by hand.
- **Blocking warnings stay blocking.** `NO_STYLE` / `NO_HASH` in the plan stop
  the build unless the producer lists them in `allowWarnings` on purpose.
- **Text is placed by ink box**, not by node origin. The ink pass exports each
  text at 4x, measures the glyph ink with sub-pixel edges, moves the node, and
  measures again; `textDeltas` is that second residual and must be ≤ 0.05 px.
  Strokes and effects go on after the measure, so the ink box excludes them.
- **Fonts arrive from the caller** (`--font` or `plan.font`). No font name is
  written in this skill. A family missing on the machine comes back as a
  `MISSING_FONT` warning; stop and fix it before trusting text geometry.
- **One frame, never its neighbours.** The build places the frame by
  `figcraft-hygiene` S-10 but moves no other node. The caller tidies the page
  afterwards with `figcraft-hygiene`.
- **Images go in as real files.** An image op names a `path` (placed into the
  file during the build) or the `hash` of an image already in the file. An
  unknown hash is refused before anything is written: FigCraft itself accepts
  any hash string and draws a missing image.

## What changed from figma-build

| figma-build | figcraft-build |
|---|---|
| `figma_helpers.js` + `figma_build.js` + `figma_build_gen.py` → one `use_figma` payload | `figcraft_build.py` → FigCraft command steps run by `figcraft-cli run` (or MCP `batch`) |
| `figma_helpers_selftest.js` and `--selftest` (two self-tests) | one `--selftest`: builds every op kind headless and checks geometry |
| `textByInk` reads `absoluteRenderBounds` | FigCraft has no render-bounds read; the ink pass measures exported PNG alpha |
| `rectHash` / `nineSliceFrame` need `getImageByHash` | image ops take `path` or `hash`; the runner checks hashes in the `.figcraft` zip (`images/<sha256>`) |
| `reparentKeepWorld`, `deleteByIds`, `readGeometry` helpers | not needed: `node.create` takes `parent` with parent-relative x/y; `edit.delete {ids}`; `get_node {fields}` |
| `instanceAt` resizes at instance level | `instance.create` then `node.set {width, height}` |
| `upload_assets` placement frames to clean up (P-4) | none: `image.place` loads bytes; the runner deletes its own `_tmp_image` layers in the same step |

## Producers

- `psd-to-figcraft` imports PSD screens into FigCraft.
- Any producer writes the plan JSON and runs the command above. A plan written
  for `figma-build` runs here as is when its image ops carry `path` (or hashes
  of images already in the `.figcraft` file) and its `componentId`, `styleId`
  and `gridStyleId` are FigCraft ids from this file (`component.list`,
  `style.list`).
