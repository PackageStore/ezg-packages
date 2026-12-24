# FigCraft hygiene: reading, running, debt

Detail of `SKILL.md` moved here for its size cap. Read the section you need.

## How it reads FigCraft

`scripts/adapt.mjs` turns FigCraft's layer JSON into the node shape the
predicates read, so the predicates are the same files as in `figma-hygiene`:

| FigCraft JSON | Read as |
|---|---|
| `absoluteBounds` (page coordinates) | `absoluteBoundingBox` |
| `clip` | `clipsContent` |
| `layout.mode` (`horizontal`, `vertical`, `grid`; absent = none) | `layoutMode` |
| `constraints` `left/top`, `right/bottom`, `center`, `leftRight/topBottom`, `scale` | `MIN`, `MAX`, `CENTER`, `STRETCH`, `SCALE` |
| paint `type` `solid`, `image`, `linearGradient` … | `SOLID`, `IMAGE`, `GRADIENT_LINEAR` … |
| effect `innerShadow` with `offset: [x, y]` | `INNER_SHADOW` with `offset {x, y}` |
| `cornerRadius` (number or `[tl, tr, br, bl]`) | `topLeftRadius` … `bottomLeftRadius` |
| `styles.grid`, `styles.text`, `textStyleRanges` | `gridStyleId`, `textStyleId` (empty when mixed or none) |
| `mainComponent`, `mainComponentName` on an INSTANCE | `getMainComponentAsync()` |
| integer `id` | string id (`"12"`) |

The Figma bridge's `lint` tool has no FigCraft counterpart, so the rows it ran
(S-2, S-6, S-9, V-3) are predicates here (`s2-generic.js`, `s6-reuse.js`,
`s9-names.js`, `v3-text-style.js`). S-6 compares a structural signature (type,
size, paints, children) across every target of the run, so audit all screens of
a page together to catch repeats across screens.

