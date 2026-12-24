# Error recovery (FigCraft)

> Part of the [figcraft-generate-library skill](../SKILL.md).

## 1. Core protocol

A `batch` (default `onError: "abort"`), a `run_command` and a `figcraft-cli run`
are **atomic**: a failing step rolls back the whole call, and the error names
the step and the parameter. Nothing partial is left behind.

1. Stop. 2. Read the error. 3. Inspect if unclear (`get_node`, `variable.list`,
`component.list`). 4. Fix the steps. 5. Retry.

`onError: "continue"` rolls back only the failed step and returns
`{step, command, ok, result | error}` per step: use it only for independent
steps (e.g. many `variable.update` calls), never for a chain built with `$ref`.

The scripts here (`tokens.py`, `doc_page.py`) are one atomic run each.
`figcraft-components/scripts/variants.py` and `states.py` save twice (build,
then layout); see `figcraft-components/reference/error-recovery.md`.

## 2. ID-based cleanup

Never delete by name prefix: it matches nodes a person made.
`scripts/cleanup.py --file F --nodes <ids> --variables <ids> --collections <ids>`
removes exactly the ledger ids and reports `missing`. Deleting a variable keeps
the values on bound layers and gives its aliases its values; deleting a
collection deletes its variables.

## 3. Check before create

| Asset | Check |
|---|---|
| Collection, variable | `variable.list` by name (`tokens.py` does it) |
| Page | `page.list` by name (`doc_page.py` does it) |
| Component, set | `component.list` by name and page (`variants.py` does it) |
| Style | `style.list` by name |

## 4. State ledger

Write it to the session scratchpad (`<scratchpad>/design-system-state-<RUN_ID>.json`)
and re-read it at the start of every turn:

```json
{
  "runId": "ds-build-001",
  "file": "<abs path>.figcraft",
  "scope": "single-component",
  "step": "component-button",
  "entities": {
    "collections": {"Primitives": "VariableCollectionId:1"},
    "variables": {"color/bg/primary": "VariableID:4"},
    "pages": {"Button": 2},
    "components": {"Button": 13}
  },
  "pendingValidations": ["Button:screenshot"],
  "completedSteps": ["discovery", "foundations/verified"]
}
```

Ids: nodes are integers per file; variables `VariableID:<n>`, collections
`VariableCollectionId:<n>`, styles `S:<n>`. They stay stable in the saved file.

## 5. Resume

1. `python3 <scripts>/inspect.py --file F` — names of pages, collections,
   variables, styles, components.
2. Rebuild the `{name: id}` map from it; compare with the ledger file.
3. Resume at the first step whose outputs are missing or unvalidated.

A headless MCP session that restarted holds no documents: `open_file {path}`
again. In the attached app, check `doc.list` for the file's `dirty` flag first.

## 6. Error table

| Error | Cause | Fix |
|---|---|---|
| `invalid parameters for <command>: ...` | Wrong key or type; the message lists the known keys | Fix every listed parameter |
| `$ref "x" names no step` | Reference to a missing `as` name | Use a name the error lists |
| `unknown variant property State` | `addVariant` on a base whose name lacks `State=` | Name the base `<Axis>=<Value>` first |
| `select components only` (`combineVariants`) | A non-main in `ids` (`edit.duplicate` of a main makes an instance) | Use `component.addVariant` |
| `isn't a scope for color variables` | Scope id not valid for the type | Use the scope table |
| `A layer's position comes from the main component in an instance` | Moving an instance child | Edit the main component |
| `can't open <file>` | `--in` on a file that does not exist | Create it first (`run` without `--in`, with `--out`) |
| `can't reach the FigCraft app` | Attached server, app not listening | Tag the owner (`ezg-figcraft-bridge` Rule 2) |
| Missing style draws in another face, no error in a batch | Font style not installed | `text.fonts {family}` / `text.missingFonts` before building |
| Instance shows the wrong variant, no error | Hole in the variant matrix | Add the variant; validate the axis product |

## 7. Recovery by asset type

**Variables.** `tokens.py` is atomic and idempotent: fix the spec, run again.

**Pages and documentation.** `doc_page.py` refuses an existing page: delete the
broken page by id (`cleanup.py --nodes <page id>` does not take pages; use
`page.delete {id}`) and run again.

**Components.** A failed `batch` left nothing. If a later step of a script
failed after an earlier save, finish by hand from the ledger or delete the new
ids and re-run.

**QA or Code Connect.** Both are re-runnable: `codeConnect.set` replaces the
link for that language.
