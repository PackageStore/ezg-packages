---
name: psd-to-figcraft
description: Import a Photoshop screen into the project's FigCraft design file (`.figcraft`) as editable layers — art as PNG image layers, text as real FigCraft text — then prove it matches the PSD numerically. Use when asked to "import a PSD to FigCraft", "bring this PSD screen into FigCraft", "add a screen from Photoshop to the .figcraft file", or whenever a .psd under the project's PSD source directory must become a FigCraft frame. Also use before editing an already-imported FigCraft screen, because it defines the naming, 9-slice, component-reuse and verify contracts that edit must not break. PSD to Figma uses psd-to-figma.
---

# PSD → FigCraft import

Import a PSD screen into the project's `.figcraft` file as editable layers — art
as PNG image layers, text as live `TEXT` — then prove it matches the PSD
numerically. The FigCraft counterpart of `psd-to-figma`: same settings file,
same data tables, same build plan, same numeric gate. Only the steps that touch
the design file change.

> Structural and visual contracts live in the `figcraft-hygiene` skill; PSD
> authoring rules in `psd-to-figma/reference/psd-authoring-contract.md`. This
> skill adds the FigCraft steps, the commands, and the numeric tier.

Adding a screen means adding an entry to `screens.json`, not writing a new
generator. `<p2f>` is `.claude/skills/psd-to-figma/scripts` (the PSD-side
stages, shared, unchanged); `<fc>` is this skill's `scripts/`; `<data>` is the
project's data dir; `<key>` is a screen key from `screens.json`. Run each script
as `python3 <dir>/<name> --data-dir <data>` (`python3` = `psd-to-figma`'s
`.venv` for the PSD stages).

## Before anything

1. `psd-to-figma/.venv/bin/python3` — create it with `python3 -m venv .venv &&
   .venv/bin/pip install -r scripts/requirements.txt` in `psd-to-figma` if
   missing. `psd-tools` is not in the system Python.
2. `figcraft-cli` at `~/.local/bin/figcraft-cli` (skill `ezg-figcraft-bridge`).
   Load `figcraft-use` before any hand-made FigCraft write.
3. One writer per `.figcraft` file: the build writes the file on disk headless.
   When the FigCraft app has the file open, save there first and reopen it after
   the build with `open_file {path, reload: true}`.
4. Read `reference/figcraft-traps.md` before writing any FigCraft build or
   grouping step.
5. Never run a script that opens, saves or closes a PSD the owner has open in
   Photoshop: one wiped their edit history. Duplicate the document and work
   from the copy. Never leave your own PSD edits unsaved, and export what is
   visible (the merged result), not older PNG copies.

## Project settings

The same `<data>/psd2figma.json` as `psd-to-figma` (its *Project settings*
table holds every key). The shared PSD-side scripts read the `figma.*` keys by
those names, so in a FigCraft project they hold FigCraft values:

| Key | In a FigCraft project |
|---|---|
| `figcraft.file` | the `.figcraft` design file, relative to `<data>` (new key; the extractor and the build read it) |
| `figma.pages` | page id → name of the FigCraft file (`page.list`) |
| `figma.gridStyleId` | the FigCraft grid style id (`S:<n>`, `style.create {type: "grid"}`) |
| `figma.fonts.body` / `.condensed` | the font family and style as FigCraft lists them (`text.fonts`) |
| `figma.fileKey` | unused by the FigCraft steps |

Ids in every table (`component_ids.json`, `nine_slice.json`, `node_ids*`,
`style_ids*`, `accepted_debt.json`) are FigCraft ids: layer ids are integers
(`"12"`), style ids `S:<n>`. Figma ids from a Figma import never match a FigCraft
file; a screen moved from Figma is re-registered.

## Pipeline

| Stage | Brief | What it runs |
|---|---|---|
| Data | `psd-to-figma/reference/briefs/data.md` | `<p2f>/psd_manifest.py [--strict]` → `psd_manifest.json` |
| Lint | same | `<p2f>/psd_lint.py` |
| Art | `psd-to-figma/reference/briefs/art.md` (upload part: below) | `<p2f>/psd_export_pngs.py`, `<p2f>/psd_export_icons.py`, `<p2f>/nine_slice_detect.py`, then `<fc>/figcraft_images.py hashes` |
| Components | skill `figcraft-components` | masters in FigCraft; record each with `<fc>/registry_add.py component` |
| Plan | `psd-to-figma/reference/briefs/screen-build.md` | `<p2f>/build_plan_gen.py --keys <key>`, then `<fc>/figcraft_images.py paths --plan <plan>` |
| Build | skill `figcraft-build` | `figcraft_build.py --plan <plan> --file <design>.figcraft --result <result.json>`, then `<fc>/figcraft_build_save.py --in <result.json>` |
| Extract | — | `<fc>/figcraft_extract.py [--keys <key>]` → `figma_extract_<key>.json` |
| Gate | `psd-to-figma/reference/briefs/gate.md` | `<p2f>/verify_figma_vs_psd.py --json [--learn-ids]`, then `figcraft-hygiene/scripts/audit.mjs --project <project.json> --file <design>.figcraft --screens <frame> --fail-on block` |