FigCraft does not report render bounds (Figma's `absoluteRenderBounds`), so V-6
measures text by its layer box, and a text box wider than its glyphs counts by
the box. For a text-in-button verdict measure the glyph ink: in FigCraft from an
exported PNG's alpha (`figcraft-build` ink pass), in the engine from the glyph
quads (`figcraft-to-unity/references/engine-to-design.md` §Capture).

### Reading a design file outside the gate

`figcraft-cli convert <file> <out.json>` gives the whole file as JSON with no app. Checked on real UI work:

- The output path is positional, not `-o`. Check the output file's time is after the run before reading it: an old JSON at the same path gives wrong answers.
- `nodes` is a flat id map with a `parent` on each node: walk `parent`, not `children`, to find a text's frame. A rotated node's transform origin is its corner: get its centre from the matrix (x' = a·px + c·py + tx) before judging centring.
- Floors and fit: every text `font_size`, `runs[*].style.font_size` included (inline size tags); kit parts carry their own sizes. A text box twice its line height wrapped. A label instance with a `resizing` override keeps the master's x / y: check its centre against its button on every screen by script.
- An override is a property named in the child's `overrides`. Count overrides per layer per master; the same override on most instances means the master default is wrong.
- Library origin: map an instance's `component` id through `libraries.components[].ids` to the library key and version. An instance whose component id is in neither `nodes` nor `libraries` points to a stale local copy. Before diffing a library copy against its master, strip the `<libraryKey>:` prefix from bound and style ids; what still differs is real drift.
- A master change counts as landed only when every file holding that library took the update (count the changed property per file), no instance keeps a `size` override with the old size, and the same layer has one x / y / w / h on every sibling state variant.
- Detached copies: group each screen's non-instance frames by name with trailing digits collapsed, plus their child tree; three or more where a master exists is a detached copy, and so is a top-level child tree that matches a master's. An icon whose image hash equals a master's image but is not its instance is a raw copy. S-6 misses both.
- A base version of a file kept in git LFS: `git show <sha>:<file> | git lfs smudge > old.figcraft`, then convert both and compare per top frame (or unzip and read `document.json`, x / y = `transform[4]` / `[5]`). Text moved in a batch is proved this way: outside the rebuilt frames only text transforms may change.

## Running the checks

Build to the rules while you build (name prefixes, grid style, text styles,
auto layout for evenly spaced repeats, clip off), never loosely and repaired
from the findings afterwards: the gate confirms, it does not design.

Asked to check named screens, or whether they are ready to import: run the gate
on those screens only and answer with their blockers. Name page-level findings
(canvas spacing, stale debt) once, and never fix other screens unasked.

A run that created or moved masters (a build, a sync script, a promotion into a
component) also audits the whole page that holds those masters, not only the
screens it built: one `--jobs` entry `{ "name": "masters", "page": "<that page>",
"rules": ["S-10"] }` per such page. Page-scope rows run only on pages that hold
a target, so a screens-only run never sees the masters page: a script that drops
new masters into one row of a section and never grows it leaves overlaps and a
long strip there that no screen audit reports.

The engine reads the file through the FigCraft MCP server (`figcraft-cli mcp`).
Three sources:

| Source | Flag | When |
|---|---|---|
| A `.figcraft` file on disk, headless | `--file <x.figcraft>` (or `file` in `project.json`) | A worker's file, CI, any file no app has open with unsaved changes |
| The running FigCraft app | `--attach [port]` (default 7980), `--document <id or path>` | The file the owner or another session has open; unsaved changes are seen |
| A JSON dump | `--from-json <inspect.json>` | Offline: an `inspect_document {allPages: true, depth: 1000}` result saved to disk |

A headless run reads what is saved on disk. When the file is open in the app
with unsaved changes, audit with `--attach`, or save first.

```
node .claude/skills/figcraft-hygiene/scripts/audit.mjs --project <project data>/project.json \
  [--file <x.figcraft> | --attach [port] | --from-json <dump.json>] [--document <id|path>] \
  (--screens A,B | --page <name> | --nodes 12,34 | --jobs <jobs.json>) \
  [--rules S-3,V-5] [--fail-on block|any|none] [--json <out>]
```

| Use | Flags |
|---|---|
| Pre-flight | `--fail-on block --rules S-1,S-2,S-3,S-4,S-5,S-6,S-7,S-8,S-9,S-10` (the tier 1 rows) |
| Post-flight | `--fail-on block`, all rows |
| Audit | `--fail-on none`, all rows: report only |

`project.json` keys: `screensPage` (the page whose frames are screens),
`debtDir`, `file` (optional default source), `debtKey` (the debt file's name;
defaults to the `.figcraft` file's base name), `grid` (`frame {width, height}`,
`columnEdges`, `columnWidth`, `safeBottom`, optional `styleId`),
`nineSliceRegistry`, `ruleParams`, `boundNamePattern`. Relative paths resolve
from the `project.json` folder.

`--screens` targets frames by name on the screens page; `--page` targets every
frame of a page. Both see the frames directly on the page and the frames inside
its sections, at any section depth. `--nodes` targets layer ids. Page-scope rows
(S-10) run once for each page that holds a target.

`--jobs` runs several audits over one connection. `jobs.json` is an array; each
job has a `name`, exactly one of `screens`, `page`, `nodes`, and optionally
`rules` (else `--rules`) and `json` (that job's result file):

```json
[
  { "name": "screens", "page": "Screens", "json": "out/gate-screens-page.json" },
  { "name": "canvas", "nodes": ["2"], "rules": ["S-10"] }
]
```

Each job prints `job <name>` and its own summary. A job whose targets are not
found reports a config error and the next job still runs. The exit code is the
highest code of the jobs; `--json` then holds `{jobs: [...]}`.

**Many sessions.** Each headless `figcraft-cli mcp` is its own engine session on
its own copy of the file, so audits never wait on each other; FigCraft has no
lanes. Two sessions that write the same `.figcraft` file overwrite each other on
save: one writer per file, or work through the one running app (`--attach`).

**Large trees.** `get_node` cuts a subtree that does not fit `maxBytes` and marks
it `truncated`. The engine asks for 64 MB and refuses a cut tree (exit 3)
instead of checking part of it.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | The policy passed |
| 1 | Findings failed the `--fail-on` policy |
| 2 | Usage, config or debt-file error, including an unknown debt code or a target not found |
| 3 | FigCraft is not reachable, the file cannot be opened, or a tree came back cut |

Every finding has the shape `{rule, nodeId, name, path, detail}`, where `rule`
is the table id such as `S-3` and `nodeId` is the FigCraft layer id as a string.

### Tidy the canvas

```
node .claude/skills/figcraft-hygiene/scripts/tidyCanvas.mjs \
  (--file <x.figcraft> | --attach [port]) [--document <id|path>] --page <name|id> \
  [--mode check|tidy] [--save]
```

Run it on every page the workflow wrote to, the page of each master it created
or moved included. `check` (default) prints the S-10 result and exits 1 when it
fails. `tidy` moves
each misplaced master into its family section (`create_node` section,
`node.reparent`), deletes empty sections (`edit.delete`), packs every section from
100 px padding and fits it (`node.set` width/height), then packs the page, each
pass one `batch` (one undo step), and checks again. Headless, `--save` writes the
file; attached, the app holds the change until someone saves.

## Debt

Known, accepted findings live in `<debtDir>/<debtKey>.json`. The engine
subtracts them before applying the policy.

An entry is `{rule, nodeId, code, note, issue?}`. `code` must be listed in
`debt-codes.json`:

| Code | Meaning |
|---|---|
| `remote-library` | Node is in a library component copied into the file, so we cannot change it here. |
| `art-group` | Imported art group kept as one unit. |
| `mixed-font` | Text with mixed styles cannot bind one text style. |
| `no-registry` | No registry entry exists yet. |
| `pinned-geometry` | Geometry is pinned to its source and must not move. |
| `designer-intent` | The designer confirmed the deviation. |
| `other` | Anything else. It needs a non-empty `issue`. |

An entry with no matching finding is reported as stale and does not fail the
run. An unknown code fails the run (exit 2). FigCraft ids are per file: debt
moved from a Figma file's debt list does not match a FigCraft file's ids; write
it again against the FigCraft ids.

An importer marker in a layer name (a bridge's `[ignore]` tag) breaks S-9 naming on purpose: write one debt line (rule `S-9`, the node id, code `other`, the marker in `issue`) and never rename the layer.

## Failure handling

| Failure | Action |
|---|---|
| Blocking finding | Fix the node the finding names (skill `figcraft-use`), then run the same command again. |
| S-7 on a node you just made | FigCraft made it with clip on: `set_properties {clip: false}`. |
| S-10 (Tidy canvas) | Run `scripts/tidyCanvas.mjs --mode tidy` on the page, then check again; on a page kept as laid out (`designer-intent`), report it only. |
| Warning (`blocks: no`) | Reported, never fails. Fix it when the workflow touches that node. |
| Accepted deviation | Add a debt entry with a code. Do not pad the entry's note to hide a fixable defect. |

A first pass over a file full of findings fixes the safe ones first: clip off
where nothing overflows, names, a loose popup moved into one container; then
tidy every page. On a legacy file the safe pass is narrower: attach the grid
style to every screen, turn clip off only where nothing overflows, rename only
nodes no sync script reads, and list the rest as debt instead of fixing it.

## Adding a rule

1. Add a row to `rules.json` with `id`, `title`, `scope`, `engine` (`eval` or `script`), `blocks`, `fix` and `params`.
2. For `engine: eval`, add `predicates/<file>.js` (it reads the adapted node shape above) and a test `tests/<file>.test.mjs` with the harness in `tests/harness.mjs`. A field the adapter does not map yet goes into `scripts/adapt.mjs` with a case in `tests/adapt.test.mjs`.
3. Add the rule to the tier table above. `tests/check_skill_doc.py` fails until the row and its `Blocks` value match.

Tests: `node --test .claude/skills/figcraft-hygiene/tests/*.test.mjs` and
`python3 .claude/skills/figcraft-hygiene/tests/check_skill_doc.py`. The live
tests run `figcraft-cli` headless on `tests/fixtures/shop.figcraft` and skip when
it is not installed.
