---
name: figcraft-generate-library
description: "Build or update a multi-theme web / mobile-app code-driven design system in FigCraft (.figcraft files) from a codebase: Primitives + Aliases variable collections, Light/Dark modes, scopes and CSS codeSyntax, text and effect styles, component libraries with variant sets, properties and variable bindings, foundations documentation, Code Connect, and reconciling code with FigCraft. Use when the user wants a code-driven multi-theme FigCraft library, theming, foundations docs, or Code Connect. Do NOT use for Unity / single-theme game UI files — use figcraft-tokens + figcraft-components instead. Load figcraft-use for command rules. Figma files use figma-generate-library."
---

# Design system builder — FigCraft (web / mobile-app libraries)

The FigCraft counterpart of `figma-generate-library` for **code-driven,
multi-theme web and mobile-app** libraries (Primitives + Semantic aliases,
Light/Dark modes, `codeSyntax.WEB`, Code Connect).

> **Unity / single-theme game UI files:** do **not** use this skill — use
> `figcraft-tokens` + `figcraft-components` instead (single `Semantic`
> collection, literal values, no `codeSyntax`, fixed `Screens`/`Components`/`Icons`
> pages). Never mix the two flows.

**Prerequisites:** load `ezg-figcraft-bridge` and `figcraft-use` for core
FigCraft mechanics (`batch`, `$ref`, `save_file`/reload, `#RRGGBB`, fonts,
`file.saveVersion` ban, no-captures). `<scripts>` is this skill's `scripts/`
dir (`figcraft-cli run`, shares `figcraft-tokens/scripts/fc_read.py`; most
support `--emit-batch`).

---

## 1. Scope and completion contract

Before the first mutation, choose one primary scope and record its deliverables
and acceptance checks. Do not silently promote a narrow request into a full
library.

| Requested scope | Required work | Excluded unless requested or necessary |
|---|---|---|
| **Tokens / foundations only** | Requested variables, modes, scopes, code syntax, styles, and any requested specimen sheet | Components, component pages, Code Connect, full-library navigation |
| **Single component or family** | Reuse compatible foundations; create only missing tokens the component needs; build the requested variants, properties and bindings; validate | Unrelated foundations, other components, full file skeleton, broad documentation or audits |
| **Full library / design system** | Discovery, foundations, file structure, requested component inventory, documentation, integration, final QA | Work outside the agreed v1 inventory |
| **Reconciliation / update** | Diff code and FigCraft, then update only affected tokens, styles, components, docs and dependents | Rebuilding valid assets or expanding the library |

Post one concise scope-and-acceptance checklist before mutations, update at
meaningful boundaries, and finish with one summary of what was created or
changed, the validation evidence and open limitations.

Batch related steps when the batch stays safe to retry. Split at page
boundaries, hard-to-recover mutations, or for a targeted retry after a real
failure. Keep mutations sequential. Use the evidence writes return (ids,
counts, names, bounds); audit again only when evidence is missing or stale.
One visual review per coherent composition phase, one post-fix screenshot only
after a targeted visual fix.

### Definition of done

Stop when all hold for the chosen scope:

- The deliverable covers the locked inventory and is faithful to the source of
  truth, with the requested variant/state coverage, assets and review examples.
- For component tasks, main components and construction assets stay outside the
  review frame; the requested states show as instances in one compact frame.
  Look at that frame at normal scale and repair clipped, truncated,
  low-contrast, empty, misplaced or detached content.
- Variable scopes, aliases, code syntax, component properties, variants and
  bindings are verified.
- The artifact passes structural and visual validation; requested content is
  fully visible unless clipping is intentional.
- Placeholders are replaced when the source has the asset; temporary instances,
  test frames, abandoned artifacts and stray nodes are removed. No screenshot or
  capture goes into the file.
- No known defect or open decision blocks the acceptance checks.

Extra documentation, components, Code Connect, accessibility sweeps or audits
are follow-up work unless the scope requires them. Once done, stop.

### Scope changes

Update the scope and checklist; keep verified work; run only newly applicable
steps.

---

## 2. Scoped workflow

Every scope starts with focused discovery (`references/discovery-phase.md`):
read the relevant code, inspect the FigCraft file
(`python3 <scripts>/inspect.py --file F`), check libraries
(`library.list {assets: true}`), and settle code/FigCraft conflicts before
mutating. Lock the inventory, then run only its path.

### Tokens / foundations

1. Write the token spec and run `python3 <scripts>/tokens.py --spec tokens.json --file F`
   (collections, modes, primitives, aliases, scopes, code syntax, descriptions).
2. Create text and effect styles (`style.create`, `style.bind`).
3. A specimen page only when requested (`scripts/doc_page.py`).
4. Validate counts, mode values, aliases, scopes, code syntax and styles; stop.

### Single component or family

1. Reuse compatible local or library variables and styles; create only the
   missing foundations. For repeated roles, create or reuse a shared text or
   effect style and apply it to every matching node.
2. Build the base, variants, properties, bindings and dependencies
   (`references/component-creation.md`, `figcraft-components/scripts/variants.py`).
