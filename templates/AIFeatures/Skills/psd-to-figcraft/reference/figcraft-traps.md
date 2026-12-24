# FigCraft traps

The FigCraft facts this pipeline depends on, each checked on FigCraft 0.18.1
headless (`figcraft-cli run` / `figcraft-cli mcp`). **Symptom** is what you see,
**cause** is why, **rule** is what to do instead.

The PSD-side traps do not depend on the design tool and stay in
`psd-to-figma/reference/figma-traps.md`: P-10, P-11, P-12, P-14, P-15, P-16,
P-17, P-23, P-24, P-27. Read them too. The Figma Plugin API and MCP traps
(P-1 … P-9, P-13, P-18 … P-22, P-25, P-26, P-28 … P-30) map to the rows below
where FigCraft has the same problem; the others have no FigCraft counterpart.

| id | symptom | cause | rule | replaces |
|---|---|---|---|---|
| F-1 | Art or a stroke is cut at a frame edge; `figcraft-hygiene` S-7 fails on a frame you just made. | `node.create` makes every frame, component and component set with `clip: true`. | Pass `props: {"clip": false}` on create, or `node.set {clip: false}`; only a clip-box leaf for a PSD paragraph box keeps clip on. | — |
| F-2 | A script fails with `no such node 5` or builds into the wrong parent. | New ids come from the file's next id in creation order; `page.add`, instance children and placed images take ids too. | Never hard-code ids in a script: read them from each step's result, or let `figcraft-build` name steps (`as`). | P-19 |
| F-3 | A whole `figcraft-cli run` leaves the file unchanged. | A script is one all-or-nothing undo step: one failing step rolls every step back. | Fix the failing step (the error names it) and run again; never write a recovery script that looks for half the nodes. | P-28 |
| F-4 | `node.create` fails: `unknown parameter visible`. | `node.create` takes only `type, x, y, width, height, parent, index, name, text, characters, path, points, closed, props, select`; every other property goes in `props`. | Put `visible`, `clip`, fills, effects, constraints … in `props`. | — |
| F-5 | An effect is refused: `unknown properties: offsetX, offsetY`. | A shadow's offset is `offset: [x, y]`. | Write `{"type": "innerShadow", "offset": [0, -8], "radius": 0, "color": "#00000040"}`. | — |
| F-6 | Adding, removing or grouping a layer inside an instance is refused ("edit its main component, or detach"). | Instance children keep the master's structure. | Change the master, or override the instance's own layers (characters, fills, visible); never add art inside an instance. | P-2 |
| F-7 | A rect's image is missing or a placeholder after the build. | FigCraft accepts any hash string in a fill and draws a placeholder; the image exists only once its bytes are in the file (`images/<sha256>` in the archive). | Image ops carry `path` (`figcraft_images.py paths`); `figcraft-build` refuses a hash the file does not hold. | P-25, P-26, P-4 |
| F-8 | A text's ink box cannot be read from the layer JSON. | FigCraft reports no render bounds. | Measure ink by export (`figcraft-build` ink pass, used by `figcraft_extract.py`). | P-12 (the read, not the PSD side) |
| F-9 | An extract or audit sees part of a big screen. | `get_node` / `inspect_document` cut a tree larger than `maxBytes` and mark it `truncated`. | Ask with a large `maxBytes` (the scripts ask for 64–256 MB) and refuse a cut tree. | P-9 |
| F-10 | The app shows an old version after a headless build, or a save in the app overwrites the build. | A headless session works on its own copy of the file; the app holds its own. | One writer per file. Save in the app before a headless build; reopen with `open_file {path, reload: true}` after. | P-3 |
| F-11 | A child lands at the wrong place in a group. | `x`/`y` are relative to the parent frame, and groups do not count; `absoluteBounds` is in page coordinates. | Position by the nearest frame, or by `absoluteBounds`. | P-1 |
| F-12 | Colours come out wrong. | Commands take colours as `"#RRGGBB"` or `"#RRGGBBAA"` strings; effect colours read back as `{r, g, b, a}` in 0–1. | Write hex strings; read both forms. | P-18 |
| F-13 | A new text is 12 px Inter whatever the plan said. | `node.create` text defaults to Inter Regular 12, auto width. | Set `fontFamily`, `fontStyle`, `fontSize` in `props` (the runner does). | — |
| F-14 | Registry or debt entries with FigCraft ids are refused (`does not match \d+:\d+`). | The shared `registry_add.py` checks Figma ids. | Use this skill's `registry_add.py` / `figcraft_build_save.py`, which take integer ids. | — |
