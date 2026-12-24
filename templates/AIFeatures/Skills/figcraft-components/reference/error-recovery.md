# Error recovery

The FigCraft version of `figma-components/reference/error-recovery.md`. The
protocol is the same; the error table is FigCraft's, from runs on 0.18.1.

## 1. Protocol

A `batch` (default `onError: "abort"`), a `run_command` and a `figcraft-cli run`
are **atomic**: a failing step rolls back every write of the call and the error
names the step. There are no partial nodes to clean up from a failed call.

1. **Stop.** Do not fix and retry in the same breath.
2. **Read the error.** Most name the exact parameter or rule.
3. **Inspect if unclear** — `get_node`, `component.properties`, `inspect_document`.
4. **Fix the steps.**
5. **Retry.**

The costly failure is a call that *succeeds* and produces something wrong: a
silent variant hole, an unbound property on one variant, a set named
`Component 1`. Validate after every create (`scripts/validate.py`).

The scripts here run several saved calls in a row (`variants.py`: build, then
layout; `states.py`: variants, then overlays and layout). If a later call
fails, the earlier one is saved: re-read the file and finish or undo by id.

## 2. Cleanup by id, never by name

Never delete by name prefix: it matches masters a person made by hand.
`scripts/cleanup.py --file F --ids <ledger ids>` removes exactly those ids,
refuses anything on the Screens page and any component or set with live
instances, and reports `missing` ids. Live, the same is `edit.delete {ids}`
after the same checks (`component.list` gives `instances` per component).

## 3. Check before create

Every create is idempotent or it is a bug. `component.list` (name, type, page)
before every create; `scripts/variants.py` and `scripts/promote.py` return
`{existed: true, id}` instead of making a second one.

## 4. State ledger

Long component work outruns the context window. Write the ledger to disk in the
session scratchpad and re-read it at the start of every turn.

```json
{
  "runId": "components-<date>",
  "file": "<abs path>.figcraft",
  "phase": "states",
  "sets": {
    "Button": { "id": 13, "axes": ["Color"], "statesAdded": false }
  },
  "created": [],
  "pendingValidation": ["Button"],
  "done": ["audit"]
}
```

Node ids are integers per file and stay stable in the file across saves.
Never reconstruct an id from memory: every id comes from a return value or a
fresh read.

## 5. Resume

At session start, or after context truncation, run `component.list` and
`scripts/coverage.py` on `Components` and `Icons`, then reconcile against the
ledger. A headless MCP session starts empty after a restart: reopen the file
from disk (`open_file`).

## 6. Error table

| Error | Cause | Fix |
|---|---|---|
| `unknown variant property State` (`component.addVariant`) | The base's name has no `State=` | Name it `State=Default` first |
| `command component.combineVariants is not available right now: select components only` | A non-component in `ids` (often an instance made by `edit.duplicate` of a main) | Make variants with `component.addVariant`, or pass only main components |
| `A layer's position comes from the main component in an instance` | `x`/`y` on a child of an instance | Edit the master; per-instance size or position is a variant |
| `$ref "x" names no step` | A batch reference to a step name that does not exist | Use the `as` names the error lists; read a set id from `component.properties` (`field: "set"`) |
| `invalid parameters for node.create: fills must be paints or colours` | A paint in the wrong shape (e.g. an image crop as an object) | Image crop is `[a, b, c, d, e, f]` |
| `limit must be an integer from 0 to 10000` (`node.find`) | A limit above 10000 | Page through large files |
| `isn't a scope for color variables` | Wrong scope id for the variable type | Use the scope ids in `figcraft-tokens/reference/token-taxonomy.md` |
| Instance shows the wrong variant, no error | A hole in the variant matrix | `scripts/validate.py`; add the missing variant |
| A text property does nothing on some variants | Property added after the variants existed | `component.bindProperty` on each variant's layer |
| Set description reads back empty | `get_node` does not report a set's description | Read it with `fc_read.descriptions` |
| `can't reach the FigCraft app` at MCP start | The attached app is not running with `--control` | Tag the owner (`ezg-figcraft-bridge` Rule 2) |

## 7. Recovery by phase

**Audit fails.** Read-only. Re-run with a narrower page; the page may be large.

**A master is half built.** A failed call wrote nothing. If an earlier call
created the master and a later one failed, delete by the ids in the ledger
(`scripts/cleanup.py`) and rebuild.

**States half applied.** `scripts/states.py` makes the variants in its first
saved call and the overlays in its second. If the second failed, the set exists
without overlays: re-read it and add the overlays by hand from the recipe, or
delete the new variants by id and re-run on the Default master (the script
refuses a master already in a set).

**Promotion half applied.** Some screen copies are instances and some are not.
Finish the swap (`scripts/promote.py adopt --apply` on the rest) rather than
reverting, then run the screen verify pass. If verify fails, the master's
geometry is wrong; fix the master, not the instances.

**Description or binding failed.** Deterministic and cheap. Re-run; both are
idempotent.