3. A dedicated page when the file's convention or a requested showcase needs it;
   otherwise the existing component area.
4. Validate variant count, properties, bindings, applied style ids, structure
   and look; stop.

### Full library / design system

1. **Discovery:** lock the token and component inventory; print the gap analysis.
2. **Foundations:** collections, variables, aliases, scopes, code syntax, styles.
3. **File structure:** the agreed cover, getting-started, foundations and
   component pages plus requested documentation (`scripts/doc_page.py`).
4. **Components:** the agreed inventory in dependency order, with properties,
   bindings, documentation and validation.
5. **Integration and QA:** Code Connect for the agreed components
   (`references/code-connect-setup.md`); audit naming, scopes and bindings;
   visually validate every agreed page. Publish when asked: `library.publish`
   (save the file so other files see it) or `library.publishToServer`.

### Reconciliation / update

1. Inventory existing assets and find the exact drift from code.
2. Update affected assets in place, keeping valid names, ids, bindings and
   library structure.
3. Validate the changed assets and their known dependents; stop.

If an acceptance check fails, fix that defect before continuing. Never
substitute fake assets, approximate typography, broken interactions or
unverified state.

This skill's workflow, validation rules and definition of done take precedence
over the references. Load only the references the chosen path needs.

---

## 3. Critical rules

**FigCraft basics** (from `figcraft-use`, enforced here too):

- Every change is a command: `batch {commands}` for several steps as one undo
  step, chained with `as` and `{"$ref": name}`. No JavaScript runs in the file.
- Keep every returned id (nodes are integers per file; `VariableID:<n>`,
  `VariableCollectionId:<n>`, `S:<n>`) and return all created ids to the ledger.
- `page.select {id}` before creating on a page; a new layer goes to the current
  page unless a `parent` is given.
- Colours are `#RRGGBB` / `#RRGGBBAA` hex strings (not 0–1 floats).
- Fonts: check with `text.fonts {family}` or `text.missingFonts` before
  writing text; a missing style draws in the nearest face without an error in a
  batch.

**Design-system rules:**

1. **Foundations before dependent components.** Reuse compatible variables and
   styles; create missing ones before the component that needs them.
2. **Inspect before creating** (`inspect.py`, `component.list`, `variable.list`,
   `style.list`). Match the file's conventions.
3. **Match the file's component organization** — usually one page per component
   in a full library; a single component may use the existing area.
4. **Bind visual properties to variables** by default — fills, strokes,
   padding, radius, gap (`variable.bind`). Exceptions: deliberately fixed
   geometry (icon pixel grid, static dividers).
5. **Scopes on every variable** — never all scopes. Background
   `FRAME_FILL, SHAPE_FILL`; text `TEXT_FILL`; border `STROKE_COLOR`; spacing
   `GAP`; radii `CORNER_RADIUS`; primitives `[]` (hidden).
6. **Code syntax on every semantic variable** the code uses — WEB with the
   `var()` wrapper: `var(--color-bg-primary)`; ANDROID and iOS without a wrapper.
7. **Alias semantics to primitives** — a value `{alias: <primitive>}`; never
   duplicate raw values in the semantic layer.
8. **Lay variants out after creating them** — FigCraft stacks them in one
   column and names the set `Component 1`; `variants.py` lays out and names.
9. **`instanceSwap` for icons** — never a variant per icon. Cap the matrix at 30
   combinations; split above it.
10. **Deterministic naming** — consistent, unique names for idempotent cleanup
    and resume; ids in the ledger.
11. **No destructive cleanup** — delete only ledger ids (`scripts/cleanup.py`),
    never by name match.
12. **Validate from evidence before proceeding** — never build on unvalidated
    work. One structural audit per coherent phase only when needed; one visual
    review per composition phase, one post-fix screenshot after a visual fix.
13. **Never parallelize writes** to one file; in the attached app, one writer.
14. **Never invent ids** — read them from the ledger or a fresh read.
15. **Use the scripts** — `tokens.py`, `doc_page.py`, `figcraft-components`
    `variants.py` / `validate.py` — instead of long hand-written batches.
16. **Add component properties before variants**, or bind each variant's layer
    with `component.bindProperty`: a property added after the variants binds
    only the layer it was added on.
17. **A variant hole is silent** in FigCraft (an instance gets a near variant);
    validate the axis product.

---

## 4. State management (long workflows)

Do not store workflow state on design objects. Use deterministic names and the
exact returned ids in a state ledger written to the session scratchpad
(`design-system-state-<RUN_ID>.json`), re-read at the start of every turn.
Shape and resume protocol: `references/error-recovery.md` §4–5.

| Entity | Stable identity | Existence check |
|---|---|---|
| Pages | name + ledger id | `page.list` |
| Components and sets | name + ledger id | `component.list` |
| Variables, collections | name within collection | `variable.list` |
| Styles | name | `style.list` |

**Idempotency check** before every create: by name and ledger id; if it exists,
skip or update.

**Continuation prompt** for a new chat:
> "I'm continuing a design system build in FigCraft. Run ID: {RUN_ID}. File: {path}. Load the figcraft-generate-library skill and resume from the last completed step."