**Upload has no FigCraft step.** FigCraft stores an image under the SHA-256 of
its bytes (`images/<sha256>` in the `.figcraft` archive; checked by the tests),
so `figcraft_images.py hashes` writes `image_hashes.json` (stem → sha256) from
the exported PNGs with no network, and `build_plan_gen.py` emits no `NO_HASH`.
`figcraft_images.py paths` then adds each PNG's `path` to the plan's image ops,
and `figcraft-build` places the image into the file during the build.

**The runner.** `<p2f>/pipeline.py --data-dir <data> run --stages
lint,manifest,export,icons,borders,plan` runs the PSD-side stages with their
stamps and diffs. Its `extract` stage calls the Figma REST extractor, so run
`<fc>/figcraft_extract.py` instead, then `pipeline.py run --stages gate`. Hashes,
plan paths, build and build-save stay manual, as upload and build do in
`psd-to-figma`. State and checkpoints: `psd-to-figma/reference/checkpoints.md`.

Build **components first, screens second** — a screen is assembled from
instances, never loose art. Record every component, 9-slice and style through
`<fc>/registry_add.py` (the shared `registry_add.py`, taking FigCraft ids); see
`psd-to-figma/reference/component-registry.md`.

## Locked decisions

The locked decisions of `psd-to-figma` hold as written (hybrid PNG art + real
text, one fixed frame size, hidden layers skipped and logged, node names from
`node_names.json`, one font family, a local grid style, the manifest as single
source of truth, collisions fail loud, fill opacity as data, generated builds,
reuse from data, ids over names, a flat source stays flat, raster art stays
available, containers hug their content). In FigCraft terms:

- **Build with the tested runner**, never hand-written commands — `figcraft-build`'s
  `figcraft_build.py`, self-tested once per session with `--selftest`.
- **Font SSOT.** Every TEXT carries `fontFamily`/`fontStyle` = `figma.fonts.body`
  and binds a text style recorded in `styleIdFiles`. A violation is a bug, never
  debt.
- **Clip off by default.** FigCraft creates frames with clip on; only a PSD
  paragraph box kept as a clip-box leaf (`clipLeafNames`) clips.

## Verify

The bar is the `psd-to-figma` bar: **0.00 px art, 2.00 px text ink, 0
unmapped**, zero font/style violations, and `figcraft-hygiene` `audit.mjs`
exiting 0. `verify_figma_vs_psd.py` reads `figma_extract_<key>.json` and does
not care which tool wrote it; its pins, `PIN_STALE`, `--learn-ids` and
`name_map.json` work as in `psd-to-figma` (*Verify* and
`reference/contracts.md`).

Text ink: FigCraft reports no render bounds, so `figcraft_extract.py` measures
each text's ink with `figcraft-build`'s ink pass (the text exported at 4x, its
alpha bounds with sub-pixel edges). The record's `inkX/inkY/inkW/inkH` are that
box in frame coordinates; everything else in the record is read from
`get_node`.

## FigCraft lacks (facts, FigCraft 0.18.1)

- No upload API and no image placement frames: images enter through
  `image.place` (by `figcraft-build`), keyed by SHA-256.
- No render bounds (`absoluteRenderBounds`): ink is measured by export.
- No `figma.mixed`: a text with several styles shows as several
  `textStyleRanges`/`styledRuns`; the extractor writes `MIXED` as the Figma
  extractor does.
- No REST read of the file: `figma_extract_rest.py` (`FIGMA_TOKEN`) has no
  counterpart and is not needed; the file is on disk.
- Layer ids are per-file integers: Figma ids, Figma debt pins and Figma registry
  entries do not carry over.

## References

- `reference/figcraft-traps.md` — FigCraft facts that replace the Figma API
  traps; the PSD-side traps stay in `psd-to-figma/reference/figma-traps.md`.
- `psd-to-figma/reference/` — briefs, contracts, checkpoints, PSD authoring
  contract, component registry, nine-slice: all shared.
- Plan contract and runner → `figcraft-build`. Hygiene → `figcraft-hygiene`.

Tests: `python3 -m unittest discover -s .claude/skills/psd-to-figcraft/tests`
(the live cases run `figcraft-cli` headless and skip without it).

## Definition of done

- `verify_figma_vs_psd.py` meets the bar (`art max 0.00`, `unmapped 0`, zero font/style violations).
- `<p2f>/visual_diff.py` leaves no unexplained region.
- `component_ids.json` and `nine_slice.json` record every node created, with FigCraft ids.
- Every deviation is fixed or pinned with a reason; no probe frame remains.
- Every page written to is tidy, 100 px apart (`figcraft-hygiene` S-10, `tidyCanvas.mjs --mode tidy`).