---

## 5. Library discovery — reuse decision

FigCraft has no `get_libraries` / `search_design_system`. `library.list {assets: true}`
lists the enabled libraries with their components, styles, collections and
variables; match names there and in the local inventory. Only when both are
empty record "no design system assets available".

**Reuse if** the property API matches, the token model is compatible, the
naming matches, and the asset is editable or usable as a linked copy.
**Rebuild if** the API or token model is incompatible or you cannot change it.
**Wrap if** the look matches but the API does not: place the library component
(`library.import`, then `instance.create`) inside a new wrapper component and
expose a clean API.

**Priority:** local existing → enabled library (`library.place`,
`library.importVariable`, `library.applyStyle`, `library.extendCollection`) →
a library file the user points to (`library.add {path}`) → create new.

---

## 6. Decision forks

Ask when two or more reasonable answers exist and neither the code, the file
nor the locked plan picks one. Present each option with its trade-off and a
recommendation.

| Fork | What to show | Example |
|---|---|---|
| Code ≠ FigCraft on a token or component | Both versions with provenance (file/line vs node) | "Code says `--color-bg-primary = #FFFFFF`, FigCraft has `#FAFAFA`. Which wins?" |
| A library has a close match | Its summary and the gap list | "The library `Button` has no loading state. Wrap it or rebuild?" |
| Scope ambiguity at plan lock | What is in, out, unclear | "`Field` is referenced but not defined. In v1?" |
| A code token with no FigCraft type (durations, easing) | The token and the options | "Keep `motion/fast` as a number variable, or leave it out?" |

If the user rejects an option you built on, fix it before moving on.

---

## 7. Naming conventions

Match the file's conventions. Fresh file: variables `color/bg/primary`,
`spacing/sm`, `radius/md`, `typography/body/font-size`; primitives `blue/500`;
components `Button`, `Input`; variants `Size=Medium, Style=Primary, State=Default`;
page separators: a page named with a leading `-` is a divider.
Full reference: `references/naming-conventions.md`.

---

## 8. Token architecture

| Complexity | Pattern |
|---|---|
| < 50 tokens | One collection, 2 modes (Light/Dark) |
| 50–200 tokens | **Standard:** Primitives (1 mode) + Color semantic (Light/Dark) + Spacing (1 mode) + Typography (1 mode) |
| 200+ tokens | **Advanced:** several semantic collections, 4–8 modes (Light/Dark × Contrast × Brand); FigCraft also has extended collections (`variable.extendCollection`) for brand or theme overrides |

Variable types: `color`, `number`, `string`, `boolean`. FigCraft has no
timing or easing variables. Details: `references/token-creation.md`.

---

## 9. Anti-patterns

- Ignoring existing conventions, or skipping code, file and library discovery.
- Expanding a narrow request into unrelated foundations, documentation or a full library.
- All-scopes variables, raw values duplicated in the semantic layer, missing code syntax.
- Components before their foundations.
- Hard-coded fills, strokes, spacing or radii when a variable exists.
- A variant per icon; a matrix over 30; variants left stacked; a set left named `Component 1`.
- Properties added after variants and never bound on the other variants.
- Library components placed and then detached.
- Building on unvalidated work; parallel writes; ids from memory; cleanup by name.
- Screenshots or captures placed in the file as "documentation".

---

## 10. References

Read on demand; do not infer contents from file names.

| Doc | Load when |
|---|---|
| `references/discovery-phase.md` | Inspecting the file and libraries before mutation; code → token import |
| `references/token-creation.md` | Collections, modes, variables, aliases, scopes, code syntax, styles |
| `references/documentation-creation.md` | The scope includes cover or foundations documentation |
| `references/component-creation.md` | Creating a component or variant (with `figcraft-components/reference/component-creation.md`) |
| `references/code-connect-setup.md` | The scope includes Code Connect or variable code syntax |
| `references/naming-conventions.md` | Naming variables, pages, variants or styles |
| `references/error-recovery.md` | A step fails, or abandoned state needs cleanup or resume |

## 11. Scripts

| Script | Purpose | Replaces (figma-generate-library) |
|---|---|---|
| `scripts/inspect.py` | Pages, components, collections, variables, styles, libraries, missing fonts | `inspectFileStructure.js` |
| `scripts/tokens.py` | Collections, modes and tokens (aliases, scopes, code syntax) from a spec; idempotent | `createVariableCollection.js`, `createSemanticTokens.js` |
| `scripts/doc_page.py` | A documentation page with title, description, sections, bound swatches, type specimens | `createDocumentationPage.js` |
| `scripts/validate.py` | Nodes exist with the expected type, name and child count | `validateCreation.js` |
| `scripts/cleanup.py` | Remove exactly the ledger's node, variable and collection ids | `cleanupOrphans.js` |
| `figcraft-components/scripts/variants.py` | A component set from a bound base and an axis matrix, laid out | `createComponentWithVariants.js` |
| — | Binding is one `variable.bind {ids, field, variable}` step per property in a `batch` | `bindVariablesToComponent.js` |
